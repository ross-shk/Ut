#!/usr/bin/env python3
"""Tests for Windows native dependency discovery."""

from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import build  # noqa: E402


class WindowsDependencyTests(unittest.TestCase):
    def test_msys2_include_directory_is_used(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            ucrt64 = Path(temporary) / "ucrt64"
            with mock.patch.object(build, "MSYS2_UCRT64", ucrt64):
                self.assertIn(
                    str(ucrt64 / "include"), build.windows_include_dirs()
                )

    def test_msys2_library_directory_is_used_for_sqlite(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            ucrt64 = Path(temporary) / "ucrt64"
            (ucrt64 / "lib").mkdir(parents=True)
            with (
                mock.patch.object(build, "MSYS2_UCRT64", ucrt64),
                mock.patch("platform.system", return_value="Windows"),
            ):
                arguments = build.sqlite_link_args()
            self.assertEqual(arguments[:2], ["-L", str(ucrt64 / "lib")])

    def test_pkg_config_library_directory_is_used_for_sqlite(self) -> None:
        with (
            mock.patch("platform.system", return_value="Linux"),
            mock.patch("build.shutil.which", return_value="/usr/bin/pkg-config"),
            mock.patch(
                "subprocess.check_output",
                return_value="/usr/lib/x86_64-linux-gnu\n",
            ),
            mock.patch("build.Path.is_file", return_value=True),
        ):
            arguments = build.sqlite_link_args()
        self.assertEqual(
            arguments, [str(Path("/usr/lib/x86_64-linux-gnu") / "libsqlite3.so")]
        )


if __name__ == "__main__":
    unittest.main()
