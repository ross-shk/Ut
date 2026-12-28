#!/usr/bin/env python3
"""Headless-first test harness (§7.3).

Discovers tests/t_*.pli, links them with module objects plus the selected backend,
runs with a timeout and a clean environment, and checks for an exact PASS line
and the absence of FAIL. Parallel runs are buffered and reported in sorted order.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import contextlib
import json
import os
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from build import PLI, ROOT, pli_env, sources, ensure_c_objects, backend_link_args

LOGDIR = ROOT / "build" / "test-logs"
BINDIR = ROOT / "build" / "tests"
DEFAULT_TIMEOUT = 30


@dataclass
class Result:
    name: str
    ok: bool
    output: str
    skipped: bool = False


def run_command(cmd: list[str], timeout: int):
    import subprocess
    try:
        return subprocess.run(cmd, env=pli_env(), capture_output=True, text=True,
                              timeout=timeout)
    except subprocess.TimeoutExpired:
        return None


def run_one(test: Path, link: list[Path], backend: str, timeout: int, keep: bool,
            compile_slots: threading.BoundedSemaphore | None = None,
            compile_retries: int = 1) -> Result:
    name = test.stem
    LOGDIR.mkdir(parents=True, exist_ok=True)
    BINDIR.mkdir(parents=True, exist_ok=True)
    binary = BINDIR / name
    cmd = [PLI, str(test), *(str(p) for p in link), "-o", str(binary)] + backend_link_args(backend)
    compiled = None
    slot_guard = compile_slots if compile_slots is not None else contextlib.nullcontext()
    for attempt in range(compile_retries + 1):
        with slot_guard:
            compiled = run_command(cmd, timeout)
        if compiled is not None and compiled.returncode == 0:
            break
    if compiled is None or compiled.returncode != 0:
        if compiled is None:
            detail = f"timeout after {timeout}s"
        else:
            # pli writes many diagnostics to stdout rather than stderr.
            text = (compiled.stderr.strip() + "\n" + compiled.stdout.strip()).strip()
            detail = text[:2000] or f"exit status {compiled.returncode} (no output)"
        return Result(name, False, f"compile failed: {detail}")
    env = pli_env()
    env["UTPLI_BACKEND"] = backend
    import subprocess
    try:
        executed = subprocess.run([str(binary)], env=env, capture_output=True,
                                  text=True, timeout=timeout)
        output = (executed.stdout + executed.stderr).strip()
        if executed.returncode != 0:
            output = f"exit status {executed.returncode}: {output}"
        ok = executed.returncode == 0 and f"PASS {name}" in output and "FAIL" not in output
    except subprocess.TimeoutExpired:
        output = f"timeout after {timeout}s"
        ok = False
    log = LOGDIR / f"{name}.log"
    log.write_text(output + "\n", encoding="utf-8")
    if ok and not keep:
        log.unlink(missing_ok=True)
    return Result(name, ok, output)


def main() -> int:
    parser = argparse.ArgumentParser(description="Ut test harness")
    parser.add_argument("--backend", default="headless",
                        choices=["headless", "wayland", "cocoa", "win", "x11"])
    parser.add_argument("--filter", help="substring match on test names")
    parser.add_argument("--test", help="run exactly this test name")
    parser.add_argument("--verbose", action="store_true")
    parser.add_argument("--keep", action="store_true", help="keep logs on success")
    parser.add_argument("--stress", action="store_true", help="select t_stress_* tests")
    parser.add_argument("--update-goldens", help="reserved for golden-image tests")
    parser.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT)
    parser.add_argument("--workers", type=int, default=min(8, os.cpu_count() or 1))
    parser.add_argument("--compile-workers", type=int, default=None,
                        help="max concurrent pli compiles (default: 4 on Windows, --workers elsewhere)")
    parser.add_argument("--compile-retries", type=int, default=1,
                        help="retries after a failed test compile (default: 1)")
    parser.add_argument("--json", metavar="PATH",
                        help="write results as JSON to PATH (default build/test-results.json)")
    args = parser.parse_args()

    tests = sorted((ROOT / "tests").glob("t_*.pli"))
    if args.stress:
        tests = [t for t in tests if t.stem.startswith("t_stress_")]
    if args.filter:
        tests = [t for t in tests if args.filter in t.stem]
    if args.test:
        tests = [t for t in tests if t.stem == args.test]
    if not tests:
        print("no tests matched", file=sys.stderr)
        return 1

    link = sources(args.backend) + ensure_c_objects(args.backend, 'debug')
    compile_workers = args.compile_workers
    if compile_workers is None:
        compile_workers = min(4, args.workers) if os.name == "nt" else args.workers
    compile_slots = (threading.BoundedSemaphore(compile_workers)
                     if compile_workers > 0 and compile_workers < args.workers else None)
    start = time.monotonic()
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {
            pool.submit(run_one, t, link, args.backend, args.timeout, args.keep,
                        compile_slots, max(0, args.compile_retries)): t
            for t in tests
        }
        results = [future.result() for future in futures]  # completed, but report sorted below
    by_name = {r.name: r for r in results}
    elapsed = time.monotonic() - start

    passed = failed = skipped = 0
    for test in tests:
        result = by_name[test.stem]
        if result.skipped:
            skipped += 1
            print(f"SKIP {result.name}: {result.output}")
        elif result.ok:
            passed += 1
            if args.verbose:
                print(result.output)
        else:
            failed += 1
            print(f"FAIL {result.name}: {result.output}", file=sys.stderr)
    print(f"PASS {passed}, FAIL {failed}, SKIP {skipped}, {elapsed:.2f}s")

    if args.json:
        results_path = Path(args.json)
    else:
        results_path = ROOT / "build" / "test-results.json"
    results_path.parent.mkdir(parents=True, exist_ok=True)
    by_name = {
        r.name: {
            "ok": r.ok,
            "skipped": r.skipped,
            "output": r.output,
        }
        for r in results
    }
    results_path.write_text(
        json.dumps(
            {
                "total": passed + failed + skipped,
                "passed": passed,
                "failed": failed,
                "skipped": skipped,
                "by_name": by_name,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
