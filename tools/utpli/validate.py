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


class _SpecContext:
    """Per-spec lint state: location formatting and diagnostic collection."""

    def __init__(self, spec, model, root: Path, issues, generated_symbols):
        self.spec = spec
        self.data = spec.data
        self.module = spec.module
        self.model = model
        self.root = root
        self.issues = issues
        self.generated_symbols = generated_symbols

    def where(self, pointer: str) -> str:
        return _where(self.spec, pointer)

    def report(self, rule, pointer, message, hint, severity="error"):
        self.issues.append(
            LintIssue(rule, severity, self.where(pointer), message, hint))


def _check_module_identity(ctx):
    """L002: module name matches file name and a module directory exists."""
    if ctx.spec.path.stem != ctx.module:
        ctx.report("L002", "module",
                   f"module {ctx.module!r} does not match file name {ctx.spec.path.stem!r}",
                   "Rename the file or module.")
    module_dirs_ok = (
        (ctx.root / "src" / ctx.module).is_dir()
        or (ctx.root / "platform" / ctx.module).is_dir()
        or (ctx.module == "pal" and (ctx.root / "platform").is_dir())
    )
    if not module_dirs_ok:
        ctx.report("L002", "module",
                   f"no src/{ctx.module}/ or platform/{ctx.module}/ directory",
                   "Create the module directory.")


def _check_versions(ctx):
    """L003: module version and every 'since' field are semver."""
    if not SEMVER.match(str(ctx.data.get("version", ""))):
        ctx.report("L003", "version", "version is not semver",
                   "Use MAJOR.MINOR.PATCH.")
    for collection in ("procedures", "signals", "properties", "types", "constants"):
        for index, item in enumerate(ctx.data.get(collection, [])):
            since = item.get("since")
            if since is not None and not SEMVER.match(str(since)):
                ctx.report("L003", f"{collection}[{index}].since",
                           f"{since!r} is not semver", "Use MAJOR.MINOR.PATCH.")


def _check_uniqueness(ctx):
    """L004-L007: type, procedure, signal, and property names/IDs are unique."""
    for rule, collection, key in (
        ("L004", "types", "name"),
        ("L005", "procedures", "name"),
    ):
        seen = set()
        for index, item in enumerate(ctx.data.get(collection, [])):
            name = item.get(key)
            if name in seen:
                ctx.report(rule, f"{collection}[{index}].{key}",
                           f"duplicate {key} {name!r}", "Rename it.")
            seen.add(name)
    signal_names, signal_ids = set(), set()
    for index, signal in enumerate(ctx.data.get("signals", [])):
        pair = (signal.get("owner"), signal.get("name"))
        if pair in signal_names:
            ctx.report("L006", f"signals[{index}]",
                       f"duplicate signal {pair}", "Change the name.")
        signal_names.add(pair)
        idpair = (signal.get("owner"), signal.get("id"))
        if idpair in signal_ids:
            ctx.report("L006", f"signals[{index}].id",
                       f"duplicate signal id {idpair}", "Change the ID.")
        signal_ids.add(idpair)
    property_names = set()
    for index, prop in enumerate(ctx.data.get("properties", [])):
        pair = (prop.get("owner"), prop.get("name"))
        if pair in property_names:
            ctx.report("L007", f"properties[{index}]",
                       f"duplicate property {pair}", "Rename it.")
        property_names.add(pair)


def _check_type_references(ctx):
    """L008: parameter, return, and property types resolve in the model."""
    for collection in ("procedures", "signals"):
        for index, item in enumerate(ctx.data.get(collection, [])):
            items = item.get("params", [])
            if collection == "procedures":
                items = items + [item.get("returns", {})]
            for pindex, param in enumerate(items):
                ref = param.get("type")
                if ref and ctx.model.resolve(ref, ctx.module) is None:
                    ctx.report("L008", f"{collection}[{index}].params[{pindex}].type",
                               f"unresolved type reference {ref!r}",
                               "Add the type or fix the reference.")
    for index, prop in enumerate(ctx.data.get("properties", [])):
        if ctx.model.resolve(prop.get("type", ""), ctx.module) is None:
            ctx.report("L008", f"properties[{index}].type",
                       f"unresolved type {prop.get('type')!r}", "Fix the type.")


def _check_type_definitions(ctx):
    """L009/L010/L011: handle tags, value fields, enums, and alias rejection."""
    tags = set()
    for index, typedef in enumerate(ctx.data.get("types", [])):
        kind, name = typedef.get("kind"), typedef.get("name")
        if kind == "handle":
            if not typedef.get("tag") or not typedef.get("destructor"):
                ctx.report("L009", f"types[{index}]",
                           f"handle {name!r} needs tag and destructor", "Add them.")
            if typedef.get("tag") in tags:
                ctx.report("L009", f"types[{index}].tag",
                           f"duplicate tag {typedef.get('tag')}", "Use a unique tag.")
            tags.add(typedef.get("tag"))
        if kind == "value":
            fields = typedef.get("fields", [])
            if not fields:
                ctx.report("L010", f"types[{index}].fields",
                           f"value type {name!r} has no fields", "Add fields.")
            for findex, field in enumerate(fields):
                if field.get("type") == "string":
                    ctx.report("L010", f"types[{index}].fields[{findex}].type",
                               "string fields are not allowed in v1 value types",
                               "Use a UString* handle or fixed CHAR(n).")
        if kind == "enum":
            names, values = set(), set()
            for vindex, value in enumerate(typedef.get("values", [])):
                if value.get("name") in names:
                    ctx.report("L011", f"types[{index}].values[{vindex}].name",
                               "duplicate enum name", "Rename it.")
                if value.get("value") in values:
                    ctx.report("L011", f"types[{index}].values[{vindex}].value",
                               "duplicate enum value", "Use a unique value.")
                names.add(value.get("name"))
                values.add(value.get("value"))
        if kind == "alias":
            ctx.report("L011", f"types[{index}].kind",
                       "aliases are reserved and rejected in v1", "Use a concrete type.")


def _check_public_type_names(ctx):
    """L034: handle/value type names and value field naming conventions."""
    pal_type_exception = ctx.module == "pal"
    for index, typedef in enumerate(ctx.data.get("types", [])):
        kind, name = typedef.get("kind"), typedef.get("name")
        if kind not in ("handle", "value"):
            continue
        ok = PAL_TYPE_NAME.match(str(name)) if pal_type_exception else TYPE_NAME.match(str(name))
        if not ok:
            ctx.report("L034", f"types[{index}].name",
                       f"type {name!r} is not a valid U type name (PAL_* is the pal-module exception)",
                       "Use ^U[A-Za-z0-9_]+$ or PAL_* in specs/pal.json.")
        if kind == "value":
            for findex, field in enumerate(typedef.get("fields", [])):
                if not LOWER_CAMEL.match(str(field.get("name", ""))):
                    ctx.report("L034", f"types[{index}].fields[{findex}].name",
                               f"field {field.get('name')!r} is not lower camel case",
                               "Use ^[a-z][a-zA-Z0-9_]*$.")


def _check_constant_symbol_collisions(ctx):
    """L011: spec constants must not shadow another module's generated symbols."""
    for index, constant in enumerate(ctx.data.get("constants", [])):
        name = constant.get("name")
        owner = ctx.generated_symbols.get(name)
        if owner and owner[0] != ctx.module:
            ctx.report("L011", f"constants[{index}].name",
                       f"constant {name!r} collides with generated symbol from {owner[0]}",
                       "Rename or remove the constant.")


def _check_tests(ctx):
    """L012: every procedure names tests, and each test file exists."""
    for index, proc in enumerate(ctx.data.get("procedures", [])):
        tests = proc.get("tests", [])
        if not tests:
            ctx.report("L012", f"procedures[{index}].tests",
                       f"{proc.get('name')!r} has no tests", "Add a test name.")
        for test in tests:
            if not (ctx.root / "tests" / f"{test}.pli").is_file():
                ctx.report("L012", f"procedures[{index}].tests",
                           f"missing tests/{test}.pli", "Create the test file.")


def _check_property_coherence(ctx):
    """L013: property getters, setters, and notify signals exist in-module."""
    procedures = {p.get("name") for p in ctx.data.get("procedures", [])}
    signals = {(s.get("owner"), s.get("name")) for s in ctx.data.get("signals", [])}
    for index, prop in enumerate(ctx.data.get("properties", [])):
        owner = prop.get("owner")
        if prop.get("getter") not in procedures:
            ctx.report("L013", f"properties[{index}].getter",
                       f"getter {prop.get('getter')!r} not in this module", "Add the procedure.")
        if not prop.get("readOnly") and prop.get("setter") not in procedures:
            ctx.report("L013", f"properties[{index}].setter",
                       f"setter {prop.get('setter')!r} not in this module", "Add the procedure.")
        if prop.get("notify") is not None and (owner, prop["notify"]) not in signals:
            ctx.report("L013", f"properties[{index}].notify",
                       f"signal {owner}.{prop.get('notify')} not in this module",
                       "Add the signal or set notify to null.")


def _check_signals(ctx):
    """L014: signal owners are handle types and args templates follow naming."""
    for index, signal in enumerate(ctx.data.get("signals", [])):
        owner = signal.get("owner")
        _, typedef = ctx.model.find_type(owner, ctx.module)
        if not typedef or typedef.get("kind") != "handle":
            ctx.report("L014", f"signals[{index}].owner",
                       f"signal owner {owner!r} is not a handle type in this module",
                       "Fix the owner.")
        expected = expected_args_struct(owner, signal.get("name", ""))
        if signal.get("argsStruct") != expected:
            ctx.report("L014", f"signals[{index}].argsStruct",
                       f"expected {expected!r}", "Rename the args template.")


def _check_dependencies(ctx):
    """L015: dependencies have specs and the graph is acyclic."""
    for dep in ctx.data.get("dependencies", []):
        if dep not in ctx.model.specs:
            ctx.report("L015", "dependencies",
                       f"dependency {dep!r} has no spec", "Add the spec or fix the name.")
    try:
        ctx.model.dependency_order()
    except Exception as exc:  # UtpliError from Model
        ctx.report("L015", "dependencies", str(exc), "Break the cycle.")


def _check_module_platforms(ctx):
    """L016: module platform list is a non-empty supported subset."""
    platforms = ctx.data.get("platforms", [])
    if not platforms or not set(platforms) <= PLATFORMS:
        ctx.report("L016", "platforms",
                   f"invalid platforms {platforms!r}",
                   "Use a non-empty subset of linux/macos/windows/headless.")


def _check_naming(ctx):
    """L021: public procedure/constant names and signal/property field casing."""
    for collection in ("procedures", "constants"):
        for index, item in enumerate(ctx.data.get(collection, [])):
            name = str(item.get("name", ""))
            pal_exception = collection == "procedures" and ctx.module == "pal" and PAL_NAME.match(name)
            if not pal_exception and not PUBLIC_NAME.match(name):
                ctx.report("L021", f"{collection}[{index}].name",
                           f"{name!r} is not a valid U name (PAL_* is the pal-module exception)",
                           "Use ^(U|PAL)[A-Za-z0-9_]+$ or PAL_* in specs/pal.json.")
    for collection in ("signals", "properties"):
        for index, item in enumerate(ctx.data.get(collection, [])):
            if not LOWER_CAMEL.match(str(item.get("name", ""))):
                ctx.report("L021", f"{collection}[{index}].name",
                           f"{item.get('name')!r} is not lower camel case",
                           "Use ^[a-z][a-zA-Z0-9_]*$.")


def _check_deprecations(ctx):
    """L022: deprecated items record both since and replacement."""
    for collection in ("procedures", "signals", "properties"):
        for index, item in enumerate(ctx.data.get(collection, [])):
            if item.get("stability") == "deprecated" or "deprecated" in item:
                dep = item.get("deprecated") or {}
                if not dep.get("since") or not dep.get("replacement"):
                    ctx.report("L022", f"{collection}[{index}].deprecated",
                               "deprecated items need since and replacement", "Add both.")


def _check_public_signatures(ctx):
    """L023: value types stay out of public ENTRY signatures."""
    for index, proc in enumerate(ctx.data.get("procedures", [])):
        refs = [p.get("type") for p in proc.get("params", [])]
        refs.append(proc.get("returns", {}).get("type"))
        for ref in refs:
            if ref and ctx.model.resolve(ref, ctx.module) == "value":
                ctx.report("L023", f"procedures[{index}]",
                           f"value type {ref!r} in a public signature",
                           "Use out-params or a handle.")


def _check_error_codes(ctx):
    """L024: declared error codes exist as constants visible to the module."""
    available_errors = ctx.model.all_errors(ctx.module)
    for index, proc in enumerate(ctx.data.get("procedures", [])):
        for eindex, error in enumerate(proc.get("errors", [])):
            if error.get("code") not in available_errors:
                ctx.report("L024", f"procedures[{index}].errors[{eindex}].code",
                           f"unknown error code {error.get('code')!r}",
                           "Declare the UErr_* constant.")


def _check_constants(ctx):
    """L025: constant names are unique and values fit their declared type."""
    constant_names = set()
    for index, constant in enumerate(ctx.data.get("constants", [])):
        name = constant.get("name")
        if name in constant_names:
            ctx.report("L025", f"constants[{index}].name",
                       f"duplicate constant {name!r}", "Rename it.")
        constant_names.add(name)
        value, ctype = constant.get("value"), constant.get("type")
        if isinstance(value, bool):
            if ctype != "bool":
                ctx.report("L025", f"constants[{index}].value",
                           "boolean value needs type bool", "Fix the type.")
        elif isinstance(value, int):
            limits = {"int32": (-(2**31), 2**31 - 1), "int64": (-(2**63), 2**63 - 1)}
            if ctype in limits and not limits[ctype][0] <= value <= limits[ctype][1]:
                ctx.report("L025", f"constants[{index}].value",
                           f"value {value} does not fit {ctype}", "Use a smaller value.")


def _check_emit_kinds(ctx):
    """L026: signal emit kind is direct or queued."""
    for index, signal in enumerate(ctx.data.get("signals", [])):
        if signal.get("emit") not in ("direct", "queued"):
            ctx.report("L026", f"signals[{index}].emit",
                       f"emit {signal.get('emit')!r} is not supported", "Use direct or queued.")


def _check_property_types(ctx):
    """L027: property types are supported scalars or handles."""
    allowed_properties = {"int32", "int64", "bool", "float64", "string"}
    for index, prop in enumerate(ctx.data.get("properties", [])):
        kind = ctx.model.resolve(prop.get("type", ""), ctx.module)
        if kind not in allowed_properties and kind != "handle":
            ctx.report("L027", f"properties[{index}].type",
                       f"unsupported property type {prop.get('type')!r}", "Use a supported type.")


def _check_examples(ctx):
    """L028: referenced example files exist (build.py compiles them)."""
    for index, proc in enumerate(ctx.data.get("procedures", [])):
        for example in proc.get("examples", []):
            if not (ctx.root / example).is_file():
                ctx.report("L028", f"procedures[{index}].examples",
                           f"missing example {example!r}", "Add the example file.")


def _check_procedure_platforms(ctx):
    """L029: each procedure lists a non-empty supported platform subset."""
    for index, proc in enumerate(ctx.data.get("procedures", [])):
        proc_platforms = proc.get("platforms", [])
        if not proc_platforms or not set(proc_platforms) <= PLATFORMS:
            ctx.report("L029", f"procedures[{index}].platforms",
                       "procedure has no valid platforms", "List valid platforms.")


def _check_global_symbols(ctx, specs):
    """L030: no generated symbol is produced by more than one module."""
    for symbol, (owner, kind) in sorted(ctx.generated_symbols.items()):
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
            ctx.issues.append(LintIssue(
                "L030", "error", f"global:{symbol}",
                f"symbol {symbol!r} is generated by {', '.join(producers)}",
                "Rename one of the definitions."))


def _check_constructor_contracts(ctx):
    """L031: OOM-failing constructors are nullable and document NULL()."""
    for index, proc in enumerate(ctx.data.get("procedures", [])):
        returns = proc.get("returns", {})
        ref = returns.get("type", "")
        is_constructor = proc.get("name", "").endswith("_New") and ctx.model.resolve(ref, ctx.module) == "handle"
        errors = {e.get("code") for e in proc.get("errors", [])}
        if is_constructor and "UErr_Out_Of_Memory" in errors:
            if not returns.get("nullable") or "NULL" not in proc.get("semantics", ""):
                ctx.report("L031", f"procedures[{index}].returns",
                           f"{proc.get('name')} must be nullable and document NULL() on failure",
                           "Set returns.nullable: true and describe NULL().")


def _check_void_error_contracts(ctx):
    """L032: warn when void procedures declare recoverable errors."""
    for index, proc in enumerate(ctx.data.get("procedures", [])):
        if proc.get("returns", {}).get("type") == "void" and proc.get("errors"):
            ctx.report("L032", f"procedures[{index}]",
                       f"{proc.get('name')} returns void but declares errors",
                       "Use int32 or document fatal conditions.", severity="warning")


def _check_source_scans(ctx):
    """L019/L033: scan sources for forbidden tokens and constant writes."""
    for source in sorted(ctx.root.rglob("*")):
        if source.suffix not in SOURCE_SUFFIXES or "build" in source.parts:
            continue
        try:
            text = source.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        if FORBIDDEN_TOKENS.search(text):
            ctx.issues.append(LintIssue(
                "L019", "error", source.relative_to(ctx.root).as_posix(),
                "forbidden PL/I token", "Use POINTER, LINKAGE(SYSTEM), EXTERNAL('...'), INITIAL."))
        for constant in ctx.data.get("constants", []):
            name = constant.get("name", "")
            if len(name) > 3 and re.search(rf"^\s*{re.escape(name)}\s*=", text, re.M | re.I):
                ctx.issues.append(LintIssue(
                    "L033", "error", source.relative_to(ctx.root).as_posix(),
                    f"assignment to generated constant {name}", "Use a local variable."))


# Per-spec rules in their original diagnostic order. Cross-module rules and
# source scans run once per spec as before; _deduplicate collapses repeats.
_PER_SPEC_RULES = (
    _check_module_identity,
    _check_versions,
    _check_uniqueness,
    _check_type_references,
    _check_type_definitions,
    _check_public_type_names,
    _check_constant_symbol_collisions,
    _check_tests,
    _check_property_coherence,
    _check_signals,
    _check_dependencies,
    _check_module_platforms,
    _check_naming,
    _check_deprecations,
    _check_public_signatures,
    _check_error_codes,
    _check_constants,
    _check_emit_kinds,
    _check_property_types,
    _check_examples,
    _check_procedure_platforms,
)


def _deduplicate(issues):
    """Drop repeated diagnostics, keeping first-seen order."""
    unique, seen = [], set()
    for issue in issues:
        key = (issue.rule, issue.where, issue.message)
        if key not in seen:
            seen.add(key)
            unique.append(issue)
    return unique


def lint(specs, schema, root: Path) -> list[LintIssue]:
    """Run schema validation plus semantic rules L001-L034."""
    issues = []
    for spec, message in validate_all(specs, schema):
        issues.append(LintIssue("L001", "error", _where(spec, "$"), message,
                                "Correct the field or type in the spec."))
    model = Model({spec.module: spec for spec in specs}, root)
    generated_symbols = model.generated_symbols()

    for spec in specs:
        ctx = _SpecContext(spec, model, root, issues, generated_symbols)
        for rule in _PER_SPEC_RULES:
            rule(ctx)
        _check_global_symbols(ctx, specs)
        _check_constructor_contracts(ctx)
        _check_void_error_contracts(ctx)
        _check_source_scans(ctx)

    return _deduplicate(issues)
