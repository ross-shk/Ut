#!/usr/bin/env python3
"""Build driver: syntax check, object build, and example compilation (§8.1).

The compiler is the oracle (P4). This driver never edits sources and never
silently skips a compile failure; PLI_BIN overrides the compiler executable.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLI = os.environ.get("PLI_BIN", "pli")


def pli_env() -> dict:
    env = os.environ.copy()
    include = str(ROOT / "include")
    existing = env.get("PLI_INCLUDE_PATH", "")
    env["PLI_INCLUDE_PATH"] = include + (os.pathsep + existing if existing else "")
    return env


def sources(backend: str) -> list[Path]:
    found = set()
    found.update(ROOT.glob("src/*/*.pli"))
    found.update(ROOT.glob("platform/*.pli"))
    found.update(ROOT.glob(f"platform/{backend}/*.pli"))
    return sorted(path for path in found if path.is_file())


def run(cmd: list[str], *, cwd: Path | None = None, timeout: int = 120):
    try:
        return subprocess.run(cmd, cwd=cwd, env=pli_env(), capture_output=True,
                              text=True, timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"timeout: {' '.join(cmd)}") from exc


def syntax_check(backend: str) -> int:
    failures = 0
    files = sources(backend)
    for source in files:
        result = run([PLI, "--fsyntax-only", str(source)])
        if result.returncode != 0:
            failures += 1
            print(f"FAIL {source.relative_to(ROOT)}", file=sys.stderr)
            print(result.stderr.strip()[:2000], file=sys.stderr)
    print(f"compile check: {len(files) - failures}/{len(files)} files OK")
    return 1 if failures else 0


def build_objects(backend: str, config: str) -> int:
    outdir = ROOT / "build" / "obj" / f"{backend}-{config}"
    outdir.mkdir(parents=True, exist_ok=True)
    failures = 0
    for source in sources(backend):
        result = run([PLI, "-c", str(source)], cwd=outdir)
        if result.returncode != 0:
            failures += 1
            print(f"FAIL {source.relative_to(ROOT)}", file=sys.stderr)
            print(result.stderr.strip()[:2000], file=sys.stderr)
    print(f"objects: {len(sources(backend)) - failures}/{len(sources(backend))} built in {outdir}")
    return 1 if failures else 0


def compile_examples(backend: str, *, execute: bool = True) -> int:
    outdir = ROOT / "build" / "examples"
    outdir.mkdir(parents=True, exist_ok=True)
    link = sources(backend)
    failures = 0
    examples = sorted((ROOT / "examples").glob("*.pli"))
    for example in examples:
        binary = outdir / example.stem
        cmd = [PLI, str(example), *(str(p) for p in link), "-o", str(binary)]
        result = run(cmd)
        if result.returncode != 0:
            failures += 1
            print(f"FAIL examples/{example.name}: compile", file=sys.stderr)
            print(result.stderr.strip()[:2000], file=sys.stderr)
            continue
        if execute:
            run_result = run([str(binary)], timeout=30)
            output = run_result.stdout + run_result.stderr
            if run_result.returncode != 0 or "FAIL" in output:
                failures += 1
                print(f"FAIL examples/{example.name}: run: {output.strip()[:500]}", file=sys.stderr)
    print(f"examples: {len(examples) - failures}/{len(examples)} OK")
    return 1 if failures else 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Ut build driver")
    parser.add_argument("--target", default="host", choices=["host"])
    parser.add_argument("--backend", default="headless",
                        choices=["headless", "wayland", "cocoa", "win32"])
    parser.add_argument("--config", default="debug", choices=["debug", "release"])
    parser.add_argument("--check", action="store_true", help="pli --fsyntax-only on every source")
    parser.add_argument("--examples", action="store_true", help="compile and run examples")
    args = parser.parse_args()

    if args.check:
        return syntax_check(args.backend)
    rc = build_objects(args.backend, args.config)
    if rc:
        return rc
    if args.examples:
        return compile_examples(args.backend)
    return 0


if __name__ == "__main__":
    sys.exit(main())
