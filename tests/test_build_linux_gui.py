#!/usr/bin/env python3
"""Unit tests for the Linux native GUI dynamic link driver."""

from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import build_linux_gui  # noqa: E402


class LinuxGuiLinkTests(unittest.TestCase):
    def test_prepare_sysroot_uses_crt_and_empty_archives(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            fake_crt = {}
            for name in ("crt1.o", "crti.o", "crtn.o"):
                path = root / name
                path.write_bytes(b"crt")
                fake_crt[name] = path
            with mock.patch.object(
                build_linux_gui, "cc_file_path", side_effect=lambda cc, name: fake_crt[name]
            ):
                sysroot = build_linux_gui.prepare_sysroot("cc", root / "sysroot")
            for name in ("crt1.o", "crti.o", "crtn.o"):
                link = sysroot / "x86_64" / name
                self.assertTrue(link.is_symlink())
                self.assertEqual(link.resolve(), fake_crt[name])
            for name in ("libc.a", "libm.a", "libpli_builtins-x86_64.a"):
                self.assertEqual((sysroot / "x86_64" / name).read_bytes(), b"!<arch>\n")

    def test_build_command_uses_dynamic_glibc_and_x11_archive(self) -> None:
        cmd = build_linux_gui.build_command(
            pli="pli",
            source=Path("app.pli"),
            output=Path("app"),
            backend="x11",
            lib_dir=Path("/opt/ut/lib"),
            include_dirs=[Path("/opt/ut/include")],
            sysroot=Path("/tmp/sysroot"),
            loader="/lib64/ld-linux-x86-64.so.2",
            lib_dirs=[Path("/usr/lib/x86_64-linux-gnu")],
        )
        self.assertIn("--sysroot", cmd)
        self.assertIn("-Wl,-Bdynamic", cmd)
        self.assertIn("-lX11", cmd)
        self.assertIn("-lsqlite3", cmd)
        self.assertIn("/opt/ut/lib/x11/libutall_x11.a", cmd)
        self.assertNotIn("-Wl,-Bstatic", cmd)
        self.assertLess(cmd.index("-Wl,-Bdynamic"), cmd.index("-lX11"))
        self.assertIn("-lc", cmd[cmd.index("-Wl,-Bdynamic"):])

    def test_wayland_command_links_wayland_client(self) -> None:
        cmd = build_linux_gui.build_command(
            pli="pli",
            source=Path("app.pli"),
            output=Path("app"),
            backend="wayland",
            lib_dir=Path("lib"),
            include_dirs=[],
            sysroot=Path("/tmp/sysroot"),
            loader="/lib64/ld-linux-x86-64.so.2",
            lib_dirs=[],
        )
        self.assertIn("-lwayland-client", cmd)
        self.assertIn("lib/wayland/libutall_wayland.a", cmd)


if __name__ == "__main__":
    unittest.main()
