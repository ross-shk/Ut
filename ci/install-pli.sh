#!/usr/bin/env bash
# Install/pin the PL/I compiler for CI (AI-IMPLEMENTATION.md §8.5).
# Python performs host detection, pinned-hash verification, safe extraction,
# compiler version checks, and GITHUB_PATH export.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"

if [[ -n "${PYTHON:-}" ]]; then
  PYTHON_BIN="$PYTHON"
elif command -v python3 >/dev/null 2>&1; then
  PYTHON_BIN=python3
else
  PYTHON_BIN=python
fi

exec "$PYTHON_BIN" "$ROOT/ci/install_pli.py"
