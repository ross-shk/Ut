#!/usr/bin/env python3
"""Build driver: syntax check, object build, and example compilation (§8.1).

The compiler is the oracle (P4). This driver never edits sources and never
silently skips a compile failure; PLI_BIN overrides the compiler executable.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import shutil
import glob
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLI = os.environ.get("PLI_BIN", "pli")
CC = os.environ.get("CC")
if CC is None and os.name == "nt":
    _mingw_gcc = Path(
        "C:/ProgramData/chocolatey/lib/mingw/tools/install/mingw64/bin/gcc.exe")
    if _mingw_gcc.is_file():
        CC = str(_mingw_gcc)
if CC is None:
    for _c in ("cc", "gcc"):
        if shutil.which(_c) is not None:
            CC = _c
            break
if CC is None:
    CC = "cc"


def pli_env() -> dict:
    env = os.environ.copy()
    include = (ROOT / "include").as_posix()
    existing = env.get("PLI_INCLUDE_PATH", "")
    env["PLI_INCLUDE_PATH"] = include + (os.pathsep + existing if existing else "")
    return env


def sources(backend: str) -> list[Path]:
    found = set()
    found.update(ROOT.glob("src/*/*.pli"))
    # A backend that ships its own PAL implementation replaces the common
    # headless platform/pal.pli instead of duplicating its symbols.
    if list(ROOT.glob(f"platform/{backend}/pal_*.pli")):
        pass
    else:
        found.update(ROOT.glob("platform/*.pli"))
    found.update(ROOT.glob(f"platform/{backend}/*.pli"))
    return sorted(path for path in found if path.is_file())

def c_sources(backend: str) -> list[Path]:
    found = set()
    found.update(ROOT.glob("src/*/*.c"))
    found.update(ROOT.glob("src/*/*.m"))
    found.update(ROOT.glob(f"platform/{backend}/*.c"))
    found.update(ROOT.glob(f"platform/{backend}/*.m"))
    if backend == "wayland":
        gen = ROOT / "build" / "gen-wayland" / "xdg-shell-protocol.c"
        if gen.is_file():
            found.add(gen)
    return sorted(path for path in found if path.is_file())


def sqlite_link_args() -> list[str]:
    import platform as _p
    import os
    import subprocess
    if _p.system() == "Darwin":
        sdk = None
        try:
            sdk = subprocess.check_output(["xcrun", "--show-sdk-path"], text=True).strip()
        except Exception:
            sdk = "/Library/Developer/CommandLineTools/SDKs/MacOSX26.2.sdk"
        args = []
        for lib in ("libsqlite3.tbd", "libSystem.tbd"):
            path = os.path.join(sdk, "usr", "lib", lib)
            if os.path.isfile(path):
                args.append(path)
        if args:
            return args
    if _p.system() == "Windows":
        args = []
        for libdir in ("C:/ProgramData/chocolatey/lib/mingw/tools/install/mingw64/opt/lib",
                       "C:/ProgramData/chocolatey/lib/mingw/tools/install/mingw64/x86_64-w64-mingw32/lib"):
            if os.path.isdir(libdir):
                args += ["-L", libdir]
        args += ["-lsqlite3", "-lws2_32"]
        return args
    return ["-lsqlite3"]

def backend_link_args(backend: str) -> list[str]:
    args: list[str] = []
    if backend == "win32":
        args += ["-luser32", "-lgdi32"]
    if backend == "x11":
        libs = []
        if shutil.which("pkg-config") is not None:
            try:
                libs = subprocess.check_output(
                    ["pkg-config", "--libs", "x11"], text=True).split()
            except subprocess.CalledProcessError:
                libs = []
        if not libs:
            for libdir in ("/opt/homebrew/lib", "/opt/X11/lib"):
                if Path(libdir).is_dir():
                    libs += ["-L", libdir]
            libs += ["-lX11"]
        split_libs = []
        for token in libs:
            if token.startswith("-L") and len(token) > 2:
                split_libs += ["-L", token[2:]]
            else:
                split_libs.append(token)
        args += split_libs
    if backend == "wayland":
        libs = []
        if shutil.which("pkg-config") is not None:
            try:
                libs = subprocess.check_output(
                    ["pkg-config", "--libs", "wayland-client"], text=True).split()
            except subprocess.CalledProcessError:
                libs = []
        if not libs:
            libs = ["-lwayland-client"]
        split_libs = []
        for token in libs:
            if token.startswith("-L") and len(token) > 2:
                split_libs += ["-L", token[2:]]
            else:
                split_libs.append(token)
        args += split_libs
    if backend == "cocoa":
        dylib = ROOT / "build" / "obj" / "cocoa-debug" / "libpal_cocoa.dylib"
        if dylib.is_file():
            args.append(str(dylib))
        else:
            args += ["-framework", "Cocoa"]
    args += sqlite_link_args()
    return args

def ensure_wayland_protocol() -> bool:
    """Generate xdg-shell client header + private code via wayland-scanner.

    Outputs land in build/gen-wayland/ (build artifacts, not sources). Returns
    True on success or when outputs already exist. Returns False (without raising)
    when wayland-scanner/wayland-protocols are unavailable, so that --check on
    hosts without Wayland tooling stays unaffected.
    """
    gen_dir = ROOT / "build" / "gen-wayland"
    gen_dir.mkdir(parents=True, exist_ok=True)
    header = gen_dir / "xdg-shell-client-protocol.h"
    code = gen_dir / "xdg-shell-protocol.c"
    if header.is_file() and code.is_file():
        return True
    scanner = None
    if shutil.which("wayland-scanner") is not None:
        scanner = shutil.which("wayland-scanner")
    if scanner is None and shutil.which("pkg-config") is not None:
        try:
            scanner = subprocess.check_output(
                ["pkg-config", "--variable=wayland_scanner", "wayland-scanner"],
                text=True).strip()
        except subprocess.CalledProcessError:
            scanner = None
    if not scanner:
        return False
    protodir = None
    if shutil.which("pkg-config") is not None:
        try:
            protodir = subprocess.check_output(
                ["pkg-config", "--variable=pkgdatadir", "wayland-protocols"],
                text=True).strip()
        except subprocess.CalledProcessError:
            protodir = None
    if not protodir:
        for cand in ("/usr/share/wayland-protocols", "/opt/homebrew/share/wayland-protocols"):
            if Path(cand).is_dir():
                protodir = cand
                break
    if not protodir:
        return False
    xml = Path(protodir) / "stable" / "xdg-shell" / "xdg-shell.xml"
    if not xml.is_file():
        return False
    for args_out in (["client-header", str(xml), str(header)],
                     ["private-code", str(xml), str(code)]):
        result = subprocess.run([scanner] + args_out, capture_output=True, text=True)
        if result.returncode != 0:
            print("FAIL wayland-scanner", file=sys.stderr)
            print(result.stderr.strip()[:2000], file=sys.stderr)
            return False
    return True

def c_object_path(source: Path, outdir: Path) -> Path:
    return outdir / (source.stem + ".o")

def cocoa_dylib(outdir: Path) -> Path:
    return outdir / "libpal_cocoa.dylib"

def ensure_cocoa_dylib(outdir: Path) -> bool:
    """Build the Cocoa shim dylib from platform/cocoa/*.m.

    The Objective-C shim is linked into libpal_cocoa.dylib; it must not also
    appear as a standalone .o in the object directory, because linking that
    object directly would require the Cocoa frameworks on the final link.
    """
    outdir.mkdir(parents=True, exist_ok=True)
    dylib = cocoa_dylib(outdir)
    sources = sorted((ROOT / "platform" / "cocoa").glob("*.m"))
    if dylib.is_file() and all(dylib.stat().st_mtime >= s.stat().st_mtime
                               for s in sources):
        return True
    cmd = [CC, "-shared", "-fobjc-arc"] + [str(x) for x in sources] + [
        "-framework", "Cocoa", "-framework", "Foundation",
        "-framework", "AppKit", "-o", str(dylib)]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print("FAIL cocoa shim", file=sys.stderr)
        print(result.stderr.strip()[:2000], file=sys.stderr)
        return False
    return True

def compile_c(source: Path, outdir: Path) -> int:
    outdir.mkdir(parents=True, exist_ok=True)
    obj = c_object_path(source, outdir)
    cmd = [CC, "-c"]
    if source.suffix == ".m":
        cmd += ["-fobjc-arc"]
    cflags = []
    if "platform/x11" in str(source) and shutil.which("pkg-config") is not None:
        try:
            cflags = subprocess.check_output(
                ["pkg-config", "--cflags", "x11"], text=True).split()
        except subprocess.CalledProcessError:
            cflags = []
    if "platform/wayland" in str(source):
        if shutil.which("pkg-config") is not None:
            try:
                cflags = subprocess.check_output(
                    ["pkg-config", "--cflags", "wayland-client"], text=True).split()
            except subprocess.CalledProcessError:
                cflags = []
        if not cflags:
            for inc in ("/usr/include", "/opt/homebrew/include"):
                if Path(inc).is_dir():
                    cflags += ["-I", inc]
        gen_dir = ROOT / "build" / "gen-wayland"
        if gen_dir.is_dir():
            cflags = ["-I", str(gen_dir)] + cflags
        # warning flags for hand-written shim only
        if source.name != "xdg-shell-protocol.c":
            cflags = ["-Wall", "-Wextra", "-Werror"] + cflags
    split_cflags = []
    for token in cflags:
        if (token.startswith("-I") or token.startswith("-L")) and len(token) > 2:
            split_cflags += [token[:2], token[2:]]
        else:
            split_cflags.append(token)
    if not split_cflags and source.suffix != ".m":
        for inc in ("/opt/homebrew/include", "/opt/X11/include", "/usr/include"):
            if Path(inc).is_dir():
                split_cflags += ["-I", inc]
    if os.name == "nt":
        for inc in ("C:/ProgramData/chocolatey/lib/mingw/tools/install/mingw64/opt/include",
                    "C:/ProgramData/chocolatey/lib/mingw/tools/install/mingw64/x86_64-w64-mingw32/include"):
            if Path(inc).is_dir():
                split_cflags += ["-I", inc]
        for inc in glob.glob("C:/ProgramData/chocolatey/lib/mingw/tools/install/mingw64/lib/gcc/x86_64-w64-mingw32/*/include"):
            if Path(inc).is_dir():
                split_cflags += ["-I", inc]
    cmd += split_cflags
    cmd += [str(source), "-o", str(obj)]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print(f"FAIL {source.relative_to(ROOT)}", file=sys.stderr)
        print(result.stderr.strip()[:2000], file=sys.stderr)
        return 1
    return 0

def ensure_c_objects(backend: str, config: str) -> list[Path]:
    outdir = ROOT / "build" / "obj" / f"{backend}-{config}"
    outdir.mkdir(parents=True, exist_ok=True)
    if backend == "cocoa":
        if not ensure_cocoa_dylib(outdir):
            return []
        objects = [cocoa_dylib(outdir)]
        for source in c_sources(backend):
            if source.suffix != ".c":
                continue
            obj = c_object_path(source, outdir)
            if not obj.is_file():
                if compile_c(source, outdir):
                    return []
            objects.append(obj)
        return objects
    if backend == "wayland":
        ensure_wayland_protocol()
    objects = []
    for source in c_sources(backend):
        obj = c_object_path(source, outdir)
        if not obj.is_file():
            if compile_c(source, outdir):
                return []
        objects.append(obj)
    return objects


def run(cmd: list[str], *, cwd: Path | None = None, timeout: int = 120, creationflags: int = 0):
    try:
        return subprocess.run(cmd, cwd=cwd, env=pli_env(), capture_output=True,
                              text=True, timeout=timeout, creationflags=creationflags)
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"timeout: {' '.join(cmd)}") from exc


def syntax_check(backend: str) -> int:
    failures = 0
    files = sources(backend)
    for source in files:
        result = run([PLI, "-fsyntax-only", str(source)])
        if result.returncode != 0:
            failures += 1
            print(f"FAIL {source.relative_to(ROOT)}", file=sys.stderr)
            print(result.stderr.strip()[:2000], file=sys.stderr)
    print(f"compile check: {len(files) - failures}/{len(files)} files OK")
    return 1 if failures else 0


def build_objects(backend: str, config: str) -> int:
    outdir = ROOT / "build" / "obj" / f"{backend}-{config}"
    outdir.mkdir(parents=True, exist_ok=True)
    failures = 0
    c_inputs = c_sources(backend)
    extra_objects = 0
    if backend == "cocoa":
        # The Objective-C shim is packaged in libpal_cocoa.dylib, not linked
        # as a standalone object. Drop the obsolete duplicate so a plain
        # build/obj/cocoa-debug/*.o link does not pull in the shim twice.
        stale = outdir / "pal_cocoa_shim.o"
        if stale.is_file():
            stale.unlink()
        c_inputs = [source for source in c_inputs if source.suffix != ".m"]
        extra_objects = 1
        if not ensure_cocoa_dylib(outdir):
            failures += 1
    if backend == "wayland":
        ensure_wayland_protocol()
    for source in sources(backend):
        result = run([PLI, "-c", str(source)], cwd=outdir)
        if result.returncode != 0:
            failures += 1
            print(f"FAIL {source.relative_to(ROOT)}", file=sys.stderr)
            print(result.stderr.strip()[:2000], file=sys.stderr)
    for source in c_inputs:
        if compile_c(source, outdir):
            failures += 1
    total = len(sources(backend)) + len(c_inputs) + extra_objects
    print(f"objects: {total - failures}/{total} built in {outdir}")
    return 1 if failures else 0


def compile_examples(backend: str, *, execute: bool = True) -> int:
    outdir = ROOT / "build" / "examples"
    outdir.mkdir(parents=True, exist_ok=True)
    link = sources(backend) + ensure_c_objects(backend, "debug")
    failures = 0
    examples = sorted((ROOT / "examples").glob("*.pli"))
    for example in examples:
        binary = outdir / example.stem
        cmd = [PLI, str(example), *(str(p) for p in link), "-o", str(binary)] + backend_link_args(backend)
        result = run(cmd)
        if result.returncode != 0:
            failures += 1
            print(f"FAIL examples/{example.name}: compile", file=sys.stderr)
            print(result.stderr.strip()[:2000], file=sys.stderr)
            continue
        if execute:
            exe = binary
            if not exe.is_file() and exe.with_suffix(".exe").is_file():
                exe = exe.with_suffix(".exe")
            run_env = os.environ.copy()
            run_result = subprocess.run([str(exe)], env=run_env, capture_output=True,
                                        text=True, timeout=30,
                                        creationflags=0x00000010 if os.name == "nt" else 0)
            output = run_result.stdout + run_result.stderr
            if run_result.returncode != 0 or "FAIL" in output:
                failures += 1
                print(f"FAIL examples/{example.name}: run: {output.strip()[:500]}", file=sys.stderr)
    print(f"examples: {len(examples) - failures}/{len(examples)} OK")
    return 1 if failures else 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Ut build driver")
    parser.add_argument("--target", default="host", choices=["host"])
    parser.add_argument("--backend", default="headless",
                        choices=["headless", "wayland", "cocoa", "win32", "x11"])
    parser.add_argument("--config", default="debug", choices=["debug", "release"])
    parser.add_argument("--check", action="store_true", help="pli -fsyntax-only on every source")
    parser.add_argument("--examples", action="store_true", help="compile and run examples")
    args = parser.parse_args()

    if args.check:
        return syntax_check(args.backend)
    rc = build_objects(args.backend, args.config)
    if rc:
        return rc
    if args.examples:
        return compile_examples(args.backend)
    return 0


if __name__ == "__main__":
    sys.exit(main())
