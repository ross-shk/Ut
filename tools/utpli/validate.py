"""Strict JSON Schema subset validation (§Appendix A) and semantic lint (L001–L034).

The validator is intentionally small: it implements exactly the draft 2020-12
keywords used by ``specs/spec.schema.json``. Unknown keywords are ignored by JSON
Schema, but ``additionalProperties: false`` in the schema catches spec typos.
"""

from __future__ import annotations

import re
from pathlib import Path

from .errors import LintIssue
from .model import (
    BUILTIN_TYPES,
    PLATFORMS,
    Model,
    base_type,
    expected_args_struct,
    meta_prefix,
    signal_constant,
    type_tag_name,
)
from .specio import Spec

SEMVER = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+$")
IDENT = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")
PUBLIC_NAME = re.compile(r"^(?:U|PAL)[A-Za-z0-9_]+$")
PAL_NAME = re.compile(r"^PAL[A-Z0-9_]+$")
TYPE_NAME = re.compile(r"^U[A-Za-z0-9_]+$")
PAL_TYPE_NAME = re.compile(r"^(?:U|PAL)[A-Za-z0-9_]+$")
LOWER_CAMEL = re.compile(r"^[a-z][a-zA-Z0-9_]*$")
FORBIDDEN_TOKENS = re.compile(
    r"\bPTR\b|OPTIONS\s*\(\s*ASM\s*\)|ENTRY\s*\(\s*['\"]|%DECLARE|%ACTIVATE"
)
SOURCE_SUFFIXES = {".pli", ".inc"}


def _is_type(value, name):
    if name == "object":
        return isinstance(value, dict)
    if name == "array":
        return isinstance(value, list)
    if name == "string":
        return isinstance(value, str)
    if name == "boolean":
        return isinstance(value, bool)
    if name in ("integer", "number"):
        if isinstance(value, bool):
            return False
        if name == "integer":
            return isinstance(value, int)
        return isinstance(value, (int, float))
    if name == "null":
        return value is None
    return True


class SchemaValidator:
    """Validator for the JSON Schema subset used by the Ut spec schema."""

    def __init__(self, schema: dict):
        self.root = schema

    def errors(self, instance, path="$"):
        yield from self._check(instance, self.root, path)

    def _resolve(self, ref: str, path: str):
        if not ref.startswith("#/"):
            return {}
        node = self.root
        for part in ref[2:].split("/"):
            part = part.replace("~1", "/").replace("~0", "~")
            if not isinstance(node, dict) or part not in node:
                return {}
            node = node[part]
        return node

    def _matches(self, instance, schema, path: str) -> bool:
        """Return True when instance produces no errors, stopping at the first."""
        return next(self._check(instance, schema, path), None) is None

    @staticmethod
    def _item_key(item) -> str:
        """Build a hashable representation for uniqueItems checks."""
        if isinstance(item, dict):
            return repr(sorted(item.items()))
        return repr(item)

    def _check_array(self, instance, schema, path: str):
        if "minItems" in schema and len(instance) < schema["minItems"]:
            yield f"{path}: array has fewer than {schema['minItems']} items"
        if schema.get("uniqueItems"):
            seen = set()
            for item in instance:
                key = self._item_key(item)
                if key in seen:
                    yield f"{path}: duplicate array item {item!r}"
                    break
                seen.add(key)
        if "items" in schema:
            for index, item in enumerate(instance):
                yield from self._check(item, schema["items"], f"{path}[{index}]")

    def _check_object(self, instance, schema, path: str):
        for key in schema.get("required", []):
            if key not in instance:
                yield f"{path}: missing required field {key!r}"
        properties = schema.get("properties", {})
        if schema.get("additionalProperties") is False:
            for key in instance:
                if key not in properties:
                    yield f"{path}: unknown field {key!r} (additionalProperties: false)"
        for key, subschema in properties.items():
            if key in instance:
                yield from self._check(instance[key], subschema, f"{path}.{key}")

    def _check_combinators(self, instance, schema, path: str):
        for subschema in schema.get("allOf", []):
            yield from self._check(instance, subschema, path)
        if "anyOf" in schema:
            branches = schema["anyOf"]
            if not any(self._matches(instance, sub, path) for sub in branches):
                yield f"{path}: no anyOf branch matched"
        if "oneOf" in schema:
            branches = schema["oneOf"]
            matches = sum(1 for sub in branches if self._matches(instance, sub, path))
            if matches != 1:
                yield f"{path}: oneOf matched {matches} branches (expected 1)"
        if "if" in schema:
            branch_name = "then" if self._matches(instance, schema["if"], path) else "else"
            branch = schema.get(branch_name)
            if branch is not None:
                yield from self._check(instance, branch, path)
        if "not" in schema and self._matches(instance, schema["not"], path):
            yield f"{path}: value matched a forbidden schema"

    def _check(self, instance, schema, path):
        if not isinstance(schema, dict):
            return
        if "$ref" in schema:
            yield from self._check(instance, self._resolve(schema["$ref"], path), path)
            return

        if "type" in schema:
            expected = schema["type"]
            expected_types = expected if isinstance(expected, list) else [expected]
            if not any(_is_type(instance, kind) for kind in expected_types):
                yield f"{path}: expected type {' or '.join(expected_types)}, got {type(instance).__name__}"
                return

        if "const" in schema and instance != schema["const"]:
            yield f"{path}: expected constant {schema['const']!r}"
        if "enum" in schema:
            choices = schema["enum"]
            if not any(instance == item and type(instance) is type(item) for item in choices):
                yield f"{path}: value {instance!r} not in enum {schema['enum']!r}"
        if isinstance(instance, str):
            if "pattern" in schema and re.search(schema["pattern"], instance) is None:
                yield f"{path}: string {instance!r} does not match /{schema['pattern']}/"
            if "minLength" in schema and len(instance) < schema["minLength"]:
                yield f"{path}: string shorter than {schema['minLength']}"
        if isinstance(instance, (int, float)) and not isinstance(instance, bool):
            if "minimum" in schema and instance < schema["minimum"]:
                yield f"{path}: value {instance} below minimum {schema['minimum']}"
        if isinstance(instance, list):
            yield from self._check_array(instance, schema, path)
        if isinstance(instance, dict):
            yield from self._check_object(instance, schema, path)

        yield from self._check_combinators(instance, schema, path)


def validate_all(specs, schema) -> list[tuple[Spec, str]]:
    validator = SchemaValidator(schema)
    result = []
    for spec in specs:
        for message in validator.errors(spec.data):
            result.append((spec, message))
    return result


def _where(spec: Spec, pointer: str) -> str:
    return f"{spec.path.name}:{pointer}"


def lint(specs, schema, root: Path) -> list[LintIssue]:
    """Run schema validation plus semantic rules L001–L034."""
    issues = []
    for spec, message in validate_all(specs, schema):
        issues.append(LintIssue("L001", "error", _where(spec, "$"), message,
                                "Correct the field or type in the spec."))
    model = Model({spec.module: spec for spec in specs}, root)
    generated_symbols = model.generated_symbols()

    for spec in specs:
        module = spec.module
        data = spec.data
        w = lambda pointer: _where(spec, pointer)
        add = issues.append

        # L002 — module identity and directory.
        if spec.path.stem != module:
            add(LintIssue("L002", "error", w("module"),
                          f"module {module!r} does not match file name {spec.path.stem!r}",
                          "Rename the file or module."))
        module_dirs_ok = (
            (root / "src" / module).is_dir()
            or (root / "platform" / module).is_dir()
            or (module == "pal" and (root / "platform").is_dir())
        )
        if not module_dirs_ok:
            add(LintIssue("L002", "error", w("module"),
                          f"no src/{module}/ or platform/{module}/ directory",
                          "Create the module directory."))

        # L003 — semver.
        if not SEMVER.match(str(data.get("version", ""))):
            add(LintIssue("L003", "error", w("version"), "version is not semver",
                          "Use MAJOR.MINOR.PATCH."))
        for collection in ("procedures", "signals", "properties", "types", "constants"):
            for index, item in enumerate(data.get(collection, [])):
                since = item.get("since")
                if since is not None and not SEMVER.match(str(since)):
                    add(LintIssue("L003", "error", w(f"{collection}[{index}].since"),
                                  f"{since!r} is not semver", "Use MAJOR.MINOR.PATCH."))

        # L004/L005/L006/L007 — uniqueness inside a module.
        for rule, collection, key in (
            ("L004", "types", "name"),
            ("L005", "procedures", "name"),
        ):
            seen = set()
            for index, item in enumerate(data.get(collection, [])):
                name = item.get(key)
                if name in seen:
                    add(LintIssue(rule, "error", w(f"{collection}[{index}].{key}"),
                                  f"duplicate {key} {name!r}", "Rename it."))
                seen.add(name)
        signal_names, signal_ids = set(), set()
        for index, signal in enumerate(data.get("signals", [])):
            pair = (signal.get("owner"), signal.get("name"))
            if pair in signal_names:
                add(LintIssue("L006", "error", w(f"signals[{index}]"),
                              f"duplicate signal {pair}", "Change the name."))
            signal_names.add(pair)
            idpair = (signal.get("owner"), signal.get("id"))
            if idpair in signal_ids:
                add(LintIssue("L006", "error", w(f"signals[{index}].id"),
                              f"duplicate signal id {idpair}", "Change the ID."))
            signal_ids.add(idpair)
        property_names = set()
        for index, prop in enumerate(data.get("properties", [])):
            pair = (prop.get("owner"), prop.get("name"))
            if pair in property_names:
                add(LintIssue("L007", "error", w(f"properties[{index}]"),
                              f"duplicate property {pair}", "Rename it."))
            property_names.add(pair)

        # L008 — type references resolve.
        for collection in ("procedures", "signals"):
            for index, item in enumerate(data.get(collection, [])):
                items = item.get("params", [])
                if collection == "procedures":
                    items = items + [item.get("returns", {})]
                for pindex, param in enumerate(items):
                    ref = param.get("type")
                    if ref and model.resolve(ref, module) is None:
                        add(LintIssue("L008", "error",
                                      w(f"{collection}[{index}].params[{pindex}].type"),
                                      f"unresolved type reference {ref!r}",
                                      "Add the type or fix the reference."))
        for index, prop in enumerate(data.get("properties", [])):
            if model.resolve(prop.get("type", ""), module) is None:
                add(LintIssue("L008", "error", w(f"properties[{index}].type"),
                              f"unresolved type {prop.get('type')!r}", "Fix the type."))

        # L009/L010/L011 — type definitions.
        tags = set()
        for index, typedef in enumerate(data.get("types", [])):
            kind, name = typedef.get("kind"), typedef.get("name")
            if kind == "handle":
                if not typedef.get("tag") or not typedef.get("destructor"):
                    add(LintIssue("L009", "error", w(f"types[{index}]"),
                                  f"handle {name!r} needs tag and destructor", "Add them."))
                if typedef.get("tag") in tags:
                    add(LintIssue("L009", "error", w(f"types[{index}].tag"),
                                  f"duplicate tag {typedef.get('tag')}", "Use a unique tag."))
                tags.add(typedef.get("tag"))
            if kind == "value":
                fields = typedef.get("fields", [])
                if not fields:
                    add(LintIssue("L010", "error", w(f"types[{index}].fields"),
                                  f"value type {name!r} has no fields", "Add fields."))
                for findex, field in enumerate(fields):
                    if field.get("type") == "string":
                        add(LintIssue("L010", "error",
                                      w(f"types[{index}].fields[{findex}].type"),
                                      "string fields are not allowed in v1 value types",
                                      "Use a UString* handle or fixed CHAR(n)."))
            if kind == "enum":
                names, values = set(), set()
                for vindex, value in enumerate(typedef.get("values", [])):
                    if value.get("name") in names:
                        add(LintIssue("L011", "error",
                                      w(f"types[{index}].values[{vindex}].name"),
                                      "duplicate enum name", "Rename it."))
                    if value.get("value") in values:
                        add(LintIssue("L011", "error",
                                      w(f"types[{index}].values[{vindex}].value"),
                                      "duplicate enum value", "Use a unique value."))
                    names.add(value.get("name"))
                    values.add(value.get("value"))
            if kind == "alias":
                add(LintIssue("L011", "error", w(f"types[{index}].kind"),
                              "aliases are reserved and rejected in v1", "Use a concrete type."))

        # L034 — public-surface type names (handle/value) and value fields.
        pal_type_exception = module == "pal"
        for index, typedef in enumerate(data.get("types", [])):
            kind, name = typedef.get("kind"), typedef.get("name")
            if kind not in ("handle", "value"):
                continue
            ok = PAL_TYPE_NAME.match(str(name)) if pal_type_exception else TYPE_NAME.match(str(name))
            if not ok:
                add(LintIssue("L034", "error", w(f"types[{index}].name"),
                              f"type {name!r} is not a valid U type name (PAL_* is the pal-module exception)",
                              "Use ^U[A-Za-z0-9_]+$ or PAL_* in specs/pal.json."))
            if kind == "value":
                for findex, field in enumerate(typedef.get("fields", [])):
                    if not LOWER_CAMEL.match(str(field.get("name", ""))):
                        add(LintIssue("L034", "error", w(f"types[{index}].fields[{findex}].name"),
                                      f"field {field.get('name')!r} is not lower camel case",
                                      "Use ^[a-z][a-zA-Z0-9_]*$."))

        # L011 — constants must not collide with generated symbols.
        for index, constant in enumerate(data.get("constants", [])):
            name = constant.get("name")
            owner = generated_symbols.get(name)
            if owner and owner[0] != module:
                add(LintIssue("L011", "error", w(f"constants[{index}].name"),
                              f"constant {name!r} collides with generated symbol from {owner[0]}",
                              "Rename or remove the constant."))

        # L012 — every procedure has tests, and the test files exist.
        for index, proc in enumerate(data.get("procedures", [])):
            tests = proc.get("tests", [])
            if not tests:
                add(LintIssue("L012", "error", w(f"procedures[{index}].tests"),
                              f"{proc.get('name')!r} has no tests", "Add a test name."))
            for test in tests:
                if not (root / "tests" / f"{test}.pli").is_file():
                    add(LintIssue("L012", "error", w(f"procedures[{index}].tests"),
                                  f"missing tests/{test}.pli", "Create the test file."))

        # L013 — property coherence.
        procedures = {p.get("name") for p in data.get("procedures", [])}
        signals = {(s.get("owner"), s.get("name")) for s in data.get("signals", [])}
        for index, prop in enumerate(data.get("properties", [])):
            owner = prop.get("owner")
            if prop.get("getter") not in procedures:
                add(LintIssue("L013", "error", w(f"properties[{index}].getter"),
                              f"getter {prop.get('getter')!r} not in this module", "Add the procedure."))
            if not prop.get("readOnly") and prop.get("setter") not in procedures:
                add(LintIssue("L013", "error", w(f"properties[{index}].setter"),
                              f"setter {prop.get('setter')!r} not in this module", "Add the procedure."))
            if prop.get("notify") is not None and (owner, prop["notify"]) not in signals:
                add(LintIssue("L013", "error", w(f"properties[{index}].notify"),
                              f"signal {owner}.{prop.get('notify')} not in this module",
                              "Add the signal or set notify to null."))

        # L014 — signal owner, uniqueness, and generated name match.
        for index, signal in enumerate(data.get("signals", [])):
            owner = signal.get("owner")
            _, typedef = model.find_type(owner, module)
            if not typedef or typedef.get("kind") != "handle":
                add(LintIssue("L014", "error", w(f"signals[{index}].owner"),
                              f"signal owner {owner!r} is not a handle type in this module",
                              "Fix the owner."))
            expected = expected_args_struct(owner, signal.get("name", ""))
            if signal.get("argsStruct") != expected:
                add(LintIssue("L014", "error", w(f"signals[{index}].argsStruct"),
                              f"expected {expected!r}", "Rename the args template."))

        # L015 — dependencies exist and are acyclic (cycle reported by Model).
        for dep in data.get("dependencies", []):
            if dep not in model.specs:
                add(LintIssue("L015", "error", w("dependencies"),
                              f"dependency {dep!r} has no spec", "Add the spec or fix the name."))
        try:
            model.dependency_order()
        except Exception as exc:  # UtpliError from Model
            add(LintIssue("L015", "error", w("dependencies"), str(exc), "Break the cycle."))

        # L016 — platforms.
        platforms = data.get("platforms", [])
        if not platforms or not set(platforms) <= PLATFORMS:
            add(LintIssue("L016", "error", w("platforms"),
                          f"invalid platforms {platforms!r}",
                          "Use a non-empty subset of linux/macos/windows/headless."))

        # L021 — naming.
        for collection in ("procedures", "constants"):
            for index, item in enumerate(data.get(collection, [])):
                name = str(item.get("name", ""))
                pal_exception = collection == "procedures" and module == "pal" and PAL_NAME.match(name)
                if not pal_exception and not PUBLIC_NAME.match(name):
                    add(LintIssue("L021", "error", w(f"{collection}[{index}].name"),
                                  f"{name!r} is not a valid U name (PAL_* is the pal-module exception)",
                                  "Use ^(U|PAL)[A-Za-z0-9_]+$ or PAL_* in specs/pal.json."))
        for collection in ("signals", "properties"):
            for index, item in enumerate(data.get(collection, [])):
                if not LOWER_CAMEL.match(str(item.get("name", ""))):
                    add(LintIssue("L021", "error", w(f"{collection}[{index}].name"),
                                  f"{item.get('name')!r} is not lower camel case",
                                  "Use ^[a-z][a-zA-Z0-9_]*$."))

        # L022 — deprecation metadata.
        for collection in ("procedures", "signals", "properties"):
            for index, item in enumerate(data.get(collection, [])):
                if item.get("stability") == "deprecated" or "deprecated" in item:
                    dep = item.get("deprecated") or {}
                    if not dep.get("since") or not dep.get("replacement"):
                        add(LintIssue("L022", "error", w(f"{collection}[{index}].deprecated"),
                                      "deprecated items need since and replacement", "Add both."))

        # L023 — value types cannot appear in public ENTRY signatures.
        for index, proc in enumerate(data.get("procedures", [])):
            refs = [p.get("type") for p in proc.get("params", [])]
            refs.append(proc.get("returns", {}).get("type"))
            for ref in refs:
                if ref and model.resolve(ref, module) == "value":
                    add(LintIssue("L023", "error", w(f"procedures[{index}]"),
                                  f"value type {ref!r} in a public signature",
                                  "Use out-params or a handle."))

        # L024 — error codes must exist as constants.
        available_errors = model.all_errors(module)
        for index, proc in enumerate(data.get("procedures", [])):
            for eindex, error in enumerate(proc.get("errors", [])):
                if error.get("code") not in available_errors:
                    add(LintIssue("L024", "error", w(f"procedures[{index}].errors[{eindex}].code"),
                                  f"unknown error code {error.get('code')!r}",
                                  "Declare the UErr_* constant."))

        # L025 — constant uniqueness and value fit.
        constant_names = set()
        for index, constant in enumerate(data.get("constants", [])):
            name = constant.get("name")
            if name in constant_names:
                add(LintIssue("L025", "error", w(f"constants[{index}].name"),
                              f"duplicate constant {name!r}", "Rename it."))
            constant_names.add(name)
            value, ctype = constant.get("value"), constant.get("type")
            if isinstance(value, bool):
                if ctype != "bool":
                    add(LintIssue("L025", "error", w(f"constants[{index}].value"),
                                  "boolean value needs type bool", "Fix the type."))
            elif isinstance(value, int):
                limits = {"int32": (-(2**31), 2**31 - 1), "int64": (-(2**63), 2**63 - 1)}
                if ctype in limits and not limits[ctype][0] <= value <= limits[ctype][1]:
                    add(LintIssue("L025", "error", w(f"constants[{index}].value"),
                                  f"value {value} does not fit {ctype}", "Use a smaller value."))

        # L026 — emit must be a supported connection type.
        for index, signal in enumerate(data.get("signals", [])):
            if signal.get("emit") not in ("direct", "queued"):
                add(LintIssue("L026", "error", w(f"signals[{index}].emit"),
                              f"emit {signal.get('emit')!r} is not supported", "Use direct or queued."))

        # L027 — property type support.
        allowed_properties = {"int32", "int64", "bool", "float64", "string"}
        for index, prop in enumerate(data.get("properties", [])):
            kind = model.resolve(prop.get("type", ""), module)
            if kind not in allowed_properties and kind != "handle":
                add(LintIssue("L027", "error", w(f"properties[{index}].type"),
                              f"unsupported property type {prop.get('type')!r}", "Use a supported type."))

        # L028 — examples exist (compilation is checked by build.py in the gate).
        for index, proc in enumerate(data.get("procedures", [])):
            for example in proc.get("examples", []):
                if not (root / example).is_file():
                    add(LintIssue("L028", "error", w(f"procedures[{index}].examples"),
                                  f"missing example {example!r}", "Add the example file."))

        # L029 — platform coverage for procedures.
        for index, proc in enumerate(data.get("procedures", [])):
            proc_platforms = proc.get("platforms", [])
            if not proc_platforms or not set(proc_platforms) <= PLATFORMS:
                add(LintIssue("L029", "error", w(f"procedures[{index}].platforms"),
                              "procedure has no valid platforms", "List valid platforms."))

        # L030 — global symbol collisions.
        for symbol, (owner, kind) in sorted(generated_symbols.items()):
            producers = []
            for candidate in specs:
                c = candidate.data
                names = (
                    [t.get("name") for t in c.get("types", []) if t.get("kind") == "handle"]
                    + [e["name"] for e in c.get("constants", [])]
                    + [e["name"] for e in c.get("events", [])]
                    + [p["name"] for p in c.get("procedures", [])]
                    + [signal_constant(s["owner"], s["name"]) for s in c.get("signals", [])]
                    + [s["argsStruct"] for s in c.get("signals", [])]
                    + [f"{meta_prefix(c.get('module', ''))}_{k}_COUNT" for k in ("PROC", "SIG", "PROP", "CONST", "EVENT")]
                    + [f"{meta_prefix(c.get('module', ''))}_{k}_NAME" for k in ("PROC", "SIG", "PROP", "CONST", "EVENT")]
                )
                if symbol in names:
                    producers.append(c.get("module"))
            if len(producers) > 1:
                add(LintIssue("L030", "error", f"global:{symbol}",
                              f"symbol {symbol!r} is generated by {', '.join(producers)}",
                              "Rename one of the definitions."))

        # L031 — nullable, documented constructors.
        for index, proc in enumerate(data.get("procedures", [])):
            returns = proc.get("returns", {})
            ref = returns.get("type", "")
            is_constructor = proc.get("name", "").endswith("_New") and model.resolve(ref, module) == "handle"
            errors = {e.get("code") for e in proc.get("errors", [])}
            if is_constructor and "UErr_Out_Of_Memory" in errors:
                if not returns.get("nullable") or "NULL" not in proc.get("semantics", ""):
                    add(LintIssue("L031", "error", w(f"procedures[{index}].returns"),
                                  f"{proc.get('name')} must be nullable and document NULL() on failure",
                                  "Set returns.nullable: true and describe NULL()."))

        # L032 — void procedures declaring recoverable errors (warning).
        for index, proc in enumerate(data.get("procedures", [])):
            if proc.get("returns", {}).get("type") == "void" and proc.get("errors"):
                add(LintIssue("L032", "warning", w(f"procedures[{index}]"),
                              f"{proc.get('name')} returns void but declares errors",
                              "Use int32 or document fatal conditions."))

        # L019/L033 — source scans.
        for source in sorted(root.rglob("*")):
            if source.suffix not in SOURCE_SUFFIXES or "build" in source.parts:
                continue
            try:
                text = source.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            if FORBIDDEN_TOKENS.search(text):
                add(LintIssue("L019", "error", source.relative_to(root).as_posix(),
                              "forbidden PL/I token", "Use POINTER, LINKAGE(SYSTEM), EXTERNAL('...'), INITIAL."))
            for constant in data.get("constants", []):
                name = constant.get("name", "")
                if len(name) > 3 and re.search(rf"^\s*{re.escape(name)}\s*=", text, re.M | re.I):
                    add(LintIssue("L033", "error", source.relative_to(root).as_posix(),
                                  f"assignment to generated constant {name}", "Use a local variable."))

    # Cross-module rules run once per spec; collapse identical diagnostics.
    unique, seen = [], set()
    for issue in issues:
        key = (issue.rule, issue.where, issue.message)
        if key not in seen:
            seen.add(key)
            unique.append(issue)
    return unique
