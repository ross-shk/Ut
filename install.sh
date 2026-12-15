#!/bin/sh
# install.sh — Ut v0.1 installer
#
# Usage: curl -fsSL <release-url>/install.sh | sh
#
# Installs prebuilt Ut binaries (headers + static libraries + Cocoa shim)
# into the current directory by default, or into PREFIX via --prefix:
#
#     curl -fsSL https://github.com/ross-shk/Ut/releases/download/v0.1/install.sh | sh
#     pli examples/ut_demo.pli -o ut_demo -L ./lib/headless -lutall_headless && ./ut_demo   # run from the install directory
#
#     # Install into /usr (system-wide):
#     curl -fsSL https://github.com/ross-shk/Ut/releases/download/v0.1/install.sh | sh -s -- --prefix /usr
#     pli examples/ut_demo.pli -o ut_demo -L /usr/lib/headless -lutall_headless && ./ut_demo   # run from /usr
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

PREFIX="."
[ -n "${UT_PREFIX:-}" ] && PREFIX="$UT_PREFIX"
while [ $# -gt 0 ]; do
    case "$1" in
        --prefix) shift; PREFIX="${1:-.}" ;;
        --prefix=*) PREFIX="${1#--prefix=}" ;;
        -p) shift; PREFIX="${1:-.}" ;;
        *) echo "error: unknown option '$1'" >&2; exit 1 ;;
    esac
    shift
done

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
HASH_CMD=""
if command -v sha256sum >/dev/null 2>&1; then
    HASH_CMD="sha256sum -c"
elif command -v shasum >/dev/null 2>&1; then
    HASH_CMD="shasum -a 256 -c"
else
    echo "warning: neither sha256sum nor shasum is available; skipping checksum verification"
fi

mkdir -p "$WORK"

echo "==> Downloading Ut $ARCHIVE ..."
if [ "$FETCH_CMD" = "curl -fsSL" ]; then
    $FETCH_CMD "$DL_URL" -o "$TARBALL"
else
    $FETCH_CMD "$DL_URL" > "$TARBALL"
fi

echo "==> Verifying checksum ..."
if [ -z "$HASH_CMD" ]; then
    echo "warning: no checksum utility available; skipping verification"
elif $FETCH_CMD "${RELEASE_BASE}/checksums.sha256" -o "$WORK/checksums.sha256" 2>/dev/null; then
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
EXTRACT="$WORK/extract"
mkdir -p "$EXTRACT"
tar -xzf "$TARBALL" -C "$EXTRACT"
mkdir -p "$PREFIX/include" "$PREFIX/lib"
cp -R "$EXTRACT/include/ut/." "$PREFIX/include/"
cp -R "$EXTRACT/lib/ut/." "$PREFIX/lib/"

echo
echo "==> Ut v0.1 installed to $PREFIX"
echo "    Headers: $PREFIX/include/"
echo "    Libraries: $PREFIX/lib/"
echo "    Run from the install directory (pli searches ./include/):"
echo "      pli examples/ut_demo.pli -o ut_demo -L ./lib/headless -lutall_headless && ./ut_demo"
echo "    For native macOS Cocoa windows, Xcode Command Line Tools are required:"
echo "      xcode-select --install"
echo "    Build a self-contained binary (no external dylib to bundle):"
echo "      SDK=\$(xcrun --show-sdk-path)"
echo "      SV=\$(xcrun --show-sdk-version)"
echo "      clang -c -arch arm64 -isysroot \"\$SDK\" platform/cocoa/pal_cocoa_shim.m -o pal_cocoa_shim.o"
echo "      pli examples/ut_demo.pli -o ut_demo -I ./include \\"
echo "        ./lib/cocoa/libutall_cocoa.a pal_cocoa_shim.o -lSystem -lobjc \\"
echo "        --extra \"-arch,arm64,-platform_version,macos,\$SV,\$SV,-syslibroot,\$SDK\" \\"
echo "        -Wl,-framework -Wl,Cocoa -Wl,-framework -Wl,Foundation \\"
echo "        -Wl,-framework -Wl,AppKit -Wl,-framework -Wl,CoreFoundation \\"
echo "        -Wl,-framework -Wl,CoreGraphics"
echo "    The resulting binary depends only on macOS system frameworks — no dylib to bundle."
echo "    Then ut_demo can be moved to another Mac and run without the Ut source tree."
