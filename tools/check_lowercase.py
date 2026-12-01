import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from utpli.emit import _lower_line

bad = []
for pat in ("src/**/*.pli", "platform/**/*.pli", "tests/**/*.pli", "examples/**/*.pli", "include/**/*.inc"):
    for path in Path(".").glob(pat):
        if "build" in path.parts:
            continue
        original = path.read_text()
        lowered = "\n".join(_lower_line(line) for line in original.splitlines())
        if original.endswith("\n"):
            lowered += "\n"
        if lowered != original:
            bad.append(str(path))
if bad:
    for p in bad:
        print("UPPERCASE KEYWORD: " + p, file=sys.stderr)
    sys.exit(1)
