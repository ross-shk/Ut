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
