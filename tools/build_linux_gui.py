#!/usr/bin/env python3
"""Link a Linux X11 or Wayland GUI program dynamically against system glibc.

pli v1.0a defaults to a static embedded-libc link. Ut's Linux PAL shims load
libcairo.so.2 at runtime and link shared libX11/libwayland-client, which requires
a normal dynamic glibc executable with a single C library. This driver supplies
glibc crt objects through a temporary-style sysroot directory (empty libc.a,
libm.a, and libpli_builtins archives plus -lc/-lm in dynamic mode).
"""

from __future__ import annotations

import argparse
from contextlib import nullcontext
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent.parent
BACKEND_SYSTEM_LIBS = {
    "x11": ("-lX11",),
    "wayland": ("-lwayland-client",),
}
BACKEND_SHARED_PROBES = {
    "x11": "libX11.so",
    "wayland": "libwayland-client.so",
}
EMPTY_ARCHIVE = b"!<arch>\n"


def find_tool(name: str, fallback: str) -> str:
    configured = os.environ.get(name.upper())
    if configured:
        return configured
    found = shutil.which(fallback)
    if found is None:
        raise RuntimeError(f"{fallback} not found on PATH (set {name.upper()})")
    return found


def cc_output(cc: str, flag: str) -> str:
    result = subprocess.run(
        [cc, flag], capture_output=True, text=True, check=False
    )
    if result.returncode != 0:
        raise RuntimeError(f"{cc} {flag} failed: {result.stderr.strip()}")
    return result.stdout.strip()


def cc_file_path(cc: str, filename: str) -> Path | None:
    candidate = Path(cc_output(cc, f"-print-file-name={filename}"))
    if candidate.is_absolute() and candidate.is_file():
        return candidate.resolve()
    return None


def unique_existing(paths: list[Path]) -> list[Path]:
    seen: set[Path] = set()
    result = []
    for path in paths:
        resolved = path.resolve()
        if resolved.is_dir() and resolved not in seen:
            seen.add(resolved)
            result.append(resolved)
    return result


def find_lib_dirs(cc: str, backend: str, extra: list[Path] | None = None) -> list[Path]:
    candidates: list[Path] = list(extra or [])
    for entry in os.environ.get("LIBRARY_PATH", "").split(os.pathsep):
        if entry:
            candidates.append(Path(entry))
    multiarch = cc_output(cc, "-print-multiarch")
    if multiarch and "/" not in multiarch:
        candidates += [Path("/usr/lib") / multiarch, Path("/lib") / multiarch]
    for name in ("libc.so", BACKEND_SHARED_PROBES[backend]):
        resolved = cc_file_path(cc, name)
        if resolved is not None:
            candidates.append(resolved.parent)
    candidates.append(Path("/usr/lib/x86_64-linux-gnu"))
    return unique_existing(candidates)


def find_loader(cc: str) -> str:
    for candidate in (
        Path("/lib64/ld-linux-x86-64.so.2"),
        Path("/lib/x86_64-linux-gnu/ld-linux-x86-64.so.2"),
        cc_file_path(cc, "ld-linux-x86-64.so.2"),
    ):
        if candidate is not None and candidate.is_file():
            return str(candidate)
    raise RuntimeError("dynamic loader ld-linux-x86-64.so.2 not found")


def prepare_sysroot(cc: str, sysroot: Path) -> Path:
    arch_dir = sysroot / "x86_64"
    arch_dir.mkdir(parents=True, exist_ok=True)
    for name in ("crt1.o", "crti.o", "crtn.o"):
        source = cc_file_path(cc, name)
        if source is None:
            raise RuntimeError(f"glibc startup object {name} not found via {cc}")
        link = arch_dir / name
        if link.is_symlink() or link.exists():
            link.unlink()
        link.symlink_to(source)
    for name in ("libc.a", "libm.a", "libpli_builtins-x86_64.a"):
        (arch_dir / name).write_bytes(EMPTY_ARCHIVE)
    return sysroot


def build_command(
    pli: str,
    source: Path,
    output: Path,
    backend: str,
    lib_dir: Path,
    include_dirs: list[Path],
    sysroot: Path,
    loader: str,
    lib_dirs: list[Path],
) -> list[str]:
    archive = lib_dir / backend / f"libutall_{backend}.a"
    cmd = [
        pli,
        "--sysroot",
        str(sysroot),
        str(source),
        "-o",
        str(output),
        str(archive),
        f"-Wl,--dynamic-linker={loader}",
    ]
    for path in lib_dirs:
        cmd += ["-L", str(path)]
    cmd += ["-Wl,-Bdynamic", "-lc", "-lm", *BACKEND_SYSTEM_LIBS[backend]]
    cmd += ["-ldl", "-lsqlite3"]
    for path in include_dirs:
        cmd += ["-I", str(path)]
    return cmd


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("source", type=Path, nargs="?", default=Path("examples/ut_demo.pli"))
    parser.add_argument("-o", "--output", type=Path)
    parser.add_argument("--backend", choices=sorted(BACKEND_SYSTEM_LIBS), default="x11")
    parser.add_argument(
        "--prefix",
        type=Path,
        default=Path("."),
        help="installation prefix containing lib/<backend>/ (default: current directory)",
    )
    parser.add_argument(
        "--lib-dir",
        type=Path,
        action="append",
        default=[],
        help="extra library search directory (repeatable; LIBRARY_PATH is also used)",
    )
    parser.add_argument("--sysroot-dir", type=Path)
    args = parser.parse_args()

    if sys.platform != "linux":
        parser.error("Linux GUI linking is only supported on Linux hosts")

    prefix = args.prefix.resolve()
    archive = prefix / "lib" / args.backend / f"libutall_{args.backend}.a"
    if not archive.is_file():
        print(f"error: missing prebuilt library {archive}", file=sys.stderr)
        return 1
    source = args.source.resolve()
    if not source.is_file():
        print(f"error: missing source file {source}", file=sys.stderr)
        return 1

    include_dirs = unique_existing(
        [prefix / "include", ROOT / "include"]
    )

    try:
        pli = find_tool("PLI_BIN", "pli")
        cc = find_tool("CC", "cc") if shutil.which("cc") else find_tool("CC", "gcc")
        loader = find_loader(cc)
        lib_dirs = find_lib_dirs(cc, args.backend, args.lib_dir)
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    output = (args.output or Path(source.stem)).resolve()
    context = (
        nullcontext(args.sysroot_dir.resolve())
        if args.sysroot_dir is not None
        else tempfile.TemporaryDirectory(prefix="ut-gui-sysroot-")
    )
    with context as temporary:
        sysroot_path = prepare_sysroot(cc, Path(temporary))
        cmd = build_command(
            pli, source, output, args.backend, prefix / "lib", include_dirs,
            sysroot_path, loader, lib_dirs,
        )
        env = os.environ.copy()
        include_env = [str(path) for path in include_dirs]
        if env.get("PLI_INCLUDE_PATH"):
            include_env.append(env["PLI_INCLUDE_PATH"])
        env["PLI_INCLUDE_PATH"] = os.pathsep.join(include_env)

        print("linking:", shlex.join(cmd))
        result = subprocess.run(cmd, env=env)
        if result.returncode != 0:
            return result.returncode
    print(f"built native {args.backend} GUI binary: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
