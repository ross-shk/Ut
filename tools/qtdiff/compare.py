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
            left = json.dumps(wanted["result"], sort_keys=True)
            right = json.dumps(got.get("result"), sort_keys=True)
            errors.append(f"{case_id}: expected {left}, actual {right}")
    expected_ids = {item["id"] for item in expected.get("results", [])}
    for case_id in sorted(set(actual_by_id) - expected_ids):
        errors.append(f"{case_id}: unexpected actual result")
    return errors
