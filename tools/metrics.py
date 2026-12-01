#!/usr/bin/env python3
"""Diagnostic quality metrics (§11.3). Never mutates sources or gates."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

from utpli.specio import discover_specs  # noqa: E402


def count_lines(path: Path) -> int:
    try:
        return sum(1 for _ in path.open(encoding="utf-8"))
    except (OSError, UnicodeDecodeError):
        return 0


def collect(specs_dir: Path, manifest_path: Path, results_path: Path | None):
    specs = discover_specs(specs_dir, root=ROOT)
    procedures = [(spec.module, p) for spec in specs for p in spec.get("procedures", [])]
    covered = sum(1 for _, p in procedures if p.get("tests"))
    per_module = {
        spec.module: {
            "procedures": len(spec.get("procedures", [])),
            "types": len(spec.get("types", [])),
            "signals": len(spec.get("signals", [])),
            "properties": len(spec.get("properties", [])),
            "constants": len(spec.get("constants", [])),
        }
        for spec in specs
    }
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.is_file() else {}
    files = manifest.get("files", {})
    drift = 0
    import hashlib
    for relpath, expected in files.items():
        path = ROOT / relpath
        if not path.is_file() or "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            drift += 1
    generated_loc = sum(count_lines(ROOT / rel) for rel in files)
    handwritten = sorted(ROOT.glob("src/*/*.pli")) + sorted(ROOT.glob("platform/*.pli"))
    handwritten = [p for p in handwritten if not p.name.startswith("gen_")]
    handwritten_loc = sum(count_lines(p) for p in handwritten)
    results = json.loads(results_path.read_text(encoding="utf-8")) if results_path and results_path.is_file() else {}
    total = results.get("total", 0)
    passed = results.get("passed", 0)
    return {
        "specCoverage": round(covered / len(procedures), 4) if procedures else 1.0,
        "procedures": len(procedures),
        "modules": per_module,
        "generatedDrift": drift,
        "generatedLoc": generated_loc,
        "handwrittenLoc": handwritten_loc,
        "generatedHandwrittenRatio": round(generated_loc / handwritten_loc, 3) if handwritten_loc else None,
        "testPassRate": round(passed / total, 4) if total else None,
    }


def markdown(data: dict) -> str:
    lines = ["# Ut quality metrics", "", "| Metric | Value |", "|---|---:|"]
    lines += [
        f"| Spec coverage | {data['specCoverage']:.0%} |",
        f"| Public procedures | {data['procedures']} |",
        f"| Generated drift | {data['generatedDrift']} |",
        f"| Generated LOC | {data['generatedLoc']} |",
        f"| Hand-written LOC | {data['handwrittenLoc']} |",
        f"| Generated / hand-written | {data['generatedHandwrittenRatio']} |",
        f"| Test pass rate | {('--' if data['testPassRate'] is None else format(data['testPassRate'], '.0%'))} |",
        "", "## Per module", "", "| Module | Procedures | Types | Signals | Properties | Constants |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for module, counts in sorted(data["modules"].items()):
        lines.append(f"| {module} | {counts['procedures']} | {counts['types']} | "
                     f"{counts['signals']} | {counts['properties']} | {counts['constants']} |")
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Ut quality metrics")
    parser.add_argument("--specs", default="specs")
    parser.add_argument("--manifest", default="build/gen_manifest.json")
    parser.add_argument("--tests")
    parser.add_argument("--out", default="build/metrics.md")
    args = parser.parse_args()
    specs_dir = Path(args.specs)
    manifest = Path(args.manifest)
    results = Path(args.tests) if args.tests else None
    if not specs_dir.is_absolute():
        specs_dir = ROOT / specs_dir
    if not manifest.is_absolute():
        manifest = ROOT / manifest
    if results is not None and not results.is_absolute():
        results = ROOT / results
    data = collect(specs_dir, manifest, results)
    out = Path(args.out)
    if not out.is_absolute():
        out = ROOT / out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(markdown(data), encoding="utf-8")
    print(json.dumps(data, indent=2, sort_keys=True))
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
