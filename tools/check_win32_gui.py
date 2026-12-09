#!/usr/bin/env python3
"""Build simple_gui for Win32 and verify its native window is visible."""

from __future__ import annotations

import ctypes
from ctypes import wintypes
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
    binary = ROOT / "build" / "tests" / "win32_pal_shim_test.exe"
    binary.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        build.CC,
        "-Wall",
        "-Wextra",
        "-Werror",
        str(ROOT / "tests" / "native" / "win32_pal_shim_test.c"),
        str(ROOT / "platform" / "win32" / "pal_win32_shim.c"),
        "-o",
        str(binary),
        "-luser32",
        "-lgdi32",
    ]
    compiled = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if compiled.returncode != 0:
        print("FAIL win32 shim: native test compile", file=sys.stderr)
        print((compiled.stdout + compiled.stderr).strip()[:6000], file=sys.stderr)
        raise SystemExit(1)
    result = subprocess.run(
        [str(binary)], capture_output=True, text=True, timeout=10)
    output = result.stdout + result.stderr
    if result.returncode != 0:
        print(output.strip(), file=sys.stderr)
        raise SystemExit(1)
    print(output.strip())


def compile_example() -> Path:
    for source in build.c_sources("win32"):
        obj = build.c_object_path(
            source, ROOT / "build" / "obj" / "win32-debug")
        if obj.is_file() and obj.stat().st_mtime < source.stat().st_mtime:
            obj.unlink()
    objects = build.ensure_c_objects("win32", "debug")
    binary = ROOT / "build" / "examples" / "simple_gui.exe"
    cmd = [build.PLI, str(ROOT / "examples" / "simple_gui.pli")]
    cmd += [str(path) for path in build.sources("win32")]
    cmd += [str(path) for path in objects]
    cmd += ["-o", str(binary)]
    cmd += build.backend_link_args("win32")
    result = build.run(cmd)
    if result.returncode != 0:
        print("FAIL win32 simple_gui: compile", file=sys.stderr)
        print((result.stdout + result.stderr).strip()[:6000], file=sys.stderr)
        raise SystemExit(1)
    return binary


def find_visible_window() -> tuple[int, int, int, int] | None:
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
        if buffer.value != TITLE:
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
                "FAIL win32 simple_gui: no visible native window titled "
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
                f"FAIL win32 simple_gui: rc={process.returncode}; "
                f"output={(stdout + stderr).strip()!r}",
                file=sys.stderr,
            )
            raise SystemExit(1)
        if elapsed < 4.0:
            print(
                f"FAIL win32 simple_gui: event wait returned after {elapsed:.2f}s",
                file=sys.stderr,
            )
            raise SystemExit(1)
        if "pass simple_gui" not in stdout:
            print(
                f"FAIL win32 simple_gui: missing success output: {stdout!r} {stderr!r}",
                file=sys.stderr,
            )
            raise SystemExit(1)
        print(
            f"PASS win32 simple_gui: visible hwnd=0x{hwnd:x}, "
            f"size={width}x{height}, valid={still_valid}, elapsed={elapsed:.2f}s"
        )
    except subprocess.TimeoutExpired:
        process.kill()
        stdout, stderr = process.communicate()
        print(
            "FAIL win32 simple_gui: process timeout; "
            f"output={(stdout + stderr).strip()!r}",
            file=sys.stderr,
        )
        raise SystemExit(1)
    finally:
        if process.poll() is None:
            process.kill()
            process.communicate()


def main() -> int:
    if os.name != "nt":
        print("SKIP win32 simple_gui: Windows only")
        return 0
    run_shim_tests()
    binary = compile_example()
    verify_window(binary)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
