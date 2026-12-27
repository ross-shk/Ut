#!/usr/bin/env python3
"""Tests for Windows release archive construction and publishing wiring."""

from __future__ import annotations

import hashlib
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock
import zipfile


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import package_windows  # noqa: E402


ARCHIVE = "ut-0.1-windows-x86_64.zip"


class WindowsArchiveTests(unittest.TestCase):
    def test_zip_uses_installer_layout(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            staging = root / "staging"
            files = {
                "include/ut/gen_utcore_ids.inc": b"header\n",
                "lib/headless/libutall_headless.a": b"headless\n",
                "lib/win/libutall_win.a": b"windows\n",
            }
            for relative, content in files.items():
                path = staging / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(content)
            archive = root / ARCHIVE

            package_windows.write_zip(staging, archive)

            with zipfile.ZipFile(archive) as bundle:
                self.assertEqual(set(bundle.namelist()), set(files))
                for relative, content in files.items():
                    self.assertEqual(bundle.read(relative), content)

    def test_stages_native_link_dependencies(self) -> None:
        self.assertTrue(hasattr(package_windows, "stage_link_dependencies"))
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            libraries = root / "libraries"
            libraries.mkdir()
            names = ("libuser32.a", "libgdi32.a", "libws2_32.a", "libsqlite3.a")
            for name in names:
                (libraries / name).write_bytes(name.encode())
            staging = root / "staging"
            with mock.patch.object(package_windows, "WINDOWS_LIBRARY_DIRS", (libraries,)):
                package_windows.stage_link_dependencies(staging)
            for name in names:
                self.assertEqual((staging / "lib" / "win" / name).read_bytes(), name.encode())
            self.assertFalse((staging / "lib" / "deps").exists())

    def test_checksum_update_preserves_other_platforms(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive = root / ARCHIVE
            archive.write_bytes(b"new windows archive")
            old_windows = f"{'0' * 64}  {ARCHIVE}"
            macos = f"{'a' * 64}  ut-0.1-macos-arm64.tar.gz"
            checksums = root / "checksums.sha256"
            checksums.write_text(f"{old_windows}\n{macos}\n")

            package_windows.update_checksums(checksums, archive)

            lines = checksums.read_text().splitlines()
            digest = hashlib.sha256(archive.read_bytes()).hexdigest()
            self.assertEqual(lines, sorted([macos, f"{digest}  {ARCHIVE}"]))
            self.assertNotIn(old_windows, lines)

    def test_missing_object_names_its_source(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            outdir = Path(temporary)
            with self.assertRaisesRegex(RuntimeError, r"alpha[.]pli"):
                package_windows.collect_objects([Path("alpha.pli")], outdir)

    def test_collects_obj_when_o_is_absent(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            outdir = Path(temporary)
            expected = outdir / "alpha.obj"
            expected.write_bytes(b"object")

            self.assertEqual(
                package_windows.collect_objects([Path("alpha.pli")], outdir),
                [expected],
            )


class ReleaseWorkflowTests(unittest.TestCase):
    def test_manual_workflow_builds_and_uploads_release_assets(self) -> None:
        workflow = (ROOT / ".github" / "workflows" / "release-windows.yml").read_text()
        required = (
            "workflow_dispatch:",
            "RELEASE_TAG: v0.1",
            "ci/check.sh",
            "tools/package_windows.py",
            "gh release upload",
            "--clobber",
            "install.ps1",
            "checksums.sha256",
            ARCHIVE,
        )
        for text in required:
            with self.subTest(text=text):
                self.assertIn(text, workflow)


if __name__ == "__main__":
    unittest.main()
