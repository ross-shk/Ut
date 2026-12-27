#!/usr/bin/env python3
"""Build the Windows prebuilt release archive and merged SHA-256 manifest."""

from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import zipfile

import build


ROOT = Path(__file__).resolve().parent.parent
BACKENDS = ("headless", "win")
WINDOWS_LIBRARY_DIRS = (
    build.MSYS2_UCRT64 / "lib",
    Path("C:/ProgramData/chocolatey/lib/mingw/tools/install/mingw64/x86_64-w64-mingw32/lib"),
    Path("C:/ProgramData/chocolatey/lib/mingw/tools/install/mingw64/opt/lib"),
)
LINK_LIBRARIES = ("libuser32.a", "libgdi32.a", "libws2_32.a", "libsqlite3.a")
VERSION = re.compile(r"^[0-9]+\.[0-9]+(?:\.[0-9]+)?$")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def require_executable(command: str, label: str) -> None:
    if Path(command).is_file() or shutil.which(command) is not None:
        return
    raise RuntimeError(f"{label} not found: {command}")


def find_archiver() -> str:
    configured = os.environ.get("AR")
    if configured:
        require_executable(configured, "static archiver")
        return configured
    for name in ("ar", "llvm-ar"):
        found = shutil.which(name)
        if found is not None:
            return found
    suffix = ".exe" if Path(build.CC).suffix.lower() == ".exe" else ""
    sibling = Path(build.CC).with_name(f"ar{suffix}")
    if sibling.is_file():
        return str(sibling)
    raise RuntimeError("static archiver not found: set AR or install MinGW/LLVM ar")


def collect_objects(sources: list[Path], outdir: Path) -> list[Path]:
    objects = []
    missing = []
    for source in sources:
        candidates = [outdir / f"{source.stem}{suffix}" for suffix in (".o", ".obj")]
        found = next((path for path in candidates if path.is_file()), None)
        if found is None:
            missing.append(str(source))
        else:
            objects.append(found)
    if missing:
        raise RuntimeError("missing objects: " + ", ".join(missing))
    return objects


def build_backend(backend: str, staging: Path, archiver: str) -> Path:
    if backend not in BACKENDS:
        raise ValueError(f"unsupported Windows package backend: {backend}")
    if build.build_objects(backend, "release"):
        raise RuntimeError(f"failed to build {backend} release objects")

    outdir = ROOT / "build" / "obj" / f"{backend}-release"
    inputs = build.sources(backend) + build.c_sources(backend)
    objects = collect_objects(inputs, outdir)
    library = staging / "lib" / backend / f"libutall_{backend}.a"
    library.parent.mkdir(parents=True, exist_ok=True)
    library.unlink(missing_ok=True)
    subprocess.run(
        [archiver, "rcs", str(library), *(str(path) for path in objects)],
        check=True,
    )
    if not library.is_file():
        raise RuntimeError(f"archiver did not create {library}")
    print(f"library: {library} ({len(objects)} objects)")
    return library


def stage_headers(staging: Path) -> None:
    headers = sorted((ROOT / "include").glob("*.inc"))
    if not headers:
        raise RuntimeError("no generated headers found under include/")
    destination = staging / "include" / "ut"
    destination.mkdir(parents=True, exist_ok=True)
    for header in headers:
        shutil.copy2(header, destination / header.name)
    print(f"headers: staged {len(headers)} files")


def stage_link_dependencies(staging: Path) -> None:
    destination = staging / "lib" / "deps"
    destination.mkdir(parents=True, exist_ok=True)
    for name in LINK_LIBRARIES:
        source = next(
            (directory / name for directory in WINDOWS_LIBRARY_DIRS if (directory / name).is_file()),
            None,
        )
        if source is None:
            raise RuntimeError(f"missing Windows link dependency: {name}")
        shutil.copy2(source, destination / name)
    print(f"link dependencies: staged {len(LINK_LIBRARIES)} libraries")


def write_zip(staging: Path, archive: Path) -> None:
    archive.parent.mkdir(parents=True, exist_ok=True)
    archive.unlink(missing_ok=True)
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as bundle:
        for path in sorted(staging.rglob("*")):
            if path.is_file():
                bundle.write(path, path.relative_to(staging).as_posix())
    print(f"archive: {archive}")


def update_checksums(path: Path, archive: Path) -> None:
    pattern = re.compile(
        r"^[0-9a-fA-F]{64}\s+\*?" + re.escape(archive.name) + r"$"
    )
    lines = []
    if path.is_file():
        lines = [
            line
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip() and not pattern.fullmatch(line)
        ]
    lines.append(f"{sha256(archive)}  {archive.name}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(sorted(lines)) + "\n", encoding="utf-8")
    print(f"checksums: {path}")


def create_package(version: str, output: Path, checksums: Path) -> tuple[Path, Path]:
    if not VERSION.fullmatch(version):
        raise ValueError(f"invalid package version: {version}")
    require_executable(build.PLI, "PL/I compiler")
    require_executable(build.CC, "C compiler")
    archiver = find_archiver()
    output.mkdir(parents=True, exist_ok=True)

    archive = output / f"ut-{version}-windows-x86_64.zip"
    with tempfile.TemporaryDirectory(prefix=".staging-", dir=output) as temporary:
        staging = Path(temporary)
        stage_headers(staging)
        stage_link_dependencies(staging)
        for backend in BACKENDS:
            build_backend(backend, staging, archiver)
        write_zip(staging, archive)
    update_checksums(checksums, archive)
    return archive, checksums


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the Ut Windows release package")
    parser.add_argument("--version", default="0.1")
    parser.add_argument("--output", type=Path, default=ROOT / "build" / "release" / "windows")
    parser.add_argument("--checksums", type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    checksums = args.checksums.resolve() if args.checksums else output / "checksums.sha256"
    create_package(args.version, output, checksums)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
