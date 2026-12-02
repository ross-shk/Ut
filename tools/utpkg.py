#!/usr/bin/env python3
# tools/utpkg.py — Ut package manager and registry (M6 v2).
# Owner: tools. Resolves dependencies, installs file lists, manages registry.

"""Ut package manager and registry (M6 v2).

Resolves submodule dependencies from packaging/manifests/*.json, detects
circular dependencies, and installs file lists to a destination directory.
The registry (packaging/registry.json) lists available packages and their
manifest locations. No network access; purely local file operations.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST_DIR = ROOT / "packaging" / "manifests"
REGISTRY_PATH = ROOT / "packaging" / "registry.json"


def die(msg: str) -> int:
    print(f"utpkg: error: {msg}", file=sys.stderr)
    return 1


def load_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        print(f"utpkg: error: cannot read {path}: {exc}", file=sys.stderr)
        sys.exit(1)


def load_registry() -> dict:
    if not REGISTRY_PATH.is_file():
        return {"schemaVersion": 1, "packages": {}}
    return load_json(REGISTRY_PATH)


def save_registry(reg: dict) -> None:
    REGISTRY_PATH.write_text(json.dumps(reg, indent=2) + "\n")


def load_manifest(name: str) -> dict:
    path = MANIFEST_DIR / f"{name}.json"
    if not path.is_file():
        print(f"utpkg: error: manifest not found: {name}", file=sys.stderr)
        sys.exit(1)
    return load_json(path)


def topological_sort(name: str, visited: dict, order: list, stack: set) -> None:
    """DFS topological sort; visited: 0=unvisited,1=in-progress,2=done."""
    state = visited.get(name, 0)
    if state == 1:
        cycle = " -> ".join(sorted(stack | {name}))
        print(f"utpkg: error: circular dependency detected: {cycle}", file=sys.stderr)
        sys.exit(1)
    if state == 2:
        return
    visited[name] = 1
    stack.add(name)
    manifest = load_manifest(name)
    for dep in manifest.get("dependencies", []):
        topological_sort(dep, visited, order, stack)
    stack.discard(name)
    visited[name] = 2
    order.append(name)


def cmd_resolve(args: argparse.Namespace) -> int:
    name = args.name
    visited: dict = {}
    order: list = []
    topological_sort(name, visited, order, set())
    for n in order:
        print(n)
    return 0


def cmd_install(args: argparse.Namespace) -> int:
    name = args.name
    dest = Path(args.dest)
    dest.mkdir(parents=True, exist_ok=True)

    visited: dict = {}
    order: list = []
    topological_sort(name, visited, order, set())

    installed: set = set()
    for pkg in order:
        manifest = load_manifest(pkg)
        version = manifest.get("version", "?")
        print(f"utpkg: installing {pkg} {version}")
        for rel in manifest.get("files", []):
            src = ROOT / rel
            if not src.is_file():
                print(f"utpkg: error: missing file in {pkg}: {rel}", file=sys.stderr)
                return 1
            target = dest / rel
            if rel in installed:
                continue
            installed.add(rel)
            if src.is_dir():
                shutil.copytree(src, target, dirs_exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, target)
    print(f"utpkg: installed {len(order)} package(s), {len(installed)} file(s) to {dest}")
    return 0


def cmd_registry_list(args: argparse.Namespace) -> int:
    reg = load_registry()
    packages = reg.get("packages", {})
    if not packages:
        print("(no packages registered)")
        return 0
    for name in sorted(packages):
        info = packages[name]
        ver = info.get("version", "?")
        man = info.get("manifest", "?")
        print(f"{name} {ver}  {man}")
    return 0


def cmd_registry_add(args: argparse.Namespace) -> int:
    reg = load_registry()
    packages = reg.setdefault("packages", {})
    packages[args.name] = {
        "version": args.version,
        "manifest": args.manifest,
    }
    save_registry(reg)
    print(f"utpkg: registered {args.name} {args.version}")
    return 0


def cmd_registry_remove(args: argparse.Namespace) -> int:
    reg = load_registry()
    packages = reg.setdefault("packages", {})
    if args.name not in packages:
        print(f"utpkg: error: package not registered: {args.name}", file=sys.stderr)
        return 1
    del packages[args.name]
    save_registry(reg)
    print(f"utpkg: unregistered {args.name}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Ut package manager and registry")
    sub = parser.add_subparsers(dest="command", required=True)

    p_resolve = sub.add_parser("resolve", help="print dependency resolution order")
    p_resolve.add_argument("name", help="package name")
    p_resolve.set_defaults(func=cmd_resolve)

    p_install = sub.add_parser("install", help="install package + deps to destination")
    p_install.add_argument("name", help="package name")
    p_install.add_argument("dest", help="destination directory")
    p_install.set_defaults(func=cmd_install)

    p_reg = sub.add_parser("registry", help="registry management")
    reg_sub = p_reg.add_subparsers(dest="registry_command", required=True)

    p_list = reg_sub.add_parser("list", help="list registered packages")
    p_list.set_defaults(func=cmd_registry_list)

    p_add = reg_sub.add_parser("add", help="register a package")
    p_add.add_argument("name", help="package name")
    p_add.add_argument("version", help="package version")
    p_add.add_argument("manifest", help="path to manifest.json")
    p_add.set_defaults(func=cmd_registry_add)

    p_rem = reg_sub.add_parser("remove", help="unregister a package")
    p_rem.add_argument("name", help="package name")
    p_rem.set_defaults(func=cmd_registry_remove)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
