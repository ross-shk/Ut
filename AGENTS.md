# AGENTS.md — Ut workspace

## What this repo is

- Spec-driven workspace: `specs/` (schema + pal/utcore/utgui/utwidgets/utmodelview/utnetwork/utsq/utxml/utopengl/utprint/pal), `tools/` (generator, build, test harness, package manager, metrics), `ci/` gates, generated headers in `include/` and sources `src/*/gen_*`, all modules implemented, `platform/pal.pli`, `tests/`, `examples/`.
- `PLAN.md` is the authoritative architecture/phase plan; `docs/compiler-baseline.md` retains the verified compiler evidence. `AI-IMPLEMENTATION.md` owns spec schema, generator, CI, docs generation, and agent workflow. Keep both in sync via `AI-IMPLEMENTATION.md` Appendix B.
- v1.0 is a historical release record, not proof of current runtime readiness. Sources exist for all modules and backends, including the v2 self-hosting generator, queued connections, native menu-bar toggling, X11, ABI evolution, and package tooling. Current measured evidence is in `docs/capabilities.md`; native GUI execution is not implied by source presence or syntax checks.
- Specs are the source of truth. Generated files are never hand-edited; fix the spec or generator and regenerate. `build/gen_manifest.json` is the committed drift record.
- `docs/pl_i_zos_6_2_language_reference.txt` is PL/I semantic truth; `docs/programming.md` and `docs/builtins.md` are compiler references; `docs/qt6-modules.md` defines Qt scope; `docs/compiler-baseline.md` and `docs/design/generator.md` record the bootstrap.
- The `../examples/...`, `./guides/builtins.md`, and `./docs/GRAMMAR-COVERAGE.md` links inside `docs/programming.md` point to the compiler repo; they are not in this workspace. Do not chase them. `tools/check_docs.py` has a path-specific exemption for only these links in this file.

## Design facts that change the work

- Ut is a Qt 5–style procedural API in PL/I, not a Qt binding: no Qt, C++, `moc`, or C++ ABI. The only native code is a minimal C/Objective-C PAL shim; it never calls PL/I. PAL is poll-based.
- Callbacks are scalar `ENTRY(POINTER, POINTER, POINTER) VARIABLE` slots (`USLOT_*`), never aggregate `ENTRY` (ADR-171) and never nested procedures.
- Handles are opaque `POINTER`; strings are UTF-8 bytes (`UString_Length` returns bytes); no `stringz` in the v1 public type system.
- v1: direct signals only, in-window menus; backends Wayland/Cocoa/WinAPI/X11/headless. Queued connections and native menu-bar toggling are implemented in v2; platform-native menu integration remains deferred. Phases use S/M/L relative sizes, not dates.
- Exclude Qt3-only APIs absent in Qt6 (QCanvas, QWorkspace, QMultiLineEdit, QIconSet, QPtrList/QPtrVector/QDict, old SIGNAL/SLOT macros, QStyle v1, QSocket); use the Qt6 replacements in `docs/qt6-modules.md`.
- Generated names are fixed: `include/<module>_{ids,api,types}.inc` (including `pal_ids.inc`), `src/utcore/gen_utcore_meta.pli`, `src/utcore/gen_utslots.pli`. There is no `gen_*_args.pli`.
- Public API changes start in a spec; stable procedures need tests; constructors that can return `UErr_Out_Of_Memory` are nullable and document `NULL()` (L031). Generated constants use package-scope `INITIAL` and are never assigned (L033); `VALUE` is procedure-local only.

## Qt → Ut naming map

This project was renamed from **Qt-PLI** to **Ut**. All `Q`-prefixed identifiers, module names,
file names, and tool names became `U`-prefixed. Public procedures now use
`UType_Method`; generated signals, tags, and errors use `_Sig_`, `UObj_Tag_`, and
`UErr_` respectively. Internal `USLOT_*` names and `*_ARGS` template type names
remain uppercase. When reading Qt documentation or older drafts, apply this mapping:

| Old (Qt) | New (Ut) | Examples |
|---|---|---|
| Product name | Ut | Qt-PLI → Ut |
| API prefix | U | `QWIDGET_SHOW` → `UWidget_Show`, `QLABEL_SET_TEXT` → `ULabel_Set_Text` |
| Handle types | U | `QObject` → `UObject`, `QWidget` → `UWidget`, `QString` → `UString` |
| Module/package | ut | `qtcore` → `utcore`, `qtgui` → `utgui`, `qtwidgets` → `utwidgets` |
| Meta-package | ut-all | `qt-all` → `ut-all` |
| Generator tool | utpligen | `qtpligen` → `utpligen` |
| Slot pool package | UTSLOTS | `QTSLOTS` → `UTSLOTS`, `QSLOT_*` → `USLOT_*` |
| Error codes | UErr_* | `QERR_NONE` → `UErr_None`, `QERR_OUT_OF_MEMORY` → `UErr_Out_Of_Memory` |
| Type tags | UObj_Tag_* | `QOBJ_TAG_OBJECT` → `UObj_Tag_Object` |
| Events | UEVENT_* (unchanged PAL convention) | `QEVENT_PAINT` → `UEVENT_PAINT`, `QEVENT_QUIT` → `UEVENT_QUIT` |
| Memory counters | private UMEM_* accessed via UMem_Stats | `QMEM_LIVE_OBJECTS` → `UMEM_LIVE_OBJECTS` |
| Signal constants | U*_Sig_* | `QPUSHBUTTON_SIG_CLICKED` → `UPushButton_Sig_Clicked` |
| Source files | u*.pli | `qobject.pli` → `uobject.pli`, `qwidget.pli` → `uwidget.pli` |
| Generated files | Headers `<module>_*.inc`; internal sources `gen_ut*.pli` | `gen_qtcore_ids.inc` → `utcore_ids.inc`, `gen_qtslots.pli` → `gen_utslots.pli` |
| Include files | ut*.inc | `qtpli.inc` → `utpli.inc` |
| Test files | t_ut* | `t_qtcore_qobject_new` → `t_utcore_uobject_new` |
| Preprocessor | utmoc | `qtmoc` → `utmoc` |

**Qt class names in exclusion/scope lists** (e.g., `QCanvas`, `QWorkspace`, `QNetworkAccessManager`)
are also written with the `U` prefix in Ut docs (e.g., `UCanvas`, `UWorkspace`) to maintain
consistency, even though they refer to Qt features Ut does not implement.

**Qt framework references** (Qt 5, Qt 6, Qt Core, Qt GUI, etc.) and **Qt module names**
(Qt Widgets, Qt Network, etc.) remain unchanged — they refer to the actual Qt project.

## Compiler and tool facts

- Compiler is `pli` at `/Users/yarro/.pli/bin/pli` (not on default PATH; set `PLI_BIN` or extend PATH). Use `pli --fsyntax-only file.pli` for semantic checks and `pli file.pli -o bin && ./bin` to run. The `pli_rtplat.bc` target-triple warning is harmless.
- PAL procedures deliberately keep `PAL_*` names and PAL events keep `UEVENT_*`; the schema permits the procedure exception only in `specs/pal.json` (see `AI-IMPLEMENTATION.md` §3.9).
- PL/I snippets use one leading space, start in column 2, and stop before column 72; `pli` enforces this.
- C interop: `OPTIONS(LINKAGE(SYSTEM))` plus `EXTERNAL('ExactName')`; never `OPTIONS(ASM)` or `ENTRY('name')`. C→PL/I calls with pointer parameters crash; PL/I entry variables are not C function pointers.
- PL/I code stays within columns 2-72 (non-blank lines start at column 2+, nothing past column 72). Keywords, types, and builtins are written in **lowercase**; public types/procedures use StartWithCapitals; locals, parameters, fields, and labels are lowercase; constants and documented `PAL_*`/`USLOT_*`/metadata names keep their canonical case. Quoted strings, comments, and preprocessor arguments keep their case. CI enforces this via `tools/check_lowercase.py`.

## Verified traps — do not rediscover

- `PROCEDURE` parameter lists take names only; declare attributes in the body. Use `POINTER`, not `PTR`.
- `BASED(locator)` views must be declared where the locator is in scope. Use `H -> UOBJECT.TAG` (spaces) or `UOBJECT.TAG`, never `H->UOBJECT.TAG`.
- No `ADDR(procedure)` or `FETCH`; a scalar `CHAR` cannot use `ALLOCATE BUF(n)` — use a based `CHAR(1)` array.
- `%DECLARE`/`%ACTIVATE` do not work for runtime constants; package-scope `VALUE` fails on STATIC; package-scope generated constants use `INITIAL`. `DECLARESIZE(:PAL_EVENT:)` is 64; `CURRENTSIZE` on a structure returns 4.
- `ONCODE()` is a flag (1), not a code; `PUT LIST` cannot print `POINTER`; `STATIC INITIAL(NULL())` is rejected; `EXPORTS` lists procedures only.
- `&` on integers is logical AND returning boolean 1 (even `4 & 2` yields 1); test integer bitmask bits with `mod(F, 2*M) >= M` (and `iand` does not exist). `TRANSLATE` on varying strings returns a 256-wide blank-padded value; wrap `SUBSTR(result, 1, LENGTH(orig))` before `INDEX` or equality. Never reference a based-structure member without `STRUCT.` qualification (unqualified names become implicitly declared uninitialized variables).
- If reference-conformant PL/I fails, file a minimal repro, add a `BLOCKED` test, and gate the phase. Do not work around it in product code.

## Verification here

- Verification scripts exist and work: `python3 tools/utpligen.py lint --specs specs`, `generate`, `check`, `docs`; `python3 tools/run_tests.py --backend headless`; `python3 tools/build.py --check`; `python3 tools/check_docs.py`; `./ci/check.sh` (full gate); `./ci/check_spec.sh` (spec subset). Set `PLI_BIN` if `pli` is not on PATH.
- When editing the docs: keep fences balanced; validate complete JSON spec blocks and compare the embedded schema against `specs/spec.schema.json` (Appendix A); run `tools/check_docs.py` to validate links/anchors, compile complete programs, run marked headless examples, and compare copied example sources.
- In `AI-IMPLEMENTATION.md` §3.11, the `utcore` excerpt is intentionally lint-incomplete; the `utwidgets` excerpt is schema-valid and semantically coherent. Keep those notes accurate.
- All five PL/I backend adapters (headless, wayland, cocoa, windows, x11) pass syntax checks. Headless is the runtime test gate; native object builds and GUI runs require separate evidence in `docs/capabilities.md`.
- Package manager `tools/utpkg.py` provides `resolve`, `install`, and `registry` commands; validated in `ci/check.sh`.
