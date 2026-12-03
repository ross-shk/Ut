#!/usr/bin/env python3
"""Read-only design-guidelines audit (AI-IMPLEMENTATION.md Appendix A).

Scans specs + hand-written PL/I sources for guideline violations:

  G08 — excluded Qt APIs are never used in source or specs (UCanvas,
        UWorkspace, UMultiLineEdit, UIconSet, UPtrList, UPtrVector, UDict,
        UStyle, USocket; SIGNAL(/SLOT( macros).
  G09 — `stringz` never appears in .pli/.inc source.
  G10 — no aggregate/variable ENTRY declarations (report-only until gated).
  G11 — spec ↔ code parity: spec procedures are exported and exported/symbol
        names are declared in specs.
  G12 — test file names match t_<module>_<procedure> and every spec test entry
        has a corresponding test file.
  G13/G14/G15 — spot-review checklist (callbacks not nested, based views
        declared per procedure with locator in scope, handles opaque).

Report is written to build/audit-report.md.  Use --gate to exit nonzero on
gate-class findings (errors).  Never mutates sources or specs.
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utpli.specio import discover_specs

ROOT = Path(__file__).resolve().parent.parent
EXCLUDED_IDS = ["UCanvas", "UWorkspace", "UMultiLineEdit", "UIconSet",
                "UPtrList", "UPtrVector", "UDict", "UStyle", "USocket"]
EXCLUDED_MACROS = ["SIGNAL(", "SLOT("]
# Scalar slot-pool entry shape: entry(pointer, pointer, pointer) variable.
SLOT_SHAPE_RE = re.compile(r"entry\s*\(\s*pointer\s*,\s*pointer\s*,\s*pointer\s*\)\s*variable\b", re.I)
# dcl <name>(<dims>) entry(...)   -> array of entry variables (aggregate)
ARRAY_ENTRY_RE = re.compile(r"dcl\s+[A-Za-z_][A-Za-z0-9_]*\s*\(\s*[^)]*\)\s+entry\s*\(", re.I)
# dcl <name> entry(...) variable   -> entry variable (non-scalar param list = suspect)
ENTRY_VAR_RE = re.compile(r"dcl\s+[A-Za-z_][A-Za-z0-9_]*\s+entry\s*\([^)]*\)\s*variable\b", re.I)
# procedure header: <indent><name>: procedure(
PROC_HEADER_RE = re.compile(r"^(\s*)([A-Za-z_][A-Za-z0-9_]*)\s*:\s*procedure\b", re.M)
# procedure end: <indent>end <name>;
PROC_END_RE = re.compile(r"^\s*end\s+([A-Za-z_][A-Za-z0-9_]*)\s*;\s*$", re.M)
# comment-stripping for accurate scans
COMMENT_RE = re.compile(r"/\*.*?\*/", re.S)
STRINGZ_RE = re.compile(r"\bstringz\b", re.I)
EXPORTS_RE = re.compile(r"exports\(\s*([^)]*)\)", re.S)
PROC_DEF_RE = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*:\s*procedure\b", re.M)


@dataclass
class Finding:
    id: str
    guideline: str
    file: str
    line: int | None
    message: str
    disposition: str
    severity: str = "warning"
    suggestion: str | None = None


class Audit:
    def __init__(self, gate: bool = False):
        self.gate = gate
        self.findings: list[Finding] = []

    def add(self, id, guideline, file, line, message, disposition,
            severity="warning", suggestion=None):
        self.findings.append(Finding(id, guideline, file, line, message,
                                     disposition, severity, suggestion))

    def _g08_source(self, text: str, file: str):
        stripped = COMMENT_RE.sub("", text)
        for ident in EXCLUDED_IDS:
            if ident in stripped:
                self.add(f"G08-{ident}", "G08", file, None,
                         f"excluded API identifier {ident} present",
                         "Review/remove", suggestion=f"Replace {ident} with a Qt6 replacement from docs/qt6-modules.md.")
        for macro in EXCLUDED_MACROS:
            for m in re.finditer(re.escape(macro), stripped):
                self.add(f"G08-{macro.strip('(')}", "G08", file, None,
                         f"excluded Qt macro form {macro} present",
                         "Review/remove",
                         suggestion="Use the generated scalar USLOT_ slot pool instead.")

    def _g09_stringz(self, text: str, file: str, lines: list[str]):
        for i, line in enumerate(lines, 1):
            if STRINGZ_RE.search(line):
                self.add(f"G09-{i}", "G09", f"{file}:{i}", i,
                         "`stringz` type used in source", "Review",
                         suggestion="Use USTRING (UTF-8 bytes) instead of stringz.")

    def _g10_entries(self, text: str, file: str):
        stripped = COMMENT_RE.sub("", text)
        for m in ARRAY_ENTRY_RE.finditer(stripped):
            line = text[:m.start()].count("\n") + 1
            self.add(f"G10-{m.group(0).split()[1]}", "G10", file, line,
                     "aggregate entry variable declared", "Review",
                     suggestion="Use the scalar USLOT_ slot pool; callbacks are not arrays.")
        for m in ENTRY_VAR_RE.finditer(stripped):
            segment = m.group(0)
            if SLOT_SHAPE_RE.search(segment):
                continue  # legitimate scalar slot-pool entry variable
            line = text[:m.start()].count("\n") + 1
            self.add(f"G10-{m.group(0).split()[1]}", "G10", file, line,
                     "non-scalar / variable entry declaration", "Review",
                     suggestion="Only entry(pointer, pointer, pointer) variable is permitted for callbacks.")

    def _g10_nested(self, text: str, file: str):
        lines = text.splitlines()
        header_re = re.compile(r"^(\s*)([A-Za-z_][A-Za-z0-9_]*)\s*:\s*procedure\b", re.I)
        end_re = re.compile(r"^\s*end\s+([A-Za-z_][A-Za-z0-9_]*)\s*;\s*$", re.I)
        stack: list[tuple[int, str]] = []  # (indent, name)
        nested: list[tuple[str, int]] = []  # (name, line)
        for i, line in enumerate(lines, 1):
            m = end_re.match(line)
            if m:
                name = m.group(1)
                while stack and stack[-1][1] != name:
                    stack.pop()
                if stack and stack[-1][1] == name:
                    stack.pop()
                continue
            m = header_re.match(line)
            if not m:
                continue
            indent = len(m.group(1)); name = m.group(2)
            while stack and stack[-1][0] >= indent:
                stack.pop()
            if stack and stack[-1][0] < indent:
                nested.append((name, i))
            stack.append((indent, name))
        for name, line in nested:
            self.add(f"G10-nested-{name}", "G10", file, line,
                     f"nested procedure {name} declared inside another procedure",
                     "Spot-review",
                     suggestion="Callbacks must be package-level or external procedures.")

    def run(self):
        specs = list(discover_specs(ROOT / "specs", root=ROOT))
        spec_modules = {s.module: s for s in specs}

        # ---- G08/G09/G10 source scans ----
        for path in sorted(ROOT.rglob("*")):
            if path.suffix not in (".pli", ".inc") or "build" in path.parts:
                continue
            rel = path.relative_to(ROOT).as_posix()
            try:
                text = path.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            lines = text.splitlines()
            self._g08_source(text, rel)
            self._g09_stringz(text, rel, lines)
            self._g10_entries(text, rel)
            self._g10_nested(text, rel)

        # ---- G08/G09 spec scans ----
        for spec in specs:
            data = spec.data
            for const in data.get("constants", []):
                for ident in EXCLUDED_IDS:
                    if ident in const.get("name", ""):
                        self.add(f"G08-{ident}", "G08", spec.path.as_posix(), None,
                                 f"excluded API identifier {ident} in spec constant {const.get('name')}",
                                 "Review/remove")

        # ---- G11 spec ↔ code parity ----
        for spec in specs:
            mod = spec.module
            data = spec.data
            spec_names = {p["name"] for p in data.get("procedures", [])}
            exp_all: set[str] = set()
            def_all: set[str] = set()
            files = []
            if mod == "pal":
                # PAL procedures live in platform/pal.pli; per-backend pal_*.pli
                # re-export only the subset they override (all in spec).
                files = list((ROOT / "platform").glob("pal.pli"))
            else:
                files = list((ROOT / "src" / mod).glob("*.pli"))
            for f in sorted(files):
                if f.name.startswith("gen_"):
                    continue
                src = f.read_text(encoding="utf-8")
                for m in EXPORTS_RE.finditer(src):
                    for n in re.findall(r"[A-Za-z_][A-Za-z0-9_]*", m.group(1)):
                        exp_all.add(n)
                for m in PROC_DEF_RE.finditer(src):
                    def_all.add(m.group(1))

            for n in sorted(spec_names - exp_all):
                self.add(f"G11-{mod}-{n}", "G11", spec.path.as_posix(), None,
                         f"spec procedure {n} is not exported",
                         "Gate", severity="error",
                         suggestion=f"Add {n} to package exports in src/{mod}/.")
            for n in sorted(exp_all - spec_names):
                self.add(f"G11-{mod}-{n}", "G11", spec.path.as_posix(), None,
                         f"exported symbol {n} is not declared in spec",
                         "Review",
                         suggestion=f"Either add {n} to specs/{mod}.json or remove the export.")
            for n in sorted(spec_names - def_all):
                self.add(f"G11-{mod}-{n}", "G11", spec.path.as_posix(), None,
                         f"spec procedure {n} is not implemented",
                         "Gate", severity="error",
                         suggestion=f"Implement {n} in src/{mod}/.")

        # ---- G12 test naming ----
        for spec in specs:
            mod = spec.module
            data = spec.data
            for p in data.get("procedures", []):
                tests = p.get("tests")
                if not tests:
                    continue
                if isinstance(tests, str):
                    tests = [tests]
                for test in tests:
                    # spec test entries are already t_<module>_<name> (e.g.
                    # t_utcore_uobject_new) -> that IS the test filename.
                    expected = test
                    test_file = ROOT / "tests" / f"{expected}.pli"
                    if not test_file.is_file():
                        self.add(f"G12-{mod}-{test}", "G12", spec.path.as_posix(), None,
                                 f"spec test entry {test} lacks test file {expected}.pli",
                                 "Gate",
                                 suggestion=f"Create tests/{expected}.pli.")
                    else:
                        try:
                            tsrc = test_file.read_text(encoding="utf-8")
                        except OSError:
                            continue
                        if f"PASS {expected}" not in tsrc and f'PASS {expected}' not in tsrc:
                            self.add(f"G12-{mod}-{test}", "G12",
                                     test_file.as_posix(), None,
                                     f"{expected}.pli does not assert its own PASS line",
                                     "Review",
                                     suggestion=f"End {expected}.pli with put skip list('PASS {expected}');")

        # ---- G13-G15 spot-review checklist (no auto-gating) ----
        for path in sorted(ROOT.glob("src/*/*.pli")) + sorted(ROOT.glob("platform/**/*.pli")):
            rel = path.relative_to(ROOT).as_posix()
            if path.name.startswith("gen_"):
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except OSError:
                continue
            # based view declared inside procedure (heuristic: dcl 1 <x> based(<loc>)
            # after a procedure header inside same block) — keep as spot review note.
            for m in re.finditer(r"dcl\s+1\s+[A-Za-z_][A-Za-z0-9_]*\s+based\s*\(\s*([A-Za-z_][A-Za-z0-9_]*)\s*\)", text):
                loc = m.group(1)
                block = text[m.start():m.start()+400]
                if "procedure" in block[:200]:
                    continue
                self.add(f"G14-{rel}", "G14", rel, None,
                         f"based view uses locator {loc}; verify it is declared in scope",
                         "Spot-review")

        # Order findings and write report
        self.findings.sort(key=lambda f: (f.guideline, f.file or "", f.line or 0))
        self._write_report()

        errors = [f for f in self.findings if f.severity == "error"]
        if self.gate and errors:
            print(f"audit: {len(errors)} gate-class finding(s)", file=sys.stderr)
            return 1
        return 0

    def _write_report(self):
        (ROOT / "build").mkdir(parents=True, exist_ok=True)
        out = ROOT / "build" / "audit-report.md"
        lines = ["# Ut Design-Guidelines Audit Report", "",
                 f"Total findings: {len(self.findings)}",
                 f"Errors: {sum(1 for f in self.findings if f.severity=='error')}",
                 f"Warnings: {sum(1 for f in self.findings if f.severity=='warning')}", ""]
        by_guideline: dict[str, list[Finding]] = {}
        for f in self.findings:
            by_guideline.setdefault(f.guideline, []).append(f)
        for guideline in sorted(by_guideline):
            lines.append(f"## {guideline}")
            for f in by_guideline[guideline]:
                loc = f"{f.file}:{f.line}" if f.line else (f.file or "")
                lines.append(f"- **{f.id}** `{loc}`: {f.message} — disposition: *{f.disposition}*")
                if f.suggestion:
                    lines.append(f"  - fix: {f.suggestion}")
            lines.append("")
        out.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Ut design-guidelines audit")
    parser.add_argument("--gate", action="store_true",
                        help="exit nonzero on gate-class findings")
    args = parser.parse_args()
    audit = Audit(gate=args.gate)
    return audit.run()


if __name__ == "__main__":
    sys.exit(main())
