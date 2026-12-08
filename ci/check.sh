#!/usr/bin/env bash
# Local and CI gate (AI-IMPLEMENTATION.md §8.1). A red gate blocks merge.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
PLI_BIN="${PLI_BIN:-pli}"
PYTHON="${PYTHON:-python3}"
export PLI_BIN

echo "== spec lint =="
"$PYTHON" tools/utpligen.py lint --specs specs

echo "== generated drift =="
"$PYTHON" tools/utpligen.py check --specs specs --out build/gen-check

echo "== docs drift =="
rm -rf build/docs-check
"$PYTHON" tools/utpligen.py docs --specs specs --out build/docs-check
diff -ru docs/api build/docs-check

echo "== documentation validation =="
"$PYTHON" tools/check_docs.py

echo "== packaging =="
"$PYTHON" tools/package.py --check
"$PYTHON" tools/package.py --verify-checksums

echo "== package manager resolve =="
for m in utcore utgui utwidgets utmodelview utnetwork utsq utxml utopengl utprint ut-all; do
  "$PYTHON" tools/utpkg.py resolve "$m" > /dev/null
done

echo "== package manager install =="
rm -rf /tmp/utpkg_install
"$PYTHON" tools/utpkg.py install ut-all /tmp/utpkg_install > /dev/null

echo "== lowercase keywords =="
"$PYTHON" tools/check_lowercase.py

echo "== self-hosting generator compile =="
"$PLI_BIN" --fsyntax-only tools/utpligen.pli

echo "== self-hosting generator parity =="
"$PLI_BIN" tools/utpligen.pli -o /tmp/utpligen_bin 2>/dev/null
/tmp/utpligen_bin > /tmp/utpligen_stdout.txt
rm -rf /tmp/utpligen_python_ref
"$PYTHON" tools/utpligen.py generate --specs specs --out /tmp/utpligen_python_ref
"$PYTHON" tools/utpligen_parity.py /tmp/utpligen_stdout.txt /tmp/utpligen_python_ref

echo "== forbidden tokens =="
matches="$(grep -RInE --include='*.pli' --include='*.inc' \
  '\bPTR\b|OPTIONS\s*\(\s*ASM\s*\)|ENTRY\s*\(\s*['"'"'"]|dcl[[:space:]]+[A-Za-z_][A-Za-z0-9_]*[[:space:]]*\([^)]*\)[[:space:]]+entry|%DECLARE|%ACTIVATE' \
  src include examples tests platform || true)"
if [ -n "$matches" ]; then
  printf '%s\n' "$matches" >&2
  echo "forbidden token found" >&2
  exit 1
fi

echo "== design-guidelines audit =="
"$PYTHON" tools/audit.py --gate

echo "== compile =="
"$PYTHON" tools/build.py --target host --backend headless --config debug --check
"$PYTHON" tools/build.py --target host --backend wayland --config debug --check
"$PYTHON" tools/build.py --target host --backend cocoa --config debug --check
"$PYTHON" tools/build.py --target host --backend win32 --config debug --check
"$PYTHON" tools/build.py --target host --backend x11 --config debug --check

echo "== tests =="
"$PYTHON" tools/run_tests.py --backend headless

echo "== examples =="
"$PYTHON" tools/build.py --target host --backend headless --config debug --examples

echo "OK"
