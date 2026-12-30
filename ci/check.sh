#!/usr/bin/env bash
# Local and CI gate (AI-IMPLEMENTATION.md §8.1). A red gate blocks merge.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
PLI_BIN="${PLI_BIN:-/Users/yarro/.pli/bin/pli}"
PYTHON="${PYTHON:-python3}"
export PLI_BIN

echo "== spec lint =="
"$PYTHON" tools/utpligen.py lint --specs specs

echo "== repository line endings =="
"$PYTHON" tests/test_repository_line_endings.py

echo "== generated drift =="
"$PYTHON" tools/utpligen.py check --specs specs --out build/gen-check

echo "== docs drift =="
rm -rf build/docs-check
"$PYTHON" tools/utpligen.py docs --specs specs --out build/docs-check
diff -ru docs/api build/docs-check

echo "== documentation validation =="
"$PYTHON" tools/check_docs.py

echo "== compiler bootstrap =="
"$PYTHON" tests/test_install_pli.py

echo "== Windows packaging =="
"$PYTHON" tests/test_build_dependencies.py
"$PYTHON" tests/test_install_ps1.py
"$PYTHON" tests/test_package_windows.py
"$PYTHON" tests/test_package_unix.py
"$PYTHON" tests/test_build_linux_gui.py

echo "== packaging =="
"$PYTHON" tools/package.py --check
"$PYTHON" tools/package.py --verify-checksums

echo "== package manager resolve =="
for m in utcore utgui utwidgets utmodelview utnetwork utsq utxml utopengl utprint ut-all; do
  "$PYTHON" tools/utpkg.py resolve "$m" > /dev/null
done

echo "== package manager install =="
rm -rf build/utpkg_install
"$PYTHON" tools/utpkg.py install ut-all build/utpkg_install > /dev/null

echo "== PL/I margin and case style =="
"$PYTHON" tools/check_lowercase.py

if [ "${RUNNER_OS:-}" != "Windows" ]; then
  echo "== self-hosting generator compile =="
  "$PLI_BIN" -O0 -fsyntax-only tools/utpligen.pli

  echo "== self-hosting generator parity =="
  "$PLI_BIN" -O0 tools/utpligen.pli -o build/utpligen_bin.exe 2>/dev/null
  "$PYTHON" -c "import subprocess,pathlib,sys; r=subprocess.run(['build/utpligen_bin.exe'],capture_output=True); pathlib.Path('build/utpligen_stdout.txt').write_bytes(r.stdout); pathlib.Path('build/test-logs').mkdir(parents=True,exist_ok=True); pathlib.Path('build/test-logs/utpligen-stderr.txt').write_bytes(r.stderr); print('utpligen run status:',r.returncode); sys.exit(r.returncode)"
  rm -rf build/utpligen_python_ref
  "$PYTHON" tools/utpligen.py generate --specs specs --out build/utpligen_python_ref
  "$PYTHON" tools/utpligen_parity.py build/utpligen_stdout.txt build/utpligen_python_ref
fi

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
"$PYTHON" tools/build.py --target host --backend win --config debug --check
"$PYTHON" tools/build.py --target host --backend x11 --config debug --check

echo "== tests =="
"$PYTHON" tools/run_tests.py --backend headless

echo "== Qt differential unit tests =="
"$PYTHON" tests/test_qt_diff.py

echo "== Qt differential goldens =="
"$PYTHON" tools/qt_diff.py run --domain core --backend headless

echo "== examples =="
"$PYTHON" tools/build.py --target host --backend headless --config debug --examples

echo "OK"
