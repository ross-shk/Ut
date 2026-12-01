"""Command-line interface for utpligen (§4.2)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import VERSION
from .docgen import build_docs
from .emit import build_files, build_manifest, generator_hash, write_files
from .errors import UtpliError
from .model import Model
from .specio import discover_specs, load_json
from .validate import lint

EXIT_OK, EXIT_LINT, EXIT_GENERATE, EXIT_DRIFT = 0, 1, 2, 3


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="utpligen", description="Ut spec-driven generator")
    parser.add_argument("--version", action="version", version=f"utpligen {VERSION}")
    sub = parser.add_subparsers(dest="command", required=True)

    def common(command, needs_out=False):
        p = sub.add_parser(command)
        p.add_argument("--specs", default="specs", help="spec directory (or one spec file)")
        p.add_argument("--root", default=".", help="repository root, default cwd")
        if needs_out:
            p.add_argument("--out", required=True, help="output directory")
        p.add_argument("--slots", type=int, default=256, help="global slot pool size")
        return p

    common("lint")
    common("generate", needs_out=True)
    common("check", needs_out=True)
    common("docs", needs_out=True)
    inspect = common("inspect")
    inspect.add_argument("--procedure")
    inspect.add_argument("--signal")
    inspect.add_argument("--property")
    common("symbols")
    return parser


def _load(args):
    root = Path(args.root).resolve()
    specs_path = Path(args.specs)
    single = specs_path if specs_path.is_file() else None
    directory = specs_path.parent if single else specs_path
    if not directory.is_absolute():
        directory = root / directory
    if single is not None and not single.is_absolute():
        single = root / single
    specs = discover_specs(directory, single=single, root=root)
    schema_path = root / "specs" / "spec.schema.json"
    if not schema_path.is_file():
        schema_path = directory / "spec.schema.json"
    schema = load_json(schema_path)
    return root, specs, schema


def _report(issues):
    errors = [i for i in issues if i.error]
    warnings = [i for i in issues if not i.error]
    for issue in warnings:
        print("WARNING " + str(issue))
    for issue in errors:
        print("ERROR " + str(issue), file=sys.stderr)
    return errors


def run(argv=None) -> int:
    args = _parser().parse_args(argv)
    try:
        root, specs, schema = _load(args)
        issues = lint(specs, schema, root)
        errors = _report(issues)
        if errors:
            return EXIT_LINT
        model = Model({spec.module: spec for spec in specs}, root)
        gen_sha = generator_hash(root)

        if args.command == "lint":
            print(f"lint OK: {len(specs)} module(s), {len(issues)} warning(s)")
            return EXIT_OK

        if args.command == "generate":
            out = Path(args.out)
            if not out.is_absolute():
                out = root / out
            files = build_files(model, root, gen_sha, args.slots)
            write_files(files, out)
            manifest = build_manifest(model, files)
            (out / "build" / "gen_manifest.json").parent.mkdir(parents=True, exist_ok=True)
            (out / "build" / "gen_manifest.json").write_bytes(manifest)
            print(f"generated {len(files)} file(s) into {out}")
            return EXIT_OK

        if args.command == "docs":
            out = Path(args.out)
            if not out.is_absolute():
                out = root / out
            docs = build_docs(model, gen_sha)
            write_files(docs, out)
            print(f"generated {len(docs)} doc file(s) into {out}")
            return EXIT_OK

        if args.command == "check":
            out = Path(args.out)
            if not out.is_absolute():
                out = root / out
            if out.resolve() == root.resolve():
                return _fail("check --out must be a separate tree, not the repository root", EXIT_GENERATE)
            expected = build_files(model, root, gen_sha, args.slots)
            write_files(expected, out)
            manifest_path = root / "build" / "gen_manifest.json"
            if not manifest_path.is_file():
                return _fail(f"missing committed manifest: {manifest_path}", EXIT_LINT)
            try:
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError) as exc:
                return _fail(f"cannot read manifest: {exc}", EXIT_LINT)
            drift = []
            recorded = manifest.get("files", {})
            for relpath, expected_hash in sorted(recorded.items()):
                actual = root / relpath
                if not actual.is_file():
                    drift.append(f"DRIFT {relpath}: missing")
                    continue
                import hashlib
                digest = "sha256:" + hashlib.sha256(actual.read_bytes()).hexdigest()
                if digest != expected_hash:
                    drift.append(f"DRIFT {relpath}: expected {expected_hash}, found {digest}")
            for relpath in sorted(set(expected) - set(recorded)):
                drift.append(f"DRIFT {relpath}: generated file not in manifest; regenerate")
            for relpath in sorted(set(recorded) - set(expected)):
                drift.append(f"DRIFT {relpath}: manifest file no longer generated; regenerate")
            if drift:
                for line in drift:
                    print(line, file=sys.stderr)
                return EXIT_DRIFT
            print(f"check OK: {len(recorded)} generated file(s) match the manifest")
            return EXIT_OK

        if args.command == "inspect":
            found = None
            if args.procedure:
                for spec in specs:
                    for proc in spec.get("procedures", []):
                        if proc["name"] == args.procedure:
                            found = proc
                            break
            elif args.signal:
                owner, _, name = args.signal.partition(".")
                for spec in specs:
                    for signal in spec.get("signals", []):
                        if signal.get("owner") == owner and signal.get("name") == name:
                            found = signal
                            break
            elif args.property:
                owner, _, name = args.property.partition(".")
                for spec in specs:
                    for prop in spec.get("properties", []):
                        if prop.get("owner") == owner and prop.get("name") == name:
                            found = prop
                            break
            else:
                return _fail("inspect needs --procedure, --signal, or --property", EXIT_LINT)
            if found is None:
                return _fail("requested symbol not found", EXIT_LINT)
            print(json.dumps(found, indent=2, ensure_ascii=False))
            return EXIT_OK

        if args.command == "symbols":
            table = {
                "generator": f"utpligen {VERSION}",
                "dependencyOrder": model.dependency_order(),
                "generatedSymbols": {
                    symbol: {"module": owner, "kind": kind}
                    for symbol, (owner, kind) in sorted(model.generated_symbols().items())
                },
                "modules": {
                    name: {
                        "types": [t["name"] for t in model.types(name)],
                        "procedures": [p["name"] for p in model.procedures(name)],
                        "signals": [f"{s['owner']}.{s['name']}" for s in model.signals(name)],
                        "properties": [f"{p['owner']}.{p['name']}" for p in model.properties(name)],
                        "constants": [c["name"] for c in model.constants(name)],
                        "events": [e["name"] for e in model.events(name)],
                    }
                    for name in model.dependency_order()
                },
            }
            print(json.dumps(table, indent=2, ensure_ascii=False))
            return EXIT_OK

    except UtpliError as exc:
        return _fail(str(exc), exc.code)
    return EXIT_GENERATE


def _fail(message: str, code: int) -> int:
    print("ERROR " + message, file=sys.stderr)
    return code


def main() -> None:
    sys.exit(run())
