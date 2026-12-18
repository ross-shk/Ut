#!/usr/bin/env python3
"""Install a pinned, checksum-verified PL/I compiler for CI workflows."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import os
from pathlib import Path, PurePosixPath
import platform
import shutil
import stat
import subprocess
import tarfile
import urllib.request


ROOT = Path(__file__).resolve().parent.parent
DEFAULT_VERSION = "v1.0a"
DEFAULT_RELEASE_BASE = "https://github.com/ross-shk/pli-llvm/releases/download"


@dataclass(frozen=True)
class Artifact:
    name: str
    sha256: str
    platform_dir: str


ARTIFACTS = {
    "v1.0a": {
        ("Linux", "x86_64"): Artifact(
            "pli-linux-x86_64.tar.gz",
            "8da8f01343486037ef6a33c6344550f027e53ec28c9395834c6a1a23ad8f94be",
            "linux-x86_64",
        ),
        ("Darwin", "arm64"): Artifact(
            "pli-darwin-arm64.tar.gz",
            "4c775dc64558e35553c7561ab1632b3258a06c33a70b75f208b829a9daa7e31b",
            "darwin-arm64",
        ),
        ("Windows", "x86_64"): Artifact(
            "pli-windows-x86_64.tar.gz",
            "c04502d589bf972e012f56a521a792559b4707b68e068e72abeae270315c212f",
            "windows-x86_64",
        ),
    }
}


def select_asset(system: str, machine: str, version: str) -> Artifact:
    artifacts = ARTIFACTS.get(version)
    if artifacts is None:
        raise RuntimeError(f"unsupported PL/I release: {version}")
    architecture = machine.lower()
    if architecture == "amd64":
        architecture = "x86_64"
    elif architecture == "aarch64":
        architecture = "arm64"
    try:
        return artifacts[(system, architecture)]
    except KeyError as exc:
        raise RuntimeError(
            f"unsupported PL/I host for {version}: {system} {machine}"
        ) from exc


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_checksum(path: Path, expected: str) -> None:
    actual = sha256(path)
    if actual.lower() != expected.lower():
        raise RuntimeError(
            f"SHA-256 mismatch for {path.name}: expected {expected}, got {actual}"
        )
    print(f"checksum: {path.name} OK")


def download(url: str, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(url, headers={"User-Agent": "ut-pli-bootstrap"})
    print(f"download: {url}")
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            with destination.open("wb") as output:
                shutil.copyfileobj(response, output, length=1024 * 1024)
    except Exception:
        destination.unlink(missing_ok=True)
        raise


def install_archive(archive: Path, destination: Path, binary_name: str) -> None:
    with tarfile.open(archive, "r:gz") as bundle:
        members = [
            member
            for member in bundle.getmembers()
            if member.isfile() and PurePosixPath(member.name).name == binary_name
        ]
        if len(members) != 1:
            raise RuntimeError(
                f"expected one {binary_name} in {archive.name}, found {len(members)}"
            )
        extracted = bundle.extractfile(members[0])
        if extracted is None:
            raise RuntimeError(f"cannot read {members[0].name} from {archive.name}")
        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary = destination.with_name(destination.name + ".tmp")
        try:
            with extracted, temporary.open("wb") as output:
                shutil.copyfileobj(extracted, output, length=1024 * 1024)
            temporary.chmod(
                temporary.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH
            )
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)
    print(f"installed: {destination}")


def verify_version(binary: Path, expected: str) -> str:
    result = subprocess.run(
        [str(binary), "--version"],
        capture_output=True,
        text=True,
        timeout=30,
    )
    output = (result.stdout + result.stderr).strip()
    if result.returncode != 0:
        raise RuntimeError(f"compiler --version failed: {output}")
    if expected not in output:
        raise RuntimeError(
            f"compiler version mismatch: expected {expected}, got {output}"
        )
    return output


def export_github_environment(binary: Path) -> None:
    binary = binary.resolve()
    github_path = os.environ.get("GITHUB_PATH")
    if github_path:
        with Path(github_path).open("a", encoding="utf-8") as stream:
            stream.write(str(binary.parent) + "\n")
        print(f"PATH: added {binary.parent} for subsequent workflow steps")
    github_env = os.environ.get("GITHUB_ENV")
    if github_env:
        with Path(github_env).open("a", encoding="utf-8") as stream:
            stream.write(f"PLI_BIN={binary}\n")
        print(f"ENV: exported PLI_BIN={binary}")


def resolve_executable(command: str) -> Path | None:
    direct = Path(command)
    if direct.is_file():
        return direct.resolve()
    found = shutil.which(command)
    return Path(found).resolve() if found else None


def main() -> int:
    version = os.environ.get("PLI_VERSION") or DEFAULT_VERSION
    system = platform.system()
    artifact = select_asset(system, platform.machine(), version)
    binary_name = "pli.exe" if system == "Windows" else "pli"
    prefix = Path(
        os.environ.get("PLI_HOME", str(ROOT / "build" / "toolchain"))
    ).resolve()
    installed = prefix / version / artifact.platform_dir / binary_name

    configured = os.environ.get("PLI_BIN") or "pli"
    binary = resolve_executable(configured)
    if binary is None:
        binary = installed
        if not binary.is_file():
            archive = prefix / "archives" / version / artifact.name
            if not archive.is_file():
                base_url = (
                    os.environ.get("PLI_RELEASE_BASE") or DEFAULT_RELEASE_BASE
                ).rstrip("/")
                download(f"{base_url}/{version}/{artifact.name}", archive)
            verify_checksum(archive, artifact.sha256)
            install_archive(archive, binary, binary_name)

    version_output = verify_version(binary, version)
    export_github_environment(binary)

    print(f"compiler: {binary}")
    print(version_output.splitlines()[0])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
