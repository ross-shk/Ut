#!/usr/bin/env python3
"""Build Linux or macOS prebuilt release archives and SHA-256 manifests."""

from __future__ import annotations

import argparse
import platform as host_platform
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

import build
from package_windows import (
    VERSION,
    collect_objects,
    find_archiver,
    require_executable,
    update_checksums,
)


ROOT = Path(__file__).resolve().parent.parent
PLATFORM_BACKENDS = {
    "linux": ("headless", "wayland", "x11"),
    "macos": ("headless", "cocoa"),
}
PLATFORM_ARCHES = {
    "linux": ("x86_64",),
    "macos": ("arm64", "x86_64"),
}


def host_os_name() -> str:
    if sys.platform.startswith("linux"):
        return "linux"
    if sys.platform == "darwin":
        return "macos"
    raise ValueError(f"unsupported host platform: {sys.platform}")


def normalize_arch(machine: str | None = None) -> str:
    name = (machine or host_platform.machine()).lower()
    if name in ("x86_64", "amd64"):
        return "x86_64"
    if name in ("arm64", "aarch64"):
        return "arm64"
    return name


def build_backend(backend: str, staging: Path, archiver: str, allowed: tuple[str, ...]) -> Path:
    if backend not in allowed:
        raise ValueError(f"unsupported package backend: {backend}")
    if backend == "wayland":
        gen_dir = ROOT / "build" / "gen-wayland"
        if not build.ensure_wayland_protocol() or not (
            (gen_dir / "xdg-shell-protocol.c").is_file()
            and (gen_dir / "xdg-shell-client-protocol.h").is_file()
        ):
            raise RuntimeError("wayland-scanner and wayland-protocols are required")
    if build.build_objects(backend, "release"):
        raise RuntimeError(f"failed to build {backend} release objects")

    outdir = ROOT / "build" / "obj" / f"{backend}-release"
    inputs = build.sources(backend) + build.c_sources(backend)
    objects = collect_objects(inputs, outdir)
    library = staging / "lib" / backend / f"libutall_{backend}.a"
    library.parent.mkdir(parents=True, exist_ok=True)
    library.unlink(missing_ok=True)
    if backend == "x11":
        with tempfile.TemporaryDirectory(prefix="x11-static-shim-") as temporary:
            shim = Path(temporary) / "pal_x11_shim.o"
            compile_static_x11_shim(shim)
            archive_objects(archiver, library, static_x11_object_list(objects, shim))
    else:
        archive_objects(archiver, library, objects)
    if not library.is_file():
        raise RuntimeError(f"archiver did not create {library}")
    print(f"library: {library} ({len(objects)} objects)")
    return library


def archive_objects(archiver: str, library: Path, objects: list[Path]) -> None:
    subprocess.run(
        [archiver, "rcs", str(library), *(str(path) for path in objects)],
        check=True,
    )


def static_x11_object_list(objects: list[Path], shim_obj: Path) -> list[Path]:
    return [shim_obj if path.stem == "pal_x11_shim" else path for path in objects]


def compile_static_x11_shim(output: Path) -> None:
    cflags: list[str] = []
    if shutil.which("pkg-config") is not None:
        try:
            cflags = subprocess.check_output(
                ["pkg-config", "--cflags", "x11"], text=True
            ).split()
        except subprocess.CalledProcessError:
            cflags = []
    if not cflags:
        cflags = ["-I/usr/include"]
    subprocess.run(
        [
            build.CC, "-c", "-DUT_PAL_NO_DLOPEN", *cflags,
            str(ROOT / "platform/x11/pal_x11_shim.c"), "-o", str(output),
        ],
        check=True,
    )


def stage_headers(staging: Path) -> None:
    headers = sorted((ROOT / "include").glob("*.inc"))
    if not headers:
        raise RuntimeError("no generated headers found under include/")
    destination = staging / "include" / "ut"
    destination.mkdir(parents=True, exist_ok=True)
    for header in headers:
        shutil.copy2(header, destination / header.name)
    print(f"headers: staged {len(headers)} files")


LINUX_SUPPORT_FILES = (
    "examples/ut_demo.pli",
    "examples/simple_gui.pli",
)


def stage_support_files(staging: Path, os_name: str) -> None:
    relatives = LINUX_SUPPORT_FILES if os_name == "linux" else ()
    for relative in relatives:
        source = ROOT / relative
        if not source.is_file():
            raise RuntimeError(f"missing support file {relative}")
        destination = staging / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)


def write_tar(staging: Path, archive: Path) -> None:
    archive.parent.mkdir(parents=True, exist_ok=True)
    archive.unlink(missing_ok=True)
    with tarfile.open(archive, "w:gz", format=tarfile.USTAR_FORMAT) as bundle:
        for path in sorted(staging.rglob("*")):
            if path.is_file():
                info = bundle.gettarinfo(
                    str(path), arcname=path.relative_to(staging).as_posix()
                )
                info.uid = info.gid = 0
                info.uname = info.gname = ""
                info.mtime = 0
                with path.open("rb") as stream:
                    bundle.addfile(info, stream)
    print(f"archive: {archive}")


def create_package(
    version: str,
    output: Path,
    checksums: Path,
    os_name: str | None = None,
    arch: str | None = None,
) -> tuple[Path, Path]:
    if not VERSION.fullmatch(version):
        raise ValueError(f"invalid package version: {version}")
    os_name = os_name or host_os_name()
    if os_name not in PLATFORM_BACKENDS:
        raise ValueError(f"unsupported package platform: {os_name}")
    arch = arch or normalize_arch()
    if arch not in PLATFORM_ARCHES[os_name]:
        raise ValueError(f"unsupported {os_name} package architecture: {arch}")
    if arch != normalize_arch():
        raise ValueError(f"cross-architecture packaging is not supported ({arch})")

    require_executable(build.PLI, "PL/I compiler")
    require_executable(build.CC, "C compiler")
    archiver = find_archiver()
    output.mkdir(parents=True, exist_ok=True)

    archive = output / f"ut-{version}-{os_name}-{arch}.tar.gz"
    allowed = PLATFORM_BACKENDS[os_name]
    with tempfile.TemporaryDirectory(prefix=".staging-", dir=output) as temporary:
        staging = Path(temporary)
        stage_headers(staging)
        stage_support_files(staging, os_name)
        for backend in allowed:
            build_backend(backend, staging, archiver, allowed)
        write_tar(staging, archive)
    update_checksums(checksums, archive)
    return archive, checksums


def main() -> int:
    default_os = host_os_name() if sys.platform != "win32" else None
    parser = argparse.ArgumentParser(description="Build a Unix Ut release package")
    parser.add_argument("--platform", choices=sorted(PLATFORM_BACKENDS), default=default_os)
    parser.add_argument("--arch")
    parser.add_argument("--version", default="0.1")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--checksums", type=Path)
    args = parser.parse_args()
    if args.platform is None:
        parser.error("--platform is required on non-Unix hosts")
    output = (
        args.output.resolve()
        if args.output is not None
        else ROOT / "build" / "release" / args.platform
    )
    checksums = args.checksums.resolve() if args.checksums else output / "checksums.sha256"
    create_package(args.version, output, checksums, args.platform, args.arch)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
