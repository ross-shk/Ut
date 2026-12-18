#!/usr/bin/env python3
"""Regression tests for deterministic repository text line endings."""

from __future__ import annotations

from pathlib import Path
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[1]


class RepositoryLineEndingTests(unittest.TestCase):
    def test_generated_text_files_are_pinned_to_lf(self) -> None:
        paths = (
            "include/gen_utcore_ids.inc",
            "src/utcore/gen_utcore_meta.pli",
            "docs/api/utcore.md",
        )
        for path in paths:
            with self.subTest(path=path):
                result = subprocess.run(
                    ["git", "check-attr", "text", "eol", "--", path],
                    cwd=ROOT,
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(f"{path}: text: auto", result.stdout)
                self.assertIn(f"{path}: eol: lf", result.stdout)


if __name__ == "__main__":
    unittest.main()
