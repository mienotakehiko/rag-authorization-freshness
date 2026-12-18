#!/usr/bin/env python3
"""Rewrite SHA256SUMS for every file of the repository (run after adding or changing files).

Usage:  python3 scripts/update_sha256sums.py
Check:  sha256sum -c SHA256SUMS
"""
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP = {".git", "out", "__pycache__"}


def main():
    files = sorted(p for p in ROOT.rglob("*")
                   if p.is_file() and p.name != "SHA256SUMS" and not SKIP & set(p.relative_to(ROOT).parts))
    lines = [f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(ROOT).as_posix()}\n" for p in files]
    (ROOT / "SHA256SUMS").write_text("".join(lines))
    print(len(files), "files listed in SHA256SUMS")


if __name__ == "__main__":
    main()
