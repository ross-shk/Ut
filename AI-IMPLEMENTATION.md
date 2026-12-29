# Ut — AI-First, Spec-Driven Implementation Workflow

> **Companion to `PLAN.md`.** `PLAN.md` is authoritative for scope, architecture, phases,
> compiler policy, and testing strategy. This document defines how the project is specified,
> generated, validated, tested, and handed to AI agents.
>
> **Revision note (2026-11-30).** This revision aligns the workflow with the corrected
> `PLAN.md`: verified PL/I syntax, the polled PAL, the generated scalar slot pool, and the
> compiler limitations in `PLAN.md` §2.3. The previous draft's generated example (an `ENTRY`
> member inside a based structure, `%DECLARE`, and `entries(*)`) was invalid PL/I and has been
> replaced.

## Qt → Ut naming map

This project was renamed from **Qt-PLI** to **Ut**. All `Q`-prefixed identifiers, module names,
file names, and tool names became `U`-prefixed. Public procedures use `UType_Method`;
signals use `_Sig_`, tags use `UObj_Tag_`, and errors use `UErr_`. Internal `USLOT_*`
names and `*_ARGS` template type names remain uppercase. PAL procedure and event
naming exceptions are unchanged. Apply this mapping to older drafts:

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
| Events | UEVENT_* (unchanged) | `QEVENT_PAINT` → `UEVENT_PAINT`, `QEVENT_QUIT` → `UEVENT_QUIT` |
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

## 0. Purpose and scope

This document answers four questions:

1. **What is the source of truth?** A JSON spec per module, validated against a versioned
   schema. Code, tests, docs, and generated declarations all derive from it.
2. **What is generated, and what is hand-written?** The generator emits constants, public
   declarations, signal-argument templates, the slot pool, metadata tables, and docs. Humans
   and agents write procedure bodies, widget logic, PAL shims, and tests.
3. **How is drift prevented?** CI regenerates into a temporary tree, compares only the files
   listed in the generated manifest, validates the spec semantically, compiles everything, and
   runs the test suite.
4. **How does an AI agent work here?** A repeatable loop: read context → change the spec →
   regenerate → implement the body → add tests → regenerate docs → run the gates → self-review.

**Non-goals for v1**

- A PL/I-written build system, package manager, or generator. The v1 tooling is Python 3.11+
  with the standard library (plus a pinned JSON Schema validator). Self-hosting is a v2 goal.
- Generating procedure bodies or widget layout/paint logic. The generator must not guess
  behavior.
- A general-purpose binding generator. The spec language is deliberately small and maps 1:1 to
  the PL/I API conventions in `PLAN.md` §3.10.

## 1. Principles

| # | Principle | Consequence |
|---|---|---|
| P1 | **The spec is the source of truth.** | A public API change starts in the spec, not in `.pli` code. |
| P2 | **Generated code is derived and never edited.** | Every generated file has a header and is listed in the manifest. CI fails on drift. |
| P3 | **Hand-written code is the implementation.** | Procedure bodies, widget behavior, PAL shims, and tests are reviewed like normal code. |
| P4 | **The compiler is the oracle.** | `pli --fsyntax-only` and the test suite decide whether code is valid, not an agent's confidence. |
| P5 | **No compiler workarounds.** | Reference-conformant code that fails is a compiler bug; file it and gate the phase (`PLAN.md` §2.4). |
| P6 | **Small, verifiable increments.** | One public procedure or one coherent signal/property group per change. |
| P7 | **Deterministic generation.** | Stable ordering, no timestamps, no absolute paths, LF endings, idempotent output. |
| P8 | **Everything an agent needs is in-repo.** | `AGENTS.md`, per-module context, specs, examples, tests, compiler baseline. |
| P9 | **Headless-first testing.** | GUI logic is tested through the headless PAL; real backends are smoke-tested separately. |
| P10 | **The FFI boundary is small and audited.** | The C/Objective-C shim never calls PL/I; PL/I calls the shim through a polled contract. |
| P11 | **Ownership and errors are explicit.** | Every handle/string/args pointer has a documented owner; every fallible procedure has `UErr_*` codes. |
| P12 | **No hidden state.** | Package-level `STATIC` data is allowed only for constants, the slot pool, the application singleton, and counters; document it. |
| P13 | **2–72 margins and modern PL/I case.** | PL/I starts at column 2+ and ends by column 72. Keywords, types, and builtins are lowercase; public types/procedures use StartWithCapitals; locals/fields/labels are lowercase; constants and fixed `PAL_*`/`USLOT_*` names keep canonical case. Quoted strings and comments keep their case. CI runs `tools/check_lowercase.py`. |

## 2. Repository contract

### 2.1 Directory map

```text
Xt/
  AGENTS.md                     # compact root agent guide
  PLAN.md                       # authoritative plan
  AI-IMPLEMENTATION.md          # this document
  include/
    utpli.inc                   # umbrella include for applications
    utpli_types.inc             # public value-type templates
    utpli_internal.inc          # internal shared declarations (not public API)
    <module>_ids.inc          # GENERATED: INITIAL constants (package scope)
    <module>_api.inc          # GENERATED: EXTERNAL declarations (callers only)
    <module>_types.inc        # GENERATED: value/args templates
  src/
    utcore/
      AGENTS.md                 # module context
      uobject.pli ustring.pli ... # hand-written implementations
      gen_utslots.pli           # GENERATED: global slot pool
      gen_utcore_meta.pli       # GENERATED: introspection table
    utgui/ utwidgets/ utmodelview/ utnetwork/ utsq/ utxml/ utopengl/ utprint/
  platform/
    pal.pli pal_types.pli pal_event.pli
    headless/ wayland/ cocoa/ windows/
  specs/
    spec.schema.json            # JSON Schema (Appendix A)
    utcore.json utgui.json utwidgets.json utmodelview.json pal.json ...
  tools/
    utpligen.py                 # CLI wrapper
    utpli/                      # generator package
    run_tests.py                # test harness
    build.py                    # build driver
    metrics.py                  # quality metrics
    requirements.txt            # pinned Python deps
  ci/
    check.sh                    # local gate
    check_spec.sh               # spec/generator/docs gate
    install-pli.sh              # compiler install/pin
    matrix.md                   # platform matrix notes
  tests/
    t_<module>_<procedure>.pli   # self-checking tests
    golden/*.ppm                # golden images
  examples/
    hello.pli calculator.pli tabs.pli listview.pli spec_inspector.pli
  docs/
    compiler-baseline.md compiler-issues.md api/ design/
  build/                        # ignored; generated/objects
```

### 2.2 Generated vs hand-written

| Path | Kind | Editable? | Produced by |
|---|---|---|---|
| `specs/*.json` | source | yes | humans/agents |
| `specs/spec.schema.json` | source | yes (versioned) | humans |
| `include/*_ids.inc` | generated | **no** | `utpligen` |
| `include/*_api.inc` | generated | **no** | `utpligen` |
| `include/*_types.inc` | generated | **no** | `utpligen` |
| `src/*/gen_utslots.pli` | generated | **no** | `utpligen` |
| `src/*/gen_*_meta.pli` | generated | **no** | `utpligen` |
| `docs/api/*.md` | generated | **no** | `utpligen` |
| `build/gen_manifest.json` | generated | **no** | `utpligen` |
| `include/utpli*.inc` | hand-written | yes | humans/agents |
| `src/*/*.pli` (not `gen_`) | hand-written | yes | humans/agents |
| `tests/*.pli` | hand-written | yes | humans/agents |
| `platform/**/*.c`, `*.m` | hand-written | yes | humans/agents |
| `examples/*.pli` | hand-written | yes | humans/agents |

**Rule:** if a generated file is wrong, fix the spec or the generator and regenerate. Never
patch the generated output.

### 2.3 File headers

Every generated file starts with a header that is stable across runs:

```pli
 /* GENERATED by utpligen 0.1.0 from specs/utcore.json
   spec-sha256: 4f1c...  generator-sha256: 9ab2...
      DO NOT EDIT. Run: python3 tools/utpligen.py generate --specs specs
      --out . */
```

No timestamps, usernames, hostnames, or absolute paths. The header is part of the drift
comparison.

Every hand-written file starts with a short module header:

```pli
 /* utcore/uobject.pli — UObject core: header, parent/child, signals,
    delete.
      Owner: utcore. Spec: specs/utcore.json. Tests:
      tests/t_utcore_uobject_*.pli. */
```

### 2.4 Ownership rules

- The spec owns names, signatures, signal IDs, property metadata, and documentation.
- The module owner (`src/<module>/AGENTS.md`) owns implementation choices and invariants.
- The platform owner (`platform/<os>/`) owns the shim ABI and OS-specific behavior.
- CI owns the gates; a red gate blocks merge.
- A generated file has no owner; it is a build artifact committed for reproducibility.

## 3. Spec language (v1)

### 3.1 Overview

A module spec is one JSON object. It describes the **public** API only. Internal procedures,
helper structures, and private fields are not specified; they are implementation details.

```json
{
  "schemaVersion": 1,
  "module": "utcore",
  "version": "0.1.0",
  "description": "Core object model, strings, containers, events, timers, application loop.",
  "dependencies": [],
  "platforms": ["linux", "macos", "windows", "headless"],
  "types": [],
  "procedures": [],
  "signals": [],
  "properties": [],
  "constants": [],
  "events": []
}
```

- `schemaVersion` is the spec-language version (currently `1`). It is independent of the
  module's semver.
- `module` matches the directory and file name (`specs/utcore.json` → `utcore`).
- `dependencies` are module names; the graph must be acyclic.
- `platforms` lists where the module is available. The headless platform is always allowed for
  tests.
- `types`, `procedures`, `signals`, `properties`, `constants`, and `events` are arrays; order
  is not semantically significant, but the generator sorts by name/ID for determinism.

### 3.2 Type system

The spec uses a small type-reference language. The generator maps each reference to a PL/I
declaration; the semantic linter rejects unsupported combinations.

| Spec type | PL/I mapping | Notes |
|---|---|---|
| `void` | no return | Only valid as a procedure return. |
| `int32` | `FIXED BIN(31)` | Default integer. |
| `int64` | `FIXED BIN(63)` | Counters, timestamps, sizes. |
| `bool` | `FIXED BIN(31)` | 0/1; PL/I has `BIT(1)`, but integers cross the API more predictably. |
| `float64` | `FLOAT BIN(53)` | Geometry/scale; avoid for money. |
| `pointer` | `POINTER` | Opaque/raw pointer; ownership must be documented. |
| `string` | `CHAR(*) VARYING` | UTF-8 bytes; caller/callee buffer rules in the procedure semantics. |
| `UObject*` | `POINTER` | Handle type; the `*` means "handle", not a C pointer. |
| `UPoint` | `LIKE UPOINT` template | Value type; local use/out-params in v1. |
| `enum:Align` | `FIXED BIN(31)` | Values are generated package-scope `INITIAL` constants. |
| `callback:USLOT` | `ENTRY(POINTER, POINTER, POINTER) VARIABLE` | Unified signal/slot ABI. |
| `callback:UEVENT` | `ENTRY(POINTER, POINTER, POINTER) VARIABLE` | Same ABI; `args` is a `UEVENT` pointer. |
| `UList*` | `POINTER` | Container handle. |

**Handle vs value**

- A **handle** is an opaque `POINTER` to a heap object. It has a type tag, a destructor, and
  ownership rules. Handles are passed by value at the PL/I level (a pointer variable passed by
  reference, as PL/I does), but users never dereference them.
- A **value** is a PL/I structure template (`LIKE`) with fields. Value types are used for
  local computation (`URECT`, `UPOINT`, `USIZE`) and for field access. In v1, public
  procedures do not take or return value structures through generated `ENTRY` declarations;
  they use out-params (`FIXED BIN(31)` parameters) or handles. This avoids structure-ABI
  ambiguity and keeps the generator simple.
- An **enum** is an integer with generated named constants.
- A **callback** is an entry variable with the unified ABI. Only signal/slot/event callbacks
  use it; C callbacks are confined to the PAL shim and are not described in public specs.

**Nullability and ownership**

- `nullable: true` means `NULL()` is a valid input/output. Every handle-returning constructor
  that can fail with `UErr_Out_Of_Memory` must be nullable and must document that it returns
  `NULL()` on failure (L031); this matches `PLAN.md` §3.9.
- `ownership` is one of:
  - `owned` — the caller receives a new reference and must delete/release it.
  - `borrowed` — the caller must not delete it; valid until the owner is deleted or mutated.
  - `transferred` — ownership moves from caller to callee (or callee to caller).
- If `ownership` is omitted for a handle, the default is `borrowed` for parameters and
  `owned` for returns. The linter requires explicit ownership for handle returns, including
  nullable constructors.

**Thread affinity**

- `gui` — must be called on the GUI thread.
- `any` — safe from any thread; internally synchronized or pure.
- `worker` — must not be called on the GUI thread.
- v1 defaults to `gui` for anything touching objects, widgets, signals, layouts, or painting.

### 3.3 Procedure schema

```json
{
  "name": "UObject_New",
  "summary": "Create a UObject.",
  "description": "Allocates a UObject header and optionally attaches it to a parent.",
  "params": [
    {
      "name": "parent",
      "type": "UObject*",
      "nullable": true,
      "ownership": "borrowed",
      "description": "Parent object, or NULL() for a root object."
    }
  ],
  "returns": {
    "type": "UObject*",
    "nullable": true,
    "ownership": "owned",
    "description": "New object, or NULL() on allocation failure; delete a non-null result with UObject_Delete."
  },
  "errors": [
    { "code": "UErr_Out_Of_Memory", "description": "Allocation failed; returns NULL()." }
  ],
  "thread": "gui",
  "platforms": ["linux", "macos", "windows", "headless"],
  "since": "0.1.0",
  "stability": "stable",
  "semantics": "Allocates a UObject. If parent is non-null, appends it to parent's child list; the parent owns it. On allocation failure, sets the last error to UErr_Out_Of_Memory and returns NULL().",
  "preconditions": ["parent is NULL() or a valid UObject handle."],
  "postconditions": ["If non-null, the returned object has tag UObj_Tag_Object.", "If non-null and parent is non-null, UObject_Parent(result) = parent."],
  "reentrant": true,
  "tests": ["t_utcore_uobject_new"],
  "examples": ["examples/uobject_basic.pli"],
  "complexity": "O(1)"
}
```

**Required fields:** `name`, `summary`, `params`, `returns`, `thread`, `platforms`, `since`,
`stability`, `semantics`, `tests`.

**Parameter fields**

| Field | Required | Meaning |
|---|---|---|
| `name` | yes | Lower camel case; used in docs and generated comments. |
| `type` | yes | Type reference (§3.2). |
| `nullable` | no | Default `false`. |
| `ownership` | no | `owned`/`borrowed`/`transferred`; required for handles. |
| `byvalue` | no | C-boundary only; not used in public PL/I APIs. |
| `optional` | no | Reserved; v1 linter rejects `true` (PL/I has no optional parameters). |
| `description` | no | One sentence for docs. |

**Return fields**

| Field | Required | Meaning |
|---|---|---|
| `type` | yes | Type reference; use `void` for no return. |
| `nullable` | no | Default `false`. |
| `ownership` | no | Required for handle returns (including nullable constructors). |
| `description` | no | One sentence for docs. |

**Error fields**

- `code` must be a `UErr_*` constant declared in the same module (or a dependency).
- `description` explains when the code is returned.
- A procedure with a `void` return and possible failure should return `int32` instead, so the
  caller can check `UErr_None`. The linter warns about `void` + `errors`.

**Semantics**

`semantics` is normative prose. It must state:

- what is allocated/freed and who owns it;
- what happens on `NULL()`/invalid input;
- what signals are emitted, if any;
- whether the call can re-enter user code (callbacks) and under what conditions;
- thread affinity and blocking behavior.

If a behavior cannot be stated precisely, the API is not ready.

### 3.4 Signal schema

```json
{
  "name": "clicked",
  "owner": "UPushButton",
  "id": 1,
  "params": [
    { "name": "checked", "type": "bool", "description": "Current checked state." }
  ],
  "argsStruct": "UPUSHBUTTON_CLICKED_ARGS",
  "emit": "direct",
  "description": "Emitted when the button is activated by mouse or keyboard.",
  "since": "0.1.0",
  "platforms": ["linux", "macos", "windows", "headless"]
}
```

- `owner` must be a handle type in the same module.
- `id` is unique **per owner**; the generated constant is
  `<Owner>_Sig_<Pascal_Snake>` (for example, `UPushButton_Sig_Clicked`).
- `argsStruct` is generated from `params`; it is a **template** (no `BASED`):
  ```pli
  dcl 1 UPUSHBUTTON_CLICKED_ARGS,
      2 checked fixed bin(31);
```
  A callback overlays it locally:
  ```pli
  dcl 1 a based(args) like UPUSHBUTTON_CLICKED_ARGS;
```
  Generated argument fields are sorted alphabetically by parameter name, independently
  of their order in the spec. Use the generated template or exactly the same field order.
  This overlay pattern is verified (`PLAN.md` Appendix A, test P7/P30).
- `emit` may be `direct` or `queued`. Queued delivery is implemented through
  `UObject_Emit_Queued`, `UObject_Process_Queued`, and application event processing.
- Signal parameters follow the same type/ownership rules as procedure parameters. Handles in
  signal args are **borrowed** and valid only during the callback.
- A signal is emitted only by its owner (or by a procedure documented as a proxy). The
  generator emits the constant and args template; the implementation calls
  `UObject_Emit(sender, <Owner>_Sig_<Pascal_Snake>, ADDR(args))`.

### 3.5 Property schema

```json
{
  "name": "text",
  "owner": "UPushButton",
  "type": "string",
  "getter": "UPushButton_Text",
  "setter": "UPushButton_Set_Text",
  "notify": "textChanged",
  "default": "",
  "readOnly": false,
  "description": "Button label, UTF-8.",
  "since": "0.1.0"
}
```

- `owner` must be a handle type.
- `getter` is a public procedure with signature `(owner) RETURNS(type)`; `setter` is
  `(owner, type)` returning `int32` (`UErr_None` on success). The linter checks both exist in
  the same module and match the property type.
- `notify` is a signal name on the same owner, or `null`. If present, the setter must emit it
  after the value changes.
- `readOnly: true` forbids a setter. `readOnly: false` requires one.
- `default` is documentation only; the constructor must implement it. Tests assert the default.
- Property getters return **borrowed** values (strings/handles) valid until the next mutation.
  Setters copy their input.
- Property names are lower camel case; generated docs use them as anchors.

### 3.6 Type definitions

**Handle**

```json
{
  "name": "UObject",
  "kind": "handle",
  "tag": 1,
  "destructor": "UObject_Delete",
  "parentOwned": true,
  "description": "Base object header; every Ut object starts with this layout.",
  "since": "0.1.0"
}
```

- `tag` is unique within the module; the generator emits `UObj_Tag_<TypeNameWithoutU>`
  (`UObject` → `UObj_Tag_Object`).
- `destructor` is a public procedure `(handle)`; required for every handle.
- `parentOwned: true` means deleting the parent deletes the object. The destructor must remove
  the object from its parent and disconnect its connections (`PLAN.md` §3.2, §3.5).
- The **layout** of a handle is hand-written in the module (a based structure header). The spec
  documents the tag/destructor/ownership, not the field offsets. This keeps ABI private and
  avoids generating invalid package-scope `BASED` declarations.

**Value**

```json
{
  "name": "UPoint",
  "kind": "value",
  "fields": [
    { "name": "x", "type": "int32" },
    { "name": "y", "type": "int32" }
  ],
  "description": "Integer 2D point.",
  "since": "0.1.0"
}
```

- The generator emits a template in `<module>_types.inc`:
  ```pli
  dcl 1 UPoint,
      2 x fixed bin(31),
      2 y fixed bin(31);
```
- Users declare `DCL 1 P LIKE UPOINT;`. Procedures may use `LIKE` internally.
- Value fields may be scalars, pointers, handles, or enums. **`string` fields are not
  allowed** in v1 (dynamic length); use a `UString*` handle or a fixed `CHAR(n)` field.
- Value types are not passed through generated `ENTRY` declarations in v1; use out-params or
  handles. The linter enforces this (L023).

**Enum**

```json
{
  "name": "Align",
  "kind": "enum",
  "values": [
    { "name": "ALIGN_LEFT", "value": 1 },
    { "name": "ALIGN_RIGHT", "value": 2 },
    { "name": "ALIGN_CENTER", "value": 3 }
  ],
  "description": "Text alignment.",
  "since": "0.1.0"
}
```

- Enum constants are generated as `DCL <NAME> FIXED BIN(31) INITIAL(<value>);` in
  `<module>_ids.inc`. (`VALUE` is rejected on package-scope static storage; local constants
  may still use `VALUE`.)
- Values are unique; names are unique across the module (the generator prefixes with the enum
  name only if needed; the linter rejects collisions).

**Alias** (v1.1)

- `kind: "alias"` with a `target` type is reserved. The v1 linter rejects aliases so the
  generator does not silently emit incomplete code.

### 3.7 Constants and events

**Constants**

```json
{
  "name": "UErr_Out_Of_Memory",
  "type": "int32",
  "value": -1,
  "description": "Allocation failed.",
  "since": "0.1.0"
}
```

- v1 supports `int32`, `int64`, and `bool` constants, generated as package-scope `INITIAL`
  constants (read-only by convention; L033 rejects assignments):
  ```pli
  dcl UErr_Out_Of_Memory fixed bin(31) initial(-1);
```
  The compiler rejects `VALUE` on static storage; `VALUE` remains legal for procedure-local
  constants (P24). Generated includes are package-scope, so they use `INITIAL` (P37).
- String constants are not generated in v1 (the compiler's `INITIAL`/`VALUE` behavior for `CHAR`
  is not part of the verified baseline); document them in prose or use a getter procedure.
- Constants are sorted by name for deterministic output.

**Events**

Events are PAL-level numeric IDs. They live in `specs/pal.json` so that the backend and
utcore share one definition without a dependency cycle.

```json
{
  "name": "UEVENT_PAINT",
  "id": 1,
  "description": "The window needs repainting.",
  "params": []
}
```

- Event IDs are unique within the PAL module.
- The generator emits `pal_ids.inc`; `include/utpli.inc` includes it, so applications see
  `UEVENT_*` constants.
- Event payload fields use the private `PAL_EVENT` layout in backend code. Public applications
  receive widget/model signals; no public `UEVENT_TYPE` or `UEVENT_X` accessors exist.

### 3.8 Module metadata

```json
{
  "schemaVersion": 1,
  "module": "utcore",
  "version": "0.1.0",
  "description": "Core object model, strings, containers, events, timers, application loop.",
  "dependencies": [],
  "platforms": ["linux", "macos", "windows", "headless"],
  "link": {
    "linux": ["-lm"],
    "macos": [],
    "windows": []
  },
  "include": "include/utpli.inc",
  "owners": ["utcore"],
  "generated": [
    "include/utcore_ids.inc",
    "include/utcore_api.inc",
    "include/utcore_types.inc",
    "src/utcore/gen_utcore_meta.pli"
  ],
  "spec": "specs/utcore.json"
}
```

This is a **metadata excerpt**, not a complete spec: `types`, `procedures`, `signals`,
`properties`, and `constants` are omitted for brevity. A real spec must include them (even if
empty).

- `link` lists platform libraries for the build driver; no GUI toolkit libraries.
- `generated` is the authoritative list of files the generator owns for this module. CI
  compares exactly these files (plus the global slot pool) against regenerated output.
- `spec` is informational; the build driver discovers specs by path.

### 3.9 PAL spec

`specs/pal.json` describes the PL/I-side PAL API. It is a normal module spec with:

- `module: "pal"`;
- no dependencies; PAL types are standalone and do not depend on `utcore`;
- procedures: `PAL_INIT`, `PAL_CREATE_WINDOW`, `PAL_SHOW_WINDOW`, `PAL_HIDE_WINDOW`,
  `PAL_SET_TITLE`, `PAL_PRESENT`, `PAL_POLL_EVENT`, `PAL_WAIT_EVENT`, `PAL_NOW_MS`,
  `PAL_QUIT`, `PAL_DESTROY_WINDOW`, `PAL_TEXT_MEASURE`, `PAL_TEXT_DRAW`;
- events: `UEVENT_*`;
- constants: `UPAL_*` flags (window flags, present flags);
- tests: `t_pal_*` run on the headless backend.

**Naming exception:** PAL procedures keep the documented `PAL_*` prefix (§3.9), not the
public `U*` prefix. Appendix A therefore permits `^(U|PAL)[A-Za-z0-9_]+$` for `procedure.name`,
and lint rule L021 applies the exception only to the `pal` module. PAL constants and events
still use `U*` / `UEVENT_*`.

Backend-specific C shims are **not** in the PAL spec. Their C headers live in
`platform/<os>/` and are audited separately. The shim ABI is private; the public contract is
the PL/I PAL procedures.

### 3.10 Schema summary

The full JSON Schema is in **Appendix A**. Key rules:

- The module object requires `schemaVersion`, `module`, `version`, `description`, `types`,
  `procedures`, `signals`, `properties`, and `constants`. `events` is optional.
- `additionalProperties: false` at every level: unknown fields are errors, not silently
  ignored. This prevents typos from producing plausible-but-wrong output.
- Every public procedure requires at least one test.
- Handle types require `tag`; value types require `fields`; enum types require `values`.
- Deprecated procedures require a `deprecated` object with `since` and `replacement`.
- The schema is versioned; the generator supports the current version and one previous
  version during migrations.

### 3.11 Example specs

**`specs/utcore.json` (excerpt)**

```json
{
  "schemaVersion": 1,
  "module": "utcore",
  "version": "0.1.0",
  "description": "Core object model, strings, containers, events, timers, application loop.",
  "dependencies": [],
  "platforms": ["linux", "macos", "windows", "headless"],
  "types": [
    {
      "name": "UObject",
      "kind": "handle",
      "tag": 1,
      "destructor": "UObject_Delete",
      "parentOwned": true,
      "description": "Base object header."
    },
    {
      "name": "UString",
      "kind": "handle",
      "tag": 2,
      "destructor": "UString_Delete",
      "parentOwned": false,
      "description": "UTF-8 string handle."
    },
    {
      "name": "UPoint",
      "kind": "value",
      "fields": [
        { "name": "x", "type": "int32" },
        { "name": "y", "type": "int32" }
      ],
      "description": "Integer 2D point."
    }
  ],
  "procedures": [
    {
      "name": "UObject_New",
      "summary": "Create a UObject.",
      "params": [
        { "name": "parent", "type": "UObject*", "nullable": true, "ownership": "borrowed" }
      ],
      "returns": { "type": "UObject*", "nullable": true, "ownership": "owned" },
      "errors": [{ "code": "UErr_Out_Of_Memory" }],
      "thread": "gui",
      "platforms": ["linux", "macos", "windows", "headless"],
      "since": "0.1.0",
      "stability": "stable",
      "semantics": "Allocates a UObject. If parent is non-null, appends it to parent's child list; the parent owns it. On allocation failure, returns NULL() and sets UErr_Out_Of_Memory.",
      "tests": ["t_utcore_uobject_new"]
    },
    {
      "name": "UObject_Delete",
      "summary": "Delete an object and its children.",
      "params": [
        { "name": "object", "type": "UObject*", "nullable": true, "ownership": "transferred" }
      ],
      "returns": { "type": "void" },
      "thread": "gui",
      "platforms": ["linux", "macos", "windows", "headless"],
      "since": "0.1.0",
      "stability": "stable",
      "semantics": "NULL() is a no-op. Otherwise cancels queued sends and deletes children, emits destroyed once, disconnects inbound and outbound connections, detaches from the parent, unregisters the object, frees owned properties, and frees the block.",
      "tests": ["t_utcore_uobject_delete"]
    },
    {
      "name": "UObject_Tag",
      "summary": "Return the object's type tag.",
      "params": [
        { "name": "object", "type": "UObject*", "nullable": false, "ownership": "borrowed" }
      ],
      "returns": { "type": "int32" },
      "thread": "gui",
      "platforms": ["linux", "macos", "windows", "headless"],
      "since": "0.1.0",
      "stability": "stable",
      "semantics": "Returns UObj_Tag_Object for a UObject; widget tags for subclasses. Returns 0 if object is NULL().",
      "tests": ["t_utcore_uobject_tag"]
    },
    {
      "name": "UObject_Connect",
      "summary": "Connect a signal to a callback.",
      "params": [
        { "name": "sender", "type": "UObject*", "nullable": false, "ownership": "borrowed" },
        { "name": "signal_id", "type": "int32" },
        { "name": "receiver", "type": "UObject*", "nullable": false, "ownership": "borrowed" },
        { "name": "callback", "type": "callback:USLOT" }
      ],
      "returns": { "type": "int32" },
      "errors": [{ "code": "UErr_No_Slot" }],
      "thread": "gui",
      "platforms": ["linux", "macos", "windows", "headless"],
      "since": "0.1.0",
      "stability": "stable",
      "semantics": "Allocates a slot, stores callback, prepends a connection node to sender. The callback ABI is ENTRY(receiver, sender, args). Returns UErr_None or UErr_No_Slot.",
      "tests": ["t_utcore_uobject_connect"]
    },
    {
      "name": "UString_From_Utf8",
      "summary": "Create a string from UTF-8 bytes.",
      "params": [
        { "name": "text", "type": "string", "ownership": "borrowed" }
      ],
      "returns": { "type": "UString*", "nullable": true, "ownership": "owned" },
      "errors": [{ "code": "UErr_Out_Of_Memory" }],
      "thread": "any",
      "platforms": ["linux", "macos", "windows", "headless"],
      "since": "0.1.0",
      "stability": "stable",
      "semantics": "Copies the bytes, including embedded NULs; UString_Length returns the byte count. Returns NULL() on allocation failure. Delete with UString_Delete.",
      "tests": ["t_utcore_qstring_from_utf8"]
    }
  ],
  "signals": [
    {
      "name": "destroyed",
      "owner": "UObject",
      "id": 1,
      "params": [{ "name": "object", "type": "UObject*", "ownership": "borrowed" }],
      "argsStruct": "UOBJECT_DESTROYED_ARGS",
      "emit": "direct",
      "since": "0.1.0"
    }
  ],
  "properties": [
    {
      "name": "objectName",
      "owner": "UObject",
      "type": "string",
      "getter": "UObject_Object_Name",
      "setter": "UObject_Set_Object_Name",
      "notify": null,
      "default": "",
      "readOnly": false,
      "since": "0.1.0"
    }
  ],
  "constants": [
    { "name": "UErr_None", "type": "int32", "value": 0 },
    { "name": "UErr_Out_Of_Memory", "type": "int32", "value": -1 },
    { "name": "UErr_Invalid_Argument", "type": "int32", "value": -3 },
    { "name": "UErr_No_Slot", "type": "int32", "value": -4 },
    { "name": "UObj_Tag_Object", "type": "int32", "value": 1 },
    { "name": "UObj_Tag_String", "type": "int32", "value": 2 }
  ]
}
```

> This `utcore` excerpt omits some procedures (`UObject_Emit`, the `objectName` accessors,
> `UString_Delete`, `UString_Length`, `UString_Copy_To`) and the full error/tag constant set.
> A real spec includes them; the excerpt is sized to show the schema, not to lint clean.

**`specs/utwidgets.json` (excerpt)**

```json
{
  "schemaVersion": 1,
  "module": "utwidgets",
  "version": "0.1.0",
  "description": "Widgets, layouts, menus, and dialogs.",
  "dependencies": ["utcore", "utgui"],
  "platforms": ["linux", "macos", "windows", "headless"],
  "types": [
    {
      "name": "UWidget",
      "kind": "handle",
      "tag": 10,
      "destructor": "UWidget_Delete",
      "parentOwned": true,
      "description": "Base widget; top-level when parent is NULL()."
    },
    {
      "name": "UPushButton",
      "kind": "handle",
      "tag": 11,
      "destructor": "UWidget_Delete",
      "parentOwned": true,
      "description": "Push button."
    }
  ],
  "procedures": [
    {
      "name": "UWidget_New",
      "summary": "Create a widget.",
      "params": [
        { "name": "parent", "type": "UWidget*", "nullable": true, "ownership": "borrowed" }
      ],
      "returns": { "type": "UWidget*", "nullable": true, "ownership": "owned" },
      "errors": [{ "code": "UErr_Out_Of_Memory" }],
      "thread": "gui",
      "platforms": ["linux", "macos", "windows", "headless"],
      "since": "0.1.0",
      "stability": "stable",
      "semantics": "Creates a widget. If parent is null, it is a top-level window; otherwise it is a child and is clipped to the parent. On allocation failure, returns NULL() and sets UErr_Out_Of_Memory.",
      "tests": ["t_utwidgets_qwidget_new"]
    },
    {
      "name": "UWidget_Show",
      "summary": "Show a widget.",
      "params": [
        { "name": "widget", "type": "UWidget*", "nullable": false, "ownership": "borrowed" }
      ],
      "returns": { "type": "void" },
      "thread": "gui",
      "platforms": ["linux", "macos", "windows", "headless"],
      "since": "0.1.0",
      "stability": "stable",
      "semantics": "Marks the widget visible. If it has no parent, creates the PAL window on first show.",
      "tests": ["t_utwidgets_qwidget_show"]
    },
    {
      "name": "UWidget_Delete",
      "summary": "Delete a widget and its children.",
      "params": [
        { "name": "widget", "type": "UWidget*", "nullable": false, "ownership": "transferred" }
      ],
      "returns": { "type": "void" },
      "thread": "gui",
      "platforms": ["linux", "macos", "windows", "headless"],
      "since": "0.1.0",
      "stability": "stable",
      "semantics": "Deletes children, disconnects signals, destroys the PAL window if top-level, and frees the widget. NULL() is rejected (assert in debug, no-op in release).",
      "tests": ["t_utwidgets_qwidget_delete"]
    },
    {
      "name": "UPushButton_New",
      "summary": "Create a push button.",
      "params": [
        { "name": "parent", "type": "UWidget*", "nullable": true, "ownership": "borrowed" }
      ],
      "returns": { "type": "UPushButton*", "nullable": true, "ownership": "owned" },
      "errors": [{ "code": "UErr_Out_Of_Memory" }],
      "thread": "gui",
      "platforms": ["linux", "macos", "windows", "headless"],
      "since": "0.1.0",
      "stability": "stable",
      "semantics": "Creates a push button with an empty label and unchecked state. On allocation failure, returns NULL() and sets UErr_Out_Of_Memory.",
      "tests": ["t_utwidgets_qpushbutton_new"]
    },
    {
      "name": "UPushButton_Set_Text",
      "summary": "Set the button label.",
      "params": [
        { "name": "button", "type": "UPushButton*", "nullable": false, "ownership": "borrowed" },
        { "name": "text", "type": "string" }
      ],
      "returns": { "type": "int32" },
      "thread": "gui",
      "platforms": ["linux", "macos", "windows", "headless"],
      "since": "0.1.0",
      "stability": "stable",
      "semantics": "Copies the UTF-8 text; emits UPushButton_Sig_Text_Changed after the change.",
      "tests": ["t_utwidgets_qpushbutton_set_text"]
    },
    {
      "name": "UPushButton_Text",
      "summary": "Return the button label.",
      "params": [
        { "name": "button", "type": "UPushButton*", "nullable": false, "ownership": "borrowed" }
      ],
      "returns": { "type": "string", "ownership": "borrowed" },
      "thread": "gui",
      "platforms": ["linux", "macos", "windows", "headless"],
      "since": "0.1.0",
      "stability": "stable",
      "semantics": "Returns a borrowed UTF-8 view valid until the next UPushButton_Set_Text on this button. The caller must copy it to retain it.",
      "tests": ["t_utwidgets_qpushbutton_text"]
    }
  ],
  "signals": [
    {
      "name": "clicked",
      "owner": "UPushButton",
      "id": 1,
      "params": [{ "name": "checked", "type": "bool" }],
      "argsStruct": "UPUSHBUTTON_CLICKED_ARGS",
      "emit": "direct",
      "since": "0.1.0"
    },
    {
      "name": "textChanged",
      "owner": "UPushButton",
      "id": 2,
      "params": [],
      "argsStruct": "UPUSHBUTTON_TEXT_CHANGED_ARGS",
      "emit": "direct",
      "since": "0.1.0"
    }
  ],
  "properties": [
    {
      "name": "text",
      "owner": "UPushButton",
      "type": "string",
      "getter": "UPushButton_Text",
      "setter": "UPushButton_Set_Text",
      "notify": "textChanged",
      "default": "",
      "readOnly": false,
      "since": "0.1.0"
    }
  ],
  "constants": []
}
```

> Note: signal constants are **generated** from the `signals` array. Do not also list them in
> `constants`; the linter rejects a constant whose name collides with a generated signal
> constant (L011/L030). The excerpt uses an empty `constants` array because its error/tag
> constants come from `utcore`.

### 3.12 Spec lint rules

`utpligen lint` enforces these rules. Each diagnostic includes the rule ID, spec path, JSON
pointer, and a one-line fix.

| Rule | Check | Fix |
|---|---|---|
| L001 | Schema validates (Appendix A). | Correct the field/type. |
| L002 | `module` matches file name and `src/<module>/` exists. | Rename the file/module. |
| L003 | `version` and `since` are semver. | Use `MAJOR.MINOR.PATCH`. |
| L004 | Type names unique. | Rename. |
| L005 | Procedure names unique. | Rename. |
| L006 | Signal `owner+name` and `owner+id` unique. | Change the name/ID. |
| L007 | Property `owner+name` unique. | Rename. |
| L008 | Every type reference resolves (builtin, handle, value, enum, callback). | Add the type or fix the reference. |
| L009 | Handle types have `tag` and `destructor`; tags unique per module. | Add/fix. |
| L010 | Value types have `fields`; field types resolve; no `string` fields. | Fix fields. |
| L011 | Enum values/names unique; constants don't collide with generated names. | Rename. |
| L012 | Every public procedure has ≥1 test; each listed test file exists. | Add `tests/t_...pli`. |
| L013 | Property getter exists; setter exists unless `readOnly`; `notify` signal exists. | Add/fix procedures/signals. |
| L014 | Signal owner exists; `argsStruct` is unique and matches `U<OWNER>_<NAME>_ARGS`. | Fix. |
| L015 | Dependencies exist in `specs/` and are acyclic. | Fix the graph. |
| L016 | `platforms` non-empty and subset of `linux|macos|windows|headless`. | Fix. |
| L019 | No forbidden tokens in source: `PTR`, `OPTIONS(ASM)`, `ENTRY('`, runtime `%DECLARE`/`%ACTIVATE`. | Use `POINTER`, `LINKAGE(SYSTEM)`, `EXTERNAL('`, package-scope `INITIAL` or local `VALUE`. |
| L021 | Public procedure/constant names match `^(U|PAL)[A-Za-z0-9_]+$`, with the uppercase `PAL_*` exception only in `pal.json`; signals/properties are lower camel. | Rename. |
| L022 | `stability: deprecated` requires `deprecated.since` and `replacement`. | Add. |
| L023 | No value-type params/returns in v1 public procedures. | Use out-params or handles. |
| L024 | `errors[].code` exists as a constant in the module or a dependency. | Add the constant. |
| L025 | Constant names unique; values fit the declared type. | Fix. |
| L026 | `emit` is `direct` or `queued`. | Choose the supported delivery mode. |
| L027 | Property type is supported (`int32`, `int64`, `bool`, `float64`, `string`, handle). | Fix. |
| L028 | Every `examples[]` path exists. Example compilation is a separate `build.py --examples` CI stage. | Add/fix the example. |
| L029 | Platform-specific procedures list platforms; `headless` is allowed for tests. | Fix. |
| L030 | No duplicate generated symbol across modules (global namespace). | Rename. |
| L031 | A `_New` handle constructor that declares `UErr_Out_Of_Memory` has `returns.nullable: true` and documents `NULL()` on failure. | Set `nullable: true`; update semantics/tests. |
| L032 | `void` procedures do not declare recoverable `errors` (warn; use `int32` or document fatal conditions). | Change the return type or remove the error. |
| L033 | Generated constants from `<module>_ids.inc` are never assigned in hand-written source (best-effort scan). | Use a local variable; generated constants are read-only by convention. |
| L034 | Public handle/value type names match `^U[A-Za-z0-9_]+$` (`PAL_*` only in `pal.json`); value-type fields lower camel. | Rename the type or field. |

L017, L018, and L020 are design/drift identifiers from the original checklist, not
diagnostics emitted by the current linter. Aggregate `ENTRY` and callback-design
checks belong to `tools/audit.py --gate`; generated headers and manifest hashes
belong to `utpligen check`. Do not describe those stages as `utpligen lint` rules.

## 4. Code generator (`tools/utpligen`)

### 4.1 Responsibilities

The generator:

1. Loads and validates every spec against the schema.
2. Runs semantic lint (L001–L034).
3. Builds a symbol table (modules, types, procedures, signals, properties, constants).
4. Emits generated files deterministically.
5. Emits API documentation.
6. Writes a manifest with the spec hash, generator version, and per-file SHA-256.
7. Never edits hand-written files; writes only under `--out` (it reads specs and templates).

It does **not** generate procedure bodies, widget behavior, layout algorithms, painting code,
tests, or C shims.

### 4.2 CLI

```bash
# Validate specs only
python3 tools/utpligen.py lint --specs specs

# Generate into the repo (normal developer flow)
python3 tools/utpligen.py generate --specs specs --out .

# Generate into a temp tree and compare only manifest files (CI)
python3 tools/utpligen.py check --specs specs --out build/gen-check

# Generate API docs
python3 tools/utpligen.py docs --specs specs --out docs/api

# Inspect one procedure/signal/property (agent-friendly)
python3 tools/utpligen.py inspect --specs specs/utcore.json --procedure UObject_New
python3 tools/utpligen.py inspect --specs specs/utwidgets.json --signal UPushButton.clicked

# Print the symbol table as JSON (for tooling)
python3 tools/utpligen.py symbols --specs specs --format json
```

Exit codes: `0` success; `1` validation/lint error; `2` generation error; `3` drift detected.

`check` must not modify the working tree. It writes to `--out`, reads the committed manifest,
and compares the listed files byte-for-byte. It ignores files not owned by the generator.

### 4.3 Outputs

| File | Contents | Consumers |
|---|---|---|
| `include/<module>_ids.inc` | package-scope `INITIAL` constants: signal IDs, error codes, tags, enum values, PAL flags | all callers |
| `include/<module>_api.inc` | `DCL <PROC> ENTRY(...) ... EXTERNAL;` for public procedures | callers only (never the implementing module) |
| `include/<module>_types.inc` | value-type templates and signal-args templates | callers, implementations |
| `src/<module>/gen_<module>_meta.pli` | introspection: procedure/signal/property names, kinds, IDs | `spec_inspector`, docs tests |
| `src/utcore/gen_utslots.pli` | global scalar slot pool + `USLOT_ALLOC/FREE/SET/INVOKE` | utcore and all signal users |
| `docs/api/<module>.md` | module API reference | humans, agents |
| `docs/api/index.md` | module index | humans |
| `build/gen_manifest.json` | spec hashes + file hashes | CI, packaging |

**Generated file ownership**

- `<module>_ids.inc` is safe to include anywhere.
- `<module>_api.inc` declares procedures `EXTERNAL`. **Do not include it in the module
  that defines those procedures** — the compiler rejects a procedure that is both declared
  `EXTERNAL` and defined in the same block (verified; see `PLAN.md` §4.1). Callers include it
  at package scope or inside the calling procedure.
- `<module>_types.inc` contains templates only (no `BASED` locator). Callbacks overlay
  them locally with `DCL 1 A BASED(ARGS) LIKE <TEMPLATE>;`.
- `gen_utslots.pli` is global and generated once, not per module. It exports a fixed
  `USLOT_MAX` (default 256); increase it in `specs/utcore.json` under a generator setting or a
  dedicated `specs/slots.json` if needed.

### 4.4 Determinism rules

1. Sort modules by name; types/procedures/signals/properties/constants by name; signals also
   by ID; enum values by value then name.
2. Emit LF line endings, UTF-8, two-space indentation, no tabs.
3. No timestamps, usernames, hostnames, absolute paths, or random IDs.
4. The header contains the spec SHA-256 and generator SHA-256, both stable.
5. The manifest lists files in sorted order with SHA-256.
6. Re-running the generator on unchanged inputs produces byte-identical output.
7. JSON is parsed with duplicate-key detection; duplicate keys are an error.
8. Floats in specs are avoided for constants; use integers or strings.

### 4.5 Naming rules

| Artifact | Pattern | Example |
|---|---|---|
| Signal constant | `<Owner>_Sig_<Pascal_Snake>` | `UPushButton_Sig_Clicked` |
| Signal args template | `<OWNER>_<UPPER_SNAKE>_ARGS` | `UPUSHBUTTON_CLICKED_ARGS` |
| Type tag | `UObj_Tag_<TypeName>` | `UObj_Tag_Widget` |
| Error | `UErr_<Pascal_Snake>` | `UErr_No_Slot` |
| Event | `UEVENT_<UPPER_SNAKE>` (unchanged PAL convention) | `UEVENT_PAINT` |
| Enum constant | `U<Enum>_<Value>` | `UHeader_Horizontal` |
| Generated header | `<module>_<kind>.inc` | `utcore_ids.inc` |
| Meta procedure | `U<MODULE>_<KIND>_<VERB>` | `UTCORE_PROC_NAME` |

Collisions across modules are lint errors (L030). If a collision is intentional (e.g., a
re-export), document it in the spec and use an alias procedure rather than duplicate symbols.

### 4.6 Bootstrap order

1. `specs/spec.schema.json` (hand-written, versioned).
2. `tools/utpligen.py` + generator tests.
3. `specs/pal.json` → PAL constants/events/API.
4. `specs/utcore.json` → IDs/types/API/slots/meta.
5. `specs/utgui.json`, `specs/utwidgets.json`, … in dependency order.

The generator is Python and does not depend on utcore, so there is no chicken-and-egg
problem in v1. Self-hosting in PL/I is a v2 goal and must preserve the same spec/output
contract.

### 4.7 What is *not* generated

- `.pli` procedure bodies (including constructors, destructors, setters, emitters).
- Widget paint/layout/event logic.
- Tests (the spec lists them; humans/agents write them).
- C/Objective-C shims and Wayland protocol stubs (`wayland-scanner` generates those).
- Build files, package manifests (hand-written; the generator may validate them in v2).

### 4.8 Extending the generator

1. Add a template under `tools/utpli/templates/`.
2. Add a golden test: `tests/generator/<case>/spec.json` + expected output.
3. Update the schema if the spec gains a field; bump `schemaVersion` for breaking changes.
4. Update `docs/design/generator.md` and the manifest version.
5. Run `python3 tools/utpligen.py check --specs specs` and `ci/check.sh`.

Generator changes are reviewed like compiler changes: deterministic output, golden tests, and
no unrelated diffs.

### 4.9 Generated examples (valid PL/I)

**`include/utcore_ids.inc`**

```pli
 /* GENERATED by utpligen 0.1.0 from specs/utcore.json
   spec-sha256: <hash>  generator-sha256: <hash>
   DO NOT EDIT. */

 dcl UObj_Tag_Object fixed bin(31) initial(1);
 dcl UObj_Tag_String fixed bin(31) initial(2);
 dcl UObject_Sig_Destroyed fixed bin(31) initial(1);
 dcl UErr_None fixed bin(31) initial(0);
 dcl UErr_Out_Of_Memory fixed bin(31) initial(-1);
 dcl UErr_Invalid_Argument fixed bin(31) initial(-3);
 dcl UErr_No_Slot fixed bin(31) initial(-4);
```

Generated IDs use `INITIAL` because the compiler rejects `VALUE` on package-scope static
storage (P37). They are read-only by convention; lint rule L033 rejects assignments to them.

**`include/utcore_types.inc`**

```pli
 /* GENERATED — do not edit. */
 dcl 1 UPoint,
    2 x fixed bin(31),
    2 y fixed bin(31);

 dcl 1 UOBJECT_DESTROYED_ARGS,
    2 object pointer;
```

**`include/utcore_api.inc`**

```pli
 /* GENERATED — callers only; do not include in utcore itself. */
 dcl UObject_New entry(pointer) returns(pointer) external;
 dcl UObject_Delete entry(pointer) external;
 dcl UObject_Tag entry(pointer) returns(fixed bin(31)) external;
 dcl UObject_Connect entry(pointer, fixed bin(31), pointer,
                          entry(pointer, pointer, pointer)
            variable)
    returns(fixed bin(31)) external;
 dcl UObject_Emit entry(pointer, fixed bin(31), pointer)
   external;
 dcl UString_From_Utf8 entry(char(*) varying) returns(pointer)
   external;
 dcl UString_Delete entry(pointer) external;
 dcl UString_Length entry(pointer) returns(fixed bin(31))
   external;
 dcl UString_Copy_To entry(pointer, char(*) varying) external;
```

**`src/utcore/gen_utslots.pli`** (excerpt; the generator emits all `USLOT_MAX` slots)

```pli
 /* GENERATED — do not edit. */
 UTSLOTS: package exports(USLOT_ALLOC, USLOT_FREE, USLOT_SET,
   USLOT_INVOKE);

  dcl USLOT_USED(256) fixed bin(31) static initial((256)0);

  dcl USLOT_001 entry(pointer, pointer, pointer) variable;
  dcl USLOT_002 entry(pointer, pointer, pointer) variable;
 /* ... USLOT_256 ... */

  USLOT_ALLOC: procedure() returns(fixed bin(31));
    dcl i fixed bin(31);
    do i = 1 to 256;
      if USLOT_USED(i) = 0 then do;
        USLOT_USED(i) = 1;
        return(i);
      end;
    end;
    return(0);
  end USLOT_ALLOC;

  USLOT_FREE: procedure(n);
    dcl n fixed bin(31);
    if n >= 1 & n <= 256 then USLOT_USED(n) = 0;
  end USLOT_FREE;

  USLOT_SET: procedure(n, cb);
    dcl n fixed bin(31);
    dcl cb entry(pointer, pointer, pointer) variable;
    select(n);
      when(1) USLOT_001 = cb;
      when(2) USLOT_002 = cb;
 /* ... */
    end;
  end USLOT_SET;

  USLOT_INVOKE: procedure(n, receiver, sender, args);
    dcl n fixed bin(31);
    dcl receiver pointer;
    dcl sender pointer;
    dcl args pointer;
    select(n);
      when(1) call USLOT_001(receiver, sender, args);
      when(2) call USLOT_002(receiver, sender, args);
 /* ... */
      otherwise return;
    end;
  end USLOT_INVOKE;

 end UTSLOTS;
```

**`src/utcore/gen_utcore_meta.pli`** (introspection without a JSON parser)

```pli
 /* GENERATED — do not edit. */
 UTCORE_META: package exports(UTCORE_PROC_COUNT,
   UTCORE_PROC_NAME);

  UTCORE_PROC_COUNT: procedure() returns(fixed bin(31));
    return(76); /* Generated count; changes with the spec. */
  end UTCORE_PROC_COUNT;

  UTCORE_PROC_NAME: procedure(i) returns(char(*) varying);
    dcl i fixed bin(31);
    select(i);
      when(1) return('UApplication_Delete');
      when(2) return('UApplication_Exec');
 /* ... alphabetically sorted public names ... */
      when(26) return('UObject_Connect');
      when(27) return('UObject_Delete');
 /* ... */
      otherwise return('');
    end;
  end UTCORE_PROC_NAME;

 end UTCORE_META;
```

This table is what `examples/spec_inspector.pli` prints. It avoids implementing a JSON parser
in PL/I for v1.

## 5. Validation and drift checking

### 5.1 The gate pipeline

`ci/check.sh` is the executable source of truth for gate order; §8.1 summarizes its stages.
It covers spec lint, generated and documentation drift, documentation validation, packaging,
package-manager operations, lowercase keywords, self-hosting parity, forbidden constructs,
the design audit, five backend syntax checks, headless tests, and example builds. Every stage
is blocking. Real-display smoke tests, coverage, and scheduled stress runs are separate
release/follow-up work, not steps silently skipped by this script.

### 5.2 Drift and the manifest

`build/gen_manifest.json`:

```json
{
  "generator": "utpligen 0.1.0",
  "schemaVersion": 1,
  "specs": {
    "utcore": "sha256:4f1c...",
    "pal": "sha256:9ab2..."
  },
  "files": {
    "include/utcore_ids.inc": "sha256:...",
    "include/utcore_api.inc": "sha256:...",
    "include/utcore_types.inc": "sha256:...",
    "src/utcore/gen_utcore_meta.pli": "sha256:...",
    "src/utcore/gen_utslots.pli": "sha256:..."
  }
}
```

`utpligen check`:

1. Regenerates into `--out`.
2. Reads the committed manifest (or regenerates it).
3. Compares only the listed files.
4. Reports `DRIFT <file>: expected <hash>, found <hash>` for each mismatch.
5. Fails with exit code 3 if any file is missing, extra, or different.

Do not compare the whole tree; hand-written files are not generated and must not be diffed
against generator output.

### 5.3 Semantic lint highlights

The lint rules in §3.12 are not just schema checks. The most important semantic checks:

- **L012 test coverage:** a stable public procedure without a test is a design smell. Add the
  test before implementation (test-first). Experimental items still need at least one smoke
  test (the schema requires `tests`); use an issue to track the remaining coverage before the
  item becomes stable.
- **L013 property coherence:** a property whose getter/setter/notify don't exist is broken
  documentation. The linter resolves names in the symbol table, not by grepping.
- **L015 dependency cycles:** a cycle makes build order undefined. The linter builds a graph
  and reports the cycle path.
- **L019 forbidden constructs:** this catches the exact compiler limitations from `PLAN.md`
  §2.3. L018 is an old checklist identifier, not a current lint diagnostic.
- **L023 value-type params:** v1 public `ENTRY` declarations cannot express a `LIKE` parameter
  portably. Use out-params or a handle; the docs can still describe the value type.
- **L030 global symbol collisions:** PL/I has a flat external namespace; two modules exporting
  `UThing_New` under different module prefixes would collide. Keep the type prefix unique.
- **L031 allocation nullability:** constructors declaring `UErr_Out_Of_Memory` must have a
  nullable return whose description documents `NULL()`.
- **L033 generated-constant writes:** package-scope generated constants use `INITIAL` because
  the compiler rejects `VALUE` on static storage. The scan rejects assignments to names
  declared in `<module>_ids.inc`; use a local variable if a mutable copy is needed.

### 5.4 Definition and symbol checks

The checks have distinct owners:

- `utpligen lint` resolves spec references and checks that declared tests and examples exist.
- `utpligen check` compares generated files and the manifest; it does not scan hand-written
  definitions or compile examples.
- `tools/audit.py --gate` performs source/design parity, forbidden-construct, and test-naming
  checks. Its report identifies missing public definitions and unexpected source exports.
- `tools/build.py --target host --backend headless --config debug --examples` compiles every
  example. `tools/check_docs.py` separately checks examples copied into documentation.

A public implementation must be traceable to a spec entry and a real test; a green generator
run alone is not evidence that the implementation exists or behaves correctly.

### 5.5 Docs drift

Docs are generated from the same spec. `utpligen docs` writes:

- `docs/api/<module>.md` — module page.
- `docs/api/index.md` — module list.
- `docs/api/types.md` — shared value/handle types.
- `docs/api/signals.md` — signal catalog.

CI compares these files byte-for-byte. A doc change without a spec change is impossible; a
spec change without regenerated docs fails.

### 5.6 Spec version migration

- `schemaVersion` is an integer. The generator supports the current version and one previous
  version.
- A breaking schema change requires:
  1. a new `schemaVersion`;
  2. a migration script `tools/migrate_spec_vN_to_vM.py`;
  3. a migration note in `docs/design/spec-migrations.md`;
  4. regenerated specs and docs in the same PR.
- The generator refuses unknown versions with a clear error and a link to the migration guide.

## 6. Documentation generation

### 6.1 Templates

| Page | Contents |
|---|---|
| Module page | Description, platform badges, dependency list, types, procedures, signals, properties, constants, examples. |
| Procedure section | Signature, summary, semantics, params table, returns (type, nullability, ownership), errors, thread, platforms, since/stability, tests, examples. |
| Type section | Kind, tag/destructor (handles), fields (values), values (enums), ownership notes. |
| Signal section | Owner, ID, generated constant, args template, params, emit mode, since. |
| Property section | Owner, type, getter/setter, notify, default, readOnly, since. |
| Index | Modules sorted by dependency order, then name. |

### 6.2 Anchors and cross-links

- Procedure anchor: `#UObject_New` (lowercase name).
- Type anchor: `#uobject`, `#upoint`.
- Signal anchor: `#upushbutton-clicked`.
- Property anchor: `#upushbutton-text`.
- Cross-links: parameter/return types link to their type section; property notify links to the
  signal; error codes link to the constants table.
- Stability badge: `stable`, `experimental`, `deprecated`.
- Platform badge: `linux`, `macos`, `windows`, `headless`.

### 6.3 Example output

````markdown
### UObject_New

```pli
 dcl UObject_New entry(pointer) returns(pointer) external;
```

Create a UObject.

**Semantics.** Allocates a UObject. If `parent` is non-null, appends it to the parent's child
list; the parent owns it. On allocation failure, sets `UErr_Out_Of_Memory` and returns `NULL()`.

| Parameter | Type | Null | Ownership | Description |
|---|---|---|---|---|
| `parent` | `UObject*` | yes | borrowed | Parent object, or `NULL()` for a root. |

**Returns.** `UObject*` (owned; nullable, `NULL()` on allocation failure). Delete a non-null
result with `UObject_Delete`.

**Errors.** `UErr_Out_Of_Memory`.

**Thread.** GUI. **Platforms.** Linux, macOS, Windows, headless. **Since.** 0.1.0. **Stability.** stable.

**Tests.** `t_utcore_uobject_new`. **Examples.** `examples/uobject_basic.pli`.
````

### 6.4 No timestamps

Generated docs must not contain generation dates, hostnames, or absolute paths. If a date is
required for a release note, it is hand-written in `CHANGELOG.md`, not generated.

### 6.5 Documentation checks

Run `python3 tools/check_docs.py` after generating documentation. It checks fences,
JSON syntax, schema validation for complete spec objects, structural comparison of
the embedded schema with `specs/spec.schema.json`, local links and anchors, and
complete PL/I program syntax. `<!-- ut-example: run -->` marks a noninteractive
program for headless execution; nonzero status or `FAIL` output is an error. A
`<!-- ut-example-source: examples/name.pli -->` marker compares the copied block
with its source, ignoring the source's leading comments and PL/I margin.

The only external-link exemption is the documented compiler-repository material
in `docs/programming.md`. Other missing files and anchors fail the check.

## 7. Testing strategy for AI

### 7.1 Test taxonomy

| Type | Location | Proves |
|---|---|---|
| Unit | `tests/t_<module>_<procedure>.pli` | One public procedure matches its spec. |
| Contract | `tests/t_<module>_contract.pli` | Handle validation, error codes, ownership, nullability. |
| Integration | `tests/t_integration_*.pli` | Widgets + layouts + painting + events. |
| Golden image | `tests/golden/*.ppm` | Raster output matches a reference. |
| Stress/leak | `tests/t_stress_*.pli` | No leaks, no drift, bounded time. |
| Platform | `tests/platform/*` | Real backend smoke tests (manual/CI). |
| Generator | `tests/generator/<case>/` | Spec → generated output is stable. |

### 7.2 Test file convention

- Every test is a `PROCEDURE OPTIONS(MAIN)` named `T_<MODULE>_<PROCEDURE>` in upper snake
  case (PL/I labels are case-insensitive; the file name is lower case).
- On success it prints exactly `PASS <test-name>` and returns normally.
- On failure it prints `FAIL <test-name>: <detail>` and executes `STOP`.
- The harness treats **any** `FAIL` line or a non-zero exit as failure, even if `STOP` exits
  with 0 on the platform.
- Tests are self-contained: no shared global state between test files, no wall-clock sleeps,
  no network unless the test is explicitly an integration test with a local server.
- GUI tests use the headless backend (`UTPLI_BACKEND=headless`) and a deterministic clock.
- A test may use `PAL_INJECT_EVENT` to script input; it must not depend on a real window.

### 7.3 Harness (`tools/run_tests.py`)

```bash
python3 tools/run_tests.py --backend headless
python3 tools/run_tests.py --backend headless --filter utcore
python3 tools/run_tests.py --backend headless --test t_utcore_uobject_new --verbose
python3 tools/run_tests.py --backend headless --keep   # keep build/tests artifacts
```

Behavior:

1. Discover `tests/t_*.pli` (and platform tests under `tests/platform/` when requested).
2. Read the specs to determine module dependencies and link objects.
3. Compile each test with `pli -I include` and link the required module objects plus the
   selected backend.
4. Run with a timeout (default 30 s) and a clean environment.
5. Check for a `PASS <name>` line and the absence of `FAIL`.
6. Print a summary: `PASS <n>`, `FAIL <n>`, `SKIP <n>`, elapsed time.
7. Exit non-zero if any test fails.
8. Write logs to `build/test-logs/<name>.log`; keep them on failure, delete on success unless
   `--keep`.

Parallelism: a worker pool (default `min(8, cpu_count)`) is allowed because tests are
independent. Output is buffered per test and printed in deterministic order. Concurrent
`pli` compiles are capped by `--compile-workers` (default 4 on Windows, `--workers`
elsewhere) so heavy parallel links do not exhaust host resources; a failed test compile is
retried once by default (`--compile-retries`). Compile-failure reports include both `pli`
stderr and stdout diagnostics.

### 7.4 What to test for every procedure

| Aspect | Test |
|---|---|
| Happy path | Valid inputs produce the documented result. |
| Nullability | `NULL()` where allowed returns the documented default/error; where forbidden returns `UErr_Invalid_Argument` (or asserts in debug). |
| Invalid handle | A wrong-tag handle is rejected; no crash. |
| Boundary values | 0, 1, max, max+1 for integers; empty string; maximum-length string. |
| Ownership | Owned results can be deleted; borrowed results are not deleted by the caller; deleting the owner invalidates borrowed values. |
| Errors | Every declared `UErr_*` is reachable and has the documented meaning. |
| Thread | `thread: "gui"` procedures are not called from worker tests; `thread: "any"` procedures are tested from two threads if the runtime supports it. |
| Reentrancy | Callbacks that call back into the API do not corrupt state (where `reentrant: true`). |
| Platforms | The test is skipped or adapted on platforms where the procedure is unavailable. |

### 7.5 Signals, properties, and lifetime

Every signal needs tests for:

- connect + emit + callback receives the expected args;
- multiple receivers, order is documented (v1: insertion order is not guaranteed; tests must
  not depend on it);
- disconnect before emit;
- self-disconnect during emit (the saved-next-pointer rule in `PLAN.md` §3.5);
- receiver deletion disconnects automatically;
- sender deletion disconnects automatically;
- slot exhaustion (`UErr_No_Slot`) and slot reuse after disconnect;
- args pointer is invalid after the callback returns (do not store it).

Every property needs tests for:

- default value after construction;
- getter returns the set value;
- setter copies (mutating the input string afterward does not change the property);
- `notify` fires after the change, not before;
- read-only properties reject the setter at the API level (no setter generated).

### 7.6 Determinism

- The headless clock is a monotonic counter advanced by the test, not wall-clock time.
- `PAL_WAIT_EVENT(timeout)` on headless returns immediately or advances the clock by the
  timeout; tests control it.
- Golden images are exact for raster primitives. Text goldens may allow a documented
  per-platform tolerance; prefer testing metrics and non-text pixels on CI.
- Random tests use a fixed seed recorded in the test output.

### 7.7 Coverage

- **Spec coverage is enforced:** every public procedure has at least one test listed in the
  spec and a test file on disk (L012).
- **Code coverage is not a v1 gate:** the compiler does not emit DWARF yet. When it does, add
  `llvm-cov` with a target (start at 70% lines for utcore, 50% for widgets).
- **Mutation/fuzz** is Phase 8: random event sequences, malformed UTF-8, huge strings, layout
  stress, and SQL/XML parsers.

### 7.8 Example test (valid PL/I)

```pli
 t_utcore_uobject_new: procedure options(main);
  dcl UObject_New entry(pointer) returns(pointer) external;
  dcl UObject_Delete entry(pointer) external;
  dcl UObject_Tag entry(pointer) returns(fixed bin(31)) external;
  dcl UObj_Tag_Object fixed bin(31) initial(1);
  dcl h pointer;

  on error begin;
    put skip list(
      'FAIL t_utcore_uobject_new: unexpected condition');
    stop;
  end;

  h = UObject_New(null());
  if h = null() then do;
    put skip list('FAIL t_utcore_uobject_new: null handle');
    stop;
  end;
  if UObject_Tag(h) ^= UObj_Tag_Object then do;
    put skip list('FAIL t_utcore_uobject_new: wrong tag');
    stop;
  end;
  call UObject_Delete(h);
  put skip list('PASS t_utcore_uobject_new');
 end t_utcore_uobject_new;
```

### 7.9 Golden images

- Binary PPM (P6) for simplicity; PL/I writes the header and pixel bytes.
- Store goldens in `tests/golden/<test>/<case>.ppm`.
- A test writes `build/test-output/<test>/<case>.ppm`; the harness compares bytes.
- On mismatch, keep the actual file and print a diff command; CI uploads the artifact.
- `--update-goldens` is a reserved harness option; automatic golden replacement is not yet
  implemented. Review and replace reference images deliberately, and keep golden updates
  separate from logic changes.

### 7.10 Stress and leak tests

- `t_stress_objects.pli`: 1,000 create/connect/emit/delete cycles; call `UMem_Stats` before
  and after and require object and byte counts to return to baseline.
- `t_stress_windows.pli`: 1,000 top-level create/show/hide/destroy cycles (headless).
- `t_stress_signals.pli`: 100,000 emits with 10 receivers; assert callback count and no slot
  leak.
- `t_stress_layout.pli`: 1,000 resize/activate cycles; assert stable geometry and no drift.
- Select them explicitly with `run_tests.py --stress`. The current merge gate also discovers
  them with the other `tests/t_*.pli` programs; no scheduled nightly workflow exists.

## 8. CI/CD

### 8.1 Local gate

`ci/check.sh` is the single command an agent runs before finishing. The script is
canonical; do not maintain a second copied version here. Its stages are:

1. spec lint, generated-source drift, and generated-docs drift;
2. documentation validation with `tools/check_docs.py`;
3. package manifests/checksums and package-manager resolve/install checks, including
   package/spec version mapping, registry agreement, and spec dependency coverage;
4. PL/I margin (2–72) and case-style enforcement;
5. self-hosted generator syntax and Python/PL/I output parity;
6. forbidden tokens and the design-guidelines audit;
7. syntax checks for headless, Wayland, Cocoa, Windows, and X11;
8. headless tests and example builds.

```bash
PLI_BIN=/path/to/pli ./ci/check.sh
```

Notes:

- The forbidden-token grep is intentionally blunt. False positives (e.g., a comment
  explaining why `PTR` is forbidden) must be reworded or annotated; the gate stays simple.
- `tools/build.py --check` runs `--fsyntax-only` on every source for the selected backend.
  It neither builds objects nor runs tests; object builds and example execution are separate steps.
- `tools/check_docs.py` validates documentation links, anchors, complete JSON spec blocks,
  complete-program syntax, copied examples, and explicitly marked headless programs.
- `ci/check_spec.sh` is the spec/generator/docs-drift subset, used by spec-only PRs.

### 8.2 GitHub Actions matrix

```yaml
name: ci
on:
  push:
  pull_request:

jobs:
  check:
    strategy:
      fail-fast: false
      matrix:
        os: [ubuntu-latest, macos-latest, windows-latest]
    runs-on: ${{ matrix.os }}
    timeout-minutes: 45
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
      - name: Install Ut tool deps
        run: python -m pip install -r tools/requirements.txt
      - name: Install/pin PL/I compiler
        run: ./ci/install-pli.sh
        env:
          PLI_VERSION: ${{ vars.PLI_VERSION }}
      - name: Check
        run: ./ci/check.sh
        env:
          PLI_BIN: pli
          UTPLI_BACKEND: headless
      - name: Upload failure artifacts
        if: failure()
        uses: actions/upload-artifact@v4
        with:
          name: failure-${{ matrix.os }}
          path: |
            build/test-logs/
            build/test-output/
            build/gen-check/
```

- Linux installs Wayland headers (`libwayland-dev`, `wayland-protocols`) for the Wayland
  shim build; the test job still uses the headless backend.
- macOS uses the Cocoa shim for a compile-only check and headless tests.
- Windows uses the Windows shim for a compile-only check and headless tests.
- Real-window smoke tests run on a self-hosted runner or manually; they are not required for
  every PR because headless CI runners have no display.

### 8.3 Gates

| Gate | Command | Blocks merge |
|---|---|---|
| Spec schema + lint | `utpligen lint` | yes |
| Generated drift | `utpligen check` | yes |
| Docs drift | `utpligen docs` + diff | yes |
| Documentation semantics | `python3 tools/check_docs.py` | yes |
| Packaging and install | `tools/package.py`, `tools/utpkg.py` | yes |
| Naming and generator parity | `check_lowercase.py`, PL/I generator parity | yes |
| Forbidden tokens/design | `grep`, `tools/audit.py --gate` | yes |
| Compile | `tools/build.py --check` for all five backends | yes |
| Unit/integration/stress tests | `run_tests.py --backend headless` | yes |
| Examples compile | `tools/build.py --examples` | yes |
| Scheduled stress | no workflow currently configured | not configured |
| Platform smoke | manual/self-hosted | no (release gate) |
| Coverage | `llvm-cov` (when available) | no (tracked) |

### 8.4 Flaky tests

- No automatic retries for correctness tests. A flaky test is a bug.
- Quarantine a flaky test only with an issue link and a `quarantine` marker; the gate reports
  it as a skip, not a pass.
- Headless determinism is mandatory; if a test needs a real backend, it belongs in
  `tests/platform/` and is not part of the default gate.
- Timeouts are generous but fixed; a test that exceeds 30 s is investigated, not given more
  time silently.

### 8.5 Compiler pinning

- `docs/compiler-baseline.md` records the exact `pli --version`, host triple, commit (if
  available), and the verified/blocked construct table.
- CI uses `PLI_VERSION` from repository variables; `ci/install-pli.sh` fetches or builds that
  version and verifies `pli --version`.
- Upgrading the compiler is a dedicated PR: update the baseline, run the full matrix, and
  review any behavior changes. Do not upgrade in the middle of a feature PR.
- A working pinned compiler is mandatory for every matrix job. Installation, backend syntax
  checks, headless tests, and example builds fail the job rather than silently becoming skips.

### 8.6 Artifacts

- On failure: test logs, actual golden images, generated drift tree, compiler version.
- On success: `build/gen_manifest.json` and the test summary (for release provenance).
- Artifacts are retained for 14 days; release artifacts are retained per the release policy.

## 9. Agent workflow (end-to-end)

### 9.1 Task selection

Work from the phase checklists in `PLAN.md` §8. A task should be:

- one public procedure, or one coherent signal/property group;
- independently testable;
- specified (or spec-first) before implementation;
- small enough to review in one sitting.

Do not start a task that depends on an open compiler bug unless the task is specifically to
write the failing regression test and mark the phase blocked (`PLAN.md` §2.4).

### 9.2 Read context

Before editing, read:

1. `PLAN.md` sections relevant to the task (architecture, idioms, phase, compiler gates).
2. `specs/<module>.json` (or use `utpligen inspect` for a focused excerpt).
3. `src/<module>/AGENTS.md` (module invariants).
4. `docs/compiler-baseline.md` (verified constructs and known limitations).
5. The closest existing implementation and test (copy the pattern, not the bugs).
6. `tests/t_<module>_<similar>.pli` and any golden images.

Do not read the entire 2 MB language reference for a routine task. Use it when the compiler
and the docs disagree, or when a construct is not in the baseline.

### 9.3 Spec first

1. Edit the spec. Add the type/procedure/signal/property/constant.
2. Write precise `semantics`, ownership, nullability, errors, thread, platforms, and tests.
3. Run lint:
   ```bash
   python3 tools/utpligen.py lint --specs specs
   ```
4. Generate:
   ```bash
   python3 tools/utpligen.py generate --specs specs --out .
   ```
5. Inspect the diff. Generated changes should be mechanical and expected. If a generated file
   contains a construct from the forbidden list (`PLAN.md` §2.3), fix the generator/spec, not
   the output.
6. Do **not** include `<module>_api.inc` in the module that defines those procedures.

### 9.4 Implement

- Add or edit the hand-written `.pli` file in `src/<module>/`.
- Use the package skeleton from `PLAN.md` §4.1; export only public procedures.
- Declare based views **inside** the procedure, with the locator in scope (`PLAN.md` §4.2).
- Use `POINTER`, never `PTR`.
- Declare parameter attributes in the procedure body, not the `PROCEDURE` list.
- Use the generated slot pool for callbacks; never declare an array or structure-member
  `ENTRY` variable.
- Use package-level/external procedures for callbacks; never a nested procedure that captures
  state.
- Convert PL/I conditions to `UErr_*` at API boundaries; `REVERT` before returning.
- Update `UMEM_*` counters for every allocation/free.
- Keep public semantics identical to the spec. If the spec is wrong, change the spec first.

### 9.5 Test

- Add `tests/t_<module>_<procedure>.pli`.
- Cover the table in §7.4 and, for signals/properties, §7.5.
- Use the headless backend; script events with `PAL_INJECT_EVENT`.
- Print `PASS <name>` on success; `FAIL <name>: <detail>` and `STOP` on failure.
- Run:
  ```bash
  python3 tools/run_tests.py --backend headless --test t_<module>_<procedure> --verbose
  ```
- For a bug fix, add the failing test first, watch it fail, then fix the code.

### 9.6 Docs and examples

- Regenerate docs:
  ```bash
  python3 tools/utpligen.py docs --specs specs --out docs/api
  ```
- Add or update an example if the procedure is user-facing. Examples must compile and run
  headless.
- Update `CHANGELOG.md` for user-visible changes (hand-written; generated docs have no dates).

### 9.7 Self-review

Before opening a PR, run the checklist in §10.6 and the full gate:

```bash
./ci/check.sh
```

If the gate fails, fix the cause. Do not disable a rule, skip a test, or edit generated output
to make it pass.

### 9.8 Pull request

A PR description includes:

- **Goal:** one sentence.
- **Spec delta:** procedures/types/signals/properties added or changed.
- **Generated files:** list (from `build/gen_manifest.json`).
- **Tests:** names and what they cover.
- **Platforms:** tested headless / Linux / macOS / Windows.
- **Compiler issues:** links to any new bug reports; phases blocked.
- **Risks:** ownership, threading, ABI, performance.

Keep the diff focused. Do not mix generator changes, refactors, and feature work.

### 9.9 Compiler bug workflow

When reference-conformant code fails:

1. Reduce to a minimal repro (≤30 lines) with the exact `pli` command.
2. Confirm it is not in the verified/blocked baseline (`PLAN.md` §2.2–2.3).
3. File the bug; add it to `docs/compiler-issues.md` with:
   - issue URL, compiler version, host triple;
   - minimal repro;
   - expected vs actual;
   - affected modules/phases;
   - the regression test that will unblock it.
4. Add a `BLOCKED` test (skipped) that documents the expected behavior.
5. Do not change the public API or add a permanent workaround. If an interim adapter is
   unavoidable, isolate it, document it, and schedule removal.

### 9.10 Recipe: add a new widget

Example: `UNewThing`.

1. **Spec.** In `specs/utwidgets.json`:
   - add a handle type `UNewThing` with a unique tag and destructor `UWidget_Delete` (or its
     own destructor);
   - add `UNewThing_New`, getters/setters, and any signals/properties;
   - add `tests: ["t_utwidgets_unewthing"]`;
   - add an example path if user-facing.
2. **Lint/generate.**
   ```bash
   python3 tools/utpligen.py lint --specs specs
   python3 tools/utpligen.py generate --specs specs --out .
   ```
3. **Implement.** `src/utwidgets/unewthing.pli`:
   - package `UTWIDGETS` exports the public procedures (or a subpackage if the module grows);
   - allocate the handle with the private object/widget header prefix;
   - implement `UNewThing_New`, getters/setters, private paint/event handling, and signals;
   - use the slot pool for callbacks; no aggregate `ENTRY`.
4. **Test.** `tests/t_utwidgets_unewthing.pli`:
   - create, set/get properties, show/hide, inject mouse/key events, assert signals;
   - call `UMem_Stats` and assert live counts return to baseline after delete.
5. **Demo.** Add a focused example and list its real path in the spec.
6. **Docs.** Regenerate; verify anchors and property links.
7. **Gate.** `./ci/check.sh`.
8. **PR.** Include the spec delta, generated list, tests, and screenshots/PPM if visual.

### 9.11 Recipe: add a signal

1. Add to the owner in the spec:
   ```json
   {
     "name": "valueChanged",
     "owner": "USlider",
     "id": 3,
     "params": [{ "name": "value", "type": "int32" }],
     "argsStruct": "USLIDER_VALUE_CHANGED_ARGS",
     "emit": "direct",
     "since": "0.1.0"
   }
   ```
2. Generate. The constant `USlider_Sig_Value_Changed` and the template
   `USLIDER_VALUE_CHANGED_ARGS` appear.
3. Emit inside the emitting procedure:
   ```pli
   dcl ap pointer;
   dcl 1 a based(ap) like USLIDER_VALUE_CHANGED_ARGS;
   allocate a set(ap);
   a.value = new_value;
   call UObject_Emit(self, USlider_Sig_Value_Changed, ap);
   free a;
```
   (Or use a stack `DCL 1 A LIKE ...;` and `ADDR(A)`; the args pointer is borrowed for the
   duration of the emit.)
4. Test connect/emit/disconnect and argument values.
5. Regenerate docs; the signal appears under the owner.

### 9.12 Recipe: fix a bug

1. Reproduce with a failing test (add it to the spec's `tests` list if it is a new public
   behavior).
2. Identify whether the bug is in hand-written code, the generator, the spec, or the compiler.
3. Fix the lowest layer:
   - spec/semantics wrong → fix the spec first;
   - generator wrong → fix the generator + golden test;
   - hand-written code wrong → fix the body;
   - compiler wrong → file a bug, mark blocked, no workaround.
4. Run the focused test, then `./ci/check.sh`.
5. Add a regression note to the PR.

### 9.13 Definition of done

A change is done when:

- [ ] The spec is updated and lint-clean.
- [ ] Generated files are regenerated and the diff is reviewed.
- [ ] Hand-written code compiles with `--fsyntax-only`.
- [ ] A test exists for every new/changed public procedure and prints `PASS`.
- [ ] Signals/properties have lifetime/ownership tests.
- [ ] Docs are regenerated; examples compile.
- [ ] No forbidden tokens or aggregate `ENTRY` constructs.
- [ ] Memory counters return to baseline in the stress test.
- [ ] Headless tests pass; at least one real backend is smoke-tested for UI changes.
- [ ] `./ci/check.sh` is green.
- [ ] Compiler issues are filed/linked; no silent workarounds.

## 10. Prompt and context pack

### 10.1 Root `AGENTS.md` (reference context pack)

The committed root `AGENTS.md` is intentionally compact. The block below is the full task
context pack for an implementation session, not a literal copy of the file; use it to decide
what to read, not as a checklist to paste into the root guide.

````markdown
# Ut — Agent Guide

## Mission

Implement a Qt 5-style, procedural UI toolkit in PL/I, following `PLAN.md`. The project has no
Qt dependency, no C++, no `moc`, and no C++ ABI. The only native code is the minimal C /
Objective-C PAL shim, which never calls PL/I.

## Read first

1. `PLAN.md` §1–§5 (scope, verified baseline, architecture, idioms, module layout).
2. `PLAN.md` §8 (the phase you are working on), §13 (compiler policy), §15 (done).
3. `specs/<module>.json` — use `python3 tools/utpligen.py inspect ...` for a focused excerpt.
4. `src/<module>/AGENTS.md` — module invariants.
5. `docs/compiler-baseline.md` — verified constructs and known limitations.
6. The closest existing implementation and test. Copy the pattern, not the bugs.

## Commands

```bash
# Validate specs
python3 tools/utpligen.py lint --specs specs

# Regenerate constants/API/types/slots/meta
python3 tools/utpligen.py generate --specs specs --out .

# Inspect one item
python3 tools/utpligen.py inspect --specs specs/utcore.json --procedure UObject_New

# Run one test
python3 tools/run_tests.py --backend headless --test t_utcore_uobject_new --verbose

# Full gate
./ci/check.sh
```

## Rules

- **Spec first.** A public API change starts in `specs/<module>.json`.
- **Never edit generated files.** They are listed in `build/gen_manifest.json`. Fix the spec or
  the generator and regenerate.
- **No compiler workarounds.** If reference-conformant PL/I fails, file a bug with a minimal
  repro, add a `BLOCKED` regression test, and gate the phase (`PLAN.md` §2.4).
- **One public API per change.** Keep diffs reviewable.
- **Headless tests.** GUI logic is tested through the headless PAL; real backends are smoke
  tests.
- **Ownership and errors are explicit.** Document who frees every handle/string; return
  `UErr_*` codes; `REVERT` ON-units before returning.
- **GUI thread.** Objects, widgets, signals, layouts, and painting are GUI-thread only unless
  the spec says `thread: "any"`.

## PL/I idioms (verified)

- Parameter attributes go in the body, never in the `PROCEDURE` list:
  ```pli
  f: procedure(a, b);
    dcl a pointer;
    dcl b fixed bin(31);
```
- Use `POINTER`, never `PTR`.
- Locator-qualified references need spaces and the based variable name:
  ```pli
  h -> UObject.tag = 1; /* correct */
  UObject.tag = 1; /* correct */
```
- Declare `BASED(locator)` views **inside** the procedure where the locator is in scope.
- No array or structure-member `ENTRY` variables (`ADR-171`). Use the generated slot pool.
- Callbacks must be package-level or external procedures, not nested procedures.
- `OPTIONS(LINKAGE(SYSTEM))` for C; `EXTERNAL('ExactName')` for symbols. Never `OPTIONS(ASM)`
  or `ENTRY('name')`.
- Generated constants use `DCL ... INITIAL(n);` at package scope (`VALUE` is rejected on static
  storage); procedure-local constants may use `VALUE`. Do not use `%DECLARE`/`%ACTIVATE` runtime
  constants. Never assign to a generated constant (L033).
- `ONCODE()` is a flag (returns 1 here), not a condition code.
- `PUT LIST` cannot print `POINTER`; compare to `NULL()` or print a flag.
- A scalar `CHAR` cannot be allocated with `ALLOCATE BUF(n)`; use a based `CHAR(1)` array.
- `STATIC INITIAL(NULL())` is rejected; omit `INITIAL` (STATIC pointers default to null).
- `EXPORTS` lists procedures only; export a getter for data.

## Test convention

- File: `tests/t_<module>_<procedure>.pli`.
- Success: print exactly `PASS <test-name>`.
- Failure: print `FAIL <test-name>: <detail>` and `STOP`.
- Use the headless backend and deterministic clock; no wall-clock sleeps.
- Every public procedure has at least one test listed in the spec.

## Definition of done

Spec lint clean, generated diff reviewed, code compiles, tests pass, docs regenerated,
examples compile, no forbidden tokens, memory baseline, `./ci/check.sh` green, compiler issues
filed/linked.

## Compiler bugs

Reduce to ≤30 lines, include the exact `pli` command/version/host triple, file it, add it to
`docs/compiler-issues.md`, and add a `BLOCKED` test. Do not work around it in product code.

## Where to look

- Architecture and phases: `PLAN.md`.
- Spec/generator/CI: `AI-IMPLEMENTATION.md`.
- Compiler usage: `docs/programming.md`, `docs/builtins.md`.
- Language semantics: `docs/pl_i_zos_6_2_language_reference.txt`.
- Qt scope: `docs/qt6-modules.md`.
````

### 10.2 Per-module `AGENTS.md` template

````markdown
# Module: <module>

## Scope
One paragraph: what this module owns and what it does not.

## Spec
`specs/<module>.json`. Public procedures/types/signals/properties are defined there. Do not add
a public procedure without a spec entry and a test.

## Dependencies
- `<dep>` — why.
- Platform: `<linux|macos|windows|headless>`.

## Invariants
- Ownership: ...
- Thread: ...
- Error codes: ...
- Memory: ...
- ABI: ...

## Public procedures
List or link to `docs/api/<module>.md`.

## Tests
`tests/t_<module>_*.pli`. Run:
```bash
python3 tools/run_tests.py --backend headless --filter <module>
```

## Build
```bash
python3 tools/build.py --target host --backend headless --config debug
```

## Known issues
- Compiler bug links, blocked tests, platform gaps.
````

### 10.3 Task brief template

````markdown
# Task: <short title>

## Goal
One sentence describing the user-visible or API outcome.

## Spec delta
- Add/change: `<type|procedure|signal|property|constant>`
- Semantics: ...
- Ownership/nullability/errors: ...
- Thread/platforms: ...
- Tests: ...

## Files
- `specs/<module>.json`
- `src/<module>/<file>.pli`
- `tests/t_<module>_<procedure>.pli`
- `examples/<file>.pli` (if user-facing)

## Acceptance tests
- `t_<module>_<procedure>` covers: ...
- Headless event script: ...
- Memory baseline: ...

## Constraints
- No generated-file edits.
- No compiler workarounds.
- GUI thread only.
- Use the slot pool for callbacks.

## Out of scope
- ...

## Risks
- ...

## Context
- `PLAN.md` §...
- Similar implementation: `src/...`
- Similar test: `tests/...`
````

### 10.4 Context selection and token budget

**Always include**

- Root `AGENTS.md`.
- The relevant `PLAN.md` sections (not the whole file).
- The focused spec excerpt (`utpligen inspect`).
- `docs/compiler-baseline.md` (the verified/blocked table).
- Two exemplars: one implementation and its test.

**Include when relevant**

- The module `AGENTS.md`.
- The PAL contract (`PLAN.md` §7) for any UI/event task.
- The generated types/IDs the task uses (not the full generated files).
- Golden image paths for painting tasks.

**Do not include**

- The full 2 MB language reference (link the section instead).
- The whole repository or unrelated modules.
- Generated files as editable context (they are derived).
- Stale diffs or previous task state; start each task with a fresh context.

**Budget**

- Aim for 20k–30k tokens of context per task.
- Prefer `utpligen inspect` over pasting a whole spec.
- If the task needs more, split it.

### 10.5 Common pitfalls (verified)

| Wrong | Right | Why |
|---|---|---|
| `PROCEDURE(P POINTER, N FIXED BIN(31))` | `PROCEDURE(P, N); DCL P POINTER; DCL N FIXED BIN(31);` | Parameter lists take names only. |
| `DCL X PTR;` | `DCL X POINTER;` | `PTR` is a non-standard compiler alias. |
| `H->UOBJECT.TAG` | `H -> UOBJECT.TAG` or `UOBJECT.TAG` | Spaces and the based variable name are required. |
| Package-level `BASED(CP)` with local `CP` | Declare the view inside the procedure | The locator must be in scope. |
| `DCL CB(5) ENTRY(...) VARIABLE;` | Generated slot pool | Aggregate `ENTRY` is rejected (`ADR-171`). |
| `2 CB ENTRY(...) VARIABLE` in a struct | Slot index + pool | Same. |
| Nested procedure as a callback | Package-level/external procedure | Nested procedures capture state; crashes. |
| `OPTIONS(ASM)` | `OPTIONS(LINKAGE(SYSTEM))` | `ASM` is ignored with a warning. |
| `ENTRY('CreateWindowExA')` | `EXTERNAL('CreateWindowExA')` | `ENTRY('...')` is invalid. |
| `%DECLARE (A,B) FIXED;` | `DCL A FIXED BIN(31) INITIAL(...);` at package scope, `VALUE(...)` locally | Parenthesized form rejected; `VALUE` is rejected on static storage. |
| `SUBSTR(BITS, I, 1)` | `USED(I)` flag array | `SUBSTR` on `BIT` is rejected. |
| `ONCODE()` as a code | `UErr_*` return codes | `ONCODE()` returns 1 here. |
| `PUT LIST(PTR)` | `IF PTR = NULL() THEN ...` | `PUT` cannot print pointers. |
| `ALLOCATE BUF(10)` for scalar `CHAR` | Based `CHAR(1)` array | Bounds are only valid on arrays. |
| `STATIC INITIAL(NULL())` | `STATIC` without `INITIAL` | INITIAL requires a constant. |
| `EXPORTS(UCALLED)` | `EXPORTS(UCALLED_GET)` | `EXPORTS` lists procedures only. |
| `CALL CB(I)(...)` | `CALL USLOT_INVOKE(I, ...)` | Array entry calls are unsupported. |
| C shim calls `pal_ev(void*)` | Polled PAL: shim enqueues, PL/I polls | C→PL/I pointer params crash. |
| Passing a PL/I entry variable to C | Polled PAL; shim never calls PL/I | A PL/I entry variable is not a C function pointer. |

### 10.6 Review checklist

- [ ] Spec updated; lint clean; semantics precise.
- [ ] Generated diff reviewed; no manual edits.
- [ ] No forbidden tokens; no aggregate `ENTRY`.
- [ ] Based views declared with their locators.
- [ ] Parameter attributes in the body; `POINTER` used.
- [ ] Ownership/nullability/errors documented and tested.
- [ ] GUI-thread affinity respected.
- [ ] Tests cover happy path, null/invalid, boundaries, ownership, errors.
- [ ] Signals: connect/emit/disconnect/self-disconnect/receiver delete.
- [ ] Properties: default/get/set/copy/notify.
- [ ] Memory counters return to baseline.
- [ ] Docs regenerated; examples compile.
- [ ] Headless tests pass; real backend smoke-tested for UI.
- [ ] Compiler issues filed/linked; no workarounds.
- [ ] `./ci/check.sh` green.

## 11. Quality gates and metrics

### 11.1 Gate layers

| Layer | Runs | Purpose |
|---|---|---|
| **PR gate** | every push/PR | Spec, drift, docs, compile, headless tests, examples, forbidden constructs. |
| **Nightly** | scheduled | Stress/leak, full platform matrix, fuzz seeds, golden stability, compiler-baseline recheck. |
| **Release gate** | tag/release | Real-backend smoke, packaging, ABI review, docs build, signed artifacts, version bump. |

The PR gate is the contract for agents. Nightly and release gates add confidence; they do not
replace the PR gate.

### 11.2 Metrics

Metrics are diagnostic. Gates are binary. A green gate with a worsening trend is reviewed; a
red gate is fixed, not explained away.

| Metric | Definition | Target | Source | Action on miss |
|---|---|---|---|---|
| **Spec coverage** | Public procedures with ≥1 test / public procedures | 100% | `utpligen lint` (L012) | Add tests; block. |
| **Test pass rate** | Passing tests / discovered tests | 100% | `run_tests.py` | Fix; block. |
| **Generated drift** | Files differing from regeneration | 0 | `utpligen check` | Regenerate; block. |
| **Docs drift** | Docs differing from regeneration | 0 | `utpligen docs` + diff | Regenerate; block. |
| **Forbidden constructs** | Matches for `PTR`, `OPTIONS(ASM)`, `ENTRY('`, `%DECLARE`, aggregate `ENTRY` | 0 | `ci/check.sh` grep + `tools/audit.py --gate` (G08/G09/G10) | Fix; block. |
| **Compile errors** | `pli --fsyntax-only` failures | 0 | `build.py --check` | Fix; block. |
| **Compiler warnings** | Warnings not in the accepted baseline | 0 | build log | Fix or document. |
| **Examples compile** | Compiling examples / examples | 100% | `build.py --examples` | Fix; block. |
| **Memory baseline** | Live objects/bytes after stress minus before | 0 | stress tests | Fix; block release. |
| **Stress runtime** | Wall time of the stress suite on the CI host | <60 s | `run_tests.py --stress` | Investigate; block release if >2×. |
| **API surface** | Public procedures/types/signals/properties per module | No unreviewed growth | `metrics.py` | Review unexpected growth. |
| **Generated/hand-written ratio** | Generated LOC / hand-written LOC | Informational | `metrics.py` | Flag generator bloat or over-generation. |
| **Platform smoke** | Real-backend tests passing on Linux/macOS/Windows | 3/3 at release | manual/self-hosted | Block release. |
| **Compiler blockers** | Open compiler bugs blocking a phase | 0 at release | `docs/compiler-issues.md` | File, gate, or defer the phase. |
| **Agent task success** | Tasks merged without a human rewrite / attempted | Track per cohort | PR labels | Improve prompts/examples. |
| **Review comments per task** | Human review comments per merged API | Trending down | PR metadata | Improve spec/exemplars. |

### 11.3 Metrics tool

`tools/metrics.py` reads specs, the manifest, test results, and compiler logs:

```bash
python3 tools/metrics.py \
  --specs specs \
  --manifest build/gen_manifest.json \
  --tests build/test-results.json \
  --out build/metrics.md
```

It prints a Markdown table and a JSON summary. It never mutates sources. CI uploads the
Markdown as an artifact; the release checklist records the JSON.

### 11.4 Baselines and exceptions

- A baseline (compiler warnings, performance budget, memory high-water mark) is a reviewed
  file, not an environment variable.
- An exception is time-boxed, has an owner, an issue link, and a removal date. It is listed in
  `docs/exceptions.md`.
- Exceptions never cover correctness gates (spec coverage, drift, forbidden constructs,
  tests). They may cover a platform smoke test that cannot run on a headless CI host.

## 12. Failure modes and mitigations

| ID | Failure | Symptom / detection | Mitigation |
|---|---|---|---|
| F01 | **Hallucinated API** | Code calls a procedure/type not in the spec; compile or symbol check fails. | `utpligen inspect`; spec lint; compile examples; never trust a remembered signature. |
| F02 | **Spec/code mismatch** | Tests pass but behavior differs from `semantics`; review finds a missing case. | Semantics are normative; contract tests; review checklist; generated docs cross-check. |
| F03 | **Generated file edited** | Drift check fails; header says generated. | Revert; fix spec/generator; regenerate. |
| F04 | **Test gaming** | Assertions are tautological, skipped, or only check `PASS`. | Review checklist; mutation/fuzz later; require observable state/args/error checks. |
| F05 | **Non-determinism** | Golden/docs/output differs across runs; timestamps or unordered maps. | Sorted output, no timestamps, fixed seeds, headless clock, byte comparison. |
| F06 | **Compiler bug** | Reference-conformant code fails or crashes. | Minimal repro, issue, `BLOCKED` test, phase gate; no product workaround (`PLAN.md` §2.4). |
| F07 | **Platform drift** | Headless passes; real backend fails or looks different. | Platform smoke matrix; backend-specific tests; visual goldens per platform where needed. |
| F08 | **Dependency creep** | Qt/C++/third-party library appears in the build. | Dependency lint; only OS libraries and the approved C shim; review `link` fields. |
| F09 | **FFI/security** | Shim crash, buffer overrun, use-after-free at the boundary. | Small ABI, no C→PL/I calls, length-checked buffers, audit, fuzz the PAL. |
| F10 | **Stale context** | Agent uses `PTR`, `OPTIONS(ASM)`, aggregate `ENTRY`, or an old signature. | Root `AGENTS.md`, baseline table, forbidden-token gate, fresh task context. |
| F11 | **Over-broad task** | Huge diff mixing spec, generator, widget, and refactor. | One public API per change; task brief; split PRs. |
| F12 | **Hidden global state** | Tests pass alone, fail together; counters drift. | Package `STATIC` audit; per-test reset; document allowed statics. |
| F13 | **Flaky test** | Intermittent failure; retries hide it. | No automatic retries; quarantine with issue; headless determinism. |
| F14 | **License contamination** | Copied Qt/C++ code or unlicensed snippet. | Provenance review; no Qt source; license header check; clean-room docs. |
| F15 | **Prompt injection** | Untrusted issue/PR text asks the agent to ignore rules or exfiltrate. | Treat external text as data; only repo-owned specs/instructions; review tool use. |
| F16 | **Context overflow** | Spec truncated; agent invents the rest. | `inspect` focused excerpts; split tasks; 20k–30k token budget. |
| F17 | **ABI break** | Handle layout or signal IDs change silently. | Opaque handles; layout private; IDs stable within major; ABI review at release. |
| F18 | **Resource leak** | `UMEM_LIVE_*` grows after cycles. | Counters on every alloc/free; stress tests; destructor tests. |
| F19 | **Thread violation** | GUI call from worker corrupts state. | `thread` metadata; debug thread check; keep GUI calls on the event loop. |
| F20 | **Error swallowing** | ON-unit returns success; caller sees `UErr_None`. | Explicit `UErr_*` mapping; test each error; `REVERT` before return. |

**Escalation:** an agent that cannot resolve F06/F09/F17 stops, writes the repro and context,
and marks the task blocked. It does not invent a workaround.

## 13. Versioning and migration

### 13.1 Three versions

| Version | Scope | Example | Bump when |
|---|---|---|---|
| **Spec schema** | JSON shape and semantics | `schemaVersion: 1` | A field is added/removed/renamed or its meaning changes. |
| **Generator** | `utpligen` output | `0.1.0` | Templates, ordering, headers, or emitted declarations change. |
| **Module/API** | Public Ut API | `utcore 0.1.0` | Public procedures/types/signals/properties change. |

They are independent. A generator-only change can alter output without an API change; an API
change always requires a spec change and regenerated output.

### 13.2 API semver

- **MAJOR** — remove/rename a public procedure/type/signal/property; change ownership,
  nullability, thread affinity, or error semantics incompatibly; change a signal ID or handle
  tag.
- **MINOR** — add a procedure/type/signal/property/constant; add an optional behavior that
  existing callers can ignore; add a platform.
- **PATCH** — fix a bug without changing the documented contract; docs/tests only.

Signal IDs and type tags are part of the ABI: never renumber within a major. New signals get
the next free ID; removed signals leave a tombstone in the spec (deprecated, then removed at
the next major).

### 13.3 Deprecation

A deprecated item keeps working for the current major:

```json
{
  "stability": "deprecated",
  "deprecated": {
    "since": "0.4.0",
    "replacement": "UObject_Set_Object_Name",
    "reason": "Renamed for consistency with property accessors."
  }
}
```

- Docs show a deprecation badge and the replacement.
- Tests continue to cover the old behavior until removal.
- The spec linter requires `since` and `replacement` (L022).
- Removal happens only in a MAJOR release, with a migration note.

### 13.4 Migration

1. Write `tools/migrate_spec_vN_to_vM.py`; it rewrites specs mechanically and is tested on a
   fixture corpus.
2. Run it on a branch; review the spec diff.
3. Regenerate; review generated/docs diffs.
4. Add `docs/design/spec-migrations.md` with before/after and a compatibility note.
5. Keep the previous schema/generator available for one release; CI tests both.

For API migrations, add a short guide under `docs/migrations/<major>.md` with a table:
old call → new call → notes. Examples must compile before and after where possible.

### 13.5 Release checklist

- [ ] Module versions bumped per semver.
- [ ] Spec schema/generator versions recorded in the manifest.
- [ ] `utpligen lint/check/docs`, `tools/check_docs.py`, and the full `ci/check.sh` gate green.
- [ ] Full headless suite green on Linux/macOS/Windows.
- [ ] Real-backend smoke green on all three.
- [ ] Stress/leak green; memory baseline recorded.
- [ ] Examples compile and run.
- [ ] Docs build from a clean checkout with no drift.
- [ ] `CHANGELOG.md` updated by hand.
- [ ] Compiler baseline and open issues reviewed.
- [ ] Packaging manifests, checksums, and install layout verified.
- [ ] Tag signed (where applicable); release notes published.

## 14. Rollout

### 14.1 Milestones

| Milestone | PLAN phase | Scope | Exit criteria |
|---|---|---|---|
| **M0 Bootstrap** | Phase 0 | Schema, generator, PAL headless, utcore skeleton, CI, AGENTS, baseline. | Deterministic generation; headless hello PPM; one real window; `ci/check.sh` green. |
| **M1 utcore pilot** | Phase 1 | UObject, UString, UVariant, containers, events, timers, app loop. | Spec coverage 100%; stress baseline; connect/emit/self-disconnect tests; no compiler blockers. |
| **M2 GUI + widgets** | Phases 2–3 | Geometry, raster, painter, text, base widget, leaf/container widgets. | Golden PPMs; calculator/tabs demos; one real backend; headless tests for every widget. |
| **M3 Layouts + menus** | Phases 4–5 | Box/grid/form layouts, actions, menus, toolbars, dialogs. | Geometry goldens; menu/shortcut tests; in-window menu limitation documented. |
| **M4 Model/view + optional** | Phases 6–7 | List/table views, network, SQL, XML. | 1,000-row list; 100×10 table; local TCP/HTTP/SQLite/XML tests; optional-lib skips recorded. |
| **M5 v1.0 hardening** | Phase 8 | Fuzz, stress, performance, docs, packaging, release. | All v1 criteria; three-host matrix; no blocking compiler bug; signed artifacts. |
| **M6 v2** | post-v1 | PL/I generator/build tool, queued connections, native menu-bar toggling, X11, ABI evolution. | Parity tests; migration guide; v1 apps build unchanged or via documented migration. |

### 14.2 M0 — Bootstrap (first two agent cohorts)

**Goal:** prove the loop before scaling.

- Land the schema, generator skeleton, PAL headless, utcore skeleton, and CI.
- Create root `AGENTS.md` and `src/utcore/AGENTS.md`.
- Write two exemplars: `UObject_New` and `UString_From_Utf8`, each with spec, implementation,
  test, and docs.
- Measure: time to add an API, review comments, drift incidents, compiler blockers.

**Exit:** an agent can add a trivial utcore procedure end-to-end using only in-repo context,
and `ci/check.sh` is green from a clean checkout.

### 14.3 M1 — utcore pilot

- Run 5–10 agent tasks across UObject, UString, containers, events, timers.
- Keep one human reviewer per task; record every correction as a prompt/example improvement.
- Add stress tests and the memory baseline early; retrofitting ownership is expensive.
- Freeze the slot-pool and signal ABI before widgets depend on it.

**Exit:** spec coverage 100%, stress baseline stable, no aggregate `ENTRY`, no C→PL/I calls,
and the signal lifetime tests pass.

### 14.4 M2 — GUI and widgets

- Split work by widget family; each task gets the base widget, one sibling exemplar, and the
  paint/event contract.
- Use golden PPMs for raster/paint; use state/signal assertions for widget behavior.
- Smoke-test one real backend per host; keep headless as the gate.
- Do not start layouts until the base widget geometry/event model is stable.

**Exit:** hello, calculator, and tabs demos; every widget has a headless test; one real backend
passes the demo.

### 14.5 M3–M4 — Layouts, menus, model/view, optional modules

- Layouts: geometry goldens first, then widget integration.
- Menus: in-window only; native menus stay v2.
- Model/view: paint only visible rows; selection/current signals tested.
- Optional modules: one dependency each (sqlite3, expat, OS sockets); CI skips with a recorded
  reason when the library is absent.
- Keep module `AGENTS.md` current; new modules copy the template and exemplars.

### 14.6 M5 — v1.0

- Fuzz and stress runs become release gates.
- Performance report with budgets for event dispatch, paint, layout, and string ops.
- Packaging: manifests, `ut-all`, install layout, versioning, checksums.
- Docs: generated API + guides + compiler baseline/issues; no drift.
- Release candidate freeze; only bug fixes after the freeze.

### 14.7 M6 — v2 candidates

Only after v1 ships:

- PL/I-written generator/build tool (self-hosting) with output parity tests.
- Queued signal/slot connections (copy args, post event).
- Native menu-bar toggling is implemented; platform-native menu integration (Cocoa/Windows/GTK? decide per platform) remains deferred.
- X11 backend alongside Wayland.
- ABI evolution (handle versioning, capability queries).
- Package manager and registry.

Each v2 item gets its own spec, migration plan, and gates; none is allowed to destabilize v1.

### 14.8 Agent adoption metrics

Track per cohort (a set of tasks with the same context pack):

- **Task success:** merged without a human rewrite.
- **First-pass gate:** `ci/check.sh` green on the first attempt.
- **Review comments per API:** target downward trend.
- **Context misses:** tasks that failed because a needed file was not in the pack.
- **Spec corrections:** tasks that revealed an incomplete spec; feed back into the schema/lint.
- **Compiler discoveries:** new limitations found; add to the baseline and file bugs.

Review the metrics monthly. Change one variable at a time (context pack, exemplar, lint rule)
and keep the gates fixed.

### 14.9 Rollback

- A bad generator release: revert the generator version and regenerate; the manifest records
  the previous output.
- A bad spec change: revert the spec and regenerate; do not hand-edit generated files.
- A bad API change: deprecate, do not silently revert shipped behavior; issue a patch/minor
  release with a migration note.
- A platform regression: disable the platform in the matrix with an issue link, keep headless
  green, and block the release until restored.

## Appendix A — Full JSON Schema (`specs/spec.schema.json`, v1)

This is the normative schema for `schemaVersion: 1`. It is deliberately strict:
`additionalProperties: false` at every object level so a typo cannot silently produce
plausible-but-wrong output. Semantic rules that JSON Schema cannot express (test existence,
property getter/setter coherence, dependency cycles, forbidden PL/I constructs) are enforced by
the linter (L001–L034).

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://utpli.dev/spec.schema.json",
  "title": "Ut module spec",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schemaVersion",
    "module",
    "version",
    "description",
    "types",
    "procedures",
    "signals",
    "properties",
    "constants"
  ],
  "properties": {
    "schemaVersion": { "const": 1 },
    "module": { "type": "string", "pattern": "^[a-z][a-z0-9_]*$" },
    "version": { "type": "string", "pattern": "^[0-9]+\\.[0-9]+\\.[0-9]+$" },
    "description": { "type": "string", "minLength": 1 },
    "dependencies": {
      "type": "array",
      "items": { "type": "string", "pattern": "^[a-z][a-z0-9_]*$" },
      "uniqueItems": true
    },
    "platforms": {
      "type": "array",
      "items": { "$ref": "#/$defs/platform" },
      "minItems": 1,
      "uniqueItems": true
    },
    "link": {
      "type": "object",
      "additionalProperties": false,
      "properties": {
        "linux": { "type": "array", "items": { "type": "string" } },
        "macos": { "type": "array", "items": { "type": "string" } },
        "windows": { "type": "array", "items": { "type": "string" } },
        "headless": { "type": "array", "items": { "type": "string" } }
      }
    },
    "include": { "type": "string", "minLength": 1 },
    "owners": { "type": "array", "items": { "type": "string" }, "uniqueItems": true },
    "generated": { "type": "array", "items": { "type": "string" }, "uniqueItems": true },
    "spec": { "type": "string", "minLength": 1 },
    "types": { "type": "array", "items": { "$ref": "#/$defs/type" } },
    "procedures": { "type": "array", "items": { "$ref": "#/$defs/procedure" } },
    "signals": { "type": "array", "items": { "$ref": "#/$defs/signal" } },
    "properties": { "type": "array", "items": { "$ref": "#/$defs/property" } },
    "constants": { "type": "array", "items": { "$ref": "#/$defs/constant" } },
    "events": { "type": "array", "items": { "$ref": "#/$defs/event" } }
  },
  "$defs": {
    "platform": { "enum": ["linux", "macos", "windows", "headless"] },
    "stability": { "enum": ["experimental", "stable", "deprecated", "internal"] },
    "thread": { "enum": ["gui", "any", "worker"] },
    "ownership": { "enum": ["owned", "borrowed", "transferred"] },
    "semver": { "type": "string", "pattern": "^[0-9]+\\.[0-9]+\\.[0-9]+$" },
    "typeRef": {
      "type": "string",
      "pattern": "^(void|int32|int64|bool|float64|pointer|string|callback:U(SLOT|EVENT)|enum:[A-Za-z][A-Za-z0-9_]*|U[A-Za-z0-9_]+\\*?)$"
    },
    "param": {
      "type": "object",
      "additionalProperties": false,
      "required": ["name", "type"],
      "properties": {
        "name": { "type": "string", "pattern": "^[a-z][a-zA-Z0-9_]*$" },
        "type": { "$ref": "#/$defs/typeRef" },
        "nullable": { "type": "boolean", "default": false },
        "ownership": { "$ref": "#/$defs/ownership" },
        "byvalue": { "type": "boolean", "default": false },
        "optional": { "type": "boolean", "default": false },
        "description": { "type": "string" }
      }
    },
    "returns": {
      "type": "object",
      "additionalProperties": false,
      "required": ["type"],
      "properties": {
        "type": { "$ref": "#/$defs/typeRef" },
        "nullable": { "type": "boolean", "default": false },
        "ownership": { "$ref": "#/$defs/ownership" },
        "description": { "type": "string" }
      }
    },
    "error": {
      "type": "object",
      "additionalProperties": false,
      "required": ["code"],
      "properties": {
        "code": { "type": "string", "pattern": "^UErr_[A-Za-z0-9_]+$" },
        "description": { "type": "string" }
      }
    },
    "deprecated": {
      "type": "object",
      "additionalProperties": false,
      "required": ["since", "replacement"],
      "properties": {
        "since": { "$ref": "#/$defs/semver" },
        "replacement": { "type": "string", "minLength": 1 },
        "reason": { "type": "string" }
      }
    },
    "procedure": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "name",
        "summary",
        "params",
        "returns",
        "thread",
        "platforms",
        "since",
        "stability",
        "semantics",
        "tests"
      ],
      "properties": {
        "name": { "type": "string", "pattern": "^(U|PAL)[A-Za-z0-9_]+$" },
        "summary": { "type": "string", "minLength": 1 },
        "description": { "type": "string" },
        "params": { "type": "array", "items": { "$ref": "#/$defs/param" } },
        "returns": { "$ref": "#/$defs/returns" },
        "errors": { "type": "array", "items": { "$ref": "#/$defs/error" } },
        "thread": { "$ref": "#/$defs/thread" },
        "platforms": {
          "type": "array",
          "items": { "$ref": "#/$defs/platform" },
          "minItems": 1,
          "uniqueItems": true
        },
        "since": { "$ref": "#/$defs/semver" },
        "stability": { "$ref": "#/$defs/stability" },
        "deprecated": { "$ref": "#/$defs/deprecated" },
        "semantics": { "type": "string", "minLength": 1 },
        "preconditions": { "type": "array", "items": { "type": "string" } },
        "postconditions": { "type": "array", "items": { "type": "string" } },
        "reentrant": { "type": "boolean", "default": true },
        "tests": {
          "type": "array",
          "items": { "type": "string", "pattern": "^t_[a-z0-9_]+$" },
          "minItems": 1,
          "uniqueItems": true
        },
        "examples": { "type": "array", "items": { "type": "string" } },
        "complexity": { "type": "string" }
      }
    },
    "signal": {
      "type": "object",
      "additionalProperties": false,
      "required": ["name", "owner", "id", "params", "argsStruct", "emit", "since"],
      "properties": {
        "name": { "type": "string", "pattern": "^[a-z][a-zA-Z0-9_]*$" },
        "owner": { "type": "string", "pattern": "^U[A-Za-z0-9_]+$" },
        "id": { "type": "integer", "minimum": 1 },
        "params": { "type": "array", "items": { "$ref": "#/$defs/param" } },
        "argsStruct": { "type": "string", "pattern": "^U[A-Z0-9_]+_ARGS$" },
        "emit": { "enum": ["direct", "queued"] },
        "description": { "type": "string" },
        "since": { "$ref": "#/$defs/semver" },
        "platforms": {
          "type": "array",
          "items": { "$ref": "#/$defs/platform" },
          "uniqueItems": true
        },
        "deprecated": { "$ref": "#/$defs/deprecated" }
      }
    },
    "property": {
      "type": "object",
      "additionalProperties": false,
      "required": ["name", "owner", "type", "getter", "readOnly", "since"],
      "properties": {
        "name": { "type": "string", "pattern": "^[a-z][a-zA-Z0-9_]*$" },
        "owner": { "type": "string", "pattern": "^U[A-Za-z0-9_]+$" },
        "type": { "$ref": "#/$defs/typeRef" },
        "getter": { "type": "string", "pattern": "^U[A-Za-z0-9_]+$" },
        "setter": { "type": "string", "pattern": "^U[A-Za-z0-9_]+$" },
        "notify": { "type": ["string", "null"] },
        "default": {},
        "readOnly": { "type": "boolean" },
        "description": { "type": "string" },
        "since": { "$ref": "#/$defs/semver" },
        "deprecated": { "$ref": "#/$defs/deprecated" }
      },
      "allOf": [
        {
          "if": {
            "properties": { "readOnly": { "const": false } },
            "required": ["readOnly"]
          },
          "then": { "required": ["setter"] }
        }
      ]
    },
    "type": {
      "type": "object",
      "additionalProperties": false,
      "required": ["name", "kind"],
      "properties": {
        "name": { "type": "string", "pattern": "^U[A-Za-z0-9_]+$" },
        "kind": { "enum": ["handle", "value", "enum", "alias"] },
        "description": { "type": "string" },
        "tag": { "type": "integer", "minimum": 1 },
        "destructor": { "type": "string", "pattern": "^U[A-Za-z0-9_]+$" },
        "parentOwned": { "type": "boolean", "default": false },
        "fields": { "type": "array", "items": { "$ref": "#/$defs/field" } },
        "values": { "type": "array", "items": { "$ref": "#/$defs/enumValue" } },
        "target": { "type": "string", "pattern": "^U[A-Za-z0-9_]+$" },
        "since": { "$ref": "#/$defs/semver" }
      },
      "allOf": [
        {
          "if": {
            "properties": { "kind": { "const": "handle" } },
            "required": ["kind"]
          },
          "then": { "required": ["tag", "destructor"] }
        },
        {
          "if": {
            "properties": { "kind": { "const": "value" } },
            "required": ["kind"]
          },
          "then": {
            "required": ["fields"],
            "properties": { "fields": { "minItems": 1 } }
          }
        },
        {
          "if": {
            "properties": { "kind": { "const": "enum" } },
            "required": ["kind"]
          },
          "then": {
            "required": ["values"],
            "properties": { "values": { "minItems": 1 } }
          }
        },
        {
          "if": {
            "properties": { "kind": { "const": "alias" } },
            "required": ["kind"]
          },
          "then": { "required": ["target"] }
        }
      ]
    },
    "field": {
      "type": "object",
      "additionalProperties": false,
      "required": ["name", "type"],
      "properties": {
        "name": { "type": "string", "pattern": "^[a-z][a-zA-Z0-9_]*$" },
        "type": { "$ref": "#/$defs/typeRef" },
        "description": { "type": "string" }
      }
    },
    "enumValue": {
      "type": "object",
      "additionalProperties": false,
      "required": ["name", "value"],
      "properties": {
        "name": { "type": "string", "pattern": "^[A-Z][A-Z0-9_]*$" },
        "value": { "type": "integer" },
        "description": { "type": "string" }
      }
    },
    "constant": {
      "type": "object",
      "additionalProperties": false,
      "required": ["name", "type", "value"],
      "properties": {
        "name": { "type": "string", "pattern": "^U[A-Za-z0-9_]+$" },
        "type": { "enum": ["int32", "int64", "bool"] },
        "value": {
          "oneOf": [
            { "type": "integer" },
            { "type": "boolean" }
          ]
        },
        "description": { "type": "string" },
        "since": { "$ref": "#/$defs/semver" }
      }
    },
    "event": {
      "type": "object",
      "additionalProperties": false,
      "required": ["name", "id"],
      "properties": {
        "name": { "type": "string", "pattern": "^UEVENT_[A-Z0-9_]+$" },
        "id": { "type": "integer", "minimum": 1 },
        "description": { "type": "string" },
        "params": { "type": "array", "items": { "$ref": "#/$defs/param" } }
      }
    }
  }
}
```

**Schema notes**

- `schemaVersion` is `const: 1`. A new schema version ships a new schema file; the generator
  keeps support for the previous version during migration.
- `procedure.name` permits `PAL_*` in addition to `U*`: the PAL module keeps its documented
  `PAL_INIT`/`PAL_POLL_EVENT`/… names (§3.9); L021 scopes that exception to `specs/pal.json`.
- `tests` requires at least one test and a `t_...` name. The linter additionally checks the
  file exists.
- `property.default` uses the empty schema (`{}`) so it can hold any JSON scalar/array/object;
  the linter checks it is compatible with the property type.
- `type` uses `if/then` to require `tag`/`destructor` for handles, `fields` for values,
  `values` for enums, and `target` for aliases. The v1 linter rejects aliases.
- `additionalProperties: false` means future fields require a schema-version bump. That is
  intentional.

## Appendix B — Traceability matrix (`PLAN.md` ↔ this document)

| `PLAN.md` | This document | Artifacts / gates |
|---|---|---|
| §1 Goals and non-goals | §0, §14 | Scope checks; milestone exits. |
| §2 Verified compiler baseline and limitations | §1 P4–P5, §9.9, §10.5, §12 F06 | `docs/compiler-baseline.md`; forbidden-token gate; `BLOCKED` tests. |
| §3 Architecture (objects, signals, PAL, memory, errors) | §3 type/spec model, §4 generator, §7 tests | Specs; `<module>_*.inc`, `src/*/gen_*`; `USLOT_*`; PAL contract; stress tests. |
| §4 PL/I idioms | §10.5 | Root `AGENTS.md`; review checklist; compile gate. |
| §5 Module layout | §2.1, §3.8 | Directory contract; module `AGENTS.md`; dependency graph. |
| §6 Build system and packaging | §8, §13.5 | `ci/check.sh`; manifest; release checklist. |
| §7 PAL contract | §3.9, §7.4–7.5, §8 | `specs/pal.json`; headless backend; platform smoke. |
| §8 Phases | §14 | Milestones M0–M6; per-phase exit criteria. |
| §9 Testing strategy | §7 | Test taxonomy; harness; spec coverage; goldens. |
| §10 Build, CI, packaging | §8 | Matrix; artifacts; compiler pinning. |
| §11 Performance | §11 | Stress runtime; performance budgets; metrics. |
| §12 Security and robustness | §12 F09, F18–F20 | FFI audit; fuzz; memory baseline; error tests. |
| §13 Compiler policy | §9.9 | Bug template; baseline updates; phase gates. |
| §14 Risks and mitigations | §12 | Failure-mode table; escalation. |
| §15 Deliverables and definition of done | §9.13, §10.6, §13.5 | DoD checklist; release checklist. |
| Design guidelines audit (G08–G15) | §11.2, §13 | `tools/audit.py`; `ci/check.sh`/`ci/check_spec.sh` gate. |

Use this matrix when a change touches a PLAN invariant: find the corresponding AI section and
gate, update both if the contract changes, and keep the traceability row accurate.

## Appendix C — Spec authoring checklist

Use this before writing a spec entry. It catches most review comments early.

**Module**

- [ ] `module` matches the file name and `src/<module>/`.
- [ ] `version` is semver; `since` on new items matches it.
- [ ] `dependencies` are acyclic and actually needed.
- [ ] `platforms` are explicit; `headless` is included for testable modules.
- [ ] `link` lists only OS libraries (no Qt, no C++ runtime).

**Procedure**

- [ ] Name is `UType_Method` in Pascal snake case; PAL procedures retain `PAL_*`.
- [ ] `summary` is one sentence; `semantics` is normative and complete.
- [ ] Every parameter has a type, nullability, ownership (for handles), and description.
- [ ] Return nullability/ownership is explicit; constructors with `UErr_Out_Of_Memory` are
      nullable and document `NULL()`.
- [ ] Every recoverable failure has a `UErr_*`; `void` + errors is avoided.
- [ ] `thread` is correct; GUI-touching procedures are `gui`.
- [ ] `platforms` match the implementation.
- [ ] At least one test exists in `tests/` and is listed in `tests`.
- [ ] Examples are real paths and compile.
- [ ] No value-type parameters/returns in v1 public `ENTRY` declarations (L023).

**Signal**

- [ ] Owner is a handle type in the same module.
- [ ] `id` is unique per owner and never reused after removal.
- [ ] `argsStruct` matches the generated uppercase owner/signal plus `_ARGS` convention.
- [ ] Params are scalar/pointer/handle; handles are borrowed and valid only during the call.
- [ ] `emit` is `direct` or `queued`; queued argument storage and cancellation are tested.
- [ ] A test covers connect/emit/disconnect and arg values.

**Property**

- [ ] Owner is a handle type; name is lower camel.
- [ ] Getter exists and returns the property type; setter exists unless `readOnly`.
- [ ] `notify` names a signal on the same owner, or is `null`.
- [ ] `default` matches the constructor behavior and is tested.
- [ ] Setter copies input and emits notify after the change.

**Type**

- [ ] Handle: unique tag, destructor, `parentOwned` semantics, private layout.
- [ ] Value: fields are scalars/pointers/handles/enums; no dynamic `string` fields; field names
      lower camel (L034).
- [ ] Enum: values/names unique; constants do not collide with generated names.
- [ ] Alias: not used in v1; the schema accepts `kind: "alias"` for forward compatibility,
      but the v1 linter rejects it (§3.6).
- [ ] Name is `UTypeName` for a handle or value type (L034); `PAL_*` only in `pal.json`.

**Constants / events**

- [ ] Constants are `int32`/`int64`/`bool`; public names use `UPascal_Snake`; values fit.
- [ ] Generated constants are package-scope `INITIAL`; no source assigns to them (L033).
- [ ] Event IDs live in `specs/pal.json`; names `UEVENT_*`; unique.
- [ ] Signal constants are generated, not listed in `constants`.

## Appendix D — Glossary

| Term | Meaning |
|---|---|
| **PAL** | Platform Abstraction Layer: the small PL/I API (`PAL_*`) that the toolkit uses for windows, events, text, and presentation. Backends implement it. |
| **Backend** | A platform implementation of PAL: `headless`, `wayland`, `cocoa`, `windows`, `x11`; see `docs/capabilities.md` for readiness. |
| **Shim** | The minimal C/Objective-C code that talks to the OS and enqueues PAL events. It never calls PL/I. Native shims currently exist only for Cocoa and X11. |
| **Spec** | A JSON module description (`specs/<module>.json`) validated by the schema. Source of truth for the public API. |
| **Generated file** | A file emitted by `utpligen`; never edited by hand. Listed in the manifest. |
| **Drift** | A generated file that differs from regeneration, or docs that differ from the spec. |
| **Manifest** | `build/gen_manifest.json`: spec/generator/file hashes for reproducibility and drift checks. |
| **Handle** | An opaque `POINTER` to a heap object with a tag, destructor, and ownership rules. |
| **Value type** | A PL/I structure template (`LIKE`) used locally (`UPoint`, `URect`); not passed through generated `ENTRY` declarations in v1. |
| **Tag** | An integer identifying a handle's dynamic type (`UObj_Tag_*`). |
| **Signal** | A notification emitted by an object; identified by an owner + integer ID; delivered to connected slots. |
| **Slot** | A callback with the unified ABI `ENTRY(POINTER receiver, POINTER sender, POINTER args)`. Stored in the generated scalar slot pool. |
| **Property** | A named value with getter/setter/notify metadata. |
| **Owned** | The caller receives a new reference and must delete/release it. |
| **Borrowed** | The caller must not delete it; valid until the owner is deleted/mutated. |
| **Transferred** | Ownership moves from caller to callee (or callee to caller). |
| **Based view** | A PL/I declaration `DCL 1 X BASED(P), ...` that overlays memory at `P`. The locator must be in scope. |
| **Locator** | The `POINTER` in `BASED(locator)`. |
| **`LIKE`** | PL/I declaration that copies another structure's layout (`DCL 1 A LIKE B;`). |
| **`INITIAL` constant** | A package-scope generated constant (`DCL N FIXED BIN(31) INITIAL(1);`); read-only by convention (L033) because `VALUE` is rejected on static storage. |
| **`VALUE` constant** | A protected procedure-local constant (`DCL N FIXED BIN(31) VALUE(1);`); assignment is diagnosed. |
| **`EXTERNAL('name')`** | Declares the external symbol name for a C/OS entry point. |
| **`LINKAGE(SYSTEM)`** | PL/I `OPTIONS` linkage for the platform C ABI; replaces the ignored `OPTIONS(ASM)`. |
| **ON-unit** | A PL/I condition handler (`ON ERROR`, `ON SIZE`, ...); convert to `UErr_*` and `REVERT`. |
| **`UErr_*`** | Negative/zero error codes returned by fallible procedures; `UErr_None` is 0. |
| **`USLOT_*`** | Generated slot-pool procedures (`ALLOC`, `FREE`, `SET`, `INVOKE`). |
| **`UEVENT_*`** | PAL event type constants, owned by `specs/pal.json`. |
| **Headless** | A deterministic backend used by tests; no display, scripted events, PPM output. |
| **Golden** | A reference output file (usually PPM) compared byte-for-byte. |
| **ABI** | Application binary interface: handle layout, signal IDs, calling conventions. Private but stable within a major. |
| **`UMEM_*`** | Private allocation counters (`UMEM_LIVE_OBJECTS`, `UMEM_LIVE_BYTES`), read through `UMem_Stats` by leak tests. |
| **Agent context pack** | The focused set of files given to an AI agent for a task: root/module `AGENTS.md`, relevant PLAN sections, spec excerpt, baseline, exemplars. |

## Appendix E — Reference index (no duplication)

The detailed examples and scripts live in the sections below; this index points to them instead
of copying them.

| Topic | Location |
|---|---|
| Spec examples (`utcore`, `utwidgets`) | §3.11 |
| Full JSON Schema | Appendix A |
| Generated PL/I examples (IDs, API, types, slots, meta) | §4.9 |
| Generator CLI and outputs | §4.2–4.3 |
| Drift check and manifest | §5.2 |
| Docs template and example output | §6.1–6.3 |
| Test example and harness | §7.3, §7.8 |
| Local gate script | §8.1 |
| GitHub Actions matrix | §8.2 |
| Root `AGENTS.md` | §10.1 |
| Per-module `AGENTS.md` template | §10.2 |
| Task brief template | §10.3 |
| Pitfalls and review checklist | §10.5–10.6 |
| Quality metrics | §11 |
| Failure modes | §12 |
| Versioning and release checklist | §13 |
| Rollout milestones | §14 |
| Traceability to `PLAN.md` | Appendix B |
| Spec authoring checklist | Appendix C |

**External references**

- `PLAN.md` — scope, architecture, verified compiler baseline, phases, compiler policy.
- `docs/programming.md` — compiler usage, C interop, build commands.
- `docs/builtins.md` — PL/I built-in functions.
- `docs/pl_i_zos_6_2_language_reference.txt` — language semantics (source of truth).
- `docs/qt6-modules.md` — Qt 6 module scope and Ut inclusion/exclusion.
- `docs/compiler-baseline.md` — exact `pli` version, host triple, verified/blocked constructs.
- `docs/compiler-issues.md` — open compiler bugs, repros, affected phases.
- `docs/capabilities.md` — measured implementation and native-runtime evidence.
- `plans/REFINEMENT.md` — prioritized remaining corrective work.

**Maintenance rule:** when a section moves, update this index and Appendix B in the same
change. When a generated example changes, update §4.9 and the golden generator tests together.
When a gate changes, update §8.3 and the release checklist in §13.5 together.





