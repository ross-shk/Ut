#!/usr/bin/env python3
"""Simplify %xinclude directives: %xinclude name -> %xinclude name."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PATTERN = re.compile(r"%[xX]include\s+'([^']+)\.inc'")
# only process text files under repo, skip build/.git
SKIP_DIRS = {".git", "build", "__pycache__"}

def transform(text: str) -> str:
    return PATTERN.sub(lambda m: f"%xinclude {m.group(1)}", text)

def main() -> int:
    changed = 0
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        # skip binary-ish
        try:
            data = path.read_bytes()
        except OSError:
            continue
        if b"\0" in data:
            continue
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            continue
        new = transform(text)
        if new != text:
            path.write_text(new, encoding="utf-8")
            changed += 1
    print(f"simplified xinclude in {changed} file(s)")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
PY