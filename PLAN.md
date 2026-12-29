# Ut — A Qt 5–Style UI Toolkit for PL/I

> **Revision note (2026-11-30).** This revision was checked against the actual `pli-llvm`
> compiler. It fixes invalid PL/I syntax from the previous draft, replaces the unworkable
> "no shim / direct C callbacks" assumptions with a verified poll-based PAL, and expands
> every phase with deliverables, gates, and acceptance tests.
>
> **Verification legend**
> - ✅ **verified** — compiled and ran with `pli` on 2026-11-30; see
>   [`docs/compiler-baseline.md`](docs/compiler-baseline.md) for the retained evidence.
> - ⚠️ **documented** — stated by the compiler documentation, not re-verified here.
> - ❌ **unsupported** — rejected or unreliable in the current compiler; treated as a gate.
>
> Complete PL/I examples are checked by `tools/check_docs.py`. If an example fails, treat it
> as a compiler bug or a documentation bug — do not "fix" it with a non-conforming workaround.
> See [`docs/compiler-issues.md`](docs/compiler-issues.md) and §2.4.

## Qt → Ut naming map

This project was renamed from **Qt-PLI** to **Ut**. All `Q`-prefixed identifiers, module names,
file names, and tool names became `U`-prefixed. Public procedures use `UType_Method`;
signals use `_Sig_`, tags use `UObj_Tag_`, and errors use `UErr_`. Internal `USLOT_*`,
structure fields, and `*_ARGS` templates remain uppercase. PAL procedure and event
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

## 0. How to use this plan

This is the authoritative implementation plan for Ut. It is written for an implementer
(human or AI agent) and is self-contained enough to start work without reading the previous
draft. The language reference `docs/pl_i_zos_6_2_language_reference.txt` (Enterprise PL/I for
z/OS 6.2) remains the source of truth for PL/I semantics; `docs/qt6-modules.md` is the scope
reference for Qt modules; `AI-IMPLEMENTATION.md` defines the spec-first workflow layered on
top of this plan.

**Conventions**

- **MUST / SHOULD / MAY** are normative.
- **Public API** means procedures exported from a package and listed in a spec.
- **Handle** means an opaque `POINTER`; user code never dereferences it.
- **Verified** examples are not pseudocode. They are small enough to compile as-is.
- **Compiler gate** means a phase cannot be declared complete while the named compiler
  limitation is open; file a bug and mark the phase blocked (do not work around it).

**Companion documents**

| Document | Purpose |
|---|---|
| `docs/pl_i_zos_6_2_language_reference.txt` | PL/I syntax and semantics (source of truth) |
| `docs/programming.md` | Compiler usage, C interoperability, supported constructs |
| `docs/builtins.md` | Built-in function reference |
| `docs/qt6-modules.md` | Qt 6 module list used for scope decisions |
| `docs/compiler-baseline.md` | Pinned compiler and retained construct probes |
| `docs/compiler-issues.md` | Current compiler blockers and reproduction commands |
| `plans/REFINEMENT.md` | Prioritized corrective work and unresolved release risks |
| `AI-IMPLEMENTATION.md` | Spec schema, generator, CI, agent workflow |
| `AGENTS.md` | Compact root agent guide; see `AI-IMPLEMENTATION.md` §10 |

---

## 1. What Ut is — and is not

**Ut is** a Qt 5-style, procedural UI toolkit written in PL/I. It provides the familiar
Qt concepts — objects, parent/child ownership, signals and slots, widgets, layouts, painting,
timers, an event loop — through a flat, C-style API of free procedures over opaque handles.

**Ut is not**

- a binding to the Qt library (no Qt, no C++ ABI, no `moc`, no `Q_OBJECT`);
- a Qt 6/QML/Quick implementation;
- a C++ class library with PL/I wrappers;
- a source-compatible reimplementation of every Qt 5 class.

Qt 5 is the **API model**, not a runtime dependency. Qt 6 module names are used only to decide
what is in scope and what is excluded. The library talks to the platform through a small PAL
(Platform Abstraction Layer), described in §7.

**Targets**

| Target | Backend | Status |
|---|---|---|
| Linux | Wayland (`libwayland-client`, `xdg-shell`) | v1 primary |
| macOS | Cocoa / Objective-C | v1 primary |
| Windows | WinAPI | v1 primary |
| Headless | In-memory PAL backend | v1 required for tests/CI |

**Language and compiler**

- Enterprise PL/I for z/OS 6.2 syntax/semantics, per the language reference.
- `pli-llvm` desktop compiler (binary `pli`); Linux, macOS, Windows hosts.
- Pure z/OS deployment is out of scope for v1.

**v1 success criteria**

1. A hello-world app opens a window, draws a label, and exits cleanly on Linux, macOS, and
   Windows.
2. A calculator-style app with buttons, a line edit, layouts, and keyboard input works.
3. A list/table demo displays and selects data.
4. Every public procedure has a spec entry and a self-checking test that prints `PASS`.
5. `ci/check.sh` passes: specs valid, no generated-code drift, all tests green.
6. No Qt in the dependency graph; the only native shim is the minimal C/Objective-C
   PAL shim described in §7.8.
7. Memory: a 10,000-iteration create/connect/emit/delete loop shows no unbounded growth.

---

## 2. Verified foundation (compiler baseline)

### 2.1 Toolchain

The compiler is a single driver, `pli`:

```bash
pli hello.pli -o hello            # compile + link
pli hello.pli --fsyntax-only      # parse + semantic analysis only
pli hello.pli -c -o hello.o       # object file
pli lib.pli --shared -o lib.so    # shared library (package must contain a MAIN)
pli -I include -c src/utcore/uobject.pli -o build/uobject.o
pli main.pli build/*.o -o build/app
```

Notes verified during this revision:

- `pli` accepts foreign `.o` files on the link line (used for the C shim). ✅
- A package with an `OPTIONS(MAIN)` procedure can be built with `--shared`. ✅
- A package without a MAIN can be compiled with `-c` and linked into a shared library with
  `cc -shared`. ✅
- The compiler may print a harmless warning about `pli_rtplat.bc` target triples differing
  from the host triple. ✅
- External symbols are lower-cased by default; use `EXTERNAL('ExactName')` for C names. ✅

### 2.2 Verified PL/I constructs

These constructs are used throughout the plan. Each was compiled and, where noted, run.

| Construct | Status | Notes / evidence |
|---|---|---|
| `PACKAGE ... EXPORTS(...) ... END` | ✅ | Exported procedures only; data names cannot be exported (`ADR-109`). |
| Package-level `STATIC` data | ✅ | Visible to sibling procedures; one copy per package. |
| `DCL 1 S BASED(P), 2 A ...` | ✅ | Based structure addressed through pointer `P`. |
| `S.A` (based reference) | ✅ | Uses the based variable's locator. |
| `P -> S.A` (locator-qualified) | ✅ | **Spaces are required** around `->`; `P->S.A` is mis-lexed. |
| `DCL 1 R LIKE URECT;` | ✅ | `LIKE` copies a structure template; usable for value types. |
| `ALLOCATE S SET(P)` / `FREE P -> S` | ✅ | Based structure allocation and release. |
| `DCL A(*) ... BASED(DP); ALLOCATE A(n) SET(DP);` | ✅ | Per-allocation extent; `A(i)` subscripting; `FREE DP -> A` or `FREE A`. |
| `DCL C(1) CHAR(1) BASED(DP); ALLOCATE C(n) SET(DP);` | ✅ | Byte buffers; copy with a loop. |
| `DCL S CHAR(*) VARYING` parameter | ✅ | Adjustable-length parameter; `LENGTH` is bytes. |
| `... RETURNS(CHAR(*) VARYING)` | ✅ | Caller-sized result buffer (ADR-152). |
| `DCL CB ENTRY(POINTER,POINTER,POINTER) VARIABLE;` | ✅ | Scalar entry variable; assign a procedure, then `CALL CB(...)`. |
| Entry variable as a procedure parameter | ✅ | Callback parameters cross modules. |
| Package-level procedure as a callback | ✅ | Must be exported if referenced from another module. |
| `DCL X FIXED BIN(31) VALUE(1);` (procedure-local) | ✅ | Protected named constant (ADR-108); assignment is diagnosed. Package-scope generated constants use `INITIAL` (P37). |
| `SELECT(N); WHEN(...) ... END;` | ✅ | Compiler extension (ADR-104). |
| `ON ERROR BEGIN; ... REVERT ERROR; END;` | ✅ | `ONCODE()` returns `1` inside the unit, not a condition code. |
| `OPTIONS(LINKAGE(SYSTEM)) EXTERNAL('name')` | ✅ | Calls C with C scalar/pointer conventions. |
| C function taking/returning `POINTER` | ✅ | `fill_rect(rp, ...)`, `p = call_make()` verified. |
| C function returning a `POINTER` to PL/I | ✅ | Used for shared buffers/handles. |
| No-argument PL/I procedure called from C | ✅ | `OPTIONS(LINKAGE(SYSTEM))`, scalar return. |
| `%REPLACE NAME BY value;` | ✅ | Compiler extension (ADR-077); useful for generated constants. |
| `CHAR(n) VARYINGZ` | ⚠️ | Documented for C `char *` interop (ADR-168); not re-verified here. |
| `UNALIGNED` structures | ⚠️ | Compiler extension (ADR-169); use only for ABI structs, not internal objects. |
| `DEFINED` overlays, `CONTROLLED` | ⚠️ | Supported, but not used in the v1 core; prefer `BASED` + explicit allocation. |
| `TASK` / fibers | ⚠️ | Supported; GUI remains single-threaded (§3.8). |

### 2.3 Compiler limitations and gates

These were observed during this revision. They shape the architecture; they are not optional
style preferences.

| Limitation | Evidence | Consequence / gate |
|---|---|---|
| Array and structure-member `ENTRY` variables are rejected | `DCL CB(5) ENTRY(...) VARIABLE;` and `2 CB ENTRY(...) VARIABLE` both fail with `ADR-171` | Signals/slots use a generated **scalar slot pool**, not an array of callbacks (§3.5, §4.4). Gate: file a compiler bug; the pool is the supported design until aggregate entry variables work. |
| `PROCEDURE` parameter lists take names only | `PROCEDURE(P POINTER, N FIXED BIN(31))` is a syntax error | Declare attributes in the procedure body: `PROCEDURE(P, N); DCL P POINTER; DCL N FIXED BIN(31);` |
| `PTR` is a compiler alias, not standard PL/I | `DCL X PTR;` compiles but `PTR` is not in the language reference | Use `POINTER` everywhere. |
| `OPTIONS(ASM)` is ignored with a warning | `DCL X ENTRY(...) OPTIONS(ASM) EXTERNAL;` | Use `OPTIONS(LINKAGE(SYSTEM))`; never rely on `ASM`. |
| `ENTRY('name')` is not valid | Use `EXTERNAL('name')` | `DCL F ENTRY(...) OPTIONS(LINKAGE(SYSTEM)) EXTERNAL('CreateWindowExA');` |
| `%DECLARE (A, B) FIXED;` is rejected | Parenthesized form fails | Use generated package-scope `INITIAL` constants; procedure-local `VALUE` is also legal. |
| `%ACTIVATE` does not make a bare `%DECLARE` name a runtime constant | `%ACTIVATE SIG; PUT LIST(SIG);` implicitly declared `SIG` as FLOAT | Generate `DCL ... INITIAL(n);` at package scope (or local `VALUE(n)`); never rely on `%ACTIVATE`. |
| `VALUE` is rejected on static storage | Package-scope `DCL X FIXED BIN(31) VALUE(1);` fails with `VALUE not allowed on STATIC variable` | Generated constants use package-scope `INITIAL` (P37); `VALUE` is procedure-local only. |
| `SUBSTR` on `BIT` strings is rejected | `SUBSTR(BITS, I, 1)` fails | Use a `FIXED BIN(31)` flag array for slot allocation. |
| `ADDR(procedure)` is rejected; `FETCH` is unsupported | `ADDR(T9)` and `FETCH('NAME')` fail | No dynamic procedure lookup; use the generated slot pool. |
| `STATIC INITIAL(NULL())` is rejected | “STATIC INITIAL requires constant expressions” | Omit `INITIAL`; `STATIC` pointers default to null. |
| `ONCODE()` returns 1 inside a unit, not a code | `ON ERROR` test printed `oncode 1` | Use `ONCODE()` only as a flag; use explicit `UErr_*` codes. |
| `PUT LIST` cannot print `POINTER` values | “POINTER value cannot be written with PUT LIST” | Tests compare pointers to `NULL()` or print an integer flag. |
| `BASED(locator)` must be declared where the locator is in scope | Package-level `BASED(CP)` with a procedure-local `CP` fails | Declare based views **inside each procedure**, with the locator in scope (§4.2). |
| `ALLOCATE` bounds on a scalar `CHAR` are rejected | `ALLOCATE BUF(10)` fails | Use a based array of `CHAR(1)`: `DCL C(1) CHAR(1) BASED(DP); ALLOCATE C(n) SET(DP);` |
| C → PL/I calls with parameters are unreliable | A C shim calling `pal_ev(void*)` crashed; no-arg calls work | The C shim never calls PL/I. PAL is **poll-based** (§3.3, §7). |
| PL/I entry variables are not C function pointers | Passing a PL/I entry variable to C hung | No direct PL/I callbacks into C; the shim owns OS callbacks and enqueues events. |
| Structure-valued C returns are diagnosed | Documented in `docs/programming.md` | C shims return scalars/pointers and use out-parameters for structs. |
| `EXPORTS` lists procedures only | `EXPORTS(UCALLED)` fails | Export a getter procedure (`UCALLED_GET`) instead of data. |
| `MAXLENGTH` is rejected | `tests/blocked/max_length.pli` | Checked-buffer APIs are blocked; do not substitute unchecked behavior. |
| Based-storage string results can be stale under default optimization | `tests/blocked/string_result_effects.pli`; `--no-memory-effects` avoids the symptom | One model/view result remains blocked; do not adopt the diagnostic compiler flag in product code. |

**Rule:** every limitation needs a minimal repro and an upstream compiler report. The slot
pool and polled PAL are supported architectural choices; the last two rows are unresolved
blockers. Neither has been filed upstream yet; `docs/compiler-issues.md` records their exact
reproduction commands and affected tests.

### 2.4 Compiler policy

1. `docs/pl_i_zos_6_2_language_reference.txt` is the source of truth for PL/I.
2. If `pli-llvm` rejects reference-conformant code, file a bug with a minimal repro; do not
   rewrite the code into a non-conforming workaround.
3. If a phase depends on an open compiler bug, mark the phase **blocked**; do not ship a
   silent workaround.
4. Keep a `docs/compiler-issues.md` log: issue link, minimal repro, affected modules/phases,
   status, and the exact test that will unblock it.
5. Pin the compiler version/commit used by CI; record it in `docs/compiler-baseline.md`.
6. PL/I source and generated code stays within columns 2–72. Keywords, types, and builtins are lowercase; public types/procedures use StartWithCapitals; locals/fields/labels are lowercase; constants keep canonical case. CI enforces this with `python3 tools/check_lowercase.py` (part of `ci/check.sh`).

### 2.5 Platform ABI reality: the shim is required

The previous draft said "no C++ shim" and implied no shim at all. That is not implementable:

- Wayland request functions (`wl_surface_attach`, `wl_surface_commit`, …) are `static inline`
  wrappers around `wl_proxy_marshal_flags`; they are **not exported symbols**. A PL/I
  `EXTERNAL ENTRY` cannot link to them. `xdg-shell` is a protocol extension that must be
  generated.
- Cocoa is Objective-C: messaging goes through `objc_msgSend`, selectors, and delegate
  objects. It cannot be expressed as plain C `EXTERNAL ENTRY` calls.
- WinAPI window procedures, Wayland listeners, and Cocoa delegates require C function
  pointers. PL/I entry variables are not C function pointers (verified: passing one to C
  hangs).
- C functions that return structures by value are not supported by the current PL/I C
  interop.

**Resolution:** allow a **minimal C / Objective-C shim** (no C++, no Qt) per platform. The
shim owns OS callbacks, protocol stubs, and text rasterization; it **never calls back into
PL/I**. It communicates with PL/I through a polled event queue and explicit present/measure
calls. The PL/I side remains the application and widget logic. This preserves the original
"no C++" constraint while making the plan implementable.

Shim size target: **≤ 2,000 lines per platform**, audited, with a C header that matches the
PL/I declarations. The shim is not a general-purpose binding layer; it is the thinnest
possible adapter for the OS ABI.

---

## 3. Architecture

### 3.1 Layering

```
PL/I application
  -> Ut public API        (PL/I packages: utcore, utgui, utwidgets, ...)
  -> Ut internals         (object model, layouts, painting, event dispatch)
  -> PAL                  (PL/I API; exactly one backend is linked)
  -> Backend PL/I         (pal_wayland.pli / pal_cocoa.pli / pal_win.pli / pal_headless.pli)
  -> C / Objective-C shim     (OS ABI, protocol stubs, callbacks, text)  [not present in headless]
  -> OS
```

The public API is pure PL/I. The PAL is a PL/I API; backends are PL/I packages. The C shim is
an implementation detail of a backend and is never visible to application code.

### 3.2 Object model

- Every object is an opaque `POINTER` to a heap block. The first bytes of every object are a
  `UOBJECT` header (type tag, flags, parent, child/sibling links, connection list, name,
  property list, user data).
- There is **no inheritance in data** and no vtables. "Is-a" is a type tag plus shared helper
  procedures. A `UWIDGET` handle's first bytes are layout-compatible with `UOBJECT`, so common
  operations use a `UOBJECT` based view at the same address.
- Public procedures take handles; internal procedures take handles and validate the tag.
- Parent/child ownership: `UObject_New(parent)` appends to the parent's child list;
  `UObject_Delete` deletes children first, disconnects connections, frees owned strings and
  properties, removes itself from its parent, and frees the block.
- Handles are never recycled while a connection or layout references them. `UObject_Delete`
  removes all connections where the object is sender or receiver.

### 3.3 Event loop and PAL contract

The event loop is **poll-based**, not callback-based:

```
UApplication_Exec:
  loop:
    PAL_WAIT_EVENT(event, timeout)       /* backend fills a PAL_EVENT */
    if event: UAPPLICATION_DISPATCH(event)
    UTIMER_PROCESS()
    UPOSTED_EVENT_PROCESS()
    if quit requested: break
```

The C shim's OS callbacks (WndProc, Wayland listeners, Cocoa delegate methods) only **enqueue**
events. They never call PL/I. `PAL_WAIT_EVENT` blocks on a condition variable or `poll()` with
a timeout; `PAL_POLL_EVENT` is the non-blocking variant. The headless backend implements the
same contract in pure PL/I.

This design:

- avoids the unsupported C→PL/I callback path;
- makes the event loop deterministic and testable;
- lets the headless backend inject scripted events;
- keeps the shim small and auditable.

### 3.4 Painting and presentation

- Widgets paint into a `UIMAGE` (32-bit ARGB, premultiplied? see below) owned by the widget or
  the top-level window.
- `UPAINTER_*` procedures draw rectangles, lines, images, and text into the image.
- On `UEVENT_PAINT`, the top-level window calls `PAL_PRESENT(window, image_data, w, h, stride)`.
- The backend copies/converts the buffer into the OS surface:
  - Wayland: `wl_shm` buffer, `wl_surface_attach` + `wl_surface_commit`;
  - WinAPI: `StretchDIBits` into the window DC;
  - Cocoa: `CGImage`/`CALayer` or `NSBitmapImageRep` drawing;
  - headless: copy into a test buffer / PPM file.
- Pixel format: **0xAARRGGBB**, stored as 32-bit words (little-endian memory order B,G,R,A).
  Alpha is straight (non-premultiplied) in the PL/I API; the backend converts to the platform's
  expected format (premultiplied for Cocoa, XRGB for opaque Wayland buffers).
- Text is rasterized by the shim into the PL/I buffer (`PAL_TEXT_DRAW`), because font
  rasterization/shaping is platform-specific and expensive to reimplement. Layout and
  composition remain in PL/I.
- The PL/I raster core handles: solid fills, 1-pixel lines, rectangle outlines, image blits,
  alpha blending, clipping, and integer translation. Paths, gradients, and anti-aliased
  primitives are v2.

### 3.5 Signals and slots

Qt 5 signal/slot semantics, implemented without aggregate `ENTRY` variables:

- **One callback ABI for everything:**
  `ENTRY(POINTER receiver, POINTER sender, POINTER args) VARIABLE`.
  `args` points to a generated, signal-specific argument struct; it is valid only for the
  duration of the callback.
- **Slot pool:** a generated package declares `USLOT_MAX` scalar `ENTRY` variables
  (`USLOT_001` … `USLOT_N`) and a `USLOT_USED` flag array. `USLOT_ALLOC` finds a free index;
  `USLOT_SET` assigns the callback via a generated `SELECT`; `USLOT_FREE` releases it;
  `USLOT_INVOKE` calls the selected scalar entry variable.
- **Connection node:** `{ next, receiver, signal_id, slot_index, flags }`. It stores an
  integer slot index, not an entry variable.
- **`UObject_Connect(sender, signal_id, receiver, callback)`** allocates a slot, stores the
  callback, prepends a connection node to the sender's list, and returns `UErr_None` or
  `UErr_No_Slot`.
- **`UObject_Emit(sender, signal_id, args)`** walks the sender's connection list, filters by
  `signal_id`, and calls `USLOT_INVOKE(slot, receiver, sender, args)`.
- **Disconnect:** remove the node and free the slot. If a callback disconnects itself during
  emission, the current emit uses a saved `next` pointer and defers freeing until the walk
  completes; a `CONN_BUSY` flag implements this.
- **Lifetime:** `UObject_Delete` disconnects all connections where the object is sender or
  receiver before freeing it.
- **Threading:** v1 connections are direct and must be made/emitted on the GUI thread.
  Queued connections are v2.
- **Slot procedures must be package-level or external procedures**, not nested procedures.
  Nested procedures capture enclosing state and are not safely callable through an entry
  variable (observed crash); the compiler does not diagnose it. Document this in `AGENTS.md`.

The slot pool size is generated (`USLOT_MAX`, default 256). Increase it in the spec/generator
if an application needs more simultaneous connections. The generated `SELECT` is large but
mechanical; a binary dispatch tree can replace it later without changing the API.

### 3.6 Memory model

- **Ownership:** constructors return owned handles. Getters return borrowed handles/pointers
  valid until the next mutation or until the owner is deleted.
- **Parent-owned:** child objects are deleted with the parent. `UObject_Delete(child)` also
  removes it from the parent's list. `NULL()` deletion is a no-op.
- **Strings:** `UString_From_Utf8` allocates a new handle; `UString_Delete` frees it.
  `UString_Length` returns the byte count and `UString_Copy_To` copies into a caller-owned
  PL/I string. No public `USTRING_DATA` accessor exists.
- **Signal args:** borrowed, valid only during the callback. Queued connections must copy.
- **No cycles:** the parent/child tree must be acyclic. Layouts and connections hold borrowed
  references, not ownership.
- **Allocation accounting:** private `UMEM_LIVE_OBJECTS` and `UMEM_LIVE_BYTES` counters are
  read through `UMem_Stats`; they are not public constants. Tests assert that counts return
  to baseline.
- **Failure:** allocation failure sets `UErr_Out_Of_Memory`; constructors return `NULL()`.
  API boundaries catch PL/I conditions and convert them to declared `UErr_*` codes rather
  than inventing an undeclared internal error.

### 3.7 Strings and text

- Internal encoding: **UTF-8 bytes**. PL/I `CHARACTER` is byte-oriented; `LENGTH` returns
  bytes, not code points. `UString_Length` likewise returns bytes. Code-point counting is
  not a current public API.
- `UString_From_Utf8(CHAR(*) VARYING)` copies bytes, including embedded NULs (the handle
  stores an explicit length).
- `UString_Copy_To(US, CHAR(*) VARYING)` copies bytes into a caller buffer, truncating to the
  caller's maximum; it returns `void`, not a copied-byte count.
- `UString_To_Utf8(US) RETURNS(CHAR(*) VARYING)` is a convenience with a caller-sized result;
  document truncation. Checked-buffer APIs remain blocked by the compiler's missing
  `MAXLENGTH` support (`docs/compiler-issues.md`).
- C boundaries use explicit lengths or a verified NUL-terminated representation; embedded
  NULs truncate at a NUL-terminated boundary. Do not assume unverified string interop.
- Text rendering accepts UTF-8 bytes; the shim performs shaping/fallback. v1 targets Latin
  scripts with basic kerning; complex shaping (Arabic, Indic) is v2.
- No locale-dependent case folding or collation in v1.

### 3.8 Threading

- All GUI objects, signals, layouts, and painting are **GUI-thread only**.
- The PAL event queue is thread-safe; OS callbacks may enqueue from other threads.
- Timers and queued signal emissions are processed on the GUI thread through
  `UObject_Emit_Queued`, `UObject_Process_Queued`, and application event processing.
- Worker threads may use pure PL/I data structures that are not shared with the GUI. There
  is no public `UOBJECT_POST` API.
- The PL/I runtime's tasks/fibers are not used for GUI concurrency in v1.

### 3.9 Error model

- Procedures that can fail return `FIXED BIN(31)`: `UErr_None` (0) or a declared negative
  `UErr_*` value. The current utcore errors are `UErr_Out_Of_Memory`,
  `UErr_Invalid_Argument`, and `UErr_No_Slot`; there is no `UERR_INTERNAL`.
- Constructors return `NULL()` on failure and set the last error.
- `UError_Last()` returns the last error code (currently global, GUI-thread-only state).
- `UError_Text(code)` returns a static UTF-8 string.
- Where implemented, API boundaries convert supported PL/I conditions to a declared error
  and restore the previous condition handler before returning. Do not claim blanket condition
  containment without a test.
- `ONCODE()` is used only as a flag (it returns 1 inside a unit in this compiler); do not use it
  as a condition code.
- Programming errors (invalid handle tag, null required pointer) are detected by assertions in
  debug builds; release builds return `UErr_Invalid_Argument` where practical.

### 3.10 Naming and API conventions

| Kind | Convention | Example |
|---|---|---|
| Public procedure | `U<Type>_<Method>` | `UWidget_Show`, `ULabel_Set_Text` |
| Constructor | `U<Type>_New` | `UObject_New` |
| Destructor | `U<Type>_Delete` | `UString_Delete` |
| Getter | `U<Type>_<Property>` | `ULabel_Text` |
| Setter | `U<Type>_Set_<Property>` | `ULabel_Set_Text` |
| Signal constant | `<Owner>_Sig_<Pascal_Snake>` | `UPushButton_Sig_Clicked` |
| Event constant | `UEVENT_<UPPER_SNAKE>` | `UEVENT_PAINT` |
| Error constant | `UErr_<Pascal_Snake>` | `UErr_Out_Of_Memory` |
| Type tag | `UObj_Tag_<TypeName>` | `UObj_Tag_Widget` |
| Handle type | `U<Type>` (documentation only; PL/I has no typedef) | `UWidget` → `POINTER` |
| Value template | Uppercase structure, used via `LIKE` | `URECT`, `UPOINT`, `USIZE` |
| Signal args template | Uppercase owner/signal plus `_ARGS` | `UPUSHBUTTON_CLICKED_ARGS` |
| Package | uppercase, no underscores | `UTCORE`, `UTGUI`, `UTWIDGETS` |
| Source file | lowercase | `uobject.pli`, `uwidget.pli` |
| Generated header | `<module>_<kind>.inc` | `include/utcore_ids.inc` |
| Test file | `t_<module>_<procedure>.pli` | `t_utcore_uobject_new.pli` |

Public procedures use `POINTER` (never `PTR`). Parameters are declared in the procedure body.
Value types are passed by reference (PL/I default) or via out-parameters; they are not exposed
to C.

---

## 4. PL/I idioms (compile-checked)

### 4.1 Package skeleton

```pli
 utwidgets: package exports(UWidget_Show, ULabel_New,
   ULabel_Set_Text);

  UWidget_Show: procedure(w);
    dcl w pointer;
 /* body */
  end UWidget_Show;

  ULabel_New: procedure(text) returns(pointer);
    dcl text char(*) varying;
 /* allocate and return a handle */
    return(null());
  end ULabel_New;

  ULabel_Set_Text: procedure(w, text);
    dcl w pointer;
    dcl text char(*) varying;
 /* body */
  end ULabel_Set_Text;

 end utwidgets;
```

Rules:

- `EXPORTS` lists **procedures only**; export a getter for data you want to expose.
- Do not declare exported procedures `EXTERNAL` inside their own package; define them.
- Sibling procedures can call each other without forward declarations (cousin calls work).
- To call a procedure from another package/module, declare it `EXTERNAL` in the caller.

### 4.2 Based views and locators

A `BASED` declaration must be in the same scope as its locator. The common pattern is to
declare a small view inside each procedure:

```pli
 UObject_Tag: procedure(h) returns(fixed bin(31));
  dcl h pointer;
  dcl 1 UObject based(h),
      2 tag fixed bin(31),
      2 flags fixed bin(31);
  return(UObject.tag);
 end UObject_Tag;
```

Both forms below are valid and equivalent:

```pli
 UObject.tag = 1; /* based reference */
 h -> UObject.tag = 1; /* locator-qualified; spaces required */
```

**Do not** write `H->UOBJECT.TAG` (no spaces) or `H.TAG` (the locator is not a structure).
**Do not** declare a package-level `BASED(CP)` when `CP` is a procedure-local pointer; the
compiler rejects it.

### 4.3 PAL binding (PL/I → C)

```pli
 /* platform/x11/pal_x11.pli — declarations of the C shim */
 dcl palx_init entry() returns(fixed bin(31))
    options(linkage(system)) external('palx_init');

 dcl palx_poll_event entry(pointer) returns(fixed bin(31))
    options(linkage(system)) external('palx_poll_event');

 dcl palx_present entry(pointer, fixed bin(31), fixed bin(31),
   fixed bin(31), pointer)
    options(linkage(system)) external('palx_present');
```

Matching C functions in `platform/x11/pal_x11_shim.c`:

```c
int  palx_init(void);
int  palx_poll_event(void *event_ptr);
void palx_present(void *pixels, int width, int height, int stride, void *window);
```

Rules:

- Use `OPTIONS(LINKAGE(SYSTEM))`; `OPTIONS(ASM)` is ignored.
- Use `EXTERNAL('ExactName')` for mixed-case C symbols.
- Pass structs by pointer (`ADDR(struct)`); C returns structs via out-parameters.
- The shim never calls PL/I. It enqueues events; PL/I polls.
- The shim's C structs must match the PL/I declarations; add `_Static_assert` checks in C and
  a layout test in PL/I.

### 4.4 Signals/slots (generated slot pool)

The canonical implementation is generated [`src/utcore/gen_utslots.pli`](src/utcore/gen_utslots.pli).
It provides 256 scalar `ENTRY(POINTER, POINTER, POINTER) VARIABLE` slots, allocation/free,
assignment, and dispatch. `USLOT_INVOKE` has an `OTHERWISE RETURN` arm so an invalid index does
not fall through into undefined behavior.

[`src/utcore/uobject.pli`](src/utcore/uobject.pli) owns the private connection and object
layouts and implements direct and queued delivery. Direct emission saves the next connection
before invoking a callback; disconnection during emission is deferred and reclaimed at the
outermost emission boundary. Queued emission copies the argument bytes, and object destruction
cancels queued sends before deleting children and emitting `UObject_Sig_Destroyed`. After that
emission it disconnects inbound and outbound connections, detaches/unregisters the object, and
frees its storage. Do not copy those private layouts into examples; use the public generated
declarations and the signal argument templates described in §3.4.

Callback:

```pli
 on_click: procedure(receiver, sender, args);
  dcl receiver pointer;
  dcl sender pointer;
  dcl args pointer;
  dcl 1 a based(args),
      2 checked fixed bin(31);
 /* use CHECKED */
 end on_click;
```

The callback must be a package-level or external procedure. A nested procedure that captures
enclosing state is not safe; the compiler does not diagnose it.

### 4.5 Containers

Use a linked list for `UList` (O(n) access, O(1) append/remove with a tail pointer) and a
growable array for `UVector` when contiguous storage is required.

The declarations below are **templates** at package scope. A based view is declared inside the
procedure where its locator is in scope; this is the verified pattern (P3, P32, P34).

```pli
 /* UList header template */
 dcl 1 UList,
    2 count fixed bin(31),
    2 head pointer,
    2 tail pointer;

 /* node template */
 dcl 1 ulist_node,
    2 next pointer,
    2 prev pointer,
    2 item pointer;
```

```pli
 UList_New: procedure() returns(pointer);
  dcl ul pointer;
  dcl 1 l based(ul) like UList;

  allocate l set(ul);
  l.count = 0;
  l.head = null();
  l.tail = null();
  return(ul);
 end UList_New;

 UList_Append: procedure(ul, item);
  dcl ul pointer;
  dcl item pointer;
  dcl np pointer;
  dcl tp pointer;
  dcl 1 l based(ul) like UList;
  dcl 1 n based(np) like ulist_node;
  dcl 1 p based(tp) like ulist_node;

  allocate n set(np);
  n.next = null();
  n.prev = l.tail;
  n.item = item;
  if l.tail = null() then l.head = np;
  else do;
    tp = l.tail;
    p.next = np;
  end;
  l.tail = np;
  l.count = l.count + 1;
 end UList_Append;
```

`UList_Append` links the new node after the old tail. `P` is a second view for `TP`, so the
old tail's `NEXT` pointer is updated without duplicating declarations. `UList_Delete` walks
`HEAD`/`NEXT`, frees each node, then the header; it uses the same based-view pattern.

A growable `UVector` uses a based array:

```pli
 dcl 1 UVector,
    2 count fixed bin(31),
    2 cap fixed bin(31),
    2 data pointer;

 uvector_grow: procedure(uv, new_cap);
  dcl uv pointer;
  dcl new_cap fixed bin(31);
  dcl dp pointer;
  dcl old_dp pointer;
  dcl i fixed bin(31);
  dcl 1 v based(uv) like UVector;
  dcl items(1) pointer based(dp);
  dcl old_items(1) pointer based(old_dp);

  allocate items(new_cap) set(dp);
  old_dp = v.data;
  do i = 1 to v.count;
    items(i) = old_items(i);
  end;
  if old_dp ^= null() then free old_items;
  v.data = dp;
  v.cap = new_cap;
 end uvector_grow;
```

`UVECTOR_GROW` is O(n); call sites double the capacity (`NEW_CAP = MAX(4, V.CAP * 2)`).
Access is O(1) after setting a local `DP = V.DATA` and declaring
`DCL ITEMS(1) POINTER BASED(DP);`. Both snippets compile with the pinned compiler
(P32, P34, P35).

### 4.6 Strings

```pli
 dcl 1 UString,
    2 len fixed bin(31),
    2 cap fixed bin(31),
    2 data pointer;

 UString_From_Utf8: procedure(text) returns(pointer);
  dcl text char(*) varying;
  dcl us pointer;
  dcl dp pointer;
  dcl n fixed bin(31);
  dcl i fixed bin(31);
  dcl 1 s based(us) like UString;
  dcl chars(1) char(1) based(dp);

  n = length(text);
  allocate s set(us);
  s.len = n;
  s.cap = max(n, 1);
  allocate chars(s.cap) set(dp);
  s.data = dp;
  do i = 1 to n;
    chars(i) = substr(text, i, 1);
  end;
  return(us);
 end UString_From_Utf8;
```

`UString_From_Utf8` allocates the handle and `MAX(N,1)` bytes as a `CHAR(1)` based array, then
copies the bytes. `UString_Copy_To` walks `LEN`/`DATA` and appends to the caller's
`CHAR(*) VARYING`; `UString_Delete` frees the data block, then the handle. The allocation/copy
pattern is compile-checked and round-trips UTF-8 bytes (probe P31 in
`docs/compiler-baseline.md`). The snippet omits
`ON ERROR`/`UError_Set` for brevity; API boundaries add them (§4.7).

### 4.7 Error handling

```pli
 UObject_New: procedure(parent) returns(pointer);
  dcl parent pointer;
  dcl h pointer;
  on error begin;
    call UError_Set(UErr_Out_Of_Memory);
    revert error;
    return(null());
  end;
 /* allocate; on failure: */
  call UError_Set(UErr_Out_Of_Memory);
  return(null());
 end UObject_New;
```

`ONCODE()` is a flag in this compiler. Use explicit error codes. Always `REVERT` before
returning from an ON-unit to avoid leaking the handler into the caller.

### 4.8 Main application / event loop

<!-- ut-example-source: examples/hello.pli -->
<!-- ut-example: run -->
```pli
 hello: proc options(main);

 %xinclude utcore_ids;
 %xinclude utcore_api;
 %xinclude utwidgets_ids;
 %xinclude utwidgets_api;

   declare
     application pointer,
     window pointer,
     label pointer;

   on error begin; put skip list('fail hello'); stop; end;

   application = UApplication_New();
   if application = null() then do;
     put skip list('fail application'); stop;
   end;

   window = UMainWindow_New();
   if window = null() then do;
     put skip list('fail window'); stop;
   end;
   call UMainWindow_Set_Window_Title(window, 'Hello Ut');

   label = ULabel_New(window);
   if label = null() then do;
     put skip list('fail label'); stop;
   end;
   call ULabel_Set_Text(label, 'Hello, world!');

   call UMainWindow_Set_Central_Widget(window, label);
   call UMainWindow_Show(window);

   call UApplication_Quit(application);
   if UApplication_Exec(application) ^= 0 then do;
     put skip list('fail exec'); stop;
   end;

   call UMainWindow_Delete(window);
   call UApplication_Delete(application);
   put skip list('pass hello');
 end;
```

`UApplication_Exec` returns 0 on normal quit, a negative `UErr_*` on failure. The event loop is
described in §3.3; it calls `PAL_WAIT_EVENT`, dispatches, processes timers and posted events,
and checks the quit flag.

### 4.9 Generated constants

Generated API includes use package-scope `INITIAL` constants, not `%DECLARE`/`%ACTIVATE`:

```pli
 /* include/pal_ids.inc — GENERATED, do not edit */
 dcl uevent_none fixed bin(31) initial(0);
 dcl UEVENT_PAINT fixed bin(31) initial(1);
 dcl UEVENT_RESIZE fixed bin(31) initial(2);

 /* include/utcore_ids.inc — GENERATED, do not edit */
 dcl UObject_Sig_Destroyed fixed bin(31) initial(1);
 dcl UErr_None fixed bin(31) initial(0);
 dcl UErr_Out_Of_Memory fixed bin(31) initial(-1);
```

`VALUE` constants are protected, but the compiler rejects `VALUE` on static storage, which is
what a package-scope generated include creates. Generated constants therefore use `INITIAL`
and are read-only by convention; lint rule L033 rejects assignments to them. Inside a
procedure, `VALUE` remains legal for local constants (P24). This is the supported replacement
for the previous `%DECLARE`/`%ACTIVATE` approach (P37).

### 4.10 Common pitfalls

1. **Parameter attributes go in the body**, not the `PROCEDURE` list.
2. **Use `POINTER`, not `PTR`.**
3. **Spaces around `->`**: `P -> S.A`, not `P->S.A`.
4. **Based views live with their locator**, inside the procedure.
5. **No aggregate `ENTRY` variables**; use the slot pool.
6. **No nested callbacks**; use package-level/external procedures.
7. **No `OPTIONS(ASM)`**; use `OPTIONS(LINKAGE(SYSTEM))`.
8. **No `EXTERNAL ENTRY('name')`**; use `EXTERNAL('name')`.
9. **No `%DECLARE`/`%ACTIVATE` runtime constants**; use package-scope `INITIAL`
   (procedure-local `VALUE` is allowed).
10. **No `SUBSTR` on bits**; use flag arrays.
11. **`ONCODE()` is a flag**, not a code.
12. **`PUT` cannot print pointers**; compare to `NULL()` or print a flag.

---

## 5. Module layout and dependencies

```
Xt/
  include/
    ut.inc                 # umbrella include for applications
    ut_types.inc           # public value types (URECT, UPOINT, USIZE, ...)
    ut_internal.inc        # internal shared declarations
    utcore_ids.inc utcore_api.inc utcore_types.inc
    utgui_ids.inc utgui_api.inc utgui_types.inc
    utwidgets_ids.inc utwidgets_api.inc utwidgets_types.inc
    utmodelview_ids.inc utmodelview_api.inc utmodelview_types.inc
    pal_ids.inc
  src/
    utcore/
      uobject.pli ustring.pli uvariant.pli upoint.pli usize.pli urect.pli
      uevent.pli uapplication.pli utimer.pli containers.pli uerror.pli umem.pli
      gen_utcore_meta.pli gen_utslots.pli
    utgui/
      ucolor.pli ufont.pli upen.pli ubrush.pli uimage.pli upainter.pli raster.pli text.pli
      gen_utgui_meta.pli
    utwidgets/
      uwidget.pli ulabel.pli upushbutton.pli ucheckbox.pli uradiobutton.pli
      ulineedit.pli utextedit.pli ucombobox.pli uspinbox.pli uslider.pli uprogressbar.pli
      uframe.pli ugroupbox.pli utabwidget.pli usplitter.pli uscrollarea.pli
      umainwindow.pli udialog.pli umessagebox.pli ufiledialog.pli
      ulayout.pli uboxlayout.pli ugridlayout.pli uformlayout.pli
      uaction.pli umenu.pli umenubar.pli utoolbar.pli ustatusbar.pli
      gen_utwidgets_meta.pli
    utmodelview/
      uabstractitemmodel.pli ustringlistmodel.pli ustandarditemmodel.pli
      ulistview.pli utableview.pli umodelindex.pli uitemselectionmodel.pli
      gen_utmodelview_meta.pli
    utnetwork/  utsq/  utxml/  utopengl/  utprint/     # implemented modules
  platform/
    pal.pli                         # common headless PAL
    wayland/   pal_wayland.pli      # native integration not implemented
    cocoa/     pal_cocoa.pli pal_cocoa_shim.m
     win/     pal_win.pli        # native integration not implemented
    x11/       pal_x11.pli pal_x11_shim.c
  specs/
    spec.schema.json utcore.json utgui.json utwidgets.json utmodelview.json pal.json ...
  tools/
    utpligen.py  utpli/  run_tests.py  build.py  requirements.txt
  ci/
    check.sh  check_spec.sh  matrix.md
  tests/
    t_utcore_*.pli t_utgui_*.pli t_utwidgets_*.pli t_pal_*.pli
    golden/*.ppm
  examples/
    hello.pli calculator.pli tabs.pli listview.pli spec_inspector.pli
  docs/
    pl_i_zos_6_2_language_reference.txt programming.md builtins.md qt6-modules.md
    compiler-baseline.md compiler-issues.md api/  design/
  AGENTS.md
  PLAN.md
  AI-IMPLEMENTATION.md
```

**Dependency graph (v1):**

```
utcore  <- utgui  <- utwidgets  <- utmodelview
   ^         ^           ^
   |         |           |
  PAL    platform      (backends link PAL + shim)
```

- `utcore` depends only on the PL/I runtime and the PAL event types.
- `utgui` depends on `utcore` and the PAL (for text/present).
- `utwidgets` depends on `utgui` and `utcore`.
- `utmodelview` depends on `utcore`, `utgui`, `utwidgets`.
- Optional modules declare their actual dependencies; only modules that need one use a native
  C library. PAL remains independent of `utcore`.
- No cycles. The spec lint enforces this.

**Public vs internal**

- `include/ut.inc` is for application code. It declares public procedures `EXTERNAL` and
  includes generated `INITIAL` constants and value-type templates.
- Implementing packages do **not** include their own public declarations (that would conflict
  with the definitions). They include `ut_internal.inc` for shared types/constants.
- A procedure is public only if it is listed in `EXPORTS` and in the spec. Everything else is
  internal and may change.

---

## 6. API surface by module (v1)

The tables below are the scope contract. The spec files are authoritative for signatures;
this section is the design intent.

### 6.1 utcore

The representative APIs below are examples, not a substitute for `specs/utcore.json`.

| Area | Current public procedures | Notes |
|---|---|---|
| Object | `UObject_New`, `UObject_Delete`, `UObject_Parent`, `UObject_Set_Parent`, `UObject_Tag`, `UObject_Set_Object_Name`, `UObject_Object_Name` | Parent/child ownership; no public children-enumeration procedure. |
| Signals | `UObject_Connect`, `UObject_Disconnect`, `UObject_Disconnect_All`, `UObject_Emit`, `UObject_Emit_Queued`, `UObject_Process_Queued` | Scalar slot pool; direct and queued delivery. |
| Properties | `UObject_Property_Get`, `UObject_Property_Set`, `UObject_Property_Names` | `UVariant` values; property bag. |
| Strings | `UString_From_Utf8`, `UString_Delete`, `UString_Length`, `UString_Copy_To`, `UString_To_Utf8`, `UString_Append`, `UString_Compare` | UTF-8 bytes; embedded NULs in handles. |
| Variants/containers | `UVariant_*`, `UList_*`, `UVector_*`, `UMap_*` | Spec-defined constructors, accessors, mutation, and deletion. |
| Geometry | `UPoint_*`, `USize_*`, `URect_*` | Value templates via `LIKE`; scalar parameters/results. |
| Application/timers | `UApplication_*`, `UTimer_*` | One application; GUI-thread event and timer processing. |
| Errors/memory | `UError_Last`, `UError_Text`, `UError_Set`, `UMem_Stats` | Declared errors and private allocation counters. |

PAL event IDs are generated in `pal_ids.inc`; utcore does not export `UEVENT_TYPE`
or other event-field accessors.

### 6.2 utgui

| Area | Representative procedures | Notes |
|---|---|---|
| Color/font | `UColor_*`, `UFont_*` | Colors and font properties. |
| Pen/brush | `UPen_*`, `UBrush_*` | Solid painting attributes. |
| Image | `UImage_New`, `UImage_Delete`, `UImage_Width`, `UImage_Height`, `UImage_Stride`, `UImage_Bits`, `UImage_Fill`, `UImage_Save_Ppm` | 32-bit ARGB and PPM evidence. |
| Painter | `UPainter_Begin`, `UPainter_End`, `UPainter_Set_Pen`, `UPainter_Set_Brush`, `UPainter_Set_Font`, `UPainter_Set_Clip_Rect`, `UPainter_Translate`, `UPainter_Fill_Rect`, `UPainter_Draw_Rect`, `UPainter_Draw_Line`, `UPainter_Draw_Image`, `UPainter_Draw_Text` | Software raster plus PAL text/presentation. |
| Text | `UText_Width`, `UText_Height`, `UText_Ascent`, `UText_Descent` | UTF-8 measurement through PAL. |

### 6.3 utwidgets

Use the actual `U<Type>_<Method>` names in `specs/utwidgets.json`; wildcard names in
older drafts are not callable APIs.

| Group | Representative types/procedures | Notes |
|---|---|---|
| Base | `UWidget_New`, `UWidget_Delete`, `UWidget_Show`, `UWidget_Hide`, `UWidget_Is_Visible`, `UWidget_Set_Geometry`, `UWidget_X`, `UWidget_Y`, `UWidget_Width`, `UWidget_Height`, `UWidget_Update` | Top-level with a null parent; child painting. |
| Leaves | `ULabel_*`, `UPushButton_*`, `UCheckbox_*`, `URadioButton_*`, `ULineEdit_*`, `UTextEdit_*`, `UComboBox_*`, `USpinBox_*`, `USlider_*`, `UProgressBar_*` | Spec-defined construction, properties, and signals. |
| Containers | `UFrame_*`, `UGroupBox_*`, `UTabWidget_*`, `USplitter_*`, `UScrollArea_*` | Clipping/scrolling as specified. |
| Top-level | `UMainWindow_*`, `UDialog_*`, `UMessageBox_*`, `UFileDialog_*` | Basic windows and dialogs. |
| Layouts | `ULayout_*`, `UBoxlayout_*`, `UGridlayout_*`, `UFormlayout_*` | See §6.4 and exact spec spelling. |
| Menus/actions | `UAction_*`, `UMenu_*`, `UMenuBar_*`, `UToolBar_*`, `UStatusBar_*` | In-window menus; native integration deferred. |

Signals include `UPushButton_Sig_Clicked`, `UCheckbox_Sig_Toggled`,
`ULineEdit_Sig_Text_Changed`, `ULineEdit_Sig_Return_Pressed`,
`UComboBox_Sig_Current_Index_Changed`, `USlider_Sig_Value_Changed`, and
`UAction_Sig_Triggered`. Destruction uses `UObject_Sig_Destroyed`.

### 6.4 Layouts

- `ULAYOUT` is an abstract internal handle with box/grid/form tags.
- `ULayout_Add_Widget`, `ULayout_Add_Layout`, `ULayout_Set_Contents_Margins`,
  `ULayout_Set_Spacing`, `ULayout_Activate`, `ULayout_Size_Hint`, and
  `ULayout_Minimum_Size` implement the common layout operations; use the spec for exact
  signatures.
- Box layout distributes extra space by stretch and honors size constraints. Grid layout
  uses row/column spans; form layout provides label/field pairs.
- Constraint solving, baseline alignment, and RTL mirroring are not v1 features.

### 6.5 Model/view

- `UABSTRACTITEMMODEL` is an interface concept; concrete models include
  `USTRINGLISTMODEL` and `USTANDARDITEMMODEL`.
- `UMODELINDEX` is a value template with row/column/internal fields and the specified
  `UModelIndex_*` accessors.
- `ULISTVIEW`, `UTABLEVIEW`, and `UTREEVIEW` expose model data, headers, current cells,
  and selection through their specified APIs. `UITEMSELECTIONMODEL` owns selection state;
  `USORTFILTERPROXYMODEL` provides sorting/filtering.
- Generated signal argument overlays must use the generated alphabetical field order.

### 6.6 Optional modules (Phase 7)

| Module | Scope | Dependency/readiness |
|---|---|---|
| `utnetwork` | `UTcpSocket`, `UNetworkAccessManager` HTTP GET | OS sockets; HTTP/TLS/error behavior experimental. |
| `utsq` | `USqlDatabase`, `USqlQuery` | SQLite; text/error/lifetime work remains. |
| `utxml` | `UXmlDocument`, `UXmlElement` | XML parsing and traversal. |
| `utopengl` | OpenGL widget/context | Experimental; no rendering-readiness claim. |
| `utprint` | Printer/page settings | Experimental; no document-output-readiness claim. |

Historical release contents do not establish current readiness. Use
`docs/capabilities.md` for measured evidence and complete optional components one at
a time.

---

## 7. PAL contract

### 7.1 Event types

The generated PAL events are `UEVENT_PAINT`, `UEVENT_QUIT`, `UEVENT_RESIZE`,
`UEVENT_KEY`, `UEVENT_MOUSE`, `UEVENT_TIMER`, and `UEVENT_CLOSE`. Event payloads use the
private PAL layout, not nonexistent public `UEVENT_*` accessor procedures.

### 7.2 PAL event struct

The PAL event is a fixed-layout struct shared by the backend and the shim. Only PAL/backend
implementation code uses this private layout; applications use procedural APIs.

```pli
 dcl 1 pal_event,
    2 type fixed bin(31),
    2 pad1 fixed bin(31),
    2 window pointer,
    2 x fixed bin(31),
    2 y fixed bin(31),
    2 width fixed bin(31),
    2 height fixed bin(31),
    2 key fixed bin(31),
    2 modifiers fixed bin(31),
    2 button fixed bin(31),
    2 command fixed bin(31),
    2 reserved(4) fixed bin(31);
```

A backend declares a local view inside the procedure that owns the locator:
`DCL 1 E BASED(EP) LIKE PAL_EVENT;`.

Expected size: 64 bytes on 64-bit targets. The C shim has a matching struct and
`_Static_assert(sizeof(PalEvent) == 64, ...)`. A PL/I test asserts
`DECLARESIZE(:PAL_EVENT:) = 64` (verified syntax); field offsets are checked with the C
`offsetof` assertions and, where practical, `OFFSETDIFF` on `OFFSET` values. Keep both in sync.

### 7.3 PAL procedures (PL/I API)

```pli
 /* Declarations generated in include/pal_api.inc; parameter order
    is contractual. */
 dcl PAL_CREATE_WINDOW entry(char(*) varying, fixed bin(31),
   fixed bin(31),
                            fixed bin(31)) returns(pointer);
 dcl PAL_DESTROY_WINDOW entry(pointer);
 dcl PAL_HIDE_WINDOW entry(pointer);
 dcl PAL_INIT entry() returns(fixed bin(31));
 dcl PAL_INJECT_EVENT entry(fixed bin(31), pointer, fixed bin(31),
   fixed bin(31),
                           fixed bin(31), fixed bin(31));
 dcl PAL_NOW_MS entry() returns(fixed bin(63));
 dcl PAL_POLL_EVENT entry(pointer) returns(fixed bin(31));
 dcl PAL_PRESENT entry(pointer, fixed bin(31), fixed bin(31),
   fixed bin(31), pointer);
 dcl PAL_QUIT entry();
 dcl PAL_SET_TITLE entry(pointer, char(*) varying);
 dcl PAL_SHOW_WINDOW entry(pointer);
 dcl PAL_TEXT_DRAW entry(pointer, fixed bin(31), fixed bin(31),
   fixed bin(31),
                        char(*) varying, fixed bin(31), fixed
            bin(31));
 dcl PAL_TEXT_MEASURE entry(char(*) varying, fixed bin(31))
   returns(fixed bin(31));
 dcl PAL_WAIT_EVENT entry(pointer, fixed bin(31)) returns(fixed
   bin(31));
```

Exact signatures are in `specs/pal.json`. The backend implements these procedures; the
application links exactly one backend.

### 7.4 Backends

| Backend | Current source(s) | Current implementation state |
|---|---|---|
| Headless | `platform/pal.pli` | In-memory windows, scripted input, and presentation used by the runtime gate. |
| Wayland | `platform/wayland/pal_wayland.pli` | Pure PL/I scaffold; native Wayland shim is not implemented. |
| Cocoa | `platform/cocoa/pal_cocoa.pli` + `pal_cocoa_shim.m` | Native shim present; native runtime not verified in this review. |
| Windows | `platform/win/pal_win.pli` | Pure PL/I scaffold; native Windows shim is not implemented. |
| X11 | `platform/x11/pal_x11.pli` + `pal_x11_shim.c` | Native window/presentation shim present; event delivery is incomplete and native runtime is unverified. |

The backend-specific design notes below are target architecture, not evidence of completed
native integration. `docs/capabilities.md` records measured build/runtime status.

**Wayland specifics**

- `libwayland-client` request functions are inline; the shim includes the generated
  `xdg-shell-client-protocol.h` and calls them.
- Use `wl_shm` with `WL_SHM_FORMAT_XRGB8888` (opaque) or `ARGB8888` (alpha).
- Input: `wl_seat`, `wl_pointer`, `wl_keyboard`; key codes are evdev; translate to Qt-like keys.
- Decorations: use server-side decorations via `xdg_toplevel` if available; otherwise draw a
  simple client-side title bar in v2. v1 assumes a compositor with SSD.
- Scaling: integer `wl_output` scale; fractional scaling is v2.

**Cocoa specifics**

- The shim creates `NSApplication` and an `NSWindow` with a custom `NSView`; the view's
  `drawRect:` copies the PL/I buffer into a `CGImage` and draws it.
- `PAL_WAIT_EVENT` pumps the run loop with `nextEventMatchingMask:untilDate:inMode:dequeue:`
  and `sendEvent:`; do not call `[NSApp run]`.
- Text via CoreText (`CTLineDraw`) into the PL/I buffer; font metrics via `CTFontGet*`.
- Events: `mouseDown:`, `mouseMoved:`, `keyDown:`, `keyUp:`, `flagsChanged:`,
  `windowDidResize:`, `windowWillClose:` enqueue.
- ARC (`-fobjc-arc`); no C++.

**Windows specifics**

- The shim registers a window class and `WndProc`; messages are translated to `UEVENT_*`
  and enqueued.
- `PAL_PRESENT` uses `StretchDIBits` or `SetDIBitsToDevice`.
- Text via GDI/DirectWrite into the PL/I buffer.
- DPI awareness per-process; no per-monitor DPI in v1.

**Headless backend**

- Implements the full PAL contract in pure PL/I.
- Windows are in-memory surfaces; `PAL_PRESENT` writes a PPM file.
- Events are injected by test scripts via `PAL_INJECT_EVENT` (headless-only).
- No C shim; no OS dependency.

---

## 8. Phases

Phases use relative sizes, not calendar estimates. Current corrective priorities and
measured blockers are in `plans/REFINEMENT.md`; the historical phase sequence below
describes the original architecture rollout, not current release readiness.

### Phase 0 — Toolchain & Platform Bindings (S)
- Pin the desktop `pli` compiler and platform SDKs. Define PAL declarations from
  `specs/pal.json` and use `OPTIONS(LINKAGE(SYSTEM))` plus `EXTERNAL('ExactName')`.
- Prove the headless backend and the minimal C/Objective-C shim boundary before
  adding native backends.

### Phase 1 — Core Object Model (M)
- Implement the UObject header, parent/child ownership, object name, and property bag.
- Generate signal metadata and the scalar slot pool from specs; implement connect,
  disconnect, direct/queued emit, and destruction-lifetime tests.
- `UApplication_Exec` polls PAL events. Native callbacks only enqueue events and
  never call PL/I or receive PL/I entry variables as C function pointers.

### Phase 2 — Geometry & Painting (M)
- Implement UPoint, USize, URect, UColor, UFont, UPen, UBrush, UPixmap, and UImage.
- Keep raster/layout logic in PL/I and isolate OS presentation/text operations in PAL.

### Phase 3 — Widgets (L)
- Implement the UWidget geometry, visibility, paint, input, and layout contracts.
- Add leaf and container widgets and the basic top-level windows/dialogs listed in
  their specs, with behavioral tests rather than constructor-only smoke checks.

### Phase 4 — Layouts (M)
- Implement UBoxLayout, UGridLayout, and UFormLayout, including size hints, margins,
  activation, and deterministic headless geometry tests.

### Phase 5 — Application, Menus, Actions (M)
- Implement UAction, UMenu, UMenuBar, UToolBar, and UStatusBar. Docking remains
  deferred; distinguish in-window menus from platform-native integration.

### Phase 6 — Model/View (L)
- Implement the specified models, list/table/tree views, selection models, and
  sort/filter proxy. Verify data, headers, selection/current signals, and deletion.

### Phase 7 — Networking/SQL/XML (L per component)
- Complete one optional component at a time against local fixtures, with explicit
  result lengths, error behavior, ownership, and dependency/link evidence.

### Phase 8 — Testing & Docs (M)
- Require per-procedure tests, meaningful examples, generated API docs, capability
  evidence, packaging checks, and the full `ci/check.sh` gate.

---

## 9. Packaging: Separately Downloadable Submodules

Ut is split into independently downloadable submodules so users can pull only what they need.
Each submodule is a self-contained PL/I package set with its own manifest and optional
dependency declarations.

| Submodule | Contents | Depends on |
|---|---|---|
| `utcore` | UObject, signals/slots, strings, variants, containers, timers, events, app/event loop | (none) |
| `utgui` | geometry, colors, fonts, painting, images | utcore |
| `utwidgets` | UWidget + controls, layouts, dialogs, menus | utcore, utgui |
| `utmodelview` | item models + views | utcore, utwidgets |
| `utnetwork` | UNetworkAccessManager, sockets | utcore |
| `utsq` | USqlDatabase/drivers | utcore |
| `utxml` | UXmlDocument | utcore |
| `utopengl` | OpenGL widget/context | utcore, utgui, utwidgets |
| `utprint` | printing support | utcore, utgui |

Distribution: each submodule published as a separate archive with a `manifest.json` (name,
version, deps, file list). A meta-package `ut-all` pulls everything. Dependency resolution at
install time; circular deps forbidden.

The PL/I compiler available in PATH is early-stage. `pl_i_zos_6_2_language_reference.txt`
(Enterprise PL/I for z/OS 6.2 Language Reference) is the source of truth for PL/I
syntax/semantics. Implementation must use standard, reference-conformant PL/I constructs with
no workarounds. If the compiler fails to compile code that is correct per the language
reference, file a bug report against the compiler rather than altering the source to
accommodate the compiler defect.

---

## 10. Use Native PL/I Features (Do Not Reimplement)

Prefer PL/I facilities where the pinned compiler and a focused test prove them
available. `docs/compiler-baseline.md` and `docs/builtins.md` are the availability
references; `docs/compiler-issues.md` records blockers. A name in the Enterprise PL/I
reference or a compiler roadmap is not evidence that this compiler supports it.

- **Error handling:** use `ON` units for condition handling and declared `UErr_*` values
  for public API results. Do not build a parallel exception framework or treat `ONCODE()`
  as a numeric condition identifier.
- **Memory:** use verified `ALLOCATE`/`FREE`, `BASED`/`POINTER`, `ADDR`, `NULL()`, and
  array bounds. `AREA`/`HEAP` require their own evidence before adoption.
- **Strings:** use native `CHARACTER`/`VARYING`, `SUBSTR`, `INDEX`, `LENGTH`, `TRIM`,
  `TRANSLATE`, `VERIFY`, `REPEAT`, and `COPY` where tested. `MAXLENGTH` is currently
  rejected, so checked caller-buffer designs are blocked rather than assumed available.
- **Data conversion and I/O:** use the verified conversion builtins and PL/I stream/record
  I/O instead of recreating those facilities in the toolkit.
- **Concurrency:** GUI work stays on the single event-loop thread. Do not make the core
  depend on `TASK`, `EVENT`, `WAIT`, `POST`, or `MULTITASK` without per-feature compiler
  and runtime evidence.
- **Metaprogramming:** use the spec/generator for public boilerplate. `%DECLARE` and
  `%ACTIVATE` are not runtime-constant mechanisms in the verified baseline; generated
  package-scope constants use `INITIAL` and local constants may use `VALUE`.
- **Introspection and modern builtins:** `DECLARESIZE(:TEMPLATE:)` is verified for the PAL
  layout. Other preprocessor reflection forms and proposed builtins such as
  `SHA2DIGEST256`, `UUID4`, date functions, and hex/UTF-8 validators require a minimal
  compiled probe before use; they are not available by assertion in this plan.

Only reimplement what PL/I lacks: GUI/windowing, rasterization, layout, and the polled
platform event integration. Native-language preference never justifies an unverified
compiler feature or a product workaround for a confirmed compiler defect.

---

## 11. Lean Scope: Dropped Less-Used Qt Features

To keep Ut lean, drop rarely used/legacy Qt features (in addition to §6):

- `UWhatsThis`, `UToolTip` advanced; keep basic tooltips only.
- `USTATUSBAR` permanent widgets? keep simple.
- `UDockWidget`/`UMAINWINDOW` docking (complex) → defer; basic main window + menus/toolbars only.
- `UMDIAREA`/MDI → defer (tabbed interfaces instead).
- `UWizard`, `UCalendarWidget`, `UFontDialog`/`UColorDialog` advanced → defer.
- `UFileSystemModel`, `USortFilterProxyModel` → defer; basic models only.
- `UGraphicsView`/Scene/Items → defer (use simple custom painting).
- `UOpenGLWidget` → defer (basic GL context helper only).
- `UStateMachine`, `UScxml` → defer.
- `UWebEngine`/WebView → out of scope.
- `UPrinter`/print preview → defer.
- `USessionManager`, clipboard advanced, drag-and-drop advanced → basic clipboard only.
- Accessibility (UAccessible) → defer.
- `UTranslator`/i18n → defer.
- Style sheets (USS) → defer; use native platform styling.
- `UCompleter`, `UValidator` advanced → basic line edit validation only.

Core retained: application, events, geometry, painting, basic widgets, layouts, menus/actions,
dialogs (message/file/color/font basic), timers, basic model/view (list/table), networking
(HTTP get), SQL (query), XML (DOM parse), containers, strings.
