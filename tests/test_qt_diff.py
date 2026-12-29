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
from qtdiff.emit import emit_pli, pli_byte_expression  # noqa: E402
from qtdiff.generate import generate_cases  # noqa: E402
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
                }, {
                    "id": "uimage.copy.out-of-bounds",
                    "op": "uimage.copy",
                    "args": {
                        "source": {
                            "width": 2,
                            "height": 2,
                            "pixels": [16711680, 65280, 255, 16776960],
                        },
                        "x": 1,
                        "y": 0,
                        "w": 3,
                        "h": 2,
                    },
                }],
            })
            output = root / "golden.json"
            subprocess.run([probe, str(cases_path), str(output)], check=True, timeout=30)
            golden = json.loads(output.read_text(encoding="utf-8"))
            validate_golden(golden, load_cases(cases_path))
            self.assertEqual(golden["producer"]["name"], "qt")
            self.assertEqual(golden["results"][0]["result"], {"kind": "int32", "value": 3})
            self.assertEqual(golden["results"][1]["result"], {
                "kind": "image",
                "width": 3,
                "height": 2,
                "pixels": [65280, 0, 0, 16776960, 0, 0],
            })


class EmitterTests(JsonFixtureMixin, unittest.TestCase):
    def emit_with(self, op: str, args: dict, result: dict) -> str:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path = self.write_json(root, "cases.json", {
                "schema": 1,
                "domain": "core",
                "cases": [{"id": "case.id", "op": op, "args": args}],
            })
            cases = load_cases(path)
            golden = {
                "schema": 1, "domain": "core", "case_file_sha256": cases.sha256,
                "producer": {"name": "qt", "version": "6.test"},
                "results": [{"id": "case.id", "op": op, "result": result}],
            }
            return emit_pli(cases, golden)

    def assert_rejected(self, op: str, args: dict, result: dict) -> None:
        with self.assertRaises(ValueError):
            self.emit_with(op, args, result)

    def test_emits_utf8_bytes_and_qt_expected_offset(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path = self.write_json(root, "cases.json", {
                "schema": 1,
                "domain": "core",
                "cases": [{
                    "id": "ustring.index_of.utf8",
                    "op": "ustring.index_of",
                    "args": {"haystack": "61c3a962", "needle": "c3a9", "from": 0},
                }],
            })
            cases = load_cases(path)
            golden = {
                "schema": 1, "domain": "core", "case_file_sha256": cases.sha256,
                "producer": {"name": "qt", "version": "6.test"},
                "results": [{
                    "id": "ustring.index_of.utf8", "op": "ustring.index_of",
                    "result": {"kind": "int32", "value": 1},
                }],
            }
            source = emit_pli(cases, golden)
            self.assertIn("'61c3a962'x", source)
            self.assertIn("UString_Index_Of", source)
            self.assertIn("PASS ustring.index_of.utf8", source)
            self.assertTrue(all(len(line) <= 72 for line in source.splitlines()))

    def test_rejects_an_unknown_operation(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path = self.write_json(root, "cases.json", {
                "schema": 1,
                "domain": "core",
                "cases": [{"id": "unknown", "op": "unknown.operation", "args": {}}],
            })
            cases = load_cases(path)
            golden = {
                "schema": 1, "domain": "core", "case_file_sha256": cases.sha256,
                "producer": {"name": "qt", "version": "6.test"},
                "results": [{"id": "unknown", "op": "unknown.operation", "result": {}}],
            }
            with self.assertRaisesRegex(ValueError, "no PL/I adapter"):
                emit_pli(cases, golden)

    def test_rejects_malformed_adapter_inputs_and_results(self) -> None:
        index_args = {"haystack": "61", "needle": "61", "from": 0}
        index_result = {"kind": "int32", "value": 0}
        self.assert_rejected("ustring.index_of",
                             {**index_args, "from": True}, index_result)
        self.assert_rejected("ustring.index_of",
                             {**index_args, "from": 1.5}, index_result)
        self.assert_rejected("ustring.index_of",
                             {**index_args, "from": "0"}, index_result)
        self.assert_rejected("ustring.index_of",
                             {**index_args, "from": 2 ** 31}, index_result)
        self.assert_rejected("ustring.index_of",
                             {**index_args, "haystack": "6"}, index_result)
        self.assert_rejected("ustring.index_of",
                             {**index_args, "haystack": "zz"}, index_result)
        self.assert_rejected("ustring.index_of",
                             {**index_args, "extra": 1}, index_result)
        self.assert_rejected("ustring.index_of",
                             {"haystack": "61", "from": 0}, index_result)
        self.assert_rejected("ustring.index_of",
                             index_args, {"kind": "bytes", "hex": "61"})
        self.assert_rejected("ustring.mid",
                             {"source": "61", "pos": True, "count": 1},
                             {"kind": "bytes", "hex": "61"})
        self.assert_rejected("ustring.mid",
                             {"source": "61", "pos": 0, "count": 2 ** 31},
                             {"kind": "bytes", "hex": "61"})
        self.assert_rejected("ustring.mid",
                             {"source": "61", "pos": 0, "count": 1},
                             {"kind": "bytes", "hex": "xyz"})
        self.assert_rejected("ustring.mid",
                             {"source": "61", "pos": 0, "count": 1},
                             {"kind": "bytes"})
        self.assert_rejected("urect.contains",
                             {"rect": {"x": 0, "y": 0, "w": 1}, "px": 0, "py": 0},
                             index_result)
        self.assert_rejected("urect.contains",
                             {"rect": {"x": False, "y": 0, "w": 1, "h": 1},
                              "px": 0, "py": 0},
                             index_result)
        self.assert_rejected("urect.contains",
                             {"rect": {"x": 0, "y": 0, "w": 1, "h": 1},
                              "px": 0, "py": 0},
                             {"kind": "rect", "rc": 0, "value": [0, 0, 1, 1]})
        self.assert_rejected("urect.intersected",
                             {"left": {"x": 0, "y": 0, "w": 1, "h": 1},
                              "right": {"x": 0, "y": 0, "w": 1}},
                             {"kind": "rect", "rc": 0, "value": [0, 0, 1, 1]})
        self.assert_rejected("urect.intersected",
                             {"left": {"x": 0, "y": 0, "w": 1, "h": 1},
                              "right": {"x": 0, "y": 0, "w": 1, "h": 1}},
                             {"kind": "rect", "rc": 0, "value": [0, 0, 1]})
        self.assert_rejected("urect.intersected",
                             {"left": {"x": 0, "y": 0, "w": 1, "h": 1},
                              "right": {"x": 0, "y": 0, "w": 1, "h": 1}},
                             {"kind": "rect", "rc": 0,
                              "value": [0, 0, 1, "x"]})
        self.assert_rejected("urect.intersected",
                             {"left": {"x": 0, "y": 0, "w": 1, "h": 1},
                              "right": {"x": 0, "y": 0, "w": 1, "h": 1}},
                             {"kind": "rect", "rc": 0,
                              "value": [0, 0, 1, 2 ** 31]})

    def test_failure_paths_expose_expected_and_actual_values(self) -> None:
        source = self.emit_with("ustring.index_of",
                                {"haystack": "61", "needle": "61", "from": 0},
                                {"kind": "int32", "value": 0})
        self.assertIn("put skip list('expected ', 0, ' actual ', actual);", source)
        source = self.emit_with("ustring.mid",
                                {"source": "61", "pos": 0, "count": 1},
                                {"kind": "bytes", "hex": "61"})
        self.assertIn("UString_Length(expected)", source)
        self.assertIn("UString_Length(actual)", source)
        source = self.emit_with("urect.contains",
                                {"rect": {"x": 0, "y": 0, "w": 2, "h": 2},
                                 "px": 0, "py": 0},
                                {"kind": "int32", "value": 1})
        self.assertIn("put skip list('expected ', 1, ' actual ', actual);", source)
        source = self.emit_with("urect.intersected",
                                {"left": {"x": 0, "y": 0, "w": 2, "h": 2},
                                 "right": {"x": 1, "y": 1, "w": 2, "h": 2}},
                                {"kind": "rect", "rc": 0,
                                 "value": [1, 1, 1, 1]})
        self.assertIn("put skip list('expected rc ', 0, ' actual rc ', rc);",
                      source)
        self.assertIn("put skip list('actual origin ', out.x, out.y);", source)
        self.assertIn("put skip list('actual size ', out.width, out.height);",
                      source)

    def test_emits_image_operations_and_rejects_malformed_image_data(self) -> None:
        source = {
            "width": 2,
            "height": 2,
            "pixels": [16711680, 65280, 255, 16776960],
        }
        result = {
            "kind": "image", "width": 3, "height": 2,
            "pixels": [65280, 0, 0, 16776960, 0, 0],
        }
        emitted = self.emit_with(
            "uimage.copy",
            {"source": source, "x": 1, "y": 0, "w": 3, "h": 2},
            result,
        )
        self.assertIn("UImage_Copy(src, 1, 0, 3, 2)", emitted)
        self.assertIn("UImage_New(2, 2)", emitted)
        self.assertIn("source_pixels(1) = 16711680;", emitted)
        self.assertIn("PASS case.id", emitted)
        self.assertTrue(all(len(line) <= 72 for line in emitted.splitlines()))

        mirror_source = {
            "width": 2, "height": 2,
            "pixels": [16711680, 65280, 255, 16776960],
        }
        mirrored = self.emit_with(
            "uimage.mirrored",
            {"source": mirror_source, "horizontal": 1, "vertical": 1},
            {
                "kind": "image", "width": 2, "height": 2,
                "pixels": [16776960, 255, 65280, 16711680],
            },
        )
        self.assertIn("UImage_Mirrored(src, 1, 1)", mirrored)
        self.assertIn("%xinclude utgui_ids;", mirrored)

        self.assert_rejected(
            "uimage.copy",
            {"source": source, "x": 0, "y": 0, "w": 2, "h": 2, "extra": 1},
            result,
        )
        self.assert_rejected(
            "uimage.copy",
            {"source": {**source, "width": True}, "x": 0, "y": 0, "w": 2, "h": 2},
            result,
        )
        self.assert_rejected(
            "uimage.copy",
            {"source": {**source, "pixels": [0, 0, 0]}, "x": 0, "y": 0, "w": 2, "h": 2},
            result,
        )
        self.assert_rejected(
            "uimage.copy",
            {"source": {**source, "pixels": [0, 0, 0, 2 ** 24]},
             "x": 0, "y": 0, "w": 2, "h": 2},
            result,
        )
        self.assert_rejected(
            "uimage.copy",
            {"source": {"width": 5000, "height": 5000, "pixels": []},
             "x": 0, "y": 0, "w": 2, "h": 2},
            result,
        )
        self.assert_rejected(
            "uimage.copy",
            {"source": source, "x": 1.5, "y": 0, "w": 2, "h": 2},
            result,
        )
        self.assert_rejected(
            "uimage.copy",
            {"source": source, "x": 0, "y": 0, "w": 3, "h": 2},
            {**result, "width": 2},
        )
        self.assert_rejected(
            "uimage.copy",
            {"source": source, "x": 0, "y": 0, "w": 3, "h": 2},
            {**result, "pixels": [0] * 5},
        )
        self.assert_rejected(
            "uimage.copy",
            {"source": source, "x": 0, "y": 0, "w": 3, "h": 2},
            {**result, "pixels": [0, 0, 0, 0, 0, True]},
        )
        self.assert_rejected(
            "uimage.copy",
            {"source": source, "x": 0, "y": 0, "w": 3, "h": 2},
            {**result, "kind": "bytes"},
        )
        self.assert_rejected(
            "uimage.mirrored",
            {"source": source, "horizontal": True, "vertical": 0},
            {"kind": "image", "width": 2, "height": 2,
             "pixels": [0, 0, 0, 0]},
        )
        self.assert_rejected(
            "uimage.mirrored",
            {"source": source, "horizontal": 2, "vertical": 0},
            {"kind": "image", "width": 2, "height": 2,
             "pixels": [0, 0, 0, 0]},
        )
        self.assert_rejected(
            "uimage.mirrored",
            {"source": source, "horizontal": 0, "vertical": 0},
            {"kind": "image", "width": 3, "height": 2,
             "pixels": [0] * 6},
        )


class CuratedEmitterTests(unittest.TestCase):
    def test_every_curated_case_fits_pli_margins(self) -> None:
        cases = load_cases(ROOT / "tests/qt_diff/cases/core.json")
        golden = json.loads(
            (ROOT / "tests/qt_diff/golden/core.qt6.json").read_text(encoding="utf-8")
        )
        source = emit_pli(cases, golden)
        oversized = [line for line in source.splitlines() if len(line) > 72]
        self.assertEqual(oversized, [])


class GeneratedCaseTests(unittest.TestCase):
    def test_same_seed_is_reproducible_and_inputs_stay_in_domain(self) -> None:
        first = generate_cases(seed=20261229, count=100)
        second = generate_cases(seed=20261229, count=100)
        self.assertEqual(first, second)
        self.assertEqual(len(first["cases"]), 100)
        ids = [case["id"] for case in first["cases"]]
        self.assertEqual(len(ids), len(set(ids)))
        for case in first["cases"]:
            if case["op"] == "ustring.index_of":
                size = len(case["args"]["haystack"]) // 2
                self.assertGreaterEqual(case["args"]["from"], 0)
                self.assertLessEqual(case["args"]["from"], size)
            if case["op"] == "ustring.mid":
                size = len(case["args"]["source"]) // 2
                self.assertGreaterEqual(case["args"]["pos"], 0)
                self.assertLessEqual(case["args"]["pos"], size)
                self.assertGreaterEqual(case["args"]["count"], 0)
        with self.assertRaisesRegex(ValueError, "seed"):
            generate_cases(seed=-1, count=1)
        with self.assertRaisesRegex(ValueError, "count"):
            generate_cases(seed=1, count=0)

    def test_long_byte_literals_wrap_within_pli_margins(self) -> None:
        raw = bytes(range(256)) * 2
        expression = pli_byte_expression(raw.hex())
        self.assertIn(" ||\n    ", expression)
        chunks = [line.strip() for line in expression.replace(" ||\n", "\n").splitlines()]
        self.assertGreater(len(chunks), 1)
        self.assertEqual(
            "".join(chunk[1:-2] for chunk in chunks),
            raw.hex(),
        )
        self.assertTrue(all(len(line) <= 72 for line in expression.splitlines()))
        source = EmitterTests().emit_with(
            "ustring.index_of",
            {"haystack": raw.hex(), "needle": "61", "from": 0},
            {"kind": "int32", "value": -1},
        )
        self.assertTrue(all(len(line) <= 72 for line in source.splitlines()))
        self.assertGreater(source.count("'x"), 1)


class RepositoryGateTests(unittest.TestCase):
    def test_headless_gate_runs_qt_goldens_after_unit_tests(self) -> None:
        script = (ROOT / "ci" / "check.sh").read_text(encoding="utf-8")
        ordinary = script.index("tools/run_tests.py --backend headless")
        python_tests = script.index("tests/test_qt_diff.py")
        differential = script.index("tools/qt_diff.py run --domain core")
        self.assertGreater(python_tests, ordinary)
        self.assertGreater(differential, python_tests)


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
