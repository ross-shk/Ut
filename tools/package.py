#!/usr/bin/env python3
"""Packaging manifest validator and checksum reporter (M5)."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST_DIR = ROOT / "packaging" / "manifests"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def load_manifest(name: str) -> dict:
    path = MANIFEST_DIR / f"{name}.json"
    if not path.is_file():
        raise FileNotFoundError(path)
    return json.loads(path.read_text())


def validate(name: str) -> int:
    manifest = load_manifest(name)
    failures = 0
    for rel in manifest.get("files", []):
        path = ROOT / rel
        if not path.is_file():
            print(f"MISSING {rel}", file=sys.stderr)
            failures += 1
    for dep in manifest.get("dependencies", []):
        try:
            validate(dep)
        except FileNotFoundError as exc:
            print(f"MISSING DEP MANIFEST {exc}", file=sys.stderr)
            failures += 1
    return failures


def verify_checksums() -> int:
    path = ROOT / "packaging" / "checksums.sha256"
    if not path.is_file():
        print("MISSING packaging/checksums.sha256", file=sys.stderr)
        return 1
    failures = 0
    seen = set()
    for line_no, line in enumerate(path.read_text().splitlines(), 1):
        if not line.strip():
            continue
        parts = line.split()
        if len(parts) != 2:
            print(f"BAD CHECKSUM LINE {line_no}: {line}", file=sys.stderr)
            failures += 1
            continue
        expected, rel = parts
        target = ROOT / rel
        if not target.is_file():
            print(f"MISSING {rel}", file=sys.stderr)
            failures += 1
            continue
        if sha256(target) != expected:
            print(f"CHECKSUM MISMATCH {rel}", file=sys.stderr)
            failures += 1
        seen.add(rel)
    if failures == 0:
        print(f"checksums: {len(seen)} file(s) OK")
    return failures


def main() -> int:
    parser = argparse.ArgumentParser(description="Ut packaging tool")
    parser.add_argument("--check", action="store_true", help="validate manifests")
    parser.add_argument("--checksums", action="store_true", help="print file checksums")
    parser.add_argument("--write-checksums", action="store_true", help="write packaging/checksums.sha256")
    parser.add_argument("--verify-checksums", action="store_true", help="verify packaging/checksums.sha256")
    parser.add_argument("--manifest", help="manifest name (default: all)")
    args = parser.parse_args()

    names = [args.manifest] if args.manifest else sorted(p.stem for p in MANIFEST_DIR.glob("*.json"))
    rc = 0
    for name in names:
        if args.check:
            rc |= validate(name)
        if args.checksums:
            manifest = load_manifest(name)
            for rel in manifest.get("files", []):
                path = ROOT / rel
                if path.is_file():
                    print(f"{sha256(path)}  {rel}")
    if args.write_checksums:
        lines = []
        seen = set()
        for name in names:
            manifest = load_manifest(name)
            for rel in manifest.get("files", []):
                path = ROOT / rel
                if path.is_file() and rel not in seen:
                    seen.add(rel)
                    lines.append(f"{sha256(path)}  {rel}")
        (ROOT / "packaging" / "checksums.sha256").write_text("\n".join(sorted(lines)) + "\n")
        print(f"checksums: wrote {len(lines)} file(s)")
    if args.verify_checksums:
        rc |= verify_checksums()
    if args.check and rc == 0:
        print(f"packaging: {len(names)} manifest(s) OK")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
