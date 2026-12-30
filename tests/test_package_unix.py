#!/usr/bin/env python3
"""Tests for Linux/macOS release archive construction and publishing wiring."""

from __future__ import annotations

import hashlib
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import package_unix  # noqa: E402
from package_windows import update_checksums  # noqa: E402


ARCHIVE = "ut-0.1-linux-x86_64.tar.gz"


class UnixArchiveTests(unittest.TestCase):
    def test_tar_uses_installer_layout_without_pax_metadata(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            staging = root / "staging"
            files = {
                "include/ut/utcore_ids.inc": b"header\n",
                "lib/headless/libutall_headless.a": b"headless\n",
                "lib/wayland/libutall_wayland.a": b"wayland\n",
                "lib/x11/libutall_x11.a": b"x11\n",
            }
            for relative, content in files.items():
                path = staging / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(content)
            archive = root / ARCHIVE

            package_unix.write_tar(staging, archive)

            with tarfile.open(archive) as bundle:
                self.assertEqual(set(bundle.getnames()), set(files))
                for member in bundle.getmembers():
                    self.assertEqual(member.uid, 0)
                    self.assertEqual(member.pax_headers, {})
                for relative, content in files.items():
                    stream = bundle.extractfile(relative)
                    assert stream is not None
                    self.assertEqual(stream.read(), content)

    def test_linux_backends_match_installer_libraries(self) -> None:
        self.assertEqual(
            package_unix.PLATFORM_BACKENDS["linux"],
            ("headless", "wayland", "x11"),
        )

    def test_stage_support_files_linux_only(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            staging = Path(temporary) / "staging"
            staging.mkdir()
            package_unix.stage_support_files(staging, "linux")
            for relative in package_unix.LINUX_SUPPORT_FILES:
                self.assertTrue((staging / relative).is_file(), relative)

            mac_staging = Path(temporary) / "mac-staging"
            mac_staging.mkdir()
            package_unix.stage_support_files(mac_staging, "macos")
            self.assertFalse(any(mac_staging.rglob("*")))

    def test_build_backend_rejects_unsupported_backend(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(ValueError, "unsupported package backend"):
                package_unix.build_backend("win", Path(temporary), "ar", ("headless",))

    def test_create_package_rejects_cross_architecture(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(ValueError, "cross-architecture"):
                package_unix.create_package(
                    "0.1",
                    Path(temporary),
                    Path(temporary) / "checksums.sha256",
                    os_name="macos",
                    arch="arm64",
                )

    def test_checksum_update_preserves_other_platforms(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive = root / ARCHIVE
            archive.write_bytes(b"new linux archive")
            windows = f"{'0' * 64}  ut-0.1-windows-x86_64.zip"
            macos = f"{'a' * 64}  ut-0.1-macos-arm64.tar.gz"
            checksums = root / "checksums.sha256"
            checksums.write_text(f"{windows}\n{macos}\n")

            update_checksums(checksums, archive)

            lines = checksums.read_text().splitlines()
            digest = hashlib.sha256(archive.read_bytes()).hexdigest()
            self.assertEqual(
                lines, sorted([windows, macos, f"{digest}  {ARCHIVE}"])
            )


class UnixReleaseWiringTests(unittest.TestCase):
    def test_manual_workflow_builds_and_uploads_release_assets(self) -> None:
        workflow = (ROOT / ".github" / "workflows" / "release-linux.yml").read_text()
        required = (
            "workflow_dispatch:",
            "runs-on: ubuntu-24.04",
            "RELEASE_TAG: v0.1",
            "libwayland-dev",
            "libx11-dev",
            "libsqlite3-dev",
            "ci/check.sh",
            "tools/package_unix.py",
            "gh release upload",
            "--clobber",
            "install.sh",
            "checksums.sha256",
            ARCHIVE,
        )
        for text in required:
            with self.subTest(text=text):
                self.assertIn(text, workflow)

    def test_install_sh_parses_and_targets_linux_archive(self) -> None:
        script = (ROOT / "install.sh").read_text()
        self.assertIn(ARCHIVE, script)
        self.assertIn("lib/ut-static-sysroot", script)
        self.assertIn("ut-static-x11.ld", script)
        self.assertIn("libX11.a", script)
        self.assertNotIn("--dynamic-linker", script)
        self.assertNotIn("build_linux_gui.py", script)

    def test_static_x11_object_list_replaces_only_shim(self) -> None:
        objs = [Path("/o/a.o"), Path("/o/pal_x11_shim.o"), Path("/o/b.o")]
        out = package_unix.static_x11_object_list(objs, Path("/tmp/shim.o"))
        self.assertEqual(out, [Path("/o/a.o"), Path("/tmp/shim.o"), Path("/o/b.o")])

    def test_compile_static_x11_shim_defines_no_dlopen(self) -> None:
        from unittest import mock

        with mock.patch.object(package_unix.shutil, "which", return_value=None), \
             mock.patch.object(package_unix.subprocess, "run") as run:
            package_unix.compile_static_x11_shim(Path("/tmp/shim.o"))
        args = run.call_args.args[0]
        self.assertIn("-DUT_PAL_NO_DLOPEN", args)
        subprocess.run(["sh", "-n", str(ROOT / "install.sh")], check=True)


if __name__ == "__main__":
    unittest.main()
