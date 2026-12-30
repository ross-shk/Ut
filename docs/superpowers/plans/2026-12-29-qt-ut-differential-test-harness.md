# Qt–Ut Differential Test Harness Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans to implement this plan task-by-task. Do not dispatch subagents unless the owner explicitly requests them. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a reproducible harness that executes mirrored Qt 6 and Ut operations, derives expected results from real Qt execution, and checks Ut against committed Qt-generated goldens without making Qt a product or normal test dependency.

**Architecture:** A strict JSON case file is the single source of inputs. A small C++ Qt probe executes the reference operations and writes typed results plus provenance. Python validates those results and emits a temporary self-checking PL/I program containing direct Ut calls and Qt-derived assertions; the existing Ut build functions compile and run that program on the headless backend. Explicit `update`, `run`, and `verify-qt` commands separate golden maintenance from evaluation.

**Tech Stack:** Python 3.11+, Qt 6 Core/Gui, C++17, CMake 3.16+, PL/I, the existing `tools/build.py` helpers, `unittest`, GitHub Actions.

## Global Constraints

- Ut remains a procedural PL/I toolkit, not a Qt binding: no Qt, C++, `moc`, or C++ ABI enters `src/`, `include/`, `platform/`, or shipped packages. Qt is confined to `tests/qt_diff/qt/`.
- Specs are the source of truth. A differential failure that requires a public behavior change starts in the relevant `specs/*.json`, followed by regeneration; never edit generated files by hand.
- Generated probe sources and reports live only under `build/qt-diff/`; committed case files and Qt-generated goldens live under `tests/qt_diff/`.
- PL/I lines start in column 2 or later, contain no text past column 72, and follow the repository's lowercase keyword/style rules.
- Headless is the runtime gate. Native GUI execution is not implied by a differential headless pass.
- Use Qt 6 Core and Gui only for the initial slice. `QString` is not the oracle for byte-oriented `UString` operations; use `QByteArray` so UTF-8 byte offsets and arbitrary bytes survive unchanged.
- Compare values, not object addresses. Default to exact equality; any normalization or tolerance must be operation-specific and documented.
- Never update goldens from Ut output. Never update goldens during `run`, CI verification, or failure repair.
- Keep deterministic files free of timestamps, absolute paths, and host-specific build directories. Record Qt version, OS, CPU architecture, and input hash as provenance.
- Existing top-level `tests/t_*.pli` tests remain in place. Differential tests supplement them, especially for Ut-specific null, overflow, and allocation-error behavior that Qt does not model.

---

## File Structure

| File | Responsibility |
|---|---|
| `tools/qt_diff.py` | Thin executable CLI entry point. |
| `tools/qtdiff/__init__.py` | Package marker and schema version constant. |
| `tools/qtdiff/model.py` | Strict case/golden loading, IDs, hashes, and provenance checks. |
| `tools/qtdiff/compare.py` | Typed Qt-result comparison and readable JSON diffs. |
| `tools/qtdiff/emit.py` | Deterministic PL/I emitter and per-operation assertion adapters. |
| `tools/qtdiff/runner.py` | Qt probe execution, Ut compile/link/run, logs, and summary reports. |
| `tools/qtdiff/generate.py` | Seeded ephemeral case generation for differential fuzzing. |
| `tools/qtdiff/cli.py` | `update`, `run`, `verify-qt`, and `generate-cases` commands. |
| `tests/qt_diff/qt/CMakeLists.txt` | Standalone Qt reference-probe build. |
| `tests/qt_diff/qt/main.cpp` | Actual Qt calls and typed golden serialization. |
| `tests/qt_diff/cases/core.json` | Reviewed deterministic inputs, initially strings and geometry, then images. |
| `tests/qt_diff/golden/core.qt6.json` | Committed output produced only by the Qt probe. |
| `tests/test_qt_diff.py` | Unit tests for validation, comparison, emission, and seeded generation. |
| `docs/testing/qt-differential.md` | Maintainer instructions, compatibility rules, and adapter checklist. |
| `ci/check.sh` | Runs committed-golden Ut evaluation after ordinary headless tests. |
| `.github/workflows/ci.yml` | Adds an Ubuntu Qt job that verifies goldens against live Qt without rewriting them. |

The initial vertical slice supports these operations:

| Operation ID | Actual Qt API | Ut API | Result |
|---|---|---|---|
| `ustring.index_of` | `QByteArray::indexOf` | `UString_Index_Of` | `int32` |
| `ustring.mid` | `QByteArray::mid` | `UString_Mid` | byte string |
| `urect.contains` | `QRect::contains` | `URect_Contains` | `int32` boolean |
| `urect.intersected` | `QRect::intersected` | `URect_Intersected` | return code plus rectangle |
| `uimage.copy` | `QImage::copy` | `UImage_Copy` | dimensions plus packed RGB pixels |
| `uimage.mirrored` | `QImage::mirrored` | `UImage_Mirrored` | dimensions plus packed RGB pixels |

Intentional differences stay visible in the documentation. In particular, `UString_Compare` compares byte counts first and then bytes, unlike Qt's ordinary lexicographic byte-array ordering. Do not add a comparator that hides this difference. Ut-specific overflow and null-error cases remain in tests such as `tests/t_utcore_geometry.pli` and `tests/t_utcore_ustring_search.pli`.

---

### Task 1: Strict Case and Golden Model

**Files:**
- Create: `tools/qtdiff/__init__.py`
- Create: `tools/qtdiff/model.py`
- Create: `tools/qtdiff/compare.py`
- Create: `tests/test_qt_diff.py`

**Interfaces:**
- Consumes: JSON case files with `schema`, `domain`, and `cases`; Qt result files with the same case IDs and operations.
- Produces: `load_cases(path) -> CaseFile`, `validate_golden(golden, case_file) -> None`, `case_sha256(path) -> str`, and `compare_results(expected, actual) -> list[str]`.

- [ ] **Step 1: Write failing model and comparator tests**

```python
#!/usr/bin/env python3
from __future__ import annotations

import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from qtdiff.compare import compare_results  # noqa: E402
from qtdiff.model import load_cases, validate_golden  # noqa: E402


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


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run the tests and confirm the missing-package failure**

Run: `python tests/test_qt_diff.py`

Expected: FAIL with `ModuleNotFoundError: No module named 'qtdiff'`.

- [ ] **Step 3: Implement strict loading and comparison**

`tools/qtdiff/__init__.py`:

```python
"""Qt reference-data differential testing for Ut."""

SCHEMA_VERSION = 1
```

`tools/qtdiff/model.py`:

```python
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
from typing import Any

CASE_ID = re.compile(r"^[a-z0-9]+(?:[._-][a-z0-9]+)*$")
DOMAIN = re.compile(r"^[a-z][a-z0-9_]*$")


@dataclass(frozen=True)
class Case:
    id: str
    op: str
    args: dict[str, Any]


@dataclass(frozen=True)
class CaseFile:
    path: Path
    domain: str
    cases: tuple[Case, ...]
    sha256: str


def case_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_cases(path: Path) -> CaseFile:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"{path}: case-file root must be an object")
    if set(raw) != {"schema", "domain", "cases"}:
        raise ValueError(f"{path}: unknown case-file keys or missing keys")
    if raw["schema"] != 1 or not isinstance(raw["domain"], str):
        raise ValueError(f"{path}: unsupported schema or domain")
    if not DOMAIN.fullmatch(raw["domain"]):
        raise ValueError(f"{path}: domain must be a lowercase PL/I-safe identifier")
    if not isinstance(raw["cases"], list):
        raise ValueError(f"{path}: invalid domain or cases")
    seen: set[str] = set()
    cases: list[Case] = []
    for index, item in enumerate(raw["cases"]):
        if not isinstance(item, dict) or set(item) != {"id", "op", "args"}:
            raise ValueError(f"{path}: invalid case at index {index}")
        if not isinstance(item["id"], str) or not CASE_ID.fullmatch(item["id"]):
            raise ValueError(f"{path}: invalid case id at index {index}")
        if item["id"] in seen:
            raise ValueError(f"{path}: duplicate case id {item['id']}")
        if not isinstance(item["op"], str) or not isinstance(item["args"], dict):
            raise ValueError(f"{path}: invalid operation/args for {item['id']}")
        seen.add(item["id"])
        cases.append(Case(item["id"], item["op"], item["args"]))
    if not cases:
        raise ValueError(f"{path}: at least one case is required")
    return CaseFile(path, raw["domain"], tuple(cases), case_sha256(path))


def validate_golden(golden: dict[str, Any], cases: CaseFile) -> None:
    if not isinstance(golden, dict):
        raise ValueError("golden root must be an object")
    required = {"schema", "domain", "case_file_sha256", "producer", "results"}
    if set(golden) != required or golden["schema"] != 1:
        raise ValueError("invalid golden schema or keys")
    if golden["domain"] != cases.domain:
        raise ValueError("golden domain differs from case file")
    if golden["case_file_sha256"] != cases.sha256:
        raise ValueError("stale golden: case-file SHA-256 differs; run update explicitly")
    producer = golden["producer"]
    if not isinstance(producer, dict) or producer.get("name") != "qt":
        raise ValueError("golden producer must be qt")
    if not isinstance(producer.get("version"), str) or not producer["version"]:
        raise ValueError("golden must record the Qt version")
    if not isinstance(golden["results"], list):
        raise ValueError("golden results must be an array")
    if any(not isinstance(item, dict) for item in golden["results"]):
        raise ValueError("every golden result must be an object")
    expected = [(case.id, case.op) for case in cases.cases]
    actual = [(item.get("id"), item.get("op")) for item in golden["results"]]
    if actual != expected:
        raise ValueError("golden case IDs/operations do not match the case sequence")
    if any("result" not in item for item in golden["results"]):
        raise ValueError("every golden case must contain a typed result")
```

`tools/qtdiff/compare.py`:

```python
from __future__ import annotations

import json
from typing import Any


def compare_results(expected: dict[str, Any], actual: dict[str, Any]) -> list[str]:
    actual_by_id = {item.get("id"): item for item in actual.get("results", [])}
    errors: list[str] = []
    for wanted in expected.get("results", []):
        case_id = wanted["id"]
        got = actual_by_id.get(case_id)
        if got is None:
            errors.append(f"{case_id}: missing actual result")
            continue
        if got.get("op") != wanted["op"]:
            errors.append(f"{case_id}: operation differs")
            continue
        if got.get("result") != wanted["result"]:
            left = json.dumps(wanted["result"], sort_keys=True, separators=(",", ":"))
            right = json.dumps(got.get("result"), sort_keys=True, separators=(",", ":"))
            errors.append(f"{case_id}: expected {left}, actual {right}")
    expected_ids = {item["id"] for item in expected.get("results", [])}
    for case_id in sorted(set(actual_by_id) - expected_ids):
        errors.append(f"{case_id}: unexpected actual result")
    return errors
```

- [ ] **Step 4: Run the tests and confirm they pass**

Run: `python tests/test_qt_diff.py`

Expected: `Ran 3 tests` and `OK`. Do not add the CLI entry point yet; Task 3 introduces it together with its implementation.

- [ ] **Step 5: Commit the validated model**

```bash
git add tools/qtdiff tests/test_qt_diff.py
git commit -m "test: add strict Qt differential data model"
```

---

### Task 2: Build the Real Qt Reference Probe

**Files:**
- Create: `tests/qt_diff/qt/CMakeLists.txt`
- Create: `tests/qt_diff/qt/main.cpp`
- Modify: `tests/test_qt_diff.py`

**Interfaces:**
- Consumes: `qt_diff_qt <cases.json> <golden.json>` and the case operations listed in the initial vertical slice.
- Produces: atomic Qt JSON output with `producer.version`, `producer.os`, `producer.architecture`, input SHA-256, and typed results.

- [ ] **Step 1: Add a failing probe contract test**

Append this test to `tests/test_qt_diff.py`; it is skipped only when an explicit probe path is not supplied, while CI's Qt job always supplies it.

```python
import os
import subprocess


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
```

Run: `python tests/test_qt_diff.py`

Expected: the new test reports SKIP locally; after `UT_QT_PROBE` is set it fails until the probe exists. In the Qt CI job, a missing probe is a hard failure, not a skip.

- [ ] **Step 2: Create the CMake target**

`tests/qt_diff/qt/CMakeLists.txt`:

```cmake
cmake_minimum_required(VERSION 3.16)
project(ut_qt_reference LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

find_package(Qt6 REQUIRED COMPONENTS Core Gui)

add_executable(qt_diff_qt main.cpp)
target_link_libraries(qt_diff_qt PRIVATE Qt6::Core Qt6::Gui)
```

- [ ] **Step 3: Implement actual Qt calls and typed serialization**

`tests/qt_diff/qt/main.cpp`:

```cpp
#include <QByteArray>
#include <QCoreApplication>
#include <QCryptographicHash>
#include <QFile>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QRect>
#include <QSaveFile>
#include <QSysInfo>
#include <QtGlobal>

#include <stdexcept>

static void require(bool condition, const char *message)
{
    if (!condition)
        throw std::runtime_error(message);
}

static int integer(const QJsonValue &value)
{
    require(value.isDouble(), "integer argument is missing or not a number");
    const int result = value.toInt();
    require(value.toDouble() == static_cast<double>(result), "argument is not int32");
    return result;
}

static int integer(const QJsonObject &object, const char *key)
{
    return integer(object.value(QLatin1String(key)));
}

static QByteArray bytes(const QJsonObject &object, const char *key)
{
    const QJsonValue encoded = object.value(QLatin1String(key));
    require(encoded.isString(), "byte argument is missing or not a string");
    const QString hex = encoded.toString();
    require(hex.size() % 2 == 0, "hex byte argument has odd length");
    const QByteArray result = QByteArray::fromHex(hex.toLatin1());
    require(result.toHex() == hex.toLower().toLatin1(), "invalid hex byte argument");
    return result;
}

static QRect rectangle(const QJsonObject &object)
{
    return QRect(integer(object, "x"), integer(object, "y"),
                 integer(object, "w"), integer(object, "h"));
}

static QJsonObject intResult(int value)
{
    return QJsonObject{{QStringLiteral("kind"), QStringLiteral("int32")},
                       {QStringLiteral("value"), value}};
}

static QJsonObject bytesResult(const QByteArray &value)
{
    return QJsonObject{{QStringLiteral("kind"), QStringLiteral("bytes")},
                       {QStringLiteral("hex"), QString::fromLatin1(value.toHex())}};
}

static QJsonObject rectResult(int rc, const QRect &value)
{
    return QJsonObject{
        {QStringLiteral("kind"), QStringLiteral("rect")},
        {QStringLiteral("rc"), rc},
        {QStringLiteral("value"), QJsonArray{value.x(), value.y(), value.width(), value.height()}}
    };
}

static QJsonObject runCase(const QJsonObject &test)
{
    const QString op = test.value(QStringLiteral("op")).toString();
    const QJsonObject args = test.value(QStringLiteral("args")).toObject();
    if (op == QStringLiteral("ustring.index_of")) {
        const QByteArray haystack = bytes(args, "haystack");
        const QByteArray needle = bytes(args, "needle");
        const int from = integer(args, "from");
        require(from >= 0 && from <= haystack.size(), "index_of from is outside Ut's valid domain");
        return intResult(haystack.indexOf(needle, from));
    }
    if (op == QStringLiteral("ustring.mid")) {
        const QByteArray source = bytes(args, "source");
        const int pos = integer(args, "pos");
        const int count = integer(args, "count");
        require(pos >= 0 && pos <= source.size() && count >= 0,
                "mid arguments are outside Ut's valid domain");
        return bytesResult(source.mid(pos, count));
    }
    if (op == QStringLiteral("urect.contains")) {
        const QRect rect = rectangle(args.value(QStringLiteral("rect")).toObject());
        const QPoint point(integer(args, "px"), integer(args, "py"));
        return intResult(rect.contains(point) ? 1 : 0);
    }
    if (op == QStringLiteral("urect.intersected")) {
        const QRect left = rectangle(args.value(QStringLiteral("left")).toObject());
        const QRect right = rectangle(args.value(QStringLiteral("right")).toObject());
        return rectResult(0, left.intersected(right));
    }
    throw std::runtime_error("unsupported operation");
}

int main(int argc, char **argv)
{
    QCoreApplication application(argc, argv);
    if (argc != 3) {
        qFatal("usage: qt_diff_qt <cases.json> <golden.json>");
    }
    try {
        QFile input(QString::fromLocal8Bit(argv[1]));
        require(input.open(QIODevice::ReadOnly), "cannot open case file");
        const QByteArray inputBytes = input.readAll();
        const QJsonDocument document = QJsonDocument::fromJson(inputBytes);
        require(document.isObject(), "case file is not a JSON object");
        const QJsonObject root = document.object();
        require(root.value(QStringLiteral("schema")).toInt() == 1, "unsupported case schema");
        QJsonArray results;
        const QJsonArray cases = root.value(QStringLiteral("cases")).toArray();
        for (const QJsonValue &value : cases) {
            const QJsonObject test = value.toObject();
            results.append(QJsonObject{
                {QStringLiteral("id"), test.value(QStringLiteral("id"))},
                {QStringLiteral("op"), test.value(QStringLiteral("op"))},
                {QStringLiteral("result"), runCase(test)}
            });
        }
        const QJsonObject producer{
            {QStringLiteral("name"), QStringLiteral("qt")},
            {QStringLiteral("version"), QString::fromLatin1(qVersion())},
            {QStringLiteral("os"), QSysInfo::prettyProductName()},
            {QStringLiteral("architecture"), QSysInfo::currentCpuArchitecture()}
        };
        const QJsonObject output{
            {QStringLiteral("schema"), 1},
            {QStringLiteral("domain"), root.value(QStringLiteral("domain"))},
            {QStringLiteral("case_file_sha256"), QString::fromLatin1(
                QCryptographicHash::hash(inputBytes, QCryptographicHash::Sha256).toHex())},
            {QStringLiteral("producer"), producer},
            {QStringLiteral("results"), results}
        };
        QSaveFile destination(QString::fromLocal8Bit(argv[2]));
        require(destination.open(QIODevice::WriteOnly), "cannot open golden output");
        const QByteArray encoded = QJsonDocument(output).toJson(QJsonDocument::Indented);
        require(destination.write(encoded) == encoded.size(), "cannot write complete golden output");
        require(destination.commit(), "cannot commit golden output");
        return 0;
    } catch (const std::exception &error) {
        qCritical("qt_diff_qt: %s", error.what());
        return 2;
    }
}
```

Do not convert these byte strings through `QString`: Qt documents UTF-16-oriented `QString` behavior and replacement/suppression of invalid UTF-8, whereas Ut's selected APIs operate on recorded bytes. `QByteArray` also preserves embedded NULs and slices that split UTF-8 sequences.

- [ ] **Step 4: Configure, build, and run the contract test**

```bash
cmake -S tests/qt_diff/qt -B build/qt-diff/qt -DCMAKE_BUILD_TYPE=Release
cmake --build build/qt-diff/qt --config Release --parallel
```

Set `UT_QT_PROBE` to the produced executable: `build/qt-diff/qt/qt_diff_qt` on single-configuration Unix builds, or `build/qt-diff/qt/Release/qt_diff_qt.exe` on the Windows multi-configuration build.

```bash
UT_QT_PROBE=/absolute/path/to/qt_diff_qt python tests/test_qt_diff.py
```

Expected: all non-skipped tests pass and the probe emits `value: 3` for the ASCII search case.

- [ ] **Step 5: Commit the reference probe**

```bash
git add tests/qt_diff/qt tests/test_qt_diff.py
git commit -m "test: add Qt 6 reference data probe"
```

---

### Task 3: Add Curated Inputs and Generate the First Golden

**Files:**
- Create: `tests/qt_diff/cases/core.json`
- Create by running the Qt probe: `tests/qt_diff/golden/core.qt6.json`
- Create: `tools/qt_diff.py`
- Modify: `tools/qtdiff/runner.py`
- Modify: `tools/qtdiff/cli.py`

**Interfaces:**
- Consumes: the compiled `qt_diff_qt` probe and reviewed case inputs.
- Produces: `update --domain core --probe <path>` and `verify-qt --domain core --probe <path>`; `verify-qt` writes live output only beneath `build/qt-diff/`.

- [ ] **Step 1: Write deterministic string and geometry cases**

`tests/qt_diff/cases/core.json`:

```json
{
  "schema": 1,
  "domain": "core",
  "cases": [
    {
      "id": "ustring.index_of.ascii-overlap",
      "op": "ustring.index_of",
      "args": {"haystack": "62616e616e6162616e61", "needle": "616e61", "from": 2}
    },
    {
      "id": "ustring.index_of.utf8-byte-offset",
      "op": "ustring.index_of",
      "args": {"haystack": "61c3a9c3a962c3a9", "needle": "c3a9", "from": 2}
    },
    {
      "id": "ustring.index_of.empty-needle",
      "op": "ustring.index_of",
      "args": {"haystack": "62616e616e61", "needle": "", "from": 4}
    },
    {
      "id": "ustring.index_of.embedded-nul",
      "op": "ustring.index_of",
      "args": {"haystack": "6100620063", "needle": "6200", "from": 0}
    },
    {
      "id": "ustring.mid.split-utf8-sequence",
      "op": "ustring.mid",
      "args": {"source": "61c3a962", "pos": 1, "count": 1}
    },
    {
      "id": "ustring.mid.clamped-count",
      "op": "ustring.mid",
      "args": {"source": "68656c6c6f", "pos": 3, "count": 50}
    },
    {
      "id": "urect.contains.right-bottom-exclusive",
      "op": "urect.contains",
      "args": {"rect": {"x": 10, "y": 20, "w": 5, "h": 3}, "px": 15, "py": 20}
    },
    {
      "id": "urect.contains.last-inside-point",
      "op": "urect.contains",
      "args": {"rect": {"x": 10, "y": 20, "w": 5, "h": 3}, "px": 14, "py": 22}
    },
    {
      "id": "urect.intersected.positive-overlap",
      "op": "urect.intersected",
      "args": {
        "left": {"x": 0, "y": 0, "w": 10, "h": 10},
        "right": {"x": 5, "y": 5, "w": 10, "h": 10}
      }
    },
    {
      "id": "urect.intersected.touching-edges",
      "op": "urect.intersected",
      "args": {
        "left": {"x": 0, "y": 0, "w": 10, "h": 10},
        "right": {"x": 10, "y": 0, "w": 5, "h": 10}
      }
    }
  ]
}
```

- [ ] **Step 2: Implement update and live-Qt verification**

Create `tools/qt_diff.py` now that its CLI implementation exists:

```python
#!/usr/bin/env python3
from qtdiff.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
```

In `tools/qtdiff/runner.py`, use this strict subprocess boundary:

```python
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess

from .compare import compare_results
from .model import load_cases, validate_golden


def run_qt_probe(probe: Path, cases: Path, output: Path) -> dict:
    output.parent.mkdir(parents=True, exist_ok=True)
    completed = subprocess.run(
        [str(probe), str(cases), str(output)],
        capture_output=True, text=True, timeout=60,
    )
    if completed.returncode != 0:
        raise RuntimeError(
            f"Qt probe failed ({completed.returncode}): "
            f"{completed.stdout}{completed.stderr}".strip()
        )
    golden = json.loads(output.read_text(encoding="utf-8"))
    validate_golden(golden, load_cases(cases))
    return golden


def verify_qt(probe: Path, cases: Path, golden_path: Path, live_path: Path) -> list[str]:
    expected = json.loads(golden_path.read_text(encoding="utf-8"))
    case_file = load_cases(cases)
    validate_golden(expected, case_file)
    actual = run_qt_probe(probe, cases, live_path)
    return compare_results(expected, actual)


def update_golden(probe: Path, cases: Path, golden_path: Path, candidate: Path,
                  allow_provenance_change: bool = False) -> dict:
    if candidate.resolve() == golden_path.resolve():
        raise ValueError("candidate output must differ from the committed golden path")
    previous = None
    if golden_path.exists():
        previous = json.loads(golden_path.read_text(encoding="utf-8"))
        if not isinstance(previous, dict) or not isinstance(previous.get("producer"), dict):
            raise ValueError("existing golden has invalid provenance")
    generated = run_qt_probe(probe, cases, candidate)
    if (previous is not None and previous["producer"] != generated["producer"]
            and not allow_provenance_change):
        raise RuntimeError(
            "Qt producer provenance changed; review the candidate and rerun with "
            "--allow-provenance-change before replacing the golden"
        )
    golden_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = golden_path.with_name(golden_path.name + ".tmp")
    shutil.copyfile(candidate, temporary)
    os.replace(temporary, golden_path)
    return generated
```

In `tools/qtdiff/cli.py`, wire `update` and `verify-qt` with `argparse`. `update` must always generate into `build/qt-diff/candidates/<domain>.qt6.json` (or a distinct candidate beside an explicit ephemeral `--golden`) and call `update_golden`; it must never let the Qt probe write directly to the committed path. A producer difference includes Qt version, OS, or architecture and requires `--allow-provenance-change`. `verify-qt` always targets `build/qt-diff/<domain>/live-qt.json`, prints every comparison error, and returns `1` on differences or `2` on setup/schema errors. Add a unit test proving that rejected provenance changes leave the previous golden byte-for-byte unchanged.

- [ ] **Step 3: Generate the golden and inspect its provenance**

```bash
python tools/qt_diff.py update \
  --domain core \
  --probe /absolute/path/to/qt_diff_qt
```

Expected: `tests/qt_diff/golden/core.qt6.json` contains ten results in input order, the SHA-256 of `core.json`, and the actual `qVersion()` string. Inspect every result before committing. In particular, confirm that the UTF-8 search returns a byte offset and the split-UTF-8 `mid` result is hexadecimal `c3`, not a Unicode replacement character.

Save the first result, run the update again, and compare the actual files. A bare `git diff` is insufficient here because a newly created golden is still untracked:

```bash
cp tests/qt_diff/golden/core.qt6.json build/qt-diff/core.first.qt6.json
python tools/qt_diff.py update \
  --domain core \
  --probe /absolute/path/to/qt_diff_qt
diff -u build/qt-diff/core.first.qt6.json \
  tests/qt_diff/golden/core.qt6.json
```

Expected: `diff` prints nothing and returns zero; generation is deterministic on the same Qt/platform.

- [ ] **Step 4: Verify live comparison without modifying the golden**

```bash
python tools/qt_diff.py verify-qt \
  --domain core \
  --probe /absolute/path/to/qt_diff_qt
diff -u build/qt-diff/core.first.qt6.json \
  tests/qt_diff/golden/core.qt6.json
```

Expected: `PASS Qt reference core: 10/10`, and the committed golden remains unchanged.

- [ ] **Step 5: Commit only reviewed inputs and Qt output**

```bash
git add tests/qt_diff/cases/core.json tests/qt_diff/golden/core.qt6.json \
  tools/qtdiff/runner.py tools/qtdiff/cli.py
git commit -m "test: add Qt-generated core reference goldens"
```

---

### Task 4: Emit and Run Self-Checking PL/I Against Qt Goldens

**Files:**
- Create: `tools/qtdiff/emit.py`
- Modify: `tools/qtdiff/runner.py`
- Modify: `tools/qtdiff/cli.py`
- Modify: `tests/test_qt_diff.py`

**Interfaces:**
- Consumes: validated `CaseFile` plus its Qt golden.
- Produces: `emit_pli(case_file, golden) -> str`, `run_ut(...) -> int`, and CLI `run --domain core [--backend headless] [--only <case-id>]`.

- [ ] **Step 1: Add failing emitter tests**

Append tests that construct a minimal case/golden pair and assert all of the following:

```python
from qtdiff.emit import emit_pli  # noqa: E402


class EmitterTests(JsonFixtureMixin, unittest.TestCase):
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
                "schema": 1, "domain": "core",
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


class CuratedEmitterTests(unittest.TestCase):
    def test_every_curated_case_fits_pli_margins(self) -> None:
        cases = load_cases(ROOT / "tests/qt_diff/cases/core.json")
        golden = json.loads(
            (ROOT / "tests/qt_diff/golden/core.qt6.json").read_text(encoding="utf-8")
        )
        source = emit_pli(cases, golden)
        oversized = [line for line in source.splitlines() if len(line) > 72]
        self.assertEqual(oversized, [])
```

Run: `python tests/test_qt_diff.py`

Expected: FAIL with `ModuleNotFoundError: No module named 'qtdiff.emit'`.

- [ ] **Step 2: Implement the deterministic emitter**

`tools/qtdiff/emit.py` must use a dispatcher, not a chain of case-ID special cases:

```python
from __future__ import annotations

from typing import Any

from .model import Case, CaseFile, validate_golden


def int32(value: Any, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{field} must be an int32")
    if not -(2 ** 31) <= value < 2 ** 31:
        raise ValueError(f"{field} is outside int32")
    return value


def pli_bytes(hex_text: str) -> str:
    if not isinstance(hex_text, str):
        raise ValueError("byte value must be a hexadecimal string")
    raw = bytes.fromhex(hex_text)
    if raw.hex() != hex_text.lower():
        raise ValueError("byte value contains non-hexadecimal characters")
    return "''" if not raw else f"'{raw.hex()}'x"


def emit_index_of(case: Case, result: dict[str, Any]) -> str:
    args = case.args
    if set(args) != {"haystack", "needle", "from"} or result.get("kind") != "int32":
        raise ValueError(f"invalid index_of adapter data for {case.id}")
    from_pos = int32(args["from"], "from")
    expected = int32(result["value"], "expected result")
    haystack = pli_bytes(args["haystack"])
    needle = pli_bytes(args["needle"])
    return f"""  begin;
    dcl s pointer;
    dcl n pointer;
    dcl actual fixed bin(31);
    dcl before fixed bin(31);
    before = failures;
    s = UString_From_Utf8({haystack});
    n = UString_From_Utf8({needle});
    if s = null() | n = null() then do;
      put skip list(
        'FAIL {case.id}: constructor');
      failures = failures + 1;
    end;
    else do;
      actual = UString_Index_Of(s, n, {from_pos});
      if actual ^= {expected} then do;
        put skip list(
          'FAIL {case.id}: value');
        put skip list('expected ', {expected}, ' actual ', actual);
        failures = failures + 1;
      end;
    end;
    if s ^= null() then call UString_Delete(s);
    if n ^= null() then call UString_Delete(n);
    if failures = before then
      put skip list('PASS {case.id}');
  end;
"""


def emit_mid(case: Case, result: dict[str, Any]) -> str:
    args = case.args
    if set(args) != {"source", "pos", "count"} or result.get("kind") != "bytes":
        raise ValueError(f"invalid mid adapter data for {case.id}")
    pos = int32(args["pos"], "pos")
    count = int32(args["count"], "count")
    source = pli_bytes(args["source"])
    expected_bytes = pli_bytes(result["hex"])
    return f"""  begin;
    dcl s pointer;
    dcl actual pointer;
    dcl expected pointer;
    dcl before fixed bin(31);
    before = failures;
    s = UString_From_Utf8({source});
    expected = UString_From_Utf8({expected_bytes});
    actual = UString_Mid(s, {pos}, {count});
    if s = null() | actual = null() | expected = null() then do;
      put skip list(
        'FAIL {case.id}: null result');
      failures = failures + 1;
    end;
    else if UString_Compare(actual, expected) ^= 0 then do;
      put skip list(
        'FAIL {case.id}: bytes');
      put skip list('expected length ', UString_Length(expected));
      put skip list('actual length ', UString_Length(actual));
      failures = failures + 1;
    end;
    if s ^= null() then call UString_Delete(s);
    if actual ^= null() then call UString_Delete(actual);
    if expected ^= null() then call UString_Delete(expected);
    if failures = before then
      put skip list('PASS {case.id}');
  end;
"""


def emit_contains(case: Case, result: dict[str, Any]) -> str:
    args = case.args
    if set(args) != {"rect", "px", "py"} or result.get("kind") != "int32":
        raise ValueError(f"invalid contains adapter data for {case.id}")
    rect = args["rect"]
    if set(rect) != {"x", "y", "w", "h"}:
        raise ValueError(f"invalid rectangle for {case.id}")
    values = {key: int32(value, key) for key, value in rect.items()}
    px = int32(args["px"], "px")
    py = int32(args["py"], "py")
    expected = int32(result["value"], "expected result")
    return f"""  begin;
    dcl 1 r like URect;
    dcl actual fixed bin(31);
    dcl before fixed bin(31);
    before = failures;
    r.x = {values['x']};
    r.y = {values['y']};
    r.width = {values['w']};
    r.height = {values['h']};
    actual = URect_Contains(addr(r), {px}, {py});
    if actual ^= {expected} then do;
      put skip list(
        'FAIL {case.id}: predicate');
      put skip list('expected ', {expected}, ' actual ', actual);
      failures = failures + 1;
    end;
    if failures = before then
      put skip list('PASS {case.id}');
  end;
"""


def emit_intersected(case: Case, result: dict[str, Any]) -> str:
    args = case.args
    if set(args) != {"left", "right"} or result.get("kind") != "rect":
        raise ValueError(f"invalid intersected adapter data for {case.id}")
    if (set(result) != {"kind", "rc", "value"}
            or not isinstance(result["value"], list) or len(result["value"]) != 4):
        raise ValueError(f"invalid rectangle result for {case.id}")
    left = args["left"]
    right = args["right"]
    if set(left) != {"x", "y", "w", "h"} or set(right) != {"x", "y", "w", "h"}:
        raise ValueError(f"invalid rectangle input for {case.id}")
    left = {key: int32(value, key) for key, value in left.items()}
    right = {key: int32(value, key) for key, value in right.items()}
    rc_expected = int32(result["rc"], "expected rc")
    x, y, width, height = [int32(value, "expected rectangle") for value in result["value"]]
    return f"""  begin;
    dcl 1 a like URect;
    dcl 1 b like URect;
    dcl 1 out like URect;
    dcl rc fixed bin(31);
    dcl before fixed bin(31);
    before = failures;
    a.x = {left['x']}; a.y = {left['y']};
    a.width = {left['w']}; a.height = {left['h']};
    b.x = {right['x']}; b.y = {right['y']};
    b.width = {right['w']}; b.height = {right['h']};
    rc = URect_Intersected(addr(a), addr(b), addr(out));
    if rc ^= {rc_expected} | out.x ^= {x} | out.y ^= {y} |
       out.width ^= {width} | out.height ^= {height} then do;
      put skip list(
        'FAIL {case.id}: rectangle');
      put skip list('expected rc ', {rc_expected}, ' actual rc ', rc);
      put skip list('expected origin ', {x}, {y});
      put skip list('expected size ', {width}, {height});
      put skip list('actual origin ', out.x, out.y);
      put skip list('actual size ', out.width, out.height);
      failures = failures + 1;
    end;
    if failures = before then
      put skip list('PASS {case.id}');
  end;
"""


HANDLERS = {
    "ustring.index_of": emit_index_of,
    "ustring.mid": emit_mid,
    "urect.contains": emit_contains,
    "urect.intersected": emit_intersected,
}


def emit_pli(case_file: CaseFile, golden: dict[str, Any]) -> str:
    validate_golden(golden, case_file)
    result_by_id = {item["id"]: item["result"] for item in golden["results"]}
    chunks = [
        " /* Generated Qt differential test. Do not edit. */",
        f" qt_diff_{case_file.domain}: procedure options(main);",
        " %xinclude utcore_ids;",
        " %xinclude utcore_api;",
        " %xinclude utcore_types;",
        "  dcl failures fixed bin(31) initial(0);",
        "  on error begin;",
        f"    put skip list('FAIL qt_diff_{case_file.domain}: condition');",
        "    stop;",
        "  end;",
    ]
    for case in case_file.cases:
        handler = HANDLERS.get(case.op)
        if handler is None:
            raise ValueError(f"no PL/I adapter for {case.op}")
        result = result_by_id[case.id]
        if not isinstance(result, dict):
            raise ValueError(f"result for {case.id} must be a typed object")
        chunks.append(handler(case, result).rstrip())
    chunks.extend([
        "  if failures = 0 then",
        f"    put skip list('PASS qt_diff_{case_file.domain}');",
        "  else",
        f"    put skip list('FAIL qt_diff_{case_file.domain}');",
        f" end qt_diff_{case_file.domain};",
        "",
    ])
    source = "\n".join(chunks)
    too_long = [line for line in source.splitlines() if len(line) > 72]
    if too_long:
        raise ValueError(f"generated PL/I exceeds column 72: {too_long[0]}")
    return source
```

Add emitter unit tests for boolean/non-integer numeric arguments, out-of-int32 values, invalid hex, wrong argument keys, wrong result kinds, and malformed rectangle arrays. Every adapter must reject them before emitting source. Numeric and rectangle failure paths must print expected and actual values; byte failures print expected/actual lengths while the original Qt bytes remain available in the golden.

Before using this emitter with longer random strings, add a literal wrapping helper that splits long hex literals into concatenations of at most 16 bytes per line. The curated inputs above fit within the margin. Never disable the column check.

- [ ] **Step 3: Compile and run using existing build helpers**

Add this function to `tools/qtdiff/runner.py`; it deliberately mirrors `tools/run_tests.py` rather than duplicating source discovery or platform link rules:

```python
import os
import sys

from build import PLI, ROOT, backend_link_args, ensure_c_objects, pli_env, sources
from .emit import emit_pli


def run_ut(case_path: Path, golden_path: Path, backend: str = "headless",
           only: str | None = None) -> int:
    case_file = load_cases(case_path)
    golden = json.loads(golden_path.read_text(encoding="utf-8"))
    validate_golden(golden, case_file)
    if only is not None:
        selected = tuple(case for case in case_file.cases if case.id == only)
        if not selected:
            raise ValueError(f"unknown case ID {only}")
        case_file = type(case_file)(case_file.path, case_file.domain, selected, case_file.sha256)
        golden = dict(golden)
        golden["results"] = [item for item in golden["results"] if item["id"] == only]
    out = ROOT / "build" / "qt-diff" / case_file.domain
    out.mkdir(parents=True, exist_ok=True)
    source_path = out / "ut_cases.pli"
    binary = out / ("ut_cases.exe" if os.name == "nt" else "ut_cases")
    source_path.write_text(emit_pli(case_file, golden), encoding="utf-8", newline="\n")
    link = sources(backend) + ensure_c_objects(backend, "debug")
    command = [PLI, str(source_path), *(str(path) for path in link),
               "-o", str(binary)] + backend_link_args(backend)
    compiled = subprocess.run(command, env=pli_env(), capture_output=True, text=True, timeout=120)
    (out / "compile.log").write_text(compiled.stdout + compiled.stderr, encoding="utf-8")
    if compiled.returncode != 0:
        print((compiled.stdout + compiled.stderr)[-4000:], file=sys.stderr)
        return 2
    environment = pli_env()
    environment["UTPLI_BACKEND"] = backend
    try:
        executed = subprocess.run([str(binary)], env=environment, capture_output=True,
                                  text=True, timeout=60)
    except subprocess.TimeoutExpired:
        print("FAIL Ut differential probe: timeout", file=sys.stderr)
        return 1
    output = executed.stdout + executed.stderr
    (out / "ut.log").write_text(output, encoding="utf-8")
    print(output, end="")
    expected_ids = {case.id for case in case_file.cases}
    reported_ids = {
        line.split()[1].rstrip(":") for line in output.splitlines()
        if len(line.split()) >= 2 and line.split()[0] in {"PASS", "FAIL"}
    }
    expected_results = {item["id"]: item["result"] for item in golden["results"]}
    statuses = {case_id: "missing" for case_id in expected_ids}
    for line in output.splitlines():
        tokens = line.split()
        if len(tokens) >= 2 and tokens[0] in {"PASS", "FAIL"}:
            case_id = tokens[1].rstrip(":")
            if case_id in statuses:
                statuses[case_id] = tokens[0].lower()
    report = {
        "schema": 1,
        "domain": case_file.domain,
        "backend": backend,
        "cases": [
            {"id": case.id, "op": case.op, "status": statuses[case.id],
             "expected": expected_results[case.id]}
            for case in case_file.cases
        ],
    }
    (out / "report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    complete = expected_ids <= reported_ids
    return 0 if executed.returncode == 0 and complete and "FAIL" not in output else 1
```

Wire CLI `run` to default to `tests/qt_diff/cases/<domain>.json` and `tests/qt_diff/golden/<domain>.qt6.json`, with `--cases` and `--golden` overrides for ephemeral generated suites. Return `2` for validation/build setup failures and `1` for behavioral mismatches. Keep full diagnostics in `ut.log` and per-case machine-readable status in `report.json`; do not attempt to serialize PL/I pointers or invalid UTF-8 into that report.

- [ ] **Step 4: Run unit tests, syntax checking, and the differential suite**

```bash
python tests/test_qt_diff.py
python tools/qt_diff.py run --domain core --backend headless
```

Expected: unit tests pass; the generated PL/I compiles; every case prints `PASS <case-id>`; the summary is `PASS qt_diff_core`.

If a case fails, inspect `build/qt-diff/core/ut_cases.pli`, `compile.log`, and `ut.log`. Do not regenerate the golden from Ut and do not change the expected value by hand.

- [ ] **Step 5: Commit the Ut evaluator**

```bash
git add tools/qtdiff/emit.py tools/qtdiff/runner.py tools/qtdiff/cli.py \
  tests/test_qt_diff.py
git commit -m "test: evaluate Ut against Qt-generated core goldens"
```

---

### Task 5: Add Exact QImage Pixel Comparisons

**Files:**
- Modify: `tests/qt_diff/qt/main.cpp`
- Modify: `tools/qtdiff/emit.py`
- Modify: `tests/qt_diff/cases/core.json`
- Regenerate explicitly: `tests/qt_diff/golden/core.qt6.json`
- Modify: `tests/test_qt_diff.py`

**Interfaces:**
- Consumes: image arguments `{width, height, pixels}` where each pixel is packed `0x00RRGGBB`.
- Produces: `{kind:"image", width, height, pixels:[0x00RRGGBB, ...]}` and exact PL/I assertions through `UImage_Bits`.

- [ ] **Step 1: Add failing Qt image contract coverage**

Add one `uimage.copy` case with an out-of-bounds rectangle to the probe contract test. Require the Qt result to include the requested dimensions and zero RGB pixels outside the source. Do not assert byte order from `QImage::bits()`; use `QImage::pixel()` plus `qRed`, `qGreen`, and `qBlue` to make the canonical representation explicit.

- [ ] **Step 2: Extend the Qt probe with canonical RGB serialization**

Add `#include <QImage>` and these functions to `main.cpp`:

```cpp
static QImage imageArgument(const QJsonObject &object)
{
    const int width = integer(object, "width");
    const int height = integer(object, "height");
    const QJsonArray pixels = object.value(QStringLiteral("pixels")).toArray();
    const qint64 expected = static_cast<qint64>(width) * static_cast<qint64>(height);
    require(width > 0 && height > 0 && expected <= 16 * 1024 * 1024 &&
            pixels.size() == expected, "invalid image dimensions or pixel count");
    QImage image(width, height, QImage::Format_RGB32);
    require(!image.isNull(), "QImage allocation failed");
    for (int y = 0; y < height; ++y) {
        for (int x = 0; x < width; ++x) {
            const int rgb = integer(pixels.at(y * width + x));
            require(rgb >= 0 && rgb <= 0x00ffffff, "RGB pixel is outside 24-bit range");
            image.setPixel(x, y, qRgb(qRed(rgb), qGreen(rgb), qBlue(rgb)));
        }
    }
    return image;
}

static QJsonObject imageResult(const QImage &image)
{
    require(!image.isNull(), "Qt returned a null image for a valid differential case");
    QJsonArray pixels;
    for (int y = 0; y < image.height(); ++y) {
        for (int x = 0; x < image.width(); ++x) {
            const QRgb value = image.pixel(x, y);
            pixels.append((qRed(value) << 16) | (qGreen(value) << 8) | qBlue(value));
        }
    }
    return QJsonObject{
        {QStringLiteral("kind"), QStringLiteral("image")},
        {QStringLiteral("width"), image.width()},
        {QStringLiteral("height"), image.height()},
        {QStringLiteral("pixels"), pixels}
    };
}
```

Add these dispatch branches before the unsupported-operation throw:

```cpp
    if (op == QStringLiteral("uimage.copy")) {
        const QImage source = imageArgument(args.value(QStringLiteral("source")).toObject());
        const QRect area(integer(args, "x"), integer(args, "y"),
                         integer(args, "w"), integer(args, "h"));
        require(area.width() > 0 && area.height() > 0, "copy dimensions must be positive");
        return imageResult(source.copy(area));
    }
    if (op == QStringLiteral("uimage.mirrored")) {
        const QImage source = imageArgument(args.value(QStringLiteral("source")).toObject());
        const int horizontal = integer(args, "horizontal");
        const int vertical = integer(args, "vertical");
        require((horizontal == 0 || horizontal == 1) &&
                (vertical == 0 || vertical == 1), "mirror flags must be boolean");
        return imageResult(source.mirrored(horizontal != 0, vertical != 0));
    }
```

Qt's documented `QImage::copy` behavior zero-fills areas beyond the source, which matches the intended initial comparison domain. Use `Format_RGB32`; do not introduce alpha or platform byte order into the canonical golden.

- [ ] **Step 3: Add reviewed image cases**

Extend the `cases` array in `tests/qt_diff/cases/core.json` with these two objects (add the normal JSON comma between the existing last object and this extension):

```json
[
  {
    "id": "uimage.copy.zero-filled-out-of-bounds",
    "op": "uimage.copy",
    "args": {
      "source": {
        "width": 2,
        "height": 2,
        "pixels": [16711680, 65280, 255, 16776960]
      },
      "x": 1,
      "y": 0,
      "w": 3,
      "h": 2
    }
  },
  {
    "id": "uimage.mirrored.horizontal-vertical",
    "op": "uimage.mirrored",
    "args": {
      "source": {
        "width": 2,
        "height": 2,
        "pixels": [16711680, 65280, 255, 16776960]
      },
      "horizontal": 1,
      "vertical": 1
    }
  }
]
```

Run the Qt probe to a build-only path first and inspect the image results:

```bash
/absolute/path/to/qt_diff_qt \
  tests/qt_diff/cases/core.json build/qt-diff/core/image-review.json
```

Expected: copy output is `3 x 2`; the first row is green, black, black; the second is yellow, black, black. The two-axis mirror reverses both row and column order.

- [ ] **Step 4: Emit direct pixel assertions**

Extend `emit_pli` with `%xinclude utgui_ids;`, `%xinclude utgui_api;`, and a shared image-case emitter. Its generated body must follow this exact pattern, with values taken from the case and golden:

```pli
  begin;
    dcl src pointer;
    dcl actual pointer;
    dcl bits pointer;
    dcl out_bits pointer;
    dcl source_pixels(1) fixed bin(31) based(bits);
    dcl actual_pixels(1) fixed bin(31) based(out_bits);
    dcl before fixed bin(31);
    before = failures;
    src = null();
    actual = null();
    src = UImage_New(2, 2);
    if src = null() then do;
      put skip list('FAIL image-case: source constructor');
      failures = failures + 1;
    end;
    else do;
      bits = UImage_Bits(src);
      source_pixels(1) = 16711680;
      source_pixels(2) = 65280;
      source_pixels(3) = 255;
      source_pixels(4) = 16776960;
      actual = UImage_Copy(src, 1, 0, 3, 2);
      if actual = null() then do;
        put skip list('FAIL image-case: result constructor');
        failures = failures + 1;
      end;
      else do;
        if UImage_Width(actual) ^= 3 |
           UImage_Height(actual) ^= 2 then do;
          put skip list('FAIL image-case: dimensions');
          failures = failures + 1;
        end;
        out_bits = UImage_Bits(actual);
        if actual_pixels(1) ^= 65280 then do;
          put skip list('FAIL image-case: pixel 1');
          put skip list('expected ', 65280,
            ' actual ', actual_pixels(1));
          failures = failures + 1;
        end;
        if actual_pixels(2) ^= 0 then do;
          put skip list('FAIL image-case: pixel 2');
          put skip list('expected ', 0, ' actual ', actual_pixels(2));
          failures = failures + 1;
        end;
        if actual_pixels(3) ^= 0 then do;
          put skip list('FAIL image-case: pixel 3');
          put skip list('expected ', 0, ' actual ', actual_pixels(3));
          failures = failures + 1;
        end;
        if actual_pixels(4) ^= 16776960 then do;
          put skip list('FAIL image-case: pixel 4');
          put skip list('expected ', 16776960,
            ' actual ', actual_pixels(4));
          failures = failures + 1;
        end;
        if actual_pixels(5) ^= 0 then do;
          put skip list('FAIL image-case: pixel 5');
          put skip list('expected ', 0, ' actual ', actual_pixels(5));
          failures = failures + 1;
        end;
        if actual_pixels(6) ^= 0 then do;
          put skip list('FAIL image-case: pixel 6');
          put skip list('expected ', 0, ' actual ', actual_pixels(6));
          failures = failures + 1;
        end;
      end;
    end;
    if actual ^= null() then call UImage_Delete(actual);
    if src ^= null() then call UImage_Delete(src);
    if failures = before then put skip list('PASS image-case');
  end;
```

In the Python emitter, validate the exact image argument keys, int32 dimensions/flags/pixels, pixel count, 16-megapixel limit, and `kind == "image"` before generation. Generate the operation expression as `UImage_Copy(src, x, y, w, h)` or `UImage_Mirrored(src, horizontal, vertical)` and generate one predicate per expected pixel with its index, expected value, and actual value. Initialize `src` and `actual` to `null()` before any operation so cleanup is safe. Register both image handlers in `HANDLERS`.

- [ ] **Step 5: Explicitly refresh and evaluate the golden**

```bash
python tools/qt_diff.py update --domain core --probe /absolute/path/to/qt_diff_qt
python tools/qt_diff.py run --domain core --backend headless
```

Expected: twelve Qt-derived cases run. If `uimage.mirrored` or `copy` differs, determine whether the Qt adapter, Ut implementation, or spec is wrong before changing anything. A golden update is justified here only because new inputs were added, not because Ut disagreed.

- [ ] **Step 6: Commit image differential coverage**

```bash
git add tests/qt_diff tests/test_qt_diff.py tools/qtdiff/emit.py
git commit -m "test: compare Ut image results with Qt pixels"
```

---

### Task 6: Make the Harness a Normal Gate and Document Maintenance

**Files:**
- Modify: `ci/check.sh:83-84`
- Modify: `.github/workflows/ci.yml`
- Create: `docs/testing/qt-differential.md`
- Modify: `tests/test_qt_diff.py`

**Interfaces:**
- Consumes: committed Qt goldens for the normal gate; live Qt only in the dedicated reference job.
- Produces: repeatable local commands and CI artifacts under `build/qt-diff/`.

- [ ] **Step 1: Add a failing repository-gate assertion**

Add a unit test that reads `ci/check.sh` and requires this exact ordering: ordinary PL/I tests, then the Python differential unit tests, then committed-golden evaluation. This prevents either new test layer from silently becoming an optional, uninvoked directory.

```python
class RepositoryGateTests(unittest.TestCase):
    def test_headless_gate_runs_qt_goldens_after_unit_tests(self) -> None:
        script = (ROOT / "ci" / "check.sh").read_text(encoding="utf-8")
        ordinary = script.index("tools/run_tests.py --backend headless")
        python_tests = script.index("tests/test_qt_diff.py")
        differential = script.index("tools/qt_diff.py run --domain core")
        self.assertGreater(python_tests, ordinary)
        self.assertGreater(differential, python_tests)
```

Run: `python tests/test_qt_diff.py`

Expected: FAIL with `ValueError: substring not found` until `ci/check.sh` is updated.

- [ ] **Step 2: Add the committed-golden gate**

Insert immediately after the existing headless test invocation in `ci/check.sh`:

```bash
echo "== Qt differential unit tests =="
"$PYTHON" tests/test_qt_diff.py

echo "== Qt differential goldens =="
"$PYTHON" tools/qt_diff.py run --domain core --backend headless
```

Do not install Qt in the ordinary matrix. The probe-contract unit test skips when `UT_QT_PROBE` is unset; all other unit tests run. The golden evaluation needs only Python plus the existing PL/I toolchain.

- [ ] **Step 3: Add a separate live-Qt CI job**

Append this job to `.github/workflows/ci.yml`, at the same indentation level as `check`:

```yaml
  qt-reference:
    runs-on: ubuntu-24.04
    timeout-minutes: 20
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
      - name: Install Qt reference dependencies
        run: |
          sudo apt-get update
          sudo apt-get install --yes cmake g++ qt6-base-dev
      - name: Install Ut Python test dependencies
        run: python -m pip install -r tools/requirements.txt
      - name: Build Qt reference probe
        run: |
          cmake -S tests/qt_diff/qt -B build/qt-diff/qt \
            -DCMAKE_BUILD_TYPE=Release
          cmake --build build/qt-diff/qt --parallel
      - name: Run Python and Qt probe contract tests
        run: python tests/test_qt_diff.py
        env:
          UT_QT_PROBE: build/qt-diff/qt/qt_diff_qt
      - name: Verify committed goldens against live Qt
        run: |
          python tools/qt_diff.py verify-qt \
            --domain core --probe build/qt-diff/qt/qt_diff_qt
      - name: Upload live Qt results on failure
        if: failure()
        uses: actions/upload-artifact@v4
        with:
          name: qt-reference-results
          path: build/qt-diff/core/
```

If the distribution's Qt version changes but all deterministic results remain identical, verification passes and the version difference remains visible in `live-qt.json`. If results change, review the Qt behavior and update provenance explicitly; CI must never self-update the committed file.

- [ ] **Step 4: Write the maintainer guide**

`docs/testing/qt-differential.md` must contain these exact workflows and rules:

```markdown
# Qt differential testing

Qt is a test oracle only. Ut does not link to Qt.

## Refresh reviewed goldens

cmake -S tests/qt_diff/qt -B build/qt-diff/qt -DCMAKE_BUILD_TYPE=Release
cmake --build build/qt-diff/qt --config Release --parallel
python tools/qt_diff.py update --domain core --probe /absolute/path/to/qt_diff_qt
git diff -- tests/qt_diff/cases/core.json tests/qt_diff/golden/core.qt6.json

Review every changed result. Use `--allow-provenance-change` only after reviewing
an intentional Qt version/provenance update.

## Evaluate Ut without Qt installed

python tools/qt_diff.py run --domain core --backend headless
python tools/qt_diff.py run --domain core --backend headless --only urect.contains.last-inside-point

Logs and generated PL/I are under `build/qt-diff/core/`.

## Check live Qt without changing the golden

python tools/qt_diff.py verify-qt --domain core --probe /absolute/path/to/qt_diff_qt

## Add an operation

1. Read the Ut procedure's spec semantics and preconditions.
2. Identify the Qt API with the same value semantics. Use QByteArray for
   byte-oriented UString operations; QString positions are UTF-16 code units.
3. Restrict cases to the valid shared domain. Keep Ut-only null, overflow, and
   allocation-failure assertions in ordinary PL/I tests.
4. Add a typed Qt result serializer and dispatch branch in `main.cpp`.
5. Add a direct Ut emitter with cleanup and exact assertions in `emit.py`.
6. Add curated edge cases, including empty, boundary, non-ASCII, and embedded-NUL
   inputs when the operation supports them.
7. Run `update`, review every result, then run `run` and `verify-qt`.

Never hide a divergence with a generic tolerance. Document intentional semantic
differences. Fix accidental differences in the spec/implementation through the
normal spec-first workflow. Do not mark a mismatch as expected merely to make CI
green.

## Platform-dependent behavior

Start with deterministic integers, bytes, rectangles, and RGB pixels. Fonts,
native widgets, anti-aliased painting, timers, networking, and floating-point
operations require separate platform/version-specific golden families and
comparison policies. Do not mix them into `core.qt6.json`.
```

- [ ] **Step 5: Run all focused and repository gates**

```bash
python tests/test_qt_diff.py
python tools/qt_diff.py run --domain core --backend headless
python tools/check_lowercase.py
./ci/check.sh
```

Expected: focused tests pass, all differential cases pass, and the full gate ends in `OK`. On Windows, run `bash ./ci/check.sh` from the configured Git Bash/MSYS environment with `PLI_BIN` set as required by the repository.

- [ ] **Step 6: Commit CI and documentation**

```bash
git add ci/check.sh .github/workflows/ci.yml docs/testing/qt-differential.md \
  tests/test_qt_diff.py
git commit -m "ci: gate Ut behavior against Qt reference data"
```

---

### Task 7: Add Seeded Ephemeral Differential Fuzzing

**Files:**
- Create: `tools/qtdiff/generate.py`
- Modify: `tools/qtdiff/emit.py`
- Modify: `tools/qtdiff/cli.py`
- Modify: `tests/test_qt_diff.py`
- Modify: `docs/testing/qt-differential.md`

**Interfaces:**
- Consumes: a required seed, case count, and output path.
- Produces: `generate-cases --seed N --count M --out PATH`; generated cases and goldens default to `build/qt-diff/` and are never committed wholesale.

- [ ] **Step 1: Write failing reproducibility and domain tests**

```python
from qtdiff.generate import generate_cases  # noqa: E402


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
```

Run: `python tests/test_qt_diff.py`

Expected: FAIL with `ModuleNotFoundError: No module named 'qtdiff.generate'`.

- [ ] **Step 2: Implement deterministic generation**

`tools/qtdiff/generate.py`:

```python
from __future__ import annotations

import random
from typing import Any

ALPHABET = (
    b"", b"a", b"banana", b"abc\x00def", "é".encode(),
    "aébé".encode(), b"aaaa", b"\xff\x00a",
)


def generate_cases(seed: int, count: int) -> dict[str, Any]:
    if isinstance(seed, bool) or not isinstance(seed, int) or seed < 0:
        raise ValueError("seed must be a nonnegative integer")
    if isinstance(count, bool) or not isinstance(count, int) or count <= 0:
        raise ValueError("count must be a positive integer")
    randomizer = random.Random(seed)
    cases: list[dict[str, Any]] = []
    operations = ("ustring.index_of", "ustring.mid", "urect.contains", "urect.intersected")
    for index in range(count):
        op = operations[index % len(operations)]
        case_id = f"generated.{seed}.{index:05d}"
        if op == "ustring.index_of":
            haystack = randomizer.choice(ALPHABET)
            needle = randomizer.choice(ALPHABET)
            args = {
                "haystack": haystack.hex(), "needle": needle.hex(),
                "from": randomizer.randint(0, len(haystack)),
            }
        elif op == "ustring.mid":
            source = randomizer.choice(ALPHABET)
            args = {
                "source": source.hex(), "pos": randomizer.randint(0, len(source)),
                "count": randomizer.randint(0, len(source) + 4),
            }
        elif op == "urect.contains":
            args = {
                "rect": {
                    "x": randomizer.randint(-1000, 1000),
                    "y": randomizer.randint(-1000, 1000),
                    "w": randomizer.randint(-5, 30),
                    "h": randomizer.randint(-5, 30),
                },
                "px": randomizer.randint(-1020, 1040),
                "py": randomizer.randint(-1020, 1040),
            }
        else:
            def rect() -> dict[str, int]:
                return {
                    "x": randomizer.randint(-100, 100),
                    "y": randomizer.randint(-100, 100),
                    "w": randomizer.randint(-10, 50),
                    "h": randomizer.randint(-10, 50),
                }
            args = {"left": rect(), "right": rect()}
        cases.append({"id": case_id, "op": op, "args": args})
    return {"schema": 1, "domain": "core", "cases": cases}
```

Use JSON writing with `indent=2` and a trailing LF in the CLI. The generator deliberately keeps arithmetic away from int32 overflow and uses small finite inputs. Invalid UTF-8 is valid here because the selected Ut/QByteArray operations are byte-oriented; do not add such cases to a future `QString`-based adapter.

- [ ] **Step 3: Wrap generated PL/I safely**

Replace the single-literal assumption in `emit.py` with a wrapping helper that emits adjacent concatenated chunks:

```python
def pli_byte_expression(hex_text: str, indent: int = 4) -> str:
    raw = bytes.fromhex(hex_text)
    if not raw:
        return "''"
    chunks = [raw[index:index + 16].hex() for index in range(0, len(raw), 16)]
    if len(chunks) == 1:
        return f"'{chunks[0]}'x"
    separator = " ||\n" + " " * indent
    return separator.join(f"'{chunk}'x" for chunk in chunks)
```

Use this helper for both input and expected byte strings. Keep the existing all-lines column check and add a test with a 512-byte input. If generated case IDs or expressions can exceed the margin, fail generation with the offending line rather than silently emitting invalid PL/I.

- [ ] **Step 4: Run seeded differential fuzzing**

```bash
python tools/qt_diff.py generate-cases \
  --seed 20261229 --count 250 --out build/qt-diff/generated-core.json
python tools/qt_diff.py update \
  --cases build/qt-diff/generated-core.json \
  --golden build/qt-diff/generated-core.qt6.json \
  --probe /absolute/path/to/qt_diff_qt
python tools/qt_diff.py run \
  --cases build/qt-diff/generated-core.json \
  --golden build/qt-diff/generated-core.qt6.json \
  --backend headless
```

Expected: 250 actual Qt results are generated ephemerally and Ut matches them. `git status --short` shows no committed golden changes.

For any mismatch, rerun with `--only <generated-case-id>`, inspect the generated PL/I and Qt result, reduce the input manually, and add the minimized case to `tests/qt_diff/cases/core.json`. Refresh the committed golden from Qt only after adding that reviewed regression input.

- [ ] **Step 5: Run regression tests and commit fuzz support**

```bash
python tests/test_qt_diff.py
python tools/qt_diff.py run --domain core --backend headless
git add tools/qtdiff/generate.py tools/qtdiff/emit.py tools/qtdiff/cli.py \
  tests/test_qt_diff.py docs/testing/qt-differential.md
git commit -m "test: add seeded Qt-Ut differential fuzzing"
```

---

## Differential Failure Triage

Use this order whenever Qt and Ut disagree:

1. **Validate the case.** Confirm it is inside both APIs' defined domain. Do not use Qt to define Ut's null-pointer, allocation-failure, or overflow behavior where Qt has no equivalent contract.
2. **Validate the Qt adapter.** Confirm the Qt class and units match the Ut spec: bytes versus UTF-16 code units, half-open rectangle bounds, canonical RGB versus native pixel memory, and value results versus pointers.
3. **Inspect the raw artifacts.** Compare the case JSON, Qt golden result, generated PL/I, compiler log, and Ut log. Never infer the actual value from a summary alone.
4. **Classify the difference.** An accidental implementation defect is fixed in Ut. An intentional API difference is documented and excluded from exact-equivalence cases with a reason. A spec defect follows the spec-first change and regeneration workflow.
5. **Add a regression.** Preserve the minimized input in curated cases and, when appropriate, add a focused top-level `tests/t_*.pli` test for Ut-specific error and ownership behavior.
6. **Refresh only from Qt.** Review the golden diff and rerun ordinary tests, differential tests, generated drift checks, and `ci/check.sh`.

## Acceptance Criteria

- `python tools/qt_diff.py run --domain core --backend headless` works on a machine with PL/I but without Qt installed.
- Every expected value in `tests/qt_diff/golden/core.qt6.json` is emitted by the actual Qt C++ probe, with Qt version and input SHA-256 recorded.
- Editing any curated input without refreshing the golden causes a stale-golden error, not a test against mismatched inputs.
- `verify-qt` compares live Qt results but never modifies the committed golden.
- `update` writes a build-only candidate first; rejected provenance changes leave the existing golden byte-for-byte unchanged.
- Every adapter rejects malformed keys, non-int32 numbers, invalid hex, and incorrect result kinds before generating PL/I.
- Numeric and rectangle failures expose expected and actual values; `report.json` records per-case pass/fail/missing status.
- String tests demonstrate UTF-8 byte offsets, embedded NULs, empty needles, clamped slices, and slicing inside a multibyte sequence.
- Geometry tests exercise inside/outside boundaries, overlap, and touching rectangles.
- Image tests compare dimensions and every RGB pixel, including zero-filled out-of-bounds copies and two-axis mirroring.
- Generated PL/I stays within columns 2–72, uses public generated API/type includes, frees owned handles, and is never hand-edited.
- Normal CI has no new Qt dependency; the dedicated Qt job verifies reference stability.
- Seeded fuzzing is reproducible, ephemeral, and promotes minimized regressions into curated cases.
- A differential mismatch is never resolved by copying Ut output into a golden or adding an undocumented tolerance.

## Explicitly Deferred Comparison Families

These require separate follow-up plans rather than loose tolerances in the initial harness:

- `QPainter` anti-aliased scenes and font/text rendering: group by Qt version, platform, font files, and raster options; use perceptual or channel-error policies only after exact deterministic primitives are covered.
- Native widgets and window behavior: use Qt offscreen/minimal platforms and native backend jobs; a headless Ut pass is not native GUI evidence.
- Timers and event delivery: compare state traces and bounded ordering rather than wall-clock timestamps.
- Floating-point operations: define absolute/relative or ULP comparison per operation and record architecture.
- Networking and SQL: use local deterministic fixtures and compare protocol/query values, not transient ports, timings, or environmental errors.

## Qt References Consulted

- [QString UTF-8 conversion and Unicode string semantics](https://doc.qt.io/qt-6/qstring.html)
- [QByteArray indexing, slicing, and embedded-NUL semantics](https://doc.qt.io/qt-6/qbytearray.html)
- [QRect geometry and historical right/bottom edge conventions](https://doc.qt.io/qt-6/qrect.html)
- [QImage copy, pixel format, and scaling semantics](https://doc.qt.io/qt-6/qimage.html)
- [Qt 6 CMake console-application setup](https://doc.qt.io/qt-6/cmake-get-started.html)
- [Qt Core CMake integration](https://doc.qt.io/qt-6/qtcore-index.html)
- [Qt Gui CMake integration](https://doc.qt.io/qt-6/qtgui-index.html)
