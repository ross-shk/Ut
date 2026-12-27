#!/usr/bin/env python3
"""Build simple_gui and ut_demo for Windows and verify native windows."""

from __future__ import annotations

import ctypes
from ctypes import wintypes
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import time

import build

if os.name == "nt":
    mingw_gcc = Path(
        "C:/ProgramData/chocolatey/lib/mingw/tools/install/mingw64/bin/gcc.exe")
    build.CC = os.environ.get(
        "CC", str(mingw_gcc) if mingw_gcc.is_file() else "gcc")

ROOT = Path(__file__).resolve().parent.parent
TITLE = "Simple Ut GUI"
CREATE_NEW_CONSOLE = 0x00000010


def run_shim_tests() -> None:
    binary = ROOT / "build" / "tests" / "win_pal_shim_test.exe"
    binary.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        build.CC,
        "-Wall",
        "-Wextra",
        "-Werror",
        str(ROOT / "tests" / "native" / "win_pal_shim_test.c"),
        str(ROOT / "platform" / "win" / "pal_win_shim.c"),
        "-o",
        str(binary),
        "-luser32",
        "-lgdi32",
    ]
    compiled = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if compiled.returncode != 0:
        print("FAIL win shim: native test compile", file=sys.stderr)
        print((compiled.stdout + compiled.stderr).strip()[:6000], file=sys.stderr)
        raise SystemExit(1)
    result = subprocess.run(
        [str(binary)], capture_output=True, text=True, timeout=10)
    output = result.stdout + result.stderr
    if result.returncode != 0:
        print(output.strip(), file=sys.stderr)
        raise SystemExit(1)
    print(output.strip())


def compile_example(stem: str = "simple_gui") -> Path:
    for source in build.c_sources("win"):
        obj = build.c_object_path(
            source, ROOT / "build" / "obj" / "win-debug")
        if obj.is_file() and obj.stat().st_mtime < source.stat().st_mtime:
            obj.unlink()
    objects = build.ensure_c_objects("win", "debug")
    binary = ROOT / "build" / "examples" / f"{stem}.exe"
    cmd = [build.PLI, str(ROOT / "examples" / f"{stem}.pli")]
    cmd += [str(path) for path in build.sources("win")]
    cmd += [str(path) for path in objects]
    cmd += ["-o", str(binary)]
    cmd += build.backend_link_args("win")
    result = build.run(cmd)
    if result.returncode != 0:
        print(f"FAIL win {stem}: compile", file=sys.stderr)
        print((result.stdout + result.stderr).strip()[:6000], file=sys.stderr)
        raise SystemExit(1)
    return binary


def find_visible_window(
        title: str = TITLE) -> tuple[int, int, int, int] | None:
    user32 = ctypes.windll.user32
    callback_type = ctypes.WINFUNCTYPE(
        wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    found: list[tuple[int, int, int, int]] = []

    class RECT(ctypes.Structure):
        _fields_ = [
            ("left", wintypes.LONG),
            ("top", wintypes.LONG),
            ("right", wintypes.LONG),
            ("bottom", wintypes.LONG),
        ]

    def visit(hwnd: int, _lparam: int) -> bool:
        if not user32.IsWindowVisible(hwnd):
            return True
        length = user32.GetWindowTextLengthW(hwnd)
        buffer = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buffer, length + 1)
        if buffer.value != title:
            return True
        rect = RECT()
        if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            return True
        width = rect.right - rect.left
        height = rect.bottom - rect.top
        if width > 0 and height > 0:
            found.append((int(hwnd), width, height, user32.IsWindow(hwnd)))
            return False
        return True

    user32.EnumWindows(callback_type(visit), 0)
    return found[0] if found else None


def verify_window(binary: Path) -> None:
    started = time.monotonic()
    process = subprocess.Popen(
        [str(binary)],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=CREATE_NEW_CONSOLE,
    )
    observed = None
    try:
        deadline = started + 8.0
        while time.monotonic() < deadline:
            observed = find_visible_window()
            if observed is not None:
                break
            if process.poll() is not None:
                break
            time.sleep(0.005)
        if observed is None:
            stdout, stderr = process.communicate(timeout=1)
            print(
                "FAIL win simple_gui: no visible native window titled "
                f"{TITLE!r}; process rc={process.returncode}; "
                f"elapsed={time.monotonic() - started:.3f}s; "
                f"output={(stdout + stderr).strip()!r}",
                file=sys.stderr,
            )
            raise SystemExit(1)

        hwnd, width, height, still_valid = observed
        stdout, stderr = process.communicate(timeout=8)
        elapsed = time.monotonic() - started
        if process.returncode != 0:
            print(
                f"FAIL win simple_gui: rc={process.returncode}; "
                f"output={(stdout + stderr).strip()!r}",
                file=sys.stderr,
            )
            raise SystemExit(1)
        if elapsed < 4.0:
            print(
                f"FAIL win simple_gui: event wait returned after {elapsed:.2f}s",
                file=sys.stderr,
            )
            raise SystemExit(1)
        if "pass simple_gui" not in stdout:
            print(
                f"FAIL win simple_gui: missing success output: {stdout!r} {stderr!r}",
                file=sys.stderr,
            )
            raise SystemExit(1)
        print(
            f"PASS win simple_gui: visible hwnd=0x{hwnd:x}, "
            f"size={width}x{height}, valid={still_valid}, elapsed={elapsed:.2f}s"
        )
    except subprocess.TimeoutExpired:
        process.kill()
        stdout, stderr = process.communicate()
        print(
            "FAIL win simple_gui: process timeout; "
            f"output={(stdout + stderr).strip()!r}",
            file=sys.stderr,
        )
        raise SystemExit(1)
    finally:
        if process.poll() is None:
            process.kill()
            process.communicate()


class FILETIME_(ctypes.Structure):
    _fields_ = [("low", wintypes.DWORD), ("high", wintypes.DWORD)]


class BITMAPINFOHEADER_(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG),
        ("biHeight", wintypes.LONG), ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG),
        ("biYPelsPerMeter", wintypes.LONG), ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]


def process_cpu_seconds(process: subprocess.Popen) -> float:
    kernel32 = ctypes.windll.kernel32
    kernel32.OpenProcess.argtypes = [
        wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.GetProcessTimes.argtypes = [
        wintypes.HANDLE] + [ctypes.POINTER(FILETIME_)] * 4
    kernel32.GetProcessTimes.restype = wintypes.BOOL
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel32.OpenProcess(0x1000, False, process.pid)
    if not handle:
        return 0.0
    try:
        times = [FILETIME_() for _ in range(4)]
        if not kernel32.GetProcessTimes(
                handle, *(ctypes.byref(t) for t in times)):
            return 0.0
        ticks = sum((t.high << 32) | t.low for t in times[2:])
        return ticks / 10_000_000.0
    finally:
        kernel32.CloseHandle(handle)


def client_pixels(hwnd: int) -> bytes:
    user32 = ctypes.windll.user32
    gdi32 = ctypes.windll.gdi32
    user32.GetDC.argtypes = [wintypes.HWND]
    user32.GetDC.restype = wintypes.HANDLE
    user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HANDLE]
    gdi32.CreateCompatibleDC.argtypes = [wintypes.HANDLE]
    gdi32.CreateCompatibleDC.restype = wintypes.HANDLE
    gdi32.CreateCompatibleBitmap.argtypes = [
        wintypes.HANDLE, ctypes.c_int, ctypes.c_int]
    gdi32.CreateCompatibleBitmap.restype = wintypes.HANDLE
    gdi32.SelectObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    gdi32.SelectObject.restype = wintypes.HANDLE
    gdi32.BitBlt.argtypes = [wintypes.HANDLE] + [ctypes.c_int] * 4 + [
        wintypes.HANDLE] + [ctypes.c_int] * 2 + [wintypes.DWORD]
    gdi32.GetDIBits.argtypes = [
        wintypes.HANDLE, wintypes.HANDLE, wintypes.UINT, wintypes.UINT,
        ctypes.c_void_p, ctypes.c_void_p, wintypes.UINT]
    gdi32.DeleteObject.argtypes = [wintypes.HANDLE]
    gdi32.DeleteDC.argtypes = [wintypes.HANDLE]

    rect = wintypes.RECT()
    user32.GetClientRect(hwnd, ctypes.byref(rect))
    width, height = rect.right - rect.left, rect.bottom - rect.top
    hdc_src = user32.GetDC(hwnd)
    hdc_mem = gdi32.CreateCompatibleDC(hdc_src)
    hbmp = gdi32.CreateCompatibleBitmap(hdc_src, width, height)
    old = gdi32.SelectObject(hdc_mem, hbmp)
    try:
        gdi32.BitBlt(hdc_mem, 0, 0, width, height, hdc_src,
                     0, 0, 0x00CC0020)  # SRCCOPY
        header = BITMAPINFOHEADER_()
        header.biSize = ctypes.sizeof(header)
        header.biWidth = width
        header.biHeight = -height
        header.biPlanes = 1
        header.biBitCount = 32
        buf = ctypes.create_string_buffer(width * height * 4)
        gdi32.GetDIBits(hdc_mem, hbmp, 0, height, buf,
                        ctypes.byref(header), 0)
        return buf.raw
    finally:
        gdi32.SelectObject(hdc_mem, old)
        gdi32.DeleteObject(hbmp)
        gdi32.DeleteDC(hdc_mem)
        user32.ReleaseDC(hwnd, hdc_src)


def verify_ut_demo(binary: Path) -> None:
    user32 = ctypes.windll.user32
    title = "Ut GUI Demo"
    process = subprocess.Popen(
        [str(binary)], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True, encoding="utf-8", errors="replace",
        creationflags=CREATE_NEW_CONSOLE,
    )
    hwnd = None
    try:
        deadline = time.monotonic() + 8.0
        while time.monotonic() < deadline:
            found = find_visible_window(title)
            if found is not None:
                hwnd = found[0]
                break
            if process.poll() is not None:
                break
            time.sleep(0.05)
        if hwnd is None:
            raise RuntimeError(f"no visible window titled {title!r}")

        time.sleep(0.4)
        cpu0 = process_cpu_seconds(process)
        time.sleep(1.0)
        cpu_delta = process_cpu_seconds(process) - cpu0
        if cpu_delta > 0.3:
            raise RuntimeError(f"idle event loop burned {cpu_delta:.3f}s CPU")

        before = hashlib.sha256(client_pixels(hwnd)).hexdigest()

        def click(x: int, y: int) -> None:
            lparam = (y << 16) | (x & 0xFFFF)
            user32.PostMessageW(hwnd, 0x0201, 1, lparam)  # WM_LBUTTONDOWN
            user32.PostMessageW(hwnd, 0x0202, 0, lparam)  # WM_LBUTTONUP
            time.sleep(0.3)

        # Toggle the "Shout" checkbox; repaint must change client pixels.
        click(280, 158)
        after_toggle = hashlib.sha256(client_pixels(hwnd)).hexdigest()
        if after_toggle == before:
            raise RuntimeError("checkbox click did not repaint new state")

        # Focus line edit, type '!', then click "Say hello".
        click(370, 56)
        user32.PostMessageW(hwnd, 0x0102, 33, 0)  # WM_CHAR '!'
        time.sleep(0.2)
        click(270, 92)
        after_hello = hashlib.sha256(client_pixels(hwnd)).hexdigest()
        if after_hello == after_toggle:
            raise RuntimeError("greet button click did not update output")

        user32.PostMessageW(hwnd, 0x0010, 0, 0)  # WM_CLOSE
        stdout, stderr = process.communicate(timeout=8)
        if process.returncode != 0 or "PASS ut_demo" not in stdout:
            raise RuntimeError(
                f"close failed rc={process.returncode}: "
                f"{stdout!r} {stderr!r}")
        if user32.IsWindow(hwnd):
            raise RuntimeError("native window still exists after close")
        print(f"PASS win ut_demo: idle CPU={cpu_delta:.3f}s/1.0s, "
              f"clicks and typing repainted, WM_CLOSE exited cleanly")
    except Exception as exc:
        if process.poll() is None:
            process.kill()
        stdout, stderr = process.communicate()
        print(f"FAIL win ut_demo: {exc}; output={stdout!r} {stderr!r}",
              file=sys.stderr)
        raise SystemExit(1)
    finally:
        if process.poll() is None:
            process.kill()
            process.communicate()


def main() -> int:
    if os.name != "nt":
        print("SKIP win simple_gui: Windows only")
        return 0
    run_shim_tests()
    binary = compile_example()
    verify_window(binary)
    verify_ut_demo(compile_example("ut_demo"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
