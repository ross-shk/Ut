from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys
from typing import Sequence

from .generate import generate_cases
from .model import load_cases, validate_golden
from .runner import run_qt_probe, run_ut, update_golden

ROOT = Path(__file__).resolve().parents[2]
CASES_DIR = ROOT / "tests" / "qt_diff" / "cases"
GOLDEN_DIR = ROOT / "tests" / "qt_diff" / "golden"
BUILD_DIR = ROOT / "build" / "qt-diff"


def _display(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT.resolve()).as_posix()
    except ValueError:
        return str(path)


def _cases_path(domain: str | None, cases: str | None) -> Path:
    if cases is not None:
        return Path(cases)
    return CASES_DIR / f"{domain or 'core'}.json"


def _golden_path(domain: str | None, golden: str | None) -> Path:
    if golden is not None:
        return Path(golden)
    return GOLDEN_DIR / f"{domain or 'core'}.qt6.json"


def command_update(args: argparse.Namespace) -> int:
    try:
        cases_path = _cases_path(args.domain, args.cases)
        case_file = load_cases(cases_path)
        if args.domain is not None and args.domain != case_file.domain:
            raise ValueError(
                f"case-file domain {case_file.domain!r} does not match "
                f"--domain {args.domain!r}"
            )
        golden_path = _golden_path(args.domain, args.golden)
        if args.golden is not None:
            candidate = golden_path.with_name(
                f"{golden_path.stem}.candidate{golden_path.suffix}"
            )
        else:
            candidate = BUILD_DIR / "candidates" / f"{case_file.domain}.qt6.json"
        generated = update_golden(
            Path(args.probe), cases_path, golden_path, candidate,
            allow_provenance_change=args.allow_provenance_change,
        )
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2
    print(
        f"updated {_display(golden_path)}: {len(generated['results'])} cases "
        f"(Qt {generated['producer']['version']})"
    )
    return 0


def command_verify_qt(args: argparse.Namespace) -> int:
    domain = args.domain or "core"
    cases_path = CASES_DIR / f"{domain}.json"
    golden_path = GOLDEN_DIR / f"{domain}.qt6.json"
    live_path = BUILD_DIR / domain / "live-qt.json"
    try:
        expected = json.loads(golden_path.read_text(encoding="utf-8"))
        case_file = load_cases(cases_path)
        validate_golden(expected, case_file)
        actual = run_qt_probe(Path(args.probe), cases_path, live_path)
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2
    from .compare import compare_results
    errors = compare_results(expected, actual)
    if errors:
        for error in errors:
            print(error)
        print(f"FAIL Qt reference {domain}: {len(errors)} difference(s)")
        return 1
    count = len(expected["results"])
    print(f"PASS Qt reference {domain}: {count}/{count}")
    return 0


def command_run(args: argparse.Namespace) -> int:
    try:
        cases_path = _cases_path(args.domain, args.cases)
        golden_path = _golden_path(args.domain, args.golden)
        return run_ut(cases_path, golden_path, backend=args.backend, only=args.only)
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2


def command_generate_cases(args: argparse.Namespace) -> int:
    try:
        document = generate_cases(seed=args.seed, count=args.count)
        out = Path(args.out) if args.out else BUILD_DIR / "generated-core.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(
            json.dumps(document, indent=2) + "\n",
            encoding="utf-8",
            newline="\n",
        )
    except (OSError, ValueError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2
    print(f"generated {len(document['cases'])} cases: {_display(out)}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Qt reference-data differential testing for Ut"
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    update = subparsers.add_parser(
        "update", help="explicitly refresh committed Qt goldens from Qt"
    )
    update.add_argument("--domain", help="case domain (default: core)")
    update.add_argument("--cases", help="override case-file path")
    update.add_argument("--golden", help="override golden path")
    update.add_argument("--probe", required=True, help="path to qt_diff_qt executable")
    update.add_argument(
        "--allow-provenance-change", action="store_true",
        help="allow replacing a golden whose Qt provenance changed",
    )
    update.set_defaults(handler=command_update)

    verify = subparsers.add_parser(
        "verify-qt", help="compare committed goldens against live Qt output"
    )
    verify.add_argument("--domain", default="core", help="case domain")
    verify.add_argument("--probe", required=True, help="path to qt_diff_qt executable")
    verify.set_defaults(handler=command_verify_qt)

    run = subparsers.add_parser(
        "run", help="compile and run Ut against committed Qt goldens"
    )
    run.add_argument("--domain", help="case domain (default: core)")
    run.add_argument("--cases", help="override case-file path")
    run.add_argument("--golden", help="override golden path")
    run.add_argument(
        "--backend", default="headless",
        choices=["headless", "wayland", "cocoa", "win", "x11"],
    )
    run.add_argument("--only", help="run only this case ID")
    run.set_defaults(handler=command_run)

    generate = subparsers.add_parser(
        "generate-cases", help="write a deterministic ephemeral case file"
    )
    generate.add_argument("--seed", type=int, required=True)
    generate.add_argument("--count", type=int, required=True)
    generate.add_argument(
        "--out", default=str(BUILD_DIR / "generated-core.json"),
        help="output case-file path (default: build/qt-diff/generated-core.json)",
    )
    generate.set_defaults(handler=command_generate_cases)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.handler(args)
