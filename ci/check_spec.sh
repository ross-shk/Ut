#!/usr/bin/env bash
# Spec/generator/docs subset for spec-only PRs (AI-IMPLEMENTATION.md §8.1).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
PYTHON="${PYTHON:-python3}"

echo "== spec lint =="
"$PYTHON" tools/utpligen.py lint --specs specs

echo "== generated drift =="
"$PYTHON" tools/utpligen.py check --specs specs --out build/gen-check

echo "== docs drift =="
rm -rf build/docs-check
"$PYTHON" tools/utpligen.py docs --specs specs --out build/docs-check
diff -ru docs/api build/docs-check

echo "== design-guidelines audit (G08/G09 only) =="
"$PYTHON" tools/audit.py

echo "SPEC OK"
