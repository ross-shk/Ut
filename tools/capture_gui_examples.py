#!/usr/bin/env python3
"""Capture reference Qt C++ and Ut screenshots for the GUI examples on Windows.

Requires Windows, MSVC (vcvars64.bat), MinGW gcc, and the PL/I compiler via
PLI_BIN. Pass --qt-dir pointing at a Qt 6 MSVC installation prefix.

Examples:
    python tools/capture_gui_examples.py --qt-dir build/qt-ref/qt
    python tools/capture_gui_examples.py --qt-dir build/qt-ref/qt --only ut
"""

from __future__ import annotations

import argparse
import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import struct
import subprocess
import sys
import time
import zlib

import build

ROOT = Path(__file__).resolve().parent.parent
CREATE_NEW_CONSOLE = 0x00000010
WM_CLOSE = 0x0010
WM_LBUTTONDOWN = 0x0201
WM_LBUTTONUP = 0x0202
DWMWA_EXTENDED_FRAME_BOUNDS = 9

# (stem, window title, interaction clicks for the _after capture)
EXAMPLES = [
    ("hello", "Hello Ut", []),
    ("simple_gui", "Simple Ut GUI", [(60, 70)]),
    ("calculator", "Calculator",
     [(56, 60), (338, 174), (150, 98), (244, 174)]),
    ("listview", "List View Demo", [(60, 108)]),
    ("tabs", "Tab Demo", [(130, 14)]),
    ("ut_demo", "Ut GUI Demo", [(280, 158), (270, 92)]),
]

class RECT(ctypes.Structure):
    _fields_ = [
        ("left", wintypes.LONG),
        ("top", wintypes.LONG),
        ("right", wintypes.LONG),
        ("bottom", wintypes.LONG),
    ]


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD),
        ("biWidth", wintypes.LONG),
        ("biHeight", wintypes.LONG),
        ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD),
        ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD),
        ("biXPelsPerMeter", wintypes.LONG),
        ("biYPelsPerMeter", wintypes.LONG),
        ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]


def set_thread_dpi(ctx: int) -> None:
    # -1 = DPI_AWARENESS_CONTEXT_UNAWARE, -4 = PER_MONITOR_AWARE_V2.
    ctypes.windll.user32.SetThreadDpiAwarenessContext(ctypes.c_void_p(ctx))


def set_dpi_awareness() -> None:
    set_thread_dpi(-4)


def find_window(title: str, pid: int) -> int:
    user32 = ctypes.windll.user32
    hwnd = user32.FindWindowW(None, title)
    if hwnd:
        proc_id = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(proc_id))
        if proc_id.value == pid and user32.IsWindowVisible(hwnd):
            return int(hwnd)
    # Fall back to enumeration (title or ownership may differ).
    callback_type = ctypes.WINFUNCTYPE(
        wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    found: list[int] = []

    def visit(handle: int, _lparam: int) -> bool:
        proc_id = wintypes.DWORD()
        user32.GetWindowThreadProcessId(handle, ctypes.byref(proc_id))
        if proc_id.value != pid or not user32.IsWindowVisible(handle):
            return True
        length = user32.GetWindowTextLengthW(handle)
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(handle, buf, length + 1)
        if buf.value == title:
            found.append(int(handle))
            return False
        return True

    user32.EnumWindows(callback_type(visit), 0)
    return found[0] if found else 0


def capture_png(hwnd: int, path: Path) -> None:
    user32 = ctypes.windll.user32
    gdi32 = ctypes.windll.gdi32
    prev_ctx = user32.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))
    fr = RECT()
    ctypes.windll.dwmapi.DwmGetWindowAttribute(
        hwnd, DWMWA_EXTENDED_FRAME_BOUNDS,
        ctypes.byref(fr), ctypes.sizeof(fr))
    # Bring the window above any overlapping windows before screen capture.
    user32.SetWindowPos(hwnd, -1, 0, 0, 0, 0, 0x0043)  # TOPMOST|NOMOVE|NOSIZE
    user32.SetForegroundWindow(hwnd)
    time.sleep(0.3)
    width = fr.right - fr.left - 4
    height = fr.bottom - fr.top - 4
    left, top = fr.left + 2, fr.top + 2

    hdc_screen = user32.GetDC(None)
    hdc_mem = gdi32.CreateCompatibleDC(hdc_screen)
    hbmp = gdi32.CreateCompatibleBitmap(hdc_screen, width, height)
    old = gdi32.SelectObject(hdc_mem, hbmp)
    gdi32.BitBlt(hdc_mem, 0, 0, width, height, hdc_screen,
                 left, top, 0x00CC0020)  # SRCCOPY

    header = BITMAPINFOHEADER()
    header.biSize = ctypes.sizeof(header)
    header.biWidth = width
    header.biHeight = -height
    header.biPlanes = 1
    header.biBitCount = 32
    raw = ctypes.create_string_buffer(width * height * 4)
    gdi32.GetDIBits(hdc_mem, hbmp, 0, height, raw,
                    ctypes.byref(header), 0)
    gdi32.SelectObject(hdc_mem, old)
    gdi32.DeleteObject(hbmp)
    gdi32.DeleteDC(hdc_mem)
    user32.ReleaseDC(None, hdc_screen)
    user32.SetWindowPos(hwnd, -2, 0, 0, 0, 0, 0x0043)  # NOTOPMOST
    user32.SetThreadDpiAwarenessContext(prev_ctx)

    pixels = raw.raw
    stride = width * 4
    rows = bytearray()
    for y in range(height):
        start = y * stride
        chunk = pixels[start:start + width * 4]
        row = bytearray(1 + width * 3)
        row[0] = 0
        for x in range(width):
            b = chunk[x * 4]
            g = chunk[x * 4 + 1]
            r = chunk[x * 4 + 2]
            idx = 1 + x * 3
            row[idx] = r
            row[idx + 1] = g
            row[idx + 2] = b
        rows.extend(row)

    def chunk(tag: bytes, data: bytes) -> bytes:
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
           + chunk(b"IDAT", zlib.compress(bytes(rows), 6))
           + chunk(b"IEND", b""))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png)


def click_client(hwnd: int, x: int, y: int) -> None:
    user32 = ctypes.windll.user32
    lparam = (y << 16) | (x & 0xFFFF)
    user32.PostMessageW(hwnd, WM_LBUTTONDOWN, 1, lparam)
    time.sleep(0.05)
    user32.PostMessageW(hwnd, WM_LBUTTONUP, 0, lparam)
    time.sleep(0.25)


def launch(cmd: list[str], env: dict[str, str] | None = None) -> subprocess.Popen:
    return subprocess.Popen(
        cmd, cwd=ROOT, env=env,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True, encoding="utf-8", errors="replace",
        creationflags=CREATE_NEW_CONSOLE,
    )


def capture_ut(out_dir: Path, only: str | None) -> None:
    set_thread_dpi(-1)
    build.CC = os.environ.get("CC", build.CC)
    objects = build.ensure_c_objects("win", "debug")
    for stem, title, clicks in EXAMPLES:
        if only and stem != only:
            continue
        binary = ROOT / "build" / "examples" / f"{stem}.exe"
        cmd = [build.PLI, str(ROOT / "examples" / f"{stem}.pli")]
        cmd += [str(p) for p in build.sources("win")]
        cmd += [str(p) for p in objects]
        cmd += ["-o", str(binary)] + build.backend_link_args("win")
        result = build.run(cmd)
        if result.returncode != 0:
            raise RuntimeError(
                f"compile failed for {stem}:\n{result.stdout}\n{result.stderr}")
        print(f"compiled Ut {stem}")

        proc = launch([str(binary)])
        try:
            hwnd = 0
            deadline = time.monotonic() + 10.0
            while time.monotonic() < deadline:
                hwnd = find_window(title, proc.pid)
                if hwnd or proc.poll() is not None:
                    break
                time.sleep(0.05)
            if not hwnd:
                raise RuntimeError(f"Ut {stem}: window not found")
            time.sleep(0.8)
            capture_png(hwnd, out_dir / f"{stem}.png")
            for x, y in clicks:
                click_client(hwnd, x, y)
            time.sleep(0.4)
            if clicks:
                capture_png(hwnd, out_dir / f"{stem}_after.png")
        finally:
            if proc.poll() is None and stem == "simple_gui":
                try:
                    proc.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    pass
            if proc.poll() is None:
                user32 = ctypes.windll.user32
                if hwnd:
                    user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
        out, err = proc.communicate(timeout=10)
        rc = proc.returncode
        if rc != 0:
            raise RuntimeError(f"Ut {stem} exited rc={rc}: {out}\n{err}")
        print(f"captured Ut {stem} (rc={rc}, out={out.strip()!r})")


def qt_env(qt_dir: Path) -> dict[str, str]:
    env = os.environ.copy()
    env["PATH"] = str(qt_dir / "bin") + os.pathsep + env.get("PATH", "")
    env["QT_QPA_PLATFORM_PLUGIN_PATH"] = str(qt_dir / "plugins" / "platforms")
    return env


def build_qt(qt_dir: Path, out_bin: Path) -> None:
    vcvars = (r"C:\Program Files (x86)\Microsoft Visual Studio\2022"
              r"\BuildTools\VC\Auxiliary\Build\vcvars64.bat")
    if not Path(vcvars).is_file():
        raise RuntimeError(f"vcvars64.bat not found: {vcvars}")
    out_bin.mkdir(parents=True, exist_ok=True)
    bat = ROOT / "build" / "qt-ref" / "build_qt_capture.bat"
    inc = (f'/I"{qt_dir / "include"}" /I"{qt_dir / "include" / "QtCore"}" '
           f'/I"{qt_dir / "include" / "QtGui"}" '
           f'/I"{qt_dir / "include" / "QtWidgets"}"')
    lines = [
        "@echo off",
        f'call "{vcvars}" >nul',
        "if errorlevel 1 exit /b 1",
    ]
    for stem, _title, _clicks in EXAMPLES:
        lines.append(
            f'cl /nologo /MD /std:c++17 /Zc:__cplusplus /permissive- '
            f'/EHsc /utf-8 {inc} /Fo"{out_bin / (stem + ".obj")}" '
            f'/Fe"{out_bin / (stem + ".exe")}" '
            f'"{ROOT / "examples" / "qt_reference" / (stem + ".cpp")}" '
            f'/link "{qt_dir / "lib" / "Qt6Core.lib"}" '
            f'"{qt_dir / "lib" / "Qt6Gui.lib"}" '
            f'"{qt_dir / "lib" / "Qt6Widgets.lib"}" '
            f'"{qt_dir / "lib" / "Qt6EntryPoint.lib"}" shell32.lib '
            f'/SUBSYSTEM:WINDOWS')
        lines.append("if errorlevel 1 exit /b 1")
    bat.parent.mkdir(parents=True, exist_ok=True)
    bat.write_text("\n".join(lines) + "\n", encoding="ascii")
    env = os.environ.copy()
    env["MSYS_NO_PATHCONV"] = "1"
    result = subprocess.run(["cmd.exe", "/c", str(bat)], cwd=ROOT,
                            capture_output=True, text=True, env=env)
    if result.returncode != 0:
        raise RuntimeError(f"Qt build failed:\n{result.stdout}\n{result.stderr}")


def capture_qt(qt_dir: Path, qt_bin: Path, out_dir: Path,
               only: str | None, skip_build: bool) -> None:
    set_thread_dpi(-4)
    if not skip_build:
        build_qt(qt_dir, qt_bin)
    env = qt_env(qt_dir)
    for stem, title, _clicks in EXAMPLES:
        if only and stem != only:
            continue
        exe = qt_bin / f"{stem}.exe"
        for suffix, extra in (("", []), ("_after", ["--after"])):
            if suffix == "_after" and not _clicks:
                continue
            proc = launch([str(exe)] + extra, env=env)
            try:
                hwnd = 0
                deadline = time.monotonic() + 10.0
                while time.monotonic() < deadline:
                    hwnd = find_window(title, proc.pid)
                    if hwnd or proc.poll() is not None:
                        break
                    time.sleep(0.05)
                if not hwnd:
                    raise RuntimeError(f"Qt {stem}: window not found")
                time.sleep(1.2)
                capture_png(hwnd, out_dir / f"{stem}{suffix}.png")
            finally:
                if proc.poll() is None:
                    user32 = ctypes.windll.user32
                    if hwnd:
                        user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
            out, err = proc.communicate(timeout=10)
            rc = proc.returncode
            if rc != 0:
                raise RuntimeError(
                    f"Qt {stem}{suffix} rc={rc}: {out}\n{err}")
            print(f"captured Qt {stem}{suffix}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--qt-dir", type=Path,
                        help="Qt 6 MSVC prefix (bin/, lib/, include/)")
    parser.add_argument("--qt-bin", type=Path,
                        default=ROOT / "build" / "qt-ref" / "bin")
    parser.add_argument("--out", type=Path,
                        default=ROOT / "docs" / "screenshots")
    parser.add_argument("--only", choices=[e[0] for e in EXAMPLES])
    parser.add_argument("--skip-qt-build", action="store_true")
    parser.add_argument("--skip-ut", action="store_true")
    args = parser.parse_args()

    if sys.platform != "win32":
        print("capture_gui_examples.py currently supports Windows only",
              file=sys.stderr)
        return 2
    set_dpi_awareness()
    if not args.skip_ut:
        capture_ut(args.out / "ut-fixed", args.only)
    if args.qt_dir is not None:
        capture_qt(args.qt_dir.resolve(), args.qt_bin.resolve(),
                   args.out / "qt-reference", args.only,
                   args.skip_qt_build)
    return 0


if __name__ == "__main__":
    sys.exit(main())
