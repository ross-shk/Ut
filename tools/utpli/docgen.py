"""Generated API documentation (§6). Same spec, no timestamps, byte-stable output."""

from __future__ import annotations

from .emit import md_header
from .model import Model, pli_type, signal_constant


def _sig(proc, model, module) -> str:
    params = ", ".join(pli_type(p["type"], model, module) for p in proc.get("params", []))
    returns = pli_type(proc.get("returns", {}).get("type", "void"), model, module)
    text = f"DCL {proc['name']} ENTRY({params})"
    if returns:
        text += f" RETURNS({returns})"
    return text + " EXTERNAL;"


def _badges(values) -> str:
    return " ".join(f"`{v}`" for v in values)


def _link_type(ref: str, model=None, module: str = "") -> str:
    name = ref.rstrip("*")
    enum = False
    if name.startswith("enum:"):
        name = name[5:]
        enum = True
    if ref.startswith("callback:") or ref in {"void", "int32", "int64", "bool", "float64",
                                             "pointer", "string"}:
        return f"`{ref}`"
    if model is not None:
        owner, typedef = model.find_type(name, module)
        if owner is not None and owner != module:
            return f"[`{ref}`]({owner}.md#{name.lower()})"
    return f"[`{ref}`](#{name.lower()})"


def _link_error(code: str, model=None, module: str = "") -> str:
    if model is not None:
        defining = None
        for candidate in model.search_order(module):
            for constant in model.constants(candidate):
                if constant.get("name") == code:
                    defining = candidate
                    break
            if defining:
                break
        if defining is not None and defining != module:
            return f"[`{code}`]({defining}.md#{code.lower()})"
    return f"[`{code}`](#{code.lower()})"


def _params_table(items, model, module) -> list[str]:
    lines = [
        "| Parameter | Type | Null | Ownership | Description |",
        "|---|---|---|---|---|",
    ]
    for param in items:
        null = "yes" if param.get("nullable") else "no"
        ownership = param.get("ownership", "—")
        lines.append(
            f"| `{param['name']}` | {_link_type(param['type'], model, module)} | {null} | "
            f"{ownership} | {param.get('description', '—')} |"
        )
    return lines


def module_page(model: Model, module: str, gen_sha: str) -> str:
    spec = model.specs[module]
    data = spec.data
    lines = md_header(spec.relpath, spec.sha256, gen_sha)
    lines += [f"# {module} API", "", data.get("description", ""), ""]
    lines += [f"**Version.** {data.get('version', '')}  ",
              f"**Platforms.** {_badges(data.get('platforms', []))}  ",
              f"**Dependencies.** {_badges(data.get('dependencies', [])) or 'none'}", ""]

    lines += ["## Types", ""]
    for typedef in sorted(model.types(module), key=lambda t: t["name"]):
        name, kind = typedef["name"], typedef["kind"]
        lines += [f"### {name}", "", f"**Kind.** {kind}  ",
                  f"**Since.** {typedef.get('since', '—')}", "", typedef.get("description", "")]
        if kind == "handle":
            lines += ["", f"**Tag.** {typedef.get('tag')}  ",
                      f"**Destructor.** `{typedef.get('destructor')}`  ",
                      f"**Parent-owned.** {'yes' if typedef.get('parentOwned') else 'no'}"]
        if kind == "value":
            lines += ["", "| Field | Type | Description |", "|---|---|---|"]
            for field in sorted(typedef.get("fields", []), key=lambda f: f["name"]):
                lines.append(f"| `{field['name']}` | {_link_type(field['type'], model, module)} | "
                             f"{field.get('description', '—')} |")
        if kind == "enum":
            lines += ["", "| Value | Number | Description |", "|---|---:|---|"]
            for value in sorted(typedef.get("values", []), key=lambda v: (v["value"], v["name"])):
                lines.append(f"| `{value['name']}` | {value['value']} | "
                             f"{value.get('description', '—')} |")
        lines.append("")

    lines += ["## Procedures", ""]
    for proc in sorted(model.procedures(module), key=lambda p: p["name"]):
        lines += [f"### {proc['name']}", "", "```pli", _sig(proc, model, module), "```", "",
                  proc.get("summary", ""), ""]
        if proc.get("description"):
            lines += [proc["description"], ""]
        lines += [f"**Semantics.** {proc.get('semantics', '')}", ""]
        if proc.get("preconditions"):
            lines += ["**Preconditions.**", ""] + [f"- {p}" for p in proc["preconditions"]] + [""]
        if proc.get("params"):
            lines += _params_table(proc["params"], model, module) + [""]
        returns = proc.get("returns", {})
        ret_text = f"**Returns.** {_link_type(returns.get('type', 'void'), model, module)}"
        if returns.get("nullable"):
            ret_text += "; nullable (`NULL()` on failure)"
        if returns.get("ownership"):
            ret_text += f"; {returns['ownership']}"
        if returns.get("description"):
            ret_text += f". {returns['description']}"
        lines += [ret_text, ""]
        if proc.get("errors"):
            lines += ["**Errors.** " + ", ".join(_link_error(e["code"], model, module) for e in proc["errors"]), ""]
        lines += [f"**Thread.** {proc.get('thread')}  ",
                  f"**Platforms.** {_badges(proc.get('platforms', []))}  ",
                  f"**Since.** {proc.get('since')}  ",
                  f"**Stability.** {proc.get('stability')}", ""]
        lines += ["**Tests.** " + ", ".join(f"`{t}`" for t in proc.get("tests", []))]
        if proc.get("examples"):
            lines += ["", "**Examples.** " + ", ".join(f"`{e}`" for e in proc["examples"])]
        stability = proc.get("stability")
        if stability == "deprecated":
            dep = proc.get("deprecated", {})
            lines += ["", f"**Deprecated since {dep.get('since')}.** "
                      f"Replacement: `{dep.get('replacement')}`."]
        lines.append("")

    lines += ["## Signals", ""]
    for signal in sorted(model.signals(module), key=lambda s: (s["owner"], s["id"])):
        lines += [f"### {signal['owner']}.{signal['name']}", "",
                  f"**Constant.** `{signal_constant(signal['owner'], signal['name'])}`  ",
                  f"**ID.** {signal['id']}  ",
                  f"**Args template.** `{signal['argsStruct']}`  ",
                  f"**Emit.** {signal.get('emit')}  ",
                  f"**Since.** {signal.get('since')}", "",
                  signal.get("description", "")]
        if signal.get("params"):
            lines += [""] + _params_table(signal["params"], model, module)
        lines.append("")

    lines += ["## Properties", ""]
    for prop in sorted(model.properties(module), key=lambda p: (p["owner"], p["name"])):
        lines += [f"### {prop['owner']}.{prop['name']}", "",
                  f"**Type.** {_link_type(prop['type'], model, module)}  ",
                  f"**Getter.** `{prop['getter']}`  ",
                  f"**Setter.** {('`' + prop['setter'] + '`') if prop.get('setter') else 'none'}  ",
                  f"**Notify.** {('`' + prop['notify'] + '`') if prop.get('notify') else 'none'}  ",
                  f"**Default.** `{prop.get('default')}`  ",
                  f"**Read-only.** {'yes' if prop.get('readOnly') else 'no'}  ",
                  f"**Since.** {prop.get('since')}", "",
                  prop.get("description", ""), ""]

    lines += ["## Constants", ""]
    # Explicit anchors so **Errors.** links resolve into the constants table (§6.2).
    for constant in sorted(model.constants(module), key=lambda c: c["name"]):
        lines.append(f'<a id="{constant["name"].lower()}"></a>')
    lines += ["| Constant | Type | Value | Description |", "|---|---|---|---|"]
    for constant in sorted(model.constants(module), key=lambda c: c["name"]):
        lines.append(f"| `{constant['name']}` | {constant['type']} | `{constant['value']}` | "
                     f"{constant.get('description', '—')} |")
    if model.events(module):
        lines += ["", "## Events", "", "| Event | ID | Description |", "|---|---:|---|"]
        for event in sorted(model.events(module), key=lambda e: (e["id"], e["name"])):
            lines.append(f"| `{event['name']}` | {event['id']} | "
                         f"{event.get('description', '—')} |")
    return "\n".join(lines).rstrip() + "\n"


def index_page(model: Model, gen_sha: str) -> str:
    first = model.ordered[0]
    lines = md_header(first.relpath, first.sha256, gen_sha)
    lines += ["# Ut API index", "",
              "Modules in dependency order, then name. Generated from `specs/*.json`.", "",
              "| Module | Version | Description |", "|---|---|---|"]
    for name in model.dependency_order():
        spec = model.specs[name]
        lines.append(f"| [{name}]({name}.md) | {spec.get('version')} | {spec.get('description')} |")
    lines += ["", "Shared [types](types.md) and [signals](signals.md)."]
    return "\n".join(lines) + "\n"


def types_page(model: Model, gen_sha: str) -> str:
    first = model.ordered[0]
    lines = md_header(first.relpath, first.sha256, gen_sha)
    lines += ["# Shared types", "", "All spec-defined types, sorted by name.", ""]
    rows = []
    for module in model.specs:
        for typedef in model.types(module):
            rows.append((typedef["name"], module, typedef))
    for name, module, typedef in sorted(rows):
        lines += [f"## {name}", "", f"**Module.** [{module}]({module}.md)  ",
                  f"**Kind.** {typedef['kind']}  ", typedef.get("description", ""), ""]
    return "\n".join(lines).rstrip() + "\n"


def signals_page(model: Model, gen_sha: str) -> str:
    first = model.ordered[0]
    lines = md_header(first.relpath, first.sha256, gen_sha)
    lines += ["# Signal catalog", "", "| Module | Owner | Signal | ID | Constant | Args template |",
              "|---|---|---|---:|---|---|"]
    rows = []
    for module in model.specs:
        for signal in model.signals(module):
            rows.append((module, signal))
    for module, signal in sorted(rows, key=lambda r: (r[0], r[1]["owner"], r[1]["id"])):
        lines.append(f"| [{module}]({module}.md) | {signal['owner']} | {signal['name']} | "
                     f"{signal['id']} | `{signal_constant(signal['owner'], signal['name'])}` | "
                     f"`{signal['argsStruct']}` |")
    return "\n".join(lines) + "\n"


def build_docs(model: Model, gen_sha: str) -> dict[str, bytes]:
    files = {}
    for module in model.specs:
        files[f"{module}.md"] = module_page(model, module, gen_sha).encode("utf-8")
    files["index.md"] = index_page(model, gen_sha).encode("utf-8")
    files["types.md"] = types_page(model, gen_sha).encode("utf-8")
    files["signals.md"] = signals_page(model, gen_sha).encode("utf-8")
    return {path: files[path] for path in sorted(files)}
