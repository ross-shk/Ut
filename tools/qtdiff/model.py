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
