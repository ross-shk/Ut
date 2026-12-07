"""Cross-module symbol table and type resolution."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from .errors import UtpliError
from .specio import Spec

BUILTIN_TYPES = {
    "void", "int32", "int64", "bool", "float64", "pointer", "string",
    "callback:USLOT", "callback:UEVENT",
}

PLATFORMS = {"linux", "macos", "windows", "headless"}

# Type reference -> PL/I declaration used in generated ENTRY declarations.
PLI_TYPE = {
    "void": None,
    "int32": "FIXED BIN(31)",
    "int64": "FIXED BIN(63)",
    "bool": "FIXED BIN(31)",
    "float64": "FLOAT BIN(53)",
    "pointer": "POINTER",
    "string": "CHAR(*) VARYING",
    "callback:USLOT": "ENTRY(POINTER, POINTER, POINTER) VARIABLE",
    "callback:UEVENT": "ENTRY(POINTER, POINTER, POINTER) VARIABLE",
}


def base_type(ref: str) -> str:
    """Strip the handle marker from a spec type reference."""
    if ref.endswith("*"):
        return ref[:-1]
    if ref.startswith("enum:"):
        return ref[5:]
    return ref


def pli_type(ref: str, model=None, module: str | None = None) -> str | None:
    """Map a type reference to a PL/I declaration fragment.

    A trailing ``*`` always denotes an opaque handle (POINTER). Named types are
    resolved through the model so CamelCase handle names such as ``UObject`` are
    not mistaken for value templates.
    """
    if ref in PLI_TYPE:
        return PLI_TYPE[ref]
    name = base_type(ref)
    if ref.endswith("*"):
        return "POINTER"
    if ref.startswith("enum:"):
        return "FIXED BIN(31)"
    if model is not None and module is not None:
        _, typedef = model.find_type(name, module)
        if typedef is not None:
            kind = typedef.get("kind")
            if kind in ("handle", "alias"):
                return "POINTER"
            if kind == "enum":
                return "FIXED BIN(31)"
            if kind == "value":
                return "LIKE " + name.upper()
    # Unknown named references default to opaque pointers rather than templates.
    return "POINTER"


def meta_prefix(module: str) -> str:
    """UTCORE for utcore, UPAL for pal, UTGUI for utgui, ..."""
    return "U" + (module[1:] if module.startswith("u") else module).upper()


def signal_constant(owner: str, name: str) -> str:
    return owner + "_Sig_" + to_pascal(name)


def to_pascal(name: str) -> str:
    """currentIndexChanged -> Current_Index_Changed; clicked -> Clicked."""
    parts = to_upper_snake(name).split("_")
    return "_".join(p[0] + p[1:].lower() for p in parts if p)


def to_upper_snake(name: str) -> str:
    out = []
    for i, ch in enumerate(name):
        if ch.isupper() and i and (name[i - 1].islower() or name[i - 1].isdigit()):
            out.append("_")
        out.append(ch.upper())
    return "".join(out)


def expected_args_struct(owner: str, name: str) -> str:
    return owner.upper() + "_" + to_upper_snake(name) + "_ARGS"


def type_tag_name(type_name: str) -> str:
    return "UObj_Tag_" + (type_name[1:] if type_name.startswith("U") else type_name)


@dataclass
class Model:
    specs: dict[str, Spec]
    root: object  # Path

    @property
    def ordered(self):
        return [self.specs[n] for n in sorted(self.specs)]

    def types(self, module: str):
        return self.specs[module].get("types", [])

    def procedures(self, module: str):
        return self.specs[module].get("procedures", [])

    def signals(self, module: str):
        return self.specs[module].get("signals", [])

    def properties(self, module: str):
        return self.specs[module].get("properties", [])

    def constants(self, module: str):
        return self.specs[module].get("constants", [])

    def events(self, module: str):
        return self.specs[module].get("events", [])

    def dependency_order(self):
        """Topological order by dependencies, then name (deterministic)."""
        visited, visiting, order = set(), set(), []

        def visit(name, path):
            if name in visited:
                return
            if name in visiting:
                raise UtpliError("dependency cycle: " + " -> ".join(path + [name]), code=1)
            visiting.add(name)
            for dep in sorted(self.specs[name].get("dependencies", [])):
                if dep in self.specs:
                    visit(dep, path + [name])
            visiting.discard(name)
            visited.add(name)
            order.append(name)

        for name in sorted(self.specs):
            visit(name, [])
        return order

    def search_order(self, module: str):
        """Module plus its transitive dependencies, dependencies first."""
        result, seen = [], set()

        def visit(name):
            if name in seen or name not in self.specs:
                return
            seen.add(name)
            for dep in sorted(self.specs[name].get("dependencies", [])):
                visit(dep)
            result.append(name)

        visit(module)
        return result

    def find_type(self, name: str, module: str):
        for candidate in reversed(self.search_order(module)):
            for typedef in self.types(candidate):
                if typedef.get("name") == name:
                    return candidate, typedef
        return None, None

    def resolve(self, ref: str, module: str) -> str | None:
        """Return a normalized kind for a type reference, or None if unresolved."""
        if ref in BUILTIN_TYPES:
            return "callback" if ref.startswith("callback:") else ref
        name = base_type(ref)
        if ref.startswith("enum:"):
            _, typedef = self.find_type(name, module)
            return "enum" if typedef and typedef.get("kind") == "enum" else None
        _, typedef = self.find_type(name, module)
        if not typedef:
            return None
        return typedef.get("kind")

    def generated_symbols(self):
        """Map generated symbol -> owning module for global collision checks."""
        symbols = {}
        for spec in self.ordered:
            module = spec.module
            prefix = meta_prefix(module)
            owned = []

            def add(symbol, kind):
                owned.append((symbol, kind))

            for typedef in self.types(module):
                kind = typedef.get("kind")
                if kind == "handle":
                    add(type_tag_name(typedef["name"]), "tag")
                if kind == "enum":
                    for value in typedef.get("values", []):
                        add(value["name"], "enum")
            for signal in self.signals(module):
                add(signal_constant(signal["owner"], signal["name"]), "signal")
                add(signal["argsStruct"], "args")
            for constant in self.constants(module):
                add(constant["name"], "constant")
            for event in self.events(module):
                add(event["name"], "event")
            for proc in self.procedures(module):
                add(proc["name"], "procedure")
            for kind in ("PROC", "SIG", "PROP", "CONST", "EVENT"):
                add(f"{prefix}_{kind}_COUNT", "meta")
                add(f"{prefix}_{kind}_NAME", "meta")
            for symbol, kind in owned:
                if symbol in symbols and symbols[symbol][0] != module:
                    continue
                symbols[symbol] = (module, kind)
        return symbols

    def all_errors(self, module: str):
        names = set()
        for candidate in self.search_order(module):
            for constant in self.constants(candidate):
                names.add(constant["name"])
        return names
