"""Spec discovery, strict JSON loading, and stable hashing."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from .errors import UtpliError


def _object_pairs_no_duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise UtpliError(f"duplicate JSON key {key!r}", code=1)
        result[key] = value
    return result


def load_json(path: Path):
    """Parse JSON, rejecting duplicate keys (determinism rule D7)."""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise UtpliError(f"cannot read {path}: {exc}", code=1) from exc
    try:
        return json.loads(text, object_pairs_hook=_object_pairs_no_duplicates)
    except (json.JSONDecodeError, UtpliError) as exc:
        raise UtpliError(f"invalid JSON in {path}: {exc}", code=1) from exc


@dataclass(frozen=True)
class Spec:
    """A loaded module spec plus its stable identity."""

    path: Path
    data: dict
    raw: bytes

    @property
    def module(self) -> str:
        return self.data.get("module", self.path.stem)

    @property
    def name(self) -> str:
        return self.path.stem

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.raw).hexdigest()

    @property
    def relpath(self) -> str:
        return self.path.as_posix()

    def get(self, key, default=None):
        return self.data.get(key, default)


def discover_specs(specs_dir: Path, single: Path | None = None,
                   root: Path | None = None) -> list[Spec]:
    """Load module specs from a directory, or exactly one explicit file.

    ``spec.schema.json`` is the schema, never a module spec; it is skipped.
    Paths are made relative to ``root`` so generated headers are portable.
    """
    if not specs_dir.is_dir():
        raise UtpliError(f"spec directory not found: {specs_dir}", code=1)
    if single is not None:
        paths = [single]
    else:
        paths = sorted(specs_dir.glob("*.json"))
        paths = [p for p in paths if p.name != "spec.schema.json"]

    def portable(path: Path) -> Path:
        if root is not None:
            try:
                return path.resolve().relative_to(root.resolve())
            except ValueError:
                pass
        return path
    if not paths:
        raise UtpliError(f"no module specs found in {specs_dir}", code=1)
    specs = []
    for path in paths:
        try:
            raw = path.read_bytes()
        except OSError as exc:
            raise UtpliError(f"cannot read {path}: {exc}", code=1) from exc
        try:
            data = json.loads(raw.decode("utf-8"), object_pairs_hook=_object_pairs_no_duplicates)
        except (UnicodeDecodeError, json.JSONDecodeError, UtpliError) as exc:
            raise UtpliError(f"invalid JSON in {path}: {exc}", code=1) from exc
        if not isinstance(data, dict):
            raise UtpliError(f"spec must be a JSON object: {path}", code=1)
        specs.append(Spec(path=portable(path), data=data, raw=raw))
    return specs


def hash_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()
