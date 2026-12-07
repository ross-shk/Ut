import sys
import re
from pathlib import Path


def strip_block_comments(text):
    """Replace /* ... */ with spaces, preserving newlines and positions."""
    out = []
    i = 0
    n = len(text)
    in_cmt = False
    while i < n:
        if in_cmt:
            if i + 1 < n and text[i] == "*" and text[i + 1] == "/":
                out.append(" "); out.append(" ")
                i += 2
                in_cmt = False
            else:
                out.append(" ")
                i += 1
        elif i + 1 < n and text[i] == "/" and text[i + 1] == "*":
            out.append(" "); out.append(" ")
            i += 2
            in_cmt = True
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


bad = []
for pat in ("src/**/*.pli", "platform/**/*.pli", "tests/**/*.pli", "examples/**/*.pli", "include/**/*.inc"):
    for path in Path(".").glob(pat):
        if "build" in path.parts or "gen_" in path.name:
            continue
        text = path.read_text()
        lines = text.splitlines()
        # strip block comments from full text to handle multi-line comments
        stripped = strip_block_comments(text)
        s_lines = stripped.splitlines()
        for lineno, line in enumerate(s_lines, 1):
            # preprocessor lines: directive name must be lowercase
            stripped_line = line.lstrip()
            if stripped_line.startswith("%"):
                m = re.match(r"\s*%([A-Za-z_][A-Za-z0-9_]*)", line)
                if m and m.group(1) != m.group(1).lower():
                    bad.append(f"{path}:{lineno}: uppercase preprocessor directive '%{m.group(1)}'")
                continue
            # remove string literals (single-quoted, '' = escaped quote)
            s = re.sub(r"('(?:''|[^'])*')", "''", line)
            for tok in re.findall(r"[A-Za-z_][A-Za-z0-9_]*", s):
                if tok == tok.lower() or tok == tok.upper():
                    continue  # uniform case: fine
                if tok.startswith("U"):
                    continue  # PascalCase public U identifier (e.g. UItemSelectionModel_Select_Row)
                bad.append(f"{path}:{lineno}: mixed-case identifier '{tok}'")
                break

if bad:
    for p in bad:
        print(p, file=sys.stderr)
    sys.exit(1)
