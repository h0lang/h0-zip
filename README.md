# h0-zip

**A ~95 KB Bandizip-grade zero-dependency native ZIP archiver & extractor written in pure [H0](https://github.com/h0lang/h0) — full RFC 1951 LZ77 + Dynamic Huffman DEFLATE/INFLATE, hardware-accelerated CRC-32, Smart Extract (`--smart`), UTF-8 Korean/CJK filenames, Zip-Slip defense, lossless `d`/`u` archive editing, and JSON listing in a single static binary.**

[![h0-zip CI](https://github.com/h0lang/h0-zip/actions/workflows/ci.yml/badge.svg)](https://github.com/h0lang/h0-zip/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/h0lang/h0-zip?label=release)](https://github.com/h0lang/h0-zip/releases/latest)
[![Built with H0](https://img.shields.io/badge/built%20with-H0%20Tape-ff4e7f)](https://h0lang.com)
[![License](https://img.shields.io/badge/license-Apache%202.0-blue)](LICENSE)

`h0-zip` compiles 4 pure-H0 modules (`src/h0-zip.h0`, `src/zip-deflate.h0`, `src/zip-core.h0`, and platform `mkdir`) into a single **~90 KB Linux x64** or **~103 KB Windows PE64** executable with **zero external dependencies** (no zlib, no libzip, no C runtime).

> Prebuilt Linux x64 and Windows x64 binaries are attached to [GitHub Releases](https://github.com/h0lang/h0-zip/releases/latest).

---

## Bandizip-Grade Features

- **Full RFC 1951 DEFLATE & INFLATE**:
  - **Compression**: LZ77 hash-chain sliding window (32 KB window across 64 KB chunks) + Dynamic Huffman + Fixed Huffman + Stored optimal block selection, with **smart automatic STORE fallback** for incompressible data (PNG/JPEG/random bytes)
  - **Decompression**: All 3 RFC 1951 block types (Stored, Fixed Huffman, Dynamic Huffman) with 9-bit fast table lookup — 100% interoperable with Bandizip, 7-Zip, WinRAR, macOS Archive Utility, Info-ZIP, and Python `zipfile`
- **Hardware-Accelerated CRC-32**: Verifies ISO-HDLC CRC-32 and exact uncompressed length on every extraction and integrity test (`t`), rejecting single-bit corruption
- **Smart Extract (`--smart`)**: Automatically wraps multi-root archives into `<archive_stem>/` while extracting single-root archives directly without double-nesting (`proj/proj/`)
- **UTF-8 International Filenames (EFS Bit 11)**: Full Korean, Japanese, Chinese, and Unicode filename support without mojibake
- **Zip-Slip Security Defense**: Rejects `..` path traversal, leading `/` or `\`, Windows drive prefixes (`C:`), NUL bytes, and enforces a 256 MB per-entry decompression cap
- **Full CLI Command Set**:
  - `h0-zip a [-0] <archive.zip> <file|dir>...` — Create archive (recursive directory traversal)
  - `h0-zip x [-o DIR] [--smart] <archive.zip> [entry]` — Extract with recursive `mkdir -p`
  - `h0-zip l [--json] <archive.zip>` — List entries with method, sizes, compression ratio %, and CRC-32
  - `h0-zip t <archive.zip>` — Test full DEFLATE + CRC-32 integrity in memory
  - `h0-zip p <archive.zip> <entry>` — Pipe single entry bytes directly to stdout
  - `h0-zip d <archive.zip> <entry>` — Delete entry (lossless copy of untouched entries, zero recompression)
  - `h0-zip u [-0] <archive.zip> <file>...` — Update/append entries (lossless copy of untouched entries)

## Build & Run

```sh
git clone https://github.com/h0lang/h0.git
git clone https://github.com/h0lang/h0-zip.git
cd h0-zip

# Linux x64
../h0/h0 build "$PWD/src/h0-zip.h0" \
  --with "$PWD/src/zip-deflate.h0" \
  --with "$PWD/src/zip-core.h0" \
  --with "$PWD/src/mkdir-linux.h0" -o h0-zip

# Create, test, list, and smart-extract
./h0-zip a project.zip src/ README.md
./h0-zip t project.zip
./h0-zip l --json project.zip
./h0-zip x --smart -o out project.zip

# Run 33 Bandizip-grade interop tests (against Python zipfile)
python3 -B tests/test-zip.py ./h0-zip
```

## License

Apache 2.0 — part of the [Project H0](https://h0lang.com) native ecosystem.
