#!/usr/bin/env bash
# Install/pin the PL/I compiler for CI (AI-IMPLEMENTATION.md §8.5).
# v1: PLI_BIN may point at a preinstalled compiler; PLI_VERSION, when set, is
# checked against `pli --version`. A missing compiler is reported, not hidden.
set -euo pipefail
PLI_BIN="${PLI_BIN:-/Users/yarro/.pli/bin/pli}"
EXPECTED="${PLI_VERSION:-}"

if ! command -v "$PLI_BIN" >/dev/null 2>&1; then
  echo "compiler not found: $PLI_BIN" >&2
  echo "set PLI_BIN to the compiler path, or install the pinned PLI_VERSION" >&2
  exit 1
fi

VERSION="$("$PLI_BIN" --version 2>&1 | head -1)"
echo "compiler: $PLI_BIN ($VERSION)"
if [ -n "$EXPECTED" ] && [[ "$VERSION" != *"$EXPECTED"* ]]; then
  echo "version mismatch: expected $EXPECTED, found $VERSION" >&2
  exit 1
fi
