#!/usr/bin/env python3
"""CI style gate for PL/I margin (columns 2-72) and modern casing.

- Non-blank records start at column 2 or later and end by column 72 (no tabs).
- Keywords, types, and built-ins are lowercase.
- Public API, PAL, USLOT, metadata, and constant identifiers use their canonical
  spec spelling (StartWithCapitals or documented uppercase constants).
- All other identifiers (locals, parameters, fields, labels) are lowercase.
- Preprocessor directives use lowercase directive names.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from utpli.style import byte_len, canonical_symbols, case_token, lex  # noqa: E402


def main() -> int:
    canonical = canonical_symbols(ROOT)
    bad: list[str] = []
    patterns = (
        "src/**/*.pli", "src/**/*.inc",
        "platform/**/*.pli", "platform/**/*.inc",
        "tests/**/*.pli", "tests/**/*.inc",
        "examples/**/*.pli", "examples/**/*.inc",
        "include/**/*.inc",
        "tools/**/*.pli",
    )
    files = sorted({
        p for pat in patterns for p in ROOT.glob(pat)
        if "build" not in p.parts
    })
    for path in files:
        rel = path.relative_to(ROOT).as_posix()
        text = path.read_text(encoding="utf-8")
        for lineno, line in enumerate(text.splitlines(), 1):
            if "\t" in line:
                bad.append(f"{rel}:{lineno}: tab character in PL/I source")
            if byte_len(line) > 72:
                bad.append(f"{rel}:{lineno}: line exceeds column 72 ({byte_len(line)} bytes)")
            if line and not line[0].isspace():
                bad.append(f"{rel}:{lineno}: code/comment starts in column 1 (must start at column 2+)")

        line_no = 1
        for kind, value in lex(text):
            if kind == "nl":
                line_no += 1
            elif kind == "pre":
                m = re.match(r"\s*%([A-Za-z_][A-Za-z0-9_]*)", value)
                if m and m.group(1) != m.group(1).lower():
                    bad.append(f"{rel}:{line_no}: uppercase preprocessor directive '%{m.group(1)}'")
            elif kind == "id":
                expected = case_token(value, canonical)
                if value != expected:
                    bad.append(f"{rel}:{line_no}: identifier '{value}' should be '{expected}'")

    if bad:
        for item in bad:
            print(item, file=sys.stderr)
        return 1
    print(f"style OK: {len(files)} PL/I files within columns 2-72 and lowercase/StartWithCapitals")
    return 0


if __name__ == "__main__":
    sys.exit(main())
