#!/usr/bin/env python3
"""Integration tests for the Windows prebuilt-package installer."""

from __future__ import annotations

import functools
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
import unittest
import zipfile
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer


ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / "install.ps1"
ARCHIVE = "ut-0.1-windows-x86_64.zip"
POWERSHELL = next(
    (
        executable
        for name in ("powershell.exe", "powershell", "pwsh")
        if (executable := shutil.which(name)) is not None
    ),
    None,
)


def run_powershell(args: list[str], *, env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    assert POWERSHELL is not None
    return subprocess.run(
        [
            POWERSHELL,
            "-NoLogo",
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            *args,
        ],
        capture_output=True,
        text=True,
        env=env,
        timeout=30,
    )


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        pass


@unittest.skipIf(POWERSHELL is None, "PowerShell is not available")
class PowerShellSyntaxTests(unittest.TestCase):
    def test_architecture_check_uses_windows_powershell_5_1_api(self) -> None:
        installer = INSTALLER.read_text(encoding="utf-8")
        self.assertIn("[Environment]::Is64BitOperatingSystem", installer)
        self.assertNotIn("RuntimeInformation]::OSArchitecture", installer)

    def test_install_ps1_parses(self) -> None:
        path = str(INSTALLER).replace("'", "''")
        script = (
            "$tokens = $null; $errors = $null; "
            f"[System.Management.Automation.Language.Parser]::ParseFile('{path}', "
            "[ref]$tokens, [ref]$errors) | Out-Null; "
            "if ($errors.Count -gt 0) { "
            "$errors | ForEach-Object { Write-Error $_ }; exit 1 }"
        )
        result = run_powershell(["-Command", script])
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


@unittest.skipIf(POWERSHELL is None, "PowerShell is not available")
@unittest.skipUnless(os.name == "nt", "Windows installer integration requires Windows")
class WindowsInstallerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.release = self.root / "release"
        self.release.mkdir()
        self._write_archive()

        handler = functools.partial(QuietHandler, directory=str(self.release))
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.release_base = f"http://127.0.0.1:{self.server.server_port}"

        self.bin_dir = self.root / "bin"
        self.bin_dir.mkdir()
        (self.bin_dir / "pli.cmd").write_text("@echo off\r\nexit /b 0\r\n")

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        self.temp.cleanup()

    def _write_archive(self) -> None:
        payload = self.root / "payload"
        files = {
            "include/ut/gen_utcore_ids.inc": "/* generated test header */\n",
            "lib/headless/libutall_headless.a": "headless library\n",
            "lib/win/libutall_win.a": "windows library\n",
        }
        for relative, content in files.items():
            path = payload / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)

        archive = self.release / ARCHIVE
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as bundle:
            for path in sorted(payload.rglob("*")):
                if path.is_file():
                    bundle.write(path, path.relative_to(payload).as_posix())
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        (self.release / "checksums.sha256").write_text(f"{digest}  {ARCHIVE}\n")

    def _install(self, prefix: Path, env_prefix: Path | None = None) -> subprocess.CompletedProcess:
        env = os.environ.copy()
        env["PATH"] = str(self.bin_dir) + os.pathsep + env.get("PATH", "")
        if env_prefix is not None:
            env["UT_PREFIX"] = str(env_prefix)
        return run_powershell(
            [
                "-File",
                str(INSTALLER),
                "-Prefix",
                str(prefix),
                "-ReleaseBase",
                self.release_base,
            ],
            env=env,
        )

    def test_installs_release_and_prefix_argument_wins(self) -> None:
        prefix = self.root / "installed prefix"
        env_prefix = self.root / "environment prefix"

        result = self._install(prefix, env_prefix)

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        expected = {
            "include/gen_utcore_ids.inc": "/* generated test header */\n",
            "lib/headless/libutall_headless.a": "headless library\n",
            "lib/win/libutall_win.a": "windows library\n",
        }
        for relative, content in expected.items():
            self.assertEqual((prefix / relative).read_text(), content)
        self.assertFalse(env_prefix.exists())

    def test_checksum_mismatch_fails_before_installing(self) -> None:
        (self.release / "checksums.sha256").write_text(f"{'0' * 64}  {ARCHIVE}\n")
        prefix = self.root / "rejected"

        result = self._install(prefix)

        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("SHA-256 mismatch", result.stdout + result.stderr)
        self.assertFalse(prefix.exists())


if __name__ == "__main__":
    unittest.main()
