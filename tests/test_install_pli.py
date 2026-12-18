#!/usr/bin/env python3
"""Unit tests for the pinned PL/I compiler bootstrap."""

from __future__ import annotations

import hashlib
import io
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ci"))

import install_pli  # noqa: E402


class CompilerArtifactTests(unittest.TestCase):
    def test_supported_hosts_select_exact_pinned_artifacts(self) -> None:
        cases = (
            (
                "Windows",
                "AMD64",
                "pli-windows-x86_64.tar.gz",
                "c04502d589bf972e012f56a521a792559b4707b68e068e72abeae270315c212f",
            ),
            (
                "Linux",
                "x86_64",
                "pli-linux-x86_64.tar.gz",
                "8da8f01343486037ef6a33c6344550f027e53ec28c9395834c6a1a23ad8f94be",
            ),
            (
                "Darwin",
                "arm64",
                "pli-darwin-arm64.tar.gz",
                "4c775dc64558e35553c7561ab1632b3258a06c33a70b75f208b829a9daa7e31b",
            ),
        )
        for system, machine, name, digest in cases:
            with self.subTest(system=system):
                artifact = install_pli.select_asset(system, machine, "v1.0a")
                self.assertEqual(artifact.name, name)
                self.assertEqual(artifact.sha256, digest)

    def test_unsupported_version_and_architecture_fail(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "unsupported PL/I release"):
            install_pli.select_asset("Windows", "AMD64", "v9.0")
        with self.assertRaisesRegex(RuntimeError, "unsupported PL/I host"):
            install_pli.select_asset("Windows", "ARM64", "v1.0a")


class CompilerInstallTests(unittest.TestCase):
    def test_checksum_is_mandatory(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            archive = Path(temporary) / "archive.tar.gz"
            archive.write_bytes(b"compiler archive")
            digest = hashlib.sha256(archive.read_bytes()).hexdigest()

            install_pli.verify_checksum(archive, digest)
            with self.assertRaisesRegex(RuntimeError, "SHA-256 mismatch"):
                install_pli.verify_checksum(archive, "0" * 64)

    def test_install_archive_writes_only_destination_binary(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive = root / "compiler.tar.gz"
            buffer = io.BytesIO()
            with tarfile.open(fileobj=buffer, mode="w:gz") as bundle:
                for name, content in (
                    ("windows-x86_64/pli.exe", b"compiler binary"),
                    ("../../outside.txt", b"must not escape"),
                ):
                    member = tarfile.TarInfo(name)
                    member.size = len(content)
                    member.mode = 0o755
                    bundle.addfile(member, io.BytesIO(content))
            archive.write_bytes(buffer.getvalue())
            destination = root / "install" / "pli.exe"

            install_pli.install_archive(archive, destination, "pli.exe")

            self.assertEqual(destination.read_bytes(), b"compiler binary")
            self.assertEqual(
                [path for path in root.rglob("*") if path.is_file()],
                [archive, destination],
            )

    def test_version_output_must_match_pin(self) -> None:
        with mock.patch("install_pli.subprocess.run") as run:
            run.return_value = subprocess.CompletedProcess(
                ["pli", "--version"],
                0,
                stdout="pli v1.0a (LLVM 23.1.3)\n",
                stderr="",
            )
            self.assertIn("pli v1.0a", install_pli.verify_version(Path("pli"), "v1.0a"))

        with mock.patch("install_pli.subprocess.run") as run:
            run.return_value = subprocess.CompletedProcess(
                ["pli", "--version"],
                0,
                stdout="pli v0.9\n",
                stderr="",
            )
            with self.assertRaisesRegex(RuntimeError, "version mismatch"):
                install_pli.verify_version(Path("pli"), "v1.0a")

    def test_github_export_uses_absolute_compiler_path(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            binary = (root / "toolchain" / "pli.exe").resolve()
            github_env = root / "github-env"
            github_path = root / "github-path"
            environment = {
                "GITHUB_ENV": str(github_env),
                "GITHUB_PATH": str(github_path),
            }
            with mock.patch.dict(os.environ, environment, clear=False):
                install_pli.export_github_environment(binary)

            self.assertEqual(
                github_env.read_text(encoding="utf-8"), f"PLI_BIN={binary}\n"
            )
            self.assertEqual(
                github_path.read_text(encoding="utf-8"), f"{binary.parent}\n"
            )


if __name__ == "__main__":
    unittest.main()
