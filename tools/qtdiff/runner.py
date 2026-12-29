from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from typing import Any

from build import PLI, ROOT, backend_link_args, ensure_c_objects, pli_env, sources
from .compare import compare_results
from .emit import emit_pli
from .model import load_cases, validate_golden


def run_qt_probe(probe: Path, cases: Path, output: Path) -> dict[str, Any]:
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
                  allow_provenance_change: bool = False) -> dict[str, Any]:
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


def run_ut(case_path: Path, golden_path: Path, backend: str = "headless",
           only: str | None = None) -> int:
    case_file = load_cases(case_path)
    golden = json.loads(golden_path.read_text(encoding="utf-8"))
    validate_golden(golden, case_file)
    if only is not None:
        selected = tuple(case for case in case_file.cases if case.id == only)
        if not selected:
            raise ValueError(f"unknown case ID {only}")
        case_file = type(case_file)(case_file.path, case_file.domain, selected,
                                    case_file.sha256)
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
    try:
        compiled = subprocess.run(command, env=pli_env(), capture_output=True,
                                  text=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as error:
        detail = f"{type(error).__name__}: {error}"
        (out / "compile.log").write_text(detail + "\n", encoding="utf-8")
        print(detail, file=sys.stderr)
        return 2
    compile_output = compiled.stdout + compiled.stderr
    (out / "compile.log").write_text(compile_output, encoding="utf-8")
    if compiled.returncode != 0:
        print(compile_output[-4000:], file=sys.stderr)
        return 2
    environment = pli_env()
    environment["UTPLI_BACKEND"] = backend
    try:
        executed = subprocess.run([str(binary)], env=environment, capture_output=True,
                                  text=True, timeout=60)
    except subprocess.TimeoutExpired:
        print("FAIL Ut differential probe: timeout", file=sys.stderr)
        return 1
    except OSError as error:
        print(f"FAIL Ut differential probe: {error}", file=sys.stderr)
        return 2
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
