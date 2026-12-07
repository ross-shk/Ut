#!/usr/bin/env python3
"""Documentation checker (plan Phase 2.3): fences, JSON blocks, local links."""

import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"

errors = []

# Fences + JSON blocks
for md in DOCS.rglob("*.md"):
    text = md.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    fence = None
    buf = []
    in_fence = False
    for i, line in enumerate(lines, 1):
        m = re.match(r"^```(\w*)\s*$", line)
        if m:
            if not in_fence:
                in_fence = True
                fence = m.group(1)
                buf = []
            else:
                # validate JSON fences
                if fence.lower() == "json":
                    joined = "\n".join(buf).strip()
                    if joined:
                        try:
                            json.loads(joined)
                        except Exception as e:
                            errors.append(f"{md}:{i}: invalid JSON: {e}")
                in_fence = False
                fence = None
                buf = []
            continue
        if in_fence:
            buf.append(line)
    if in_fence:
        errors.append(f"{md}: unterminated code fence")

# Local file links
link_re = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
for md in DOCS.rglob("*.md"):
    text = md.read_text(encoding="utf-8", errors="replace")
    for m in link_re.finditer(text):
        target = m.group(1).split("#")[0]
        if not target or target.startswith(("http://", "https://", "mailto:")):
            continue
        path = (md.parent / target).resolve()
        if not path.exists():
            # allow repo-root relative
            alt = (ROOT / target).resolve()
            if not alt.exists():
                print(f"WARNING: {md}: missing link target {target}", file=sys.stderr)

if errors:
    for e in errors:
        print(e, file=sys.stderr)
    print(f"check_docs: {len(errors)} issue(s)", file=sys.stderr)
    sys.exit(1)
print("check_docs: OK")
