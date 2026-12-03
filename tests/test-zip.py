#!/usr/bin/env python3
"""Bandizip-grade comprehensive test & Python zipfile interop suite for h0-zip."""
import json
import os
import random
import shutil
import struct
import subprocess
import sys
import tempfile
import zipfile
import zlib

BIN = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "./h0-zip")


def run_zip(cwd, *args):
    r = subprocess.run([BIN, *args], cwd=cwd, capture_output=True, timeout=30)
    return r.returncode, r.stdout, r.stderr


def main():
    passed = 0

    def check(name, cond, detail=""):
        nonlocal passed
        if not cond:
            raise AssertionError(f"FAIL [{name}]: {detail}")
        passed += 1

    work = tempfile.mkdtemp(prefix="h0-zip-test-")
    try:
        # Prepare test tree: nested dirs, large >100KB compressible file, empty file, incompressible random file, UTF-8 Korean/Japanese files
        os.makedirs(os.path.join(work, "proj", "src"), exist_ok=True)
        os.makedirs(os.path.join(work, "proj", "한글폴더"), exist_ok=True)

        f_main = b"fn main() {\n" + b"    println!(\"Hello Project H0 Bandizip-grade ZIP!\");\n" * 50 + b"}\n"
        f_large = (b"The quick brown fox jumps over the lazy dog. 0123456789! " * 2500)  # ~137 KB (>2 DEFLATE chunks!)
        rng = random.Random(42)
        f_rand = bytes(rng.getrandbits(8) for _ in range(4096))  # incompressible -> should auto-STORE!
        f_kor = "안녕하세요! H0 순수 네이티브 ZIP 압축 테스트입니다.\n".encode("utf-8") * 20

        with open(os.path.join(work, "proj", "src", "main.rs"), "wb") as f:
            f.write(f_main)
        with open(os.path.join(work, "proj", "large.txt"), "wb") as f:
            f.write(f_large)
        with open(os.path.join(work, "proj", "empty.bin"), "wb") as f:
            f.write(b"")
        with open(os.path.join(work, "proj", "random.bin"), "wb") as f:
            f.write(f_rand)
        with open(os.path.join(work, "proj", "한글폴더", "보고서.txt"), "wb") as f:
            f.write(f_kor)

        # 1. Recursive add (h0-zip a)
        rc, out, err = run_zip(work, "a", "proj.zip", "proj")
        check("Recursive add rc", rc == 0, (rc, out, err))
        arch_path = os.path.join(work, "proj.zip")
        check("proj.zip created", os.path.isfile(arch_path))

        # 2. Verify with Python zipfile (true cross-tool interop!)
        with zipfile.ZipFile(arch_path, "r") as zf:
            bad = zf.testzip()
            check("Python zipfile.testzip() passes", bad is None, bad)
            names = set(zf.namelist())
            check("All 5 files present including UTF-8 Korean", {
                "proj/src/main.rs",
                "proj/large.txt",
                "proj/empty.bin",
                "proj/random.bin",
                "proj/한글폴더/보고서.txt",
            } == names, names)
            check("main.rs byte-exact", zf.read("proj/src/main.rs") == f_main)
            check("large.txt (>137KB multi-block DEFLATE) byte-exact", zf.read("proj/large.txt") == f_large)
            check("empty.bin byte-exact", zf.read("proj/empty.bin") == b"")
            check("random.bin byte-exact", zf.read("proj/random.bin") == f_rand)
            check("Korean UTF-8 file byte-exact", zf.read("proj/한글폴더/보고서.txt") == f_kor)
            # Check compression ratio & smart auto-STORE on incompressible random.bin!
            info_large = zf.getinfo("proj/large.txt")
            check("DEFLATE achieves >95% compression on repetitive text", info_large.compress_type == 8 and info_large.compress_size < len(f_large) // 20, (info_large.compress_type, info_large.compress_size))
            info_rand = zf.getinfo("proj/random.bin")
            check("Smart auto-STORE on incompressible random bytes", info_rand.compress_type == 0 and info_rand.compress_size == len(f_rand), (info_rand.compress_type, info_rand.compress_size))

        # 3. h0-zip t (integrity test)
        rc, out, _ = run_zip(work, "t", "proj.zip")
        check("h0-zip t passes", rc == 0 and b"OK (5 entries verified" in out, (rc, out))

        # 4. h0-zip l --json & table
        rc, out_j, _ = run_zip(work, "l", "--json", "proj.zip")
        check("h0-zip l --json rc", rc == 0, (rc, out_j))
        entries = json.loads(out_j.decode("utf-8"))
        check("JSON list has 5 entries", len(entries) == 5, entries)
        by_name = {e["name"]: e for e in entries}
        check("JSON CRC-32 matches zlib.crc32", by_name["proj/large.txt"]["crc32"] == f"{zlib.crc32(f_large) & 0xffffffff:08x}", by_name["proj/large.txt"])

        # 5. h0-zip p (pipe single entry to stdout)
        rc, out_p, _ = run_zip(work, "p", "proj.zip", "proj/src/main.rs")
        check("h0-zip p exact bytes", rc == 0 and out_p == f_main, (rc, len(out_p)))

        # 6. h0-zip x -o extracted (full extraction + recursive mkdir -p)
        rc, out_x, _ = run_zip(work, "x", "-o", "extracted", "proj.zip")
        check("h0-zip x rc", rc == 0, (rc, out_x))
        check("Extracted large.txt matches", open(os.path.join(work, "extracted", "proj", "large.txt"), "rb").read() == f_large)
        check("Extracted Korean file matches", open(os.path.join(work, "extracted", "proj", "한글폴더", "보고서.txt"), "rb").read() == f_kor)

        # 7. Bandizip Smart Extract (--smart):
        # 7a. Single top-level folder (proj.zip) -> NO double nesting!
        rc, _, _ = run_zip(work, "x", "--smart", "-o", "smart_single", "proj.zip")
        check("--smart single-root no double folder", rc == 0 and os.path.isfile(os.path.join(work, "smart_single", "proj", "large.txt")) and not os.path.exists(os.path.join(work, "smart_single", "proj", "proj")))

        # 7b. Multi-root archive -> auto-creates <stem>/ wrapper folder!
        multi_zip = os.path.join(work, "bundle.zip")
        with zipfile.ZipFile(multi_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("a.txt", b"alpha content " * 30)
            zf.writestr("b.txt", b"beta content " * 30)
            zf.comment = b"Created by Python zipfile with comment!"
        rc, _, _ = run_zip(work, "x", "--smart", "-o", "smart_multi", "bundle.zip")
        check("--smart multi-root creates bundle/ folder", rc == 0 and os.path.isfile(os.path.join(work, "smart_multi", "bundle", "a.txt")) and os.path.isfile(os.path.join(work, "smart_multi", "bundle", "b.txt")))
        check("Python-compressed DEFLATE extracted accurately", open(os.path.join(work, "smart_multi", "bundle", "a.txt"), "rb").read() == b"alpha content " * 30)

        # 8. Lossless Delete (h0-zip d) & Update/Append (h0-zip u)
        rc, _, _ = run_zip(work, "d", "proj.zip", "proj/empty.bin")
        check("h0-zip d rc", rc == 0)
        with zipfile.ZipFile(arch_path, "r") as zf:
            check("Deleted entry gone & rest valid", zf.testzip() is None and "proj/empty.bin" not in zf.namelist() and len(zf.namelist()) == 4, zf.namelist())

        with open(os.path.join(work, "extra.txt"), "wb") as f:
            f.write(b"brand new appended file!\n" * 10)
        rc, _, _ = run_zip(work, "u", "proj.zip", "extra.txt")
        check("h0-zip u rc", rc == 0)
        with zipfile.ZipFile(arch_path, "r") as zf:
            check("Updated archive valid & has extra.txt", zf.testzip() is None and zf.read("extra.txt") == b"brand new appended file!\n" * 10 and zf.read("proj/large.txt") == f_large)

        # 9. Corrupt CRC / bit-flip detection
        raw = bytearray(open(multi_zip, "rb").read())
        raw[40] ^= 0xFF  # corrupt compressed data byte
        bad_zip = os.path.join(work, "corrupt.zip")
        open(bad_zip, "wb").write(raw)
        rc_t, _, _ = run_zip(work, "t", "corrupt.zip")
        check("Corrupt ZIP rejected by h0-zip t", rc_t != 0, rc_t)

        # 10. Zip-Slip security defense!
        for evil_name in ["../escape.txt", "sub/../../escape.txt", "/etc/evil.txt", "C:/evil.txt"]:
            evil_zip = os.path.join(work, "evil.zip")
            with zipfile.ZipFile(evil_zip, "w") as zf:
                zf.writestr(evil_name, b"pwned")
            rc_e, _, _ = run_zip(work, "x", "-o", "safe_out", "evil.zip")
            check(f"Zip-Slip blocked ({evil_name})", rc_e != 0 and not os.path.exists(os.path.join(work, "escape.txt")), rc_e)

        # 11. -0 STORE mode
        rc, _, _ = run_zip(work, "a", "-0", "stored.zip", "extra.txt")
        check("h0-zip a -0 rc", rc == 0)
        with zipfile.ZipFile(os.path.join(work, "stored.zip"), "r") as zf:
            check("-0 forces STORE (method 0)", zf.getinfo("extra.txt").compress_type == 0 and zf.read("extra.txt") == b"brand new appended file!\n" * 10)

        print(f"ALL {passed} BANDIZIP-GRADE H0-ZIP TESTS PASSED (DEFLATE/INFLATE, UTF-8 Korean, Smart Extract, Zip-Slip defense, d/u/p/t/l, Python zipfile interop)!")
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
