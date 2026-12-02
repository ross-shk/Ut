# AGENTS.md — Ut workspace

## What this repo is

- Spec-driven workspace: `specs/` (schema + pal/utcore/utgui/utwidgets/utmodelview/utnetwork/utsq/utxml/utopengl/utprint/pal), `tools/` (generator, build, test harness, package manager, metrics), `ci/` gates, generated `include/gen_*` and `src/*/gen_*`, all modules implemented, `platform/pal.pli`, `tests/`, `examples/`.
- `PLAN.md` is the authoritative architecture/phase plan and verified compiler baseline (Appendix A, P1–P37). `AI-IMPLEMENTATION.md` owns spec schema, generator, CI, docs generation, and agent workflow. Keep both in sync via `AI-IMPLEMENTATION.md` Appendix B.
- v1.0 released: all modules (utcore, utgui, utwidgets, utmodelview, utnetwork, utsq, utxml, utopengl, utprint, ut-all), all backends (headless, wayland, cocoa, win32, x11), all v2 features (self-hosting PL/I generator, queued connections, native menu-bar toggling, X11 backend, ABI evolution, package manager and registry).
- Specs are the source of truth. Generated files are never hand-edited; fix the spec or generator and regenerate. `build/gen_manifest.json` is the committed drift record.
- `docs/pl_i_zos_6_2_language_reference.txt` is PL/I semantic truth; `docs/programming.md` and `docs/builtins.md` are compiler references; `docs/qt6-modules.md` defines Qt scope; `docs/compiler-baseline.md` and `docs/design/generator.md` record the bootstrap.
- The `examples/...` and `docs/GRAMMAR-COVERAGE.md` links inside `docs/programming.md` point to the compiler repo; they are not in this workspace. Do not chase them.

## Design facts that change the work

- Ut is a Qt 3–style procedural API in PL/I, not a Qt binding: no Qt, C++, `moc`, or C++ ABI. The only native code is a minimal C/Objective-C PAL shim; it never calls PL/I. PAL is poll-based.
- Callbacks are scalar `ENTRY(POINTER, POINTER, POINTER) VARIABLE` slots (`USLOT_*`), never aggregate `ENTRY` (ADR-171) and never nested procedures.
- Handles are opaque `POINTER`; strings are UTF-8 bytes (`USTRING_LENGTH` returns bytes); no `stringz` in the v1 public type system.
- v1: direct signals only, in-window menus; backends Wayland/Cocoa/WinAPI/X11/headless. Queued connections and native menu-bar toggling are implemented in v2; platform-native menu integration remains deferred. Phases use S/M/L relative sizes, not dates.
- Exclude Qt3-only APIs absent in Qt6 (QCanvas, QWorkspace, QMultiLineEdit, QIconSet, QPtrList/QPtrVector/QDict, old SIGNAL/SLOT macros, QStyle v1, QSocket); use the Qt6 replacements in `docs/qt6-modules.md`.
- Generated names are fixed: `include/gen_<module>_{ids,api,types}.inc`, `include/gen_pal_ids.inc`, `src/utcore/gen_utcore_meta.pli`, `src/utcore/gen_utslots.pli`. There is no `gen_*_args.pli`.
- Public API changes start in a spec; stable procedures need tests; constructors that can return `UERR_OUT_OF_MEMORY` are nullable and document `NULL()` (L031). Generated constants use package-scope `INITIAL` and are never assigned (L033); `VALUE` is procedure-local only.

## Qt → Ut naming map

This project was renamed from **Qt-PLI** to **Ut**. All `Q`-prefixed identifiers, module names,
file names, and tool names became `U`-prefixed. When reading Qt documentation or older drafts,
apply this mapping:

| Old (Qt) | New (Ut) | Examples |
|---|---|---|
| Product name | Ut | Qt-PLI → Ut |
| API prefix | U | `QWIDGET_SHOW` → `UWIDGET_SHOW`, `QLABEL_SET_TEXT` → `ULABEL_SET_TEXT` |
| Handle types | U | `QObject` → `UObject`, `QWidget` → `UWidget`, `QString` → `UString` |
| Module/package | ut | `qtcore` → `utcore`, `qtgui` → `utgui`, `qtwidgets` → `utwidgets` |
| Meta-package | ut-all | `qt-all` → `ut-all` |
| Generator tool | utpligen | `qtpligen` → `utpligen` |
| Slot pool package | UTSLOTS | `QTSLOTS` → `UTSLOTS`, `QSLOT_*` → `USLOT_*` |
| Error codes | UERR_* | `QERR_NONE` → `UERR_NONE`, `QERR_OUT_OF_MEMORY` → `UERR_OUT_OF_MEMORY` |
| Type tags | UOBJ_TAG_* | `QOBJ_TAG_OBJECT` → `UOBJ_TAG_OBJECT` |
| Events | UEVENT_* | `QEVENT_PAINT` → `UEVENT_PAINT`, `QEVENT_QUIT` → `UEVENT_QUIT` |
| Memory counters | UMEM_* | `QMEM_LIVE_OBJECTS` → `UMEM_LIVE_OBJECTS` |
| Signal constants | U*_SIG_* | `QPUSHBUTTON_SIG_CLICKED` → `UPUSHBUTTON_SIG_CLICKED` |
| Source files | u*.pli | `qobject.pli` → `uobject.pli`, `qwidget.pli` → `uwidget.pli` |
| Generated files | gen_ut* | `gen_qtcore_ids.inc` → `gen_utcore_ids.inc`, `gen_qtslots.pli` → `gen_utslots.pli` |
| Include files | ut*.inc | `qtpli.inc` → `utpli.inc` |
| Test files | t_ut* | `t_qtcore_qobject_new` → `t_utcore_uobject_new` |
| Preprocessor | utmoc | `qtmoc` → `utmoc` |

**Qt class names in exclusion/scope lists** (e.g., `QCanvas`, `QWorkspace`, `QNetworkAccessManager`)
are also written with the `U` prefix in Ut docs (e.g., `UCanvas`, `UWorkspace`) to maintain
consistency, even though they refer to Qt features Ut does not implement.

**Qt framework references** (Qt 3, Qt 6, Qt Core, Qt GUI, etc.) and **Qt module names**
(Qt Widgets, Qt Network, etc.) remain unchanged — they refer to the actual Qt project.

## Compiler and tool facts

- Compiler is `pli` at `/Users/yarro/.local/bin/pli` (not on default PATH; set `PLI_BIN` or extend PATH). Use `pli --fsyntax-only file.pli` for semantic checks and `pli file.pli -o bin && ./bin` to run. The `pli_rtplat.bc` target-triple warning is harmless.
- PAL procedures deliberately keep `PAL_*` names; the schema permits that exception only in `specs/pal.json` (see `AI-IMPLEMENTATION.md` §3.9).
- PL/I snippets use one leading space, start in column 2, and stop before column 72; `pli` enforces this.
- C interop: `OPTIONS(LINKAGE(SYSTEM))` plus `EXTERNAL('ExactName')`; never `OPTIONS(ASM)` or `ENTRY('name')`. C→PL/I calls with pointer parameters crash; PL/I entry variables are not C function pointers.
- PL/I keywords, types, and builtins are written in **lowercase** in all hand-written and generated code (identifiers, quoted strings, comments, and preprocessor lines keep their case). CI enforces this via `tools/check_lowercase.py`.

## Verified traps — do not rediscover

- `PROCEDURE` parameter lists take names only; declare attributes in the body. Use `POINTER`, not `PTR`.
- `BASED(locator)` views must be declared where the locator is in scope. Use `H -> UOBJECT.TAG` (spaces) or `UOBJECT.TAG`, never `H->UOBJECT.TAG`.
- No `ADDR(procedure)` or `FETCH`; a scalar `CHAR` cannot use `ALLOCATE BUF(n)` — use a based `CHAR(1)` array.
- `%DECLARE`/`%ACTIVATE` do not work for runtime constants; package-scope `VALUE` fails on STATIC; package-scope generated constants use `INITIAL`. `DECLARESIZE(:PAL_EVENT:)` is 64; `CURRENTSIZE` on a structure returns 4.
- `ONCODE()` is a flag (1), not a code; `PUT LIST` cannot print `POINTER`; `STATIC INITIAL(NULL())` is rejected; `EXPORTS` lists procedures only.
- If reference-conformant PL/I fails, file a minimal repro, add a `BLOCKED` test, and gate the phase. Do not work around it in product code.

## Verification here

- Verification scripts exist and work: `python3 tools/utpligen.py lint --specs specs`, `generate`, `check`, `docs`; `python3 tools/run_tests.py --backend headless`; `python3 tools/build.py --check`; `./ci/check.sh` (full gate); `./ci/check_spec.sh` (spec subset). Set `PLI_BIN` if `pli` is not on PATH.
- When editing the docs: keep fences balanced; parse every JSON block and validate it against `specs/spec.schema.json` (Appendix A); compile key PL/I snippets with `pli --fsyntax-only` and run them where possible.
- In `AI-IMPLEMENTATION.md` §3.11, the `utcore` excerpt is intentionally lint-incomplete; the `utwidgets` excerpt is schema-valid and semantically coherent. Keep those notes accurate.
- All backends (headless, wayland, cocoa, win32, x11) compile and pass syntax checks. Headless is the runtime test gate.
- Package manager `tools/utpkg.py` provides `resolve`, `install`, and `registry` commands; validated in `ci/check.sh`.
