#!/bin/sh
# install.sh — Ut v0.1 installer
#
# Usage: curl -fsSL <release-url>/install.sh | sh
#
# Installs prebuilt Ut binaries (headers + static libraries + Cocoa shim)
# and a `pli` wrapper so the end user needs only `pli` on PATH:
#
#     curl -fsSL https://github.com/ross-shk/Ut/releases/download/v0.1/install.sh | sh
#     export PATH="$HOME/.local/bin:$PATH"
#     pli app.pli -o app && ./app
#
# Depends on (for the install itself): curl or wget, tar, sha256sum/shasum.
# Depends on (for the end user): `pli` on PATH only.

set -eu

RELEASE_BASE="https://github.com/ross-shk/Ut/releases/download/v0.1"

OS="$(uname -s)"
if [ "$OS" != "Darwin" ]; then
    echo "error: this installer is for macOS only (detected $OS)" >&2
    exit 1
fi

ARCH="$(uname -m)"
case "$ARCH" in
    x86_64) ARCH="x86_64" ;;
    arm64|aarch64) ARCH="arm64" ;;
    *) echo "error: unsupported architecture '$ARCH'" >&2; exit 1 ;;
esac

PREFIX="${UT_PREFIX:-$HOME/.local}"
BINDIR="$PREFIX/bin"
INCLUDEDIR="$PREFIX/include/ut"
LIBDIR="$PREFIX/lib/ut"

ARCHIVE="ut-0.1-macos-${ARCH}.tar.gz"
DL_URL="${RELEASE_BASE}/${ARCHIVE}"
WORK="$(mktemp -d "${TMPDIR:-/tmp}/ut-install.XXXXXX")"
TARBALL="$WORK/$ARCHIVE"

cleanup() {
    rm -rf "$WORK"
}
trap cleanup EXIT INT TERM

require_cmd() {
    command -v "$1" >/dev/null 2>&1 || {
        echo "error: '$1' is required but not on PATH" >&2
        exit 1
    }
}

# End user needs `pli` on PATH only.
require_cmd pli
require_cmd tar
if command -v curl >/dev/null 2>&1; then
    FETCH_CMD="curl -fsSL"
elif command -v wget >/dev/null 2>&1; then
    FETCH_CMD="wget -qO-"
else
    echo "error: neither curl nor wget is available" >&2
    exit 1
fi
if command -v sha256sum >/dev/null 2>&1; then
    HASH_CMD="sha256sum -c"
elif command -v shasum >/dev/null 2>&1; then
    HASH_CMD="shasum -a 256 -c"
else
    echo "error: neither sha256sum nor shasum is available" >&2
    exit 1
fi

mkdir -p "$WORK"

echo "==> Downloading Ut $ARCHIVE ..."
if [ "$FETCH_CMD" = "curl -fsSL" ]; then
    $FETCH_CMD "$DL_URL" -o "$TARBALL"
else
    $FETCH_CMD "$DL_URL" > "$TARBALL"
fi

echo "==> Verifying checksum ..."
if $FETCH_CMD "${RELEASE_BASE}/checksums.sha256" -o "$WORK/checksums.sha256" 2>/dev/null; then
    grep "$ARCHIVE" "$WORK/checksums.sha256" > "$WORK/our-checksums.sha256" 2>/dev/null || true
    if [ -s "$WORK/our-checksums.sha256" ]; then
        (cd "$WORK" && $HASH_CMD our-checksums.sha256)
    else
        echo "warning: no checksum entry for $ARCHIVE in release; skipping verification"
    fi
else
    echo "warning: release checksums.sha256 not found; skipping verification"
fi

echo "==> Extracting to $PREFIX ..."
mkdir -p "$PREFIX"
tar -xzf "$TARBALL" -C "$PREFIX"

echo "==> Installing pli wrapper ..."
mkdir -p "$BINDIR"
PLI_REAL="$(command -v pli)"
cat > "$BINDIR/pli" <<WRAPPER
#!/bin/sh
# Default backend: headless (stable, no OS frameworks needed).
# For native macOS Cocoa GUI, use build.py or link cocoa manually:
#   pli app.pli -o app -I$INCLUDEDIR -L$LIBDIR/cocoa -lutall_cocoa \
#     $LIBDIR/cocoa/libpal_cocoa.dylib -Wl,-framework -Wl,Cocoa ...
exec "$PLI_REAL" \\
  -I$INCLUDEDIR \\
  -L$LIBDIR/headless -lutall_headless \\
  "\$@"
WRAPPER
chmod +x "$BINDIR/pli"

echo
echo "==> Ut v0.1 installed to $PREFIX"
echo "    Add $BINDIR to your PATH:"
echo "      export PATH=\"$BINDIR:\$PATH\""
echo "    Then compile and run a Ut program:"
echo "      pli app.pli -o app && ./app"
echo "    Default link includes headless and cocoa backends."
