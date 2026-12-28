#!/usr/bin/env python3
"""Validate documentation, copied examples, and complete PL/I programs."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path
from urllib.parse import unquote

from build import PLI, backend_link_args, ensure_c_objects, pli_env, sources
from utpli.specio import load_json
from utpli.validate import SchemaValidator

ROOT = Path(__file__).resolve().parent.parent
GUIDES = (
    "README.md",
    "AGENTS.md",
    "AI-IMPLEMENTATION.md",
    "IMPLEMENTATION.md",
    "PLAN.md",
    "CHANGELOG.md",
    "plans/REFINEMENT.md",
    "plans/QT5-EXPANSION.md",
)
EXTERNAL_COMPILER_LINK = re.compile(
    r"^(?:\.\./examples/|\./guides/builtins\.md$|"
    r"\./docs/GRAMMAR-COVERAGE\.md$)"
)
MAIN = re.compile(
    r"\b(?:procedure|proc)\s*(?:\([^;]*?\)\s*)?"
    r"options\s*\(\s*main\s*\)",
    re.IGNORECASE,
)
LINK = re.compile(
    r"(?<!!)\[[^\]]+\]\(\s*(?:<([^>]+)>|([^\s)]+))"
    r"(?:\s+[^)]*)?\)"
)


def location(path: Path, line: int | None = None) -> str:
    result = path.relative_to(ROOT).as_posix()
    return f"{result}:{line}" if line else result


def documents() -> list[Path]:
    paths = sorted((ROOT / "docs").rglob("*.md"))
    paths.extend(ROOT / name for name in GUIDES)
    return paths


def markers(lines: list[str], start: int) -> tuple[str | None, bool]:
    prefix = []
    for line in reversed(lines[:start - 1]):
        if not line.strip():
            if prefix:
                break
            continue
        match = re.fullmatch(r"\s*<!--\s*(ut-example[^>]*)\s*-->\s*", line)
        if not match:
            break
        prefix.append(match.group(1).strip())
    source = None
    run = False
    for marker in prefix:
        copied = re.fullmatch(r"ut-example-source:\s*(\S+)", marker)
        if copied:
            source = copied.group(1)
        if marker == "ut-example: run":
            run = True
    return source, run


def parse_blocks(path: Path, text: str, errors: list[str]) -> list[dict]:
    blocks = []
    fence = None
    for number, line in enumerate(text.splitlines(), 1):
        match = re.match(r"^ {0,3}(`{3,}|~{3,})(.*)$", line)
        if fence is None:
            if match:
                fence = {
                    "delimiter": match.group(1),
                    "language": match.group(2).strip().split(maxsplit=1)[0].lower()
                    if match.group(2).strip() else "",
                    "start": number,
                    "lines": [],
                }
            continue
        delimiter = fence["delimiter"]
        if (match and match.group(1)[0] == delimiter[0]
                and len(match.group(1)) >= len(delimiter)
                and not match.group(2).strip()):
            fence["end"] = number
            fence["text"] = "\n".join(fence.pop("lines")) + "\n"
            fence["source"], fence["run"] = markers(text.splitlines(), fence["start"])
            blocks.append(fence)
            fence = None
        else:
            fence["lines"].append(line)
    if fence is not None:
        errors.append(f"{location(path, fence['start'])}: unterminated code fence")
    return blocks


def anchors(path: Path, text: str, blocks: list[dict]) -> set[str]:
    hidden = {line for block in blocks for line in range(block["start"], block["end"] + 1)}
    result = set()
    counts: dict[str, int] = {}
    for number, line in enumerate(text.splitlines(), 1):
        if number in hidden:
            continue
        for match in re.finditer(r"<a\s+(?:id|name)=[\"']([^\"']+)[\"']", line):
            result.add(match.group(1))
        heading = re.match(r"^ {0,3}#{1,6}\s+(.+?)\s*#*\s*$", line)
        if not heading:
            continue
        title = re.sub(r"<[^>]+>", "", heading.group(1))
        title = re.sub(r"[`*_~]", "", title).strip()
        slug = re.sub(r"[^\w\- ]", "", title).lower().replace(" ", "-")
        count = counts.get(slug, 0)
        counts[slug] = count + 1
        result.add(slug if count == 0 else f"{slug}-{count}")
    return result


def check_json(path: Path, block: dict, validator: SchemaValidator,
               required: set[str], errors: list[str]) -> None:
    source = block["text"].strip()
    if not source:
        return
    try:
        value = json.loads(source)
    except json.JSONDecodeError as exc:
        errors.append(f"{location(path, block['start'])}: invalid JSON: {exc}")
        return
    if not isinstance(value, dict):
        return
    if value.get("$id") == "https://utpli.dev/spec.schema.json" and value != validator.root:
        errors.append(
            f"{location(path, block['start'])}: embedded schema differs from "
            "specs/spec.schema.json"
        )
    if not required <= value.keys():
        return
    for message in validator.errors(value):
        errors.append(f"{location(path, block['start'])}: spec JSON: {message}")


def normalize_example(text: str, source_margin: bool = False) -> str:
    pattern = (
        r"^[ \t]*[A-Za-z][A-Za-z0-9_]*[ \t]*:[ \t]*"
        r"(?:procedure|proc)\b[^\n]*options\s*\(\s*main\s*\)"
    )
    match = re.search(pattern, text, re.MULTILINE | re.IGNORECASE)
    if source_margin and match and match.group(0).startswith(" "):
        text = "\n".join(
            line[1:] if line.startswith(" ") else line for line in text.splitlines()
        )
        match = re.search(pattern, text, re.MULTILINE | re.IGNORECASE)
    if match:
        text = text[match.start():]
    return textwrap.dedent(text).strip()


def check_copied_example(path: Path, block: dict, errors: list[str]) -> None:
    if not block["source"]:
        return
    source = ROOT / block["source"]
    if not source.is_file():
        errors.append(f"{location(path, block['start'])}: missing example {block['source']}")
        return
    if block["language"].lower() not in {"pli", "pl1"}:
        errors.append(f"{location(path, block['start'])}: copied source is not a PL/I fence")
        return
    expected = normalize_example(source.read_text(encoding="utf-8"), source_margin=True)
    actual = normalize_example(block["text"])
    if expected != actual:
        errors.append(
            f"{location(path, block['start'])}: code differs from {block['source']} "
            "(comparison starts at the MAIN procedure)"
        )


def run_documented_program(path: Path, block: dict, work: Path,
                           link: list[Path], errors: list[str]) -> None:
    source = work / f"example_{block['start']}.pli"
    binary = work / f"example_{block['start']}"
    source.write_text(block["text"], encoding="utf-8")
    command = [PLI, str(source)]
    if "%xinclude" in block["text"]:
        command.extend(str(item) for item in link)
        command.extend(backend_link_args("headless"))
    command.extend(("-o", str(binary)))
    compiled = subprocess.run(command, env=pli_env(), capture_output=True,
                              text=True, timeout=30)
    if compiled.returncode:
        errors.append(
            f"{location(path, block['start'])}: run build failed:\n"
            f"{(compiled.stdout + compiled.stderr).strip()}"
        )
        return
    env = pli_env()
    env["UTPLI_BACKEND"] = "headless"
    try:
        executed = subprocess.run([str(binary)], env=env, capture_output=True,
                                  text=True, timeout=15)
        output = (executed.stdout + executed.stderr).strip()
    except subprocess.TimeoutExpired:
        errors.append(f"{location(path, block['start'])}: execution timed out")
        return
    if executed.returncode or re.search(r"\bFAIL\b", output, re.IGNORECASE):
        errors.append(
            f"{location(path, block['start'])}: execution failed "
            f"(status {executed.returncode}):\n{output}"
        )


def main() -> int:
    errors = []
    parsed = {}
    all_anchors = {}
    schema = load_json(ROOT / "specs" / "spec.schema.json")
    required = set(schema.get("required", []))
    validator = SchemaValidator(schema)
    programs = []
    copied = 0
    for path in documents():
        text = path.read_text(encoding="utf-8")
        blocks = parse_blocks(path, text, errors)
        parsed[path] = (text, blocks)
        all_anchors[path] = anchors(path, text, blocks)
        for block in blocks:
            if block["language"] == "json":
                check_json(path, block, validator, required, errors)
            if block["language"] not in {"pli", "pl1"}:
                continue
            if block["source"]:
                copied += 1
                check_copied_example(path, block, errors)
            if MAIN.search(block["text"]):
                programs.append((path, block))
            elif block["run"]:
                errors.append(f"{location(path, block['start'])}: run marker without MAIN")
    exempt = 0
    for path, (text, blocks) in parsed.items():
        hidden = {n for block in blocks for n in range(block["start"], block["end"] + 1)}
        prose = "\n".join(line for number, line in enumerate(text.splitlines(), 1)
                          if number not in hidden)
        for match in LINK.finditer(prose):
            target = match.group(1) or match.group(2)
            if re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:", target) or target.startswith("//"):
                continue
            filename, _, fragment = target.partition("#")
            line = prose.count("\n", 0, match.start()) + 1
            if path.relative_to(ROOT).as_posix() == "docs/programming.md" and EXTERNAL_COMPILER_LINK.match(filename):
                exempt += 1
                continue
            resolved = path if not filename else (path.parent / unquote(filename)).resolve()
            if filename and not resolved.exists():
                alternative = (ROOT / unquote(filename)).resolve()
                if alternative.exists():
                    resolved = alternative
            if not resolved.exists():
                errors.append(f"{location(path, line)}: missing link target {target}")
                continue
            if fragment and unquote(fragment) not in all_anchors.get(resolved, set()):
                errors.append(f"{location(path, line)}: unresolved anchor {target}")
    with tempfile.TemporaryDirectory(prefix="docs-", dir=ROOT / "build") as temporary:
        work = Path(temporary)
        runnable = [(path, block) for path, block in programs if block["run"]]
        link = sources("headless") + ensure_c_objects("headless", "debug") if runnable else []
        for path, block in programs:
            source = work / f"syntax_{len(list(work.iterdir()))}.pli"
            source.write_text(block["text"], encoding="utf-8")
            compiled = subprocess.run([PLI, "-fsyntax-only", str(source)],
                                      env=pli_env(), capture_output=True,
                                      text=True, timeout=30)
            if compiled.returncode:
                errors.append(
                    f"{location(path, block['start'])}: program syntax failed:\n"
                    f"{(compiled.stdout + compiled.stderr).strip()}"
                )
        for path, block in runnable:
            run_documented_program(path, block, work, link, errors)
    if errors:
        print("\n".join(errors), file=sys.stderr)
        print(f"check_docs: {len(errors)} issue(s)", file=sys.stderr)
        return 1
    print(
        f"check_docs: OK; {len(parsed)} files, {len(programs)} programs, "
        f"{sum(1 for _, block in programs if block['run'])} headless runs, "
        f"{copied} copied examples, {exempt} external compiler links"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
