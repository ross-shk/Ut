#!/bin/sh
# install.sh — Ut v0.1 installer
#
# Usage: curl -fsSL <release-url>/install.sh | sh
#
# Installs prebuilt Ut binaries (headers + static libraries + shims)
# into the current directory by default, or into PREFIX via --prefix:
#
#     curl -fsSL https://github.com/ross-shk/Ut/releases/download/v0.1/install.sh | sh
#
#     # Install into /usr/local (system-wide):
#     curl -fsSL https://github.com/ross-shk/Ut/releases/download/v0.1/install.sh | sh -s -- --prefix /usr/local
#
# Depends on (for the install itself): curl or wget, tar, sha256sum/shasum.
# Depends on (for the end user): `pli` on PATH only.

set -eu

RELEASE_BASE="${UT_RELEASE_BASE:-https://github.com/ross-shk/Ut/releases/download/v0.1}"

OS="$(uname -s)"
ARCH="$(uname -m)"
case "$OS-$ARCH" in
    Darwin-x86_64)   OS_NAME="macos"   ; ARCH_NAME="x86_64" ; ARCHIVE="ut-0.1-macos-x86_64.tar.gz" ;;
    Darwin-arm64|Darwin-aarch64) OS_NAME="macos"   ; ARCH_NAME="arm64" ; ARCHIVE="ut-0.1-macos-arm64.tar.gz" ;;
    Linux-x86_64)    OS_NAME="linux"   ; ARCH_NAME="x86_64" ; ARCHIVE="ut-0.1-linux-x86_64.tar.gz" ;;
    *)
        echo "error: unsupported platform '$OS $ARCH' (supported: macOS x86_64/arm64, Linux x86_64)" >&2
        exit 1
        ;;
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
    FETCH_KIND="curl"
elif command -v wget >/dev/null 2>&1; then
    FETCH_KIND="wget"
else
    echo "error: neither curl nor wget is available" >&2
    exit 1
fi

fetch_to() {
    if [ "$FETCH_KIND" = "curl" ]; then
        curl -fsSL "$1" -o "$2"
    else
        wget -qO "$2" "$1"
    fi
}

HASH_CMD=""
if command -v sha256sum >/dev/null 2>&1; then
    HASH_CMD="sha256sum -c"
elif command -v shasum >/dev/null 2>&1; then
    HASH_CMD="shasum -a 256 -c"
else
    echo "warning: neither sha256sum nor shasum is available; skipping checksum verification"
fi

mkdir -p "$WORK"

CACHE_BUST="cb=$(date +%s)"

echo "==> Downloading Ut $ARCHIVE ..."
fetch_to "$DL_URL?$CACHE_BUST" "$TARBALL"

echo "==> Verifying checksum ..."
if [ -z "$HASH_CMD" ]; then
    echo "warning: no checksum utility available; skipping verification"
elif fetch_to "${RELEASE_BASE}/checksums.sha256?$CACHE_BUST" "$WORK/checksums.sha256" 2>/dev/null; then
    awk -v name="$ARCHIVE" '{
        n = $2
        sub(/^\*/, "", n)
        if (n == name) print $1 "  " name
    }' "$WORK/checksums.sha256" > "$WORK/our-checksums.sha256"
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
cp -R "$EXTRACT/lib/." "$PREFIX/lib/"
if [ -d "$EXTRACT/tools" ]; then
    mkdir -p "$PREFIX/tools"
    cp -R "$EXTRACT/tools/." "$PREFIX/tools/"
fi
if [ -d "$EXTRACT/examples" ]; then
    mkdir -p "$PREFIX/examples"
    cp -R "$EXTRACT/examples/." "$PREFIX/examples/"
fi

echo
echo "==> Ut v0.1 installed to $PREFIX"
echo "    Headers: $PREFIX/include/"
echo "    Libraries: $PREFIX/lib/"
if [ "$OS_NAME" = "linux" ]; then
    echo "    Install GUI link deps: build-essential libsqlite3-dev libcairo2 and libx11-dev"
    echo "    (or libwayland-dev for Wayland)."
    echo "    Then build a native GUI binary from $PREFIX:"
    echo "      python3 tools/build_linux_gui.py examples/ut_demo.pli -o ut_demo --backend x11"
    echo "      python3 tools/build_linux_gui.py examples/ut_demo.pli -o ut_demo --backend wayland"
else
    echo "    Run from the install directory (pli searches ./include/):"
    echo "      pli examples/ut_demo.pli -o ut_demo -L ./lib/headless -lutall_headless && ./ut_demo"
    echo "    For native macOS Cocoa windows, Xcode Command Line Tools are required:"
    echo "      xcode-select --install"
    echo "    Build a native Cocoa GUI binary:"
    echo "      SDK=\$(xcrun --show-sdk-path)"
    echo "      SV=\$(xcrun --show-sdk-version)"
    echo "      pli examples/ut_demo.pli -o ut_demo \\"
    echo "        ./lib/cocoa/libutall_cocoa.a -lSystem -lobjc \\"
    echo "        --extra \"-arch,\$ARCH_NAME,-platform_version,macos,\$SV,\$SV,-syslibroot,\$SDK\" \\"
    echo "        -Wl,-framework -Wl,Cocoa -Wl,-framework -Wl,Foundation \\"
    echo "        -Wl,-framework -Wl,AppKit -Wl,-framework -Wl,CoreFoundation \\"
    echo "        -Wl,-framework -Wl,CoreGraphics"
    echo "    The resulting binary depends only on macOS system frameworks — no dylib to bundle."
fi
if [ "$OS_NAME" = "macos" ]; then
    echo "    Then ut_demo can be moved to another machine of the same platform and run"
    echo "    without the Ut source tree."
fi
