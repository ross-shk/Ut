#!/usr/bin/env python3
from __future__ import annotations

import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from qtdiff.compare import compare_results  # noqa: E402
from qtdiff.model import load_cases, validate_golden  # noqa: E402
from qtdiff.runner import update_golden  # noqa: E402


class JsonFixtureMixin:
    def write_json(self, root: Path, name: str, value: object) -> Path:
        path = root / name
        path.write_text(json.dumps(value), encoding="utf-8")
        return path


class ModelTests(JsonFixtureMixin, unittest.TestCase):
    def valid_case_file(self, root: Path) -> Path:
        return self.write_json(root, "cases.json", {
            "schema": 1,
            "domain": "core",
            "cases": [{
                "id": "ustring.index_of.ascii",
                "op": "ustring.index_of",
                "args": {"haystack": "6261", "needle": "61", "from": 0},
            }],
        })

    def test_rejects_duplicate_ids_and_unknown_keys(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            case = {"id": "x", "op": "urect.contains", "args": {}}
            path = self.write_json(root, "duplicate.json", {
                "schema": 1, "domain": "core", "cases": [case, case]
            })
            with self.assertRaisesRegex(ValueError, "duplicate case id"):
                load_cases(path)

            path = self.write_json(root, "unknown.json", {
                "schema": 1, "domain": "core", "cases": [], "extra": True
            })
            with self.assertRaisesRegex(ValueError, "unknown case-file keys"):
                load_cases(path)

    def test_golden_must_match_input_hash_and_case_sequence(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path = self.valid_case_file(root)
            cases = load_cases(path)
            golden = {
                "schema": 1,
                "domain": "core",
                "case_file_sha256": cases.sha256,
                "producer": {"name": "qt", "version": "6.test"},
                "results": [{
                    "id": "ustring.index_of.ascii",
                    "op": "ustring.index_of",
                    "result": {"kind": "int32", "value": 1},
                }],
            }
            validate_golden(golden, cases)
            broken = copy.deepcopy(golden)
            broken["case_file_sha256"] = "0" * 64
            with self.assertRaisesRegex(ValueError, "stale golden"):
                validate_golden(broken, cases)


class CompareTests(unittest.TestCase):
    def test_reports_case_id_and_structured_difference(self) -> None:
        expected = {"results": [{
            "id": "r", "op": "urect.intersected",
            "result": {"kind": "rect", "rc": 0, "value": [5, 5, 5, 5]},
        }]}
        actual = {"results": [{
            "id": "r", "op": "urect.intersected",
            "result": {"kind": "rect", "rc": 0, "value": [5, 5, 4, 5]},
        }]}
        errors = compare_results(expected, actual)
        self.assertEqual(len(errors), 1)
        self.assertIn("r", errors[0])
        self.assertIn('[5, 5, 5, 5]', errors[0])
        self.assertIn('[5, 5, 4, 5]', errors[0])


class QtProbeContractTests(JsonFixtureMixin, unittest.TestCase):
    def test_real_qt_probe_emits_input_hash_and_results(self) -> None:
        probe = os.environ.get("UT_QT_PROBE")
        if not probe:
            self.skipTest("set UT_QT_PROBE to run the Qt probe contract")
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cases_path = self.write_json(root, "cases.json", {
                "schema": 1,
                "domain": "core",
                "cases": [{
                    "id": "ustring.index_of.ascii",
                    "op": "ustring.index_of",
                    "args": {"haystack": "62616e616e61", "needle": "616e61", "from": 2},
                }],
            })
            output = root / "golden.json"
            subprocess.run([probe, str(cases_path), str(output)], check=True, timeout=30)
            golden = json.loads(output.read_text(encoding="utf-8"))
            validate_golden(golden, load_cases(cases_path))
            self.assertEqual(golden["producer"]["name"], "qt")
            self.assertEqual(golden["results"][0]["result"], {"kind": "int32", "value": 3})


class UpdateGoldenTests(JsonFixtureMixin, unittest.TestCase):
    def test_rejected_provenance_change_leaves_golden_unchanged(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cases_path = self.write_json(root, "cases.json", {
                "schema": 1,
                "domain": "core",
                "cases": [{
                    "id": "ustring.index_of.ascii",
                    "op": "ustring.index_of",
                    "args": {"haystack": "6261", "needle": "61", "from": 0},
                }],
            })
            cases = load_cases(cases_path)
            golden_path = self.write_json(root, "golden.json", {
                "schema": 1,
                "domain": "core",
                "case_file_sha256": cases.sha256,
                "producer": {"name": "qt", "version": "6.old"},
                "results": [{
                    "id": "ustring.index_of.ascii",
                    "op": "ustring.index_of",
                    "result": {"kind": "int32", "value": 0},
                }],
            })
            before = golden_path.read_bytes()
            candidate = root / "candidate.json"
            generated = {
                "schema": 1,
                "domain": "core",
                "case_file_sha256": cases.sha256,
                "producer": {"name": "qt", "version": "6.new"},
                "results": [{
                    "id": "ustring.index_of.ascii",
                    "op": "ustring.index_of",
                    "result": {"kind": "int32", "value": 0},
                }],
            }
            with mock.patch("qtdiff.runner.run_qt_probe", return_value=generated):
                with self.assertRaisesRegex(RuntimeError, "provenance changed"):
                    update_golden(Path("qt_diff_qt"), cases_path, golden_path,
                                  candidate)
            self.assertEqual(golden_path.read_bytes(), before)
            self.assertFalse(candidate.exists())


if __name__ == "__main__":
    unittest.main()
