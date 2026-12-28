#!/usr/bin/env python3
"""Packaging manifest validator and checksum reporter (M5)."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST_DIR = ROOT / "packaging" / "manifests"
REGISTRY_PATH = ROOT / "packaging" / "registry.json"
SEMVER = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(path: Path) -> dict:
    return json.loads(path.read_text())


def load_manifest(name: str) -> dict:
    path = MANIFEST_DIR / f"{name}.json"
    if not path.is_file():
        raise FileNotFoundError(path)
    return load_json(path)


def validate(name: str, registry: dict | None = None) -> int:
    manifest = load_manifest(name)
    failures = 0
    if registry is None:
        registry = load_json(REGISTRY_PATH)

    if manifest.get("name") != name:
        print(f"NAME MISMATCH {name}: {manifest.get('name')}", file=sys.stderr)
        failures += 1
    package_version = str(manifest.get("version", ""))
    if not SEMVER.fullmatch(package_version):
        print(f"INVALID PACKAGE VERSION {name}: {package_version}", file=sys.stderr)
        failures += 1

    spec_path = ROOT / "specs" / f"{name}.json"
    spec = load_json(spec_path) if spec_path.is_file() else None
    if spec is not None:
        spec_version = str(spec.get("version", ""))
        module_version = str(manifest.get("moduleVersion", spec_version))
        if module_version != spec_version:
            print(
                f"MODULE VERSION MISMATCH {name}: manifest {module_version}, "
                f"spec {spec_version}",
                file=sys.stderr,
            )
            failures += 1
        if "moduleVersion" not in manifest and package_version != spec_version:
            print(
                f"PACKAGE VERSION MISMATCH {name}: package {package_version}, "
                f"spec {spec_version}; add moduleVersion for independent versioning",
                file=sys.stderr,
            )
            failures += 1
        missing_dependencies = sorted(
            set(spec.get("dependencies", []))
            - set(manifest.get("dependencies", []))
        )
        for dep in missing_dependencies:
            print(f"MISSING SPEC DEPENDENCY {name}: {dep}", file=sys.stderr)
            failures += 1
    elif "moduleVersion" in manifest:
        print(f"UNEXPECTED MODULE VERSION {name}: no module spec", file=sys.stderr)
        failures += 1

    registry_entry = registry.get("packages", {}).get(name)
    expected_manifest = f"packaging/manifests/{name}.json"
    if registry_entry is None:
        print(f"MISSING REGISTRY ENTRY {name}", file=sys.stderr)
        failures += 1
    else:
        if registry_entry.get("version") != package_version:
            print(
                f"REGISTRY VERSION MISMATCH {name}: "
                f"registry {registry_entry.get('version')}, package {package_version}",
                file=sys.stderr,
            )
            failures += 1
        if registry_entry.get("manifest") != expected_manifest:
            print(
                f"REGISTRY MANIFEST MISMATCH {name}: "
                f"{registry_entry.get('manifest')}",
                file=sys.stderr,
            )
            failures += 1

    for rel in manifest.get("files", []):
        path = ROOT / rel
        if not path.is_file():
            print(f"MISSING {rel}", file=sys.stderr)
            failures += 1
    for dep in manifest.get("dependencies", []):
        try:
            failures += validate(dep, registry)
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
        (ROOT / "packaging" / "checksums.sha256").write_bytes(
            ("\n".join(sorted(lines)) + "\n").encode("utf-8")
        )
        print(f"checksums: wrote {len(lines)} file(s)")
    if args.verify_checksums:
        rc |= verify_checksums()
    if args.check and rc == 0:
        print(f"packaging: {len(names)} manifest(s) OK")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
