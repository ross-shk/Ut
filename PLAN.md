# Ut — A Qt 3–Style UI Toolkit for PL/I

> **Revision note (2026-11-30).** This revision was checked against the actual `pli-llvm`
> compiler. It fixes invalid PL/I syntax from the previous draft, replaces the unworkable
> "no shim / direct C callbacks" assumptions with a verified poll-based PAL, and expands
> every phase with deliverables, gates, and acceptance tests.
>
> **Verification legend**
> - ✅ **verified** — compiled and ran with `pli` on 2026-11-30 (see Appendix A).
> - ⚠️ **documented** — stated by the compiler documentation, not re-verified here.
> - ❌ **unsupported** — rejected or unreliable in the current compiler; treated as a gate.
>
> Examples in this document are written to compile. If an example fails, treat it as a
> compiler bug or a documentation bug — do not "fix" it with a non-conforming workaround
> (see §13).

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
| `AI-IMPLEMENTATION.md` | Spec schema, generator, CI, agent workflow |
| `AGENTS.md` | Compact root agent guide; see `AI-IMPLEMENTATION.md` §10 |

---

## 1. What Ut is — and is not

**Ut is** a Qt 3-style, procedural UI toolkit written in PL/I. It provides the familiar
Qt concepts — objects, parent/child ownership, signals and slots, widgets, layouts, painting,
timers, an event loop — through a flat, C-style API of free procedures over opaque handles.

**Ut is not**

- a binding to the Qt library (no Qt, no C++ ABI, no `moc`, no `Q_OBJECT`);
- a Qt 6/QML/Quick implementation;
- a C++ class library with PL/I wrappers;
- a source-compatible reimplementation of every Qt 3 class.

Qt 3 is the **API model**, not a runtime dependency. Qt 6 module names are used only to decide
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
| `ONCODE()` returns 1 inside a unit, not a code | `ON ERROR` test printed `oncode 1` | Use `ONCODE()` only as a flag; use explicit `UERR_*` codes. |
| `PUT LIST` cannot print `POINTER` values | “POINTER value cannot be written with PUT LIST” | Tests compare pointers to `NULL()` or print an integer flag. |
| `BASED(locator)` must be declared where the locator is in scope | Package-level `BASED(CP)` with a procedure-local `CP` fails | Declare based views **inside each procedure**, with the locator in scope (§4.2). |
| `ALLOCATE` bounds on a scalar `CHAR` are rejected | `ALLOCATE BUF(10)` fails | Use a based array of `CHAR(1)`: `DCL C(1) CHAR(1) BASED(DP); ALLOCATE C(n) SET(DP);` |
| C → PL/I calls with parameters are unreliable | A C shim calling `pal_ev(void*)` crashed; no-arg calls work | The C shim never calls PL/I. PAL is **poll-based** (§3.3, §7). |
| PL/I entry variables are not C function pointers | Passing a PL/I entry variable to C hung | No direct PL/I callbacks into C; the shim owns OS callbacks and enqueues events. |
| Structure-valued C returns are diagnosed | Documented in `docs/programming.md` | C shims return scalars/pointers and use out-parameters for structs. |
| `EXPORTS` lists procedures only | `EXPORTS(UCALLED)` fails | Export a getter procedure (`UCALLED_GET`) instead of data. |

**Rule:** every limitation above gets a compiler bug report with a minimal repro. The
architecture must not depend on a limitation being fixed; the slot pool and polled PAL are
the supported paths.

### 2.4 Compiler policy

1. `docs/pl_i_zos_6_2_language_reference.txt` is the source of truth for PL/I.
2. If `pli-llvm` rejects reference-conformant code, file a bug with a minimal repro; do not
   rewrite the code into a non-conforming workaround.
3. If a phase depends on an open compiler bug, mark the phase **blocked**; do not ship a
   silent workaround.
4. Keep a `docs/compiler-issues.md` log: issue link, minimal repro, affected modules/phases,
   status, and the exact test that will unblock it.
5. Pin the compiler version/commit used by CI; record it in `docs/compiler-baseline.md`.
6. PL/I keywords, types, and builtins are written in lowercase in all source and generated code; identifiers and quoted strings keep their case. CI enforces this with `python3 tools/check_lowercase.py` (part of `ci/check.sh`).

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
  -> Backend PL/I         (pal_wayland.pli / pal_cocoa.pli / pal_win32.pli / pal_headless.pli)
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
- Parent/child ownership: `UOBJECT_NEW(parent)` appends to the parent's child list;
  `UOBJECT_DELETE` deletes children first, disconnects connections, frees owned strings and
  properties, removes itself from its parent, and frees the block.
- Handles are never recycled while a connection or layout references them. `UOBJECT_DELETE`
  removes all connections where the object is sender or receiver.

### 3.3 Event loop and PAL contract

The event loop is **poll-based**, not callback-based:

```
UAPPLICATION_EXEC:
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

Qt 3 signal/slot semantics, implemented without aggregate `ENTRY` variables:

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
- **`UOBJECT_CONNECT(sender, signal_id, receiver, callback)`** allocates a slot, stores the
  callback, prepends a connection node to the sender's list, and returns `UERR_NONE` or
  `UERR_NO_SLOT`.
- **`UOBJECT_EMIT(sender, signal_id, args)`** walks the sender's connection list, filters by
  `signal_id`, and calls `USLOT_INVOKE(slot, receiver, sender, args)`.
- **Disconnect:** remove the node and free the slot. If a callback disconnects itself during
  emission, the current emit uses a saved `next` pointer and defers freeing until the walk
  completes; a `CONN_BUSY` flag implements this.
- **Lifetime:** `UOBJECT_DELETE` disconnects all connections where the object is sender or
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
- **Parent-owned:** child objects are deleted with the parent. `UOBJECT_DELETE(child)` also
  removes it from the parent's list.
- **Strings:** `USTRING_FROM_UTF8` allocates a new handle; `USTRING_DELETE` frees it.
  `USTRING_DATA` returns a borrowed pointer + length. `USTRING_COPY_TO` copies into a
  caller-owned PL/I string.
- **Signal args:** borrowed, valid only during the callback. Queued connections must copy.
- **No cycles:** the parent/child tree must be acyclic. Layouts and connections hold borrowed
  references, not ownership.
- **Allocation accounting:** constructors/destructors increment `UMEM_LIVE_OBJECTS` and
  `UMEM_LIVE_BYTES` counters exposed by `UMEM_STATS`. Tests assert that counts return to
  baseline.
- **Failure:** allocation failure sets `UERR_OUT_OF_MEMORY`; constructors return `NULL()`.
  API boundaries catch PL/I conditions with `ON ERROR`/`ON SIZE` and convert them to `UERR_*`
  codes; conditions never escape to application code.

### 3.7 Strings and text

- Internal encoding: **UTF-8 bytes**. PL/I `CHARACTER` is byte-oriented; `LENGTH` returns
  bytes, not code points. `USTRING_LENGTH` returns bytes; `USTRING_CHAR_COUNT` (v1.1) will
  count code points.
- `USTRING_FROM_UTF8(CHAR(*) VARYING)` copies bytes, including embedded NULs (the handle
  stores an explicit length).
- `USTRING_COPY_TO(US, CHAR(*) VARYING)` copies bytes into a caller buffer, truncating to the
  caller's maximum; returns the number of bytes copied.
- `USTRING_TO_UTF8(US) RETURNS(CHAR(*) VARYING)` is a convenience with a caller-sized result;
  document truncation.
- C boundaries use `CHAR(*) VARYINGZ` (NUL-terminated) where the compiler supports it; the
  shim receives a `char *`. Embedded NULs truncate at the C boundary.
- Text rendering accepts UTF-8 bytes; the shim performs shaping/fallback. v1 targets Latin
  scripts with basic kerning; complex shaping (Arabic, Indic) is v2.
- No locale-dependent case folding or collation in v1.

### 3.8 Threading

- All GUI objects, signals, layouts, and painting are **GUI-thread only**.
- The PAL event queue is thread-safe; OS callbacks may enqueue from other threads.
- Timers and posted events are processed on the GUI thread.
- Worker threads may use pure PL/I data structures that are not shared with the GUI, or
  `UOBJECT_POST` (v2) to hand work to the GUI thread.
- The PL/I runtime's tasks/fibers are not used for GUI concurrency in v1.

### 3.9 Error model

- Procedures that can fail return `FIXED BIN(31)`: `UERR_NONE` (0) or a negative `UERR_*`.
- Constructors return `NULL()` on failure and set the last error.
- `UERROR_LAST()` returns the last error code for the current thread (v1: global, GUI thread).
- `UERROR_TEXT(code)` returns a static UTF-8 string.
- API boundaries install `ON ERROR`, `ON SIZE`, `ON SUBSCRIPTRANGE`, `ON ZERODIVIDE`, and
  `ON CONVERSION` handlers, convert the condition to `UERR_*`, and `REVERT` before returning.
- `ONCODE()` is used only as a flag (it returns 1 inside a unit in this compiler); do not use it
  as a condition code.
- Programming errors (invalid handle tag, null required pointer) are detected by assertions in
  debug builds; release builds return `UERR_INVALID_ARGUMENT` where practical.

### 3.10 Naming and API conventions

| Kind | Convention | Example |
|---|---|---|
| Public procedure | `U<CLASS>_<VERB>` | `UWIDGET_SHOW`, `ULABEL_SET_TEXT` |
| Constructor | `U<CLASS>_NEW` | `UOBJECT_NEW` |
| Destructor | `U<CLASS>_DELETE` or `UOBJECT_DELETE` | `USTRING_DELETE` |
| Getter | `U<CLASS>_<PROP>` | `ULABEL_TEXT` |
| Setter | `U<CLASS>_SET_<PROP>` | `ULABEL_SET_TEXT` |
| Signal constant | `U<CLASS>_SIG_<NAME>` | `UPUSHBUTTON_SIG_CLICKED` |
| Event constant | `UEVENT_<NAME>` | `UEVENT_PAINT` |
| Error constant | `UERR_<NAME>` | `UERR_OUT_OF_MEMORY` |
| Type tag | `UOBJ_TAG_<NAME>` | `UOBJ_TAG_WIDGET` |
| Handle type | `U<CLASS>` (documentation only; PL/I has no typedef) | `UWidget` → `POINTER` |
| Value type | `U<NAME>` structure, used via `LIKE` | `URECT`, `UPOINT`, `USIZE` |
| Package | uppercase, no underscores | `UTCORE`, `UTGUI`, `UTWIDGETS` |
| Source file | lowercase | `uobject.pli`, `uwidget.pli` |
| Generated file | `gen_<module>_<kind>.<ext>` | `include/gen_utcore_ids.inc` |
| Test file | `t_<module>_<procedure>.pli` | `t_utcore_uobject_new.pli` |

Public procedures use `POINTER` (never `PTR`). Parameters are declared in the procedure body.
Value types are passed by reference (PL/I default) or via out-parameters; they are not exposed
to C.

---

## 4. PL/I idioms (compile-checked)

### 4.1 Package skeleton

```pli
UTWIDGETS: PACKAGE EXPORTS(UWIDGET_SHOW, ULABEL_NEW, ULABEL_SET_TEXT);

  UWIDGET_SHOW: PROCEDURE(W);
    DCL W POINTER;
    /* body */
  END UWIDGET_SHOW;

  ULABEL_NEW: PROCEDURE(TEXT) RETURNS(POINTER);
    DCL TEXT CHAR(*) VARYING;
    /* allocate and return a handle */
    RETURN(NULL());
  END ULABEL_NEW;

  ULABEL_SET_TEXT: PROCEDURE(W, TEXT);
    DCL W POINTER;
    DCL TEXT CHAR(*) VARYING;
    /* body */
  END ULABEL_SET_TEXT;

END UTWIDGETS;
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
UOBJECT_TAG: PROCEDURE(H) RETURNS(FIXED BIN(31));
  DCL H POINTER;
  DCL 1 UOBJECT BASED(H),
      2 TAG FIXED BIN(31),
      2 FLAGS FIXED BIN(31);
  RETURN(UOBJECT.TAG);
END UOBJECT_TAG;
```

Both forms below are valid and equivalent:

```pli
UOBJECT.TAG = 1;          /* based reference */
H -> UOBJECT.TAG = 1;     /* locator-qualified; spaces required */
```

**Do not** write `H->UOBJECT.TAG` (no spaces) or `H.TAG` (the locator is not a structure).
**Do not** declare a package-level `BASED(CP)` when `CP` is a procedure-local pointer; the
compiler rejects it.

### 4.3 PAL binding (PL/I → C)

```pli
/* platform/wayland/pal_wayland_shim.pli — declarations of the C shim */
DCL PALW_INIT ENTRY(POINTER) RETURNS(POINTER)
    OPTIONS(LINKAGE(SYSTEM)) EXTERNAL('palw_init');

DCL PALW_POLL ENTRY(POINTER) RETURNS(FIXED BIN(31))
    OPTIONS(LINKAGE(SYSTEM)) EXTERNAL('palw_poll');

DCL PALW_PRESENT ENTRY(POINTER, POINTER, FIXED BIN(31), FIXED BIN(31), FIXED BIN(31))
    OPTIONS(LINKAGE(SYSTEM)) EXTERNAL('palw_present');
```

Matching C header:

```c
void *palw_init(void *config);
int   palw_poll(void *event_out);          /* 1 = event, 0 = none */
void  palw_present(void *pixels, int w, int h, int stride, void *window);
```

Rules:

- Use `OPTIONS(LINKAGE(SYSTEM))`; `OPTIONS(ASM)` is ignored.
- Use `EXTERNAL('ExactName')` for mixed-case C symbols.
- Pass structs by pointer (`ADDR(struct)`); C returns structs via out-parameters.
- The shim never calls PL/I. It enqueues events; PL/I polls.
- The shim's C structs must match the PL/I declarations; add `_Static_assert` checks in C and
  a layout test in PL/I.

### 4.4 Signals/slots (generated slot pool)

Generated slot pool (excerpt; the generator emits `USLOT_MAX` slots):

```pli
UTSLOTS: PACKAGE EXPORTS(USLOT_ALLOC, USLOT_FREE, USLOT_SET, USLOT_INVOKE);

  DCL USLOT_USED(256) FIXED BIN(31) STATIC INITIAL((256)0);

  DCL USLOT_001 ENTRY(POINTER, POINTER, POINTER) VARIABLE;
  DCL USLOT_002 ENTRY(POINTER, POINTER, POINTER) VARIABLE;
  /* ... up to USLOT_256 ... */

  USLOT_ALLOC: PROCEDURE() RETURNS(FIXED BIN(31));
    DCL I FIXED BIN(31);
    DO I = 1 TO 256;
      IF USLOT_USED(I) = 0 THEN DO;
        USLOT_USED(I) = 1;
        RETURN(I);
      END;
    END;
    RETURN(0);
  END USLOT_ALLOC;

  USLOT_FREE: PROCEDURE(N);
    DCL N FIXED BIN(31);
    IF N >= 1 & N <= 256 THEN USLOT_USED(N) = 0;
  END USLOT_FREE;

  USLOT_SET: PROCEDURE(N, CB);
    DCL N FIXED BIN(31);
    DCL CB ENTRY(POINTER, POINTER, POINTER) VARIABLE;
    SELECT(N);
      WHEN(1) USLOT_001 = CB;
      WHEN(2) USLOT_002 = CB;
      /* ... */
    END;
  END USLOT_SET;

  USLOT_INVOKE: PROCEDURE(N, RECEIVER, SENDER, ARGS);
    DCL N FIXED BIN(31);
    DCL RECEIVER POINTER;
    DCL SENDER POINTER;
    DCL ARGS POINTER;
    SELECT(N);
      WHEN(1) CALL USLOT_001(RECEIVER, SENDER, ARGS);
      WHEN(2) CALL USLOT_002(RECEIVER, SENDER, ARGS);
      /* ... */
    END;
  END USLOT_INVOKE;

END UTSLOTS;
```

Connection and emit:

```pli
UOBJECT_CONNECT: PROCEDURE(SRC, SIGNAL_ID, RECEIVER, CB) RETURNS(FIXED BIN(31));
  DCL SRC POINTER;
  DCL SIGNAL_ID FIXED BIN(31);
  DCL RECEIVER POINTER;
  DCL CB ENTRY(POINTER, POINTER, POINTER) VARIABLE;
  DCL CP POINTER;
  DCL N FIXED BIN(31);
  DCL 1 UCONN BASED(CP),
      2 NEXT POINTER,
      2 RECEIVER_OBJ POINTER,
      2 SIGNAL_ID2 FIXED BIN(31),
      2 SLOT_INDEX FIXED BIN(31);
  DCL 1 UOBJ BASED(SRC),
      2 FIRST_CONN POINTER;

  N = USLOT_ALLOC();
  IF N = 0 THEN RETURN(UERR_NO_SLOT);
  CALL USLOT_SET(N, CB);
  ALLOCATE UCONN SET(CP);
  UCONN.NEXT = UOBJ.FIRST_CONN;
  UCONN.RECEIVER_OBJ = RECEIVER;
  UCONN.SIGNAL_ID2 = SIGNAL_ID;
  UCONN.SLOT_INDEX = N;
  UOBJ.FIRST_CONN = CP;
  RETURN(UERR_NONE);
END UOBJECT_CONNECT;

UOBJECT_EMIT: PROCEDURE(SENDER, SIGNAL_ID, ARGS);
  DCL SENDER POINTER;
  DCL SIGNAL_ID FIXED BIN(31);
  DCL ARGS POINTER;
  DCL CP POINTER;
  DCL NEXT_CP POINTER;
  DCL 1 UCONN BASED(CP),
      2 NEXT POINTER,
      2 RECEIVER_OBJ POINTER,
      2 SIGNAL_ID2 FIXED BIN(31),
      2 SLOT_INDEX FIXED BIN(31);
  DCL 1 UOBJ BASED(SENDER),
      2 FIRST_CONN POINTER;

  CP = UOBJ.FIRST_CONN;
  DO WHILE (CP ^= NULL());
    NEXT_CP = UCONN.NEXT;
    IF UCONN.SIGNAL_ID2 = SIGNAL_ID THEN
      CALL USLOT_INVOKE(UCONN.SLOT_INDEX, UCONN.RECEIVER_OBJ, SENDER, ARGS);
    CP = NEXT_CP;
  END;
END UOBJECT_EMIT;
```

Callback:

```pli
ON_CLICK: PROCEDURE(RECEIVER, SENDER, ARGS);
  DCL RECEIVER POINTER;
  DCL SENDER POINTER;
  DCL ARGS POINTER;
  DCL 1 A BASED(ARGS),
      2 CHECKED FIXED BIN(31);
  /* use CHECKED */
END ON_CLICK;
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
DCL 1 ULIST,
    2 COUNT FIXED BIN(31),
    2 HEAD POINTER,
    2 TAIL POINTER;

/* node template */
DCL 1 ULIST_NODE,
    2 NEXT POINTER,
    2 PREV POINTER,
    2 ITEM POINTER;
```

```pli
ULIST_NEW: PROCEDURE() RETURNS(POINTER);
  DCL UL POINTER;
  DCL 1 L BASED(UL) LIKE ULIST;

  ALLOCATE L SET(UL);
  L.COUNT = 0;
  L.HEAD = NULL();
  L.TAIL = NULL();
  RETURN(UL);
END ULIST_NEW;

ULIST_APPEND: PROCEDURE(UL, ITEM);
  DCL UL POINTER;
  DCL ITEM POINTER;
  DCL NP POINTER;
  DCL TP POINTER;
  DCL 1 L BASED(UL) LIKE ULIST;
  DCL 1 N BASED(NP) LIKE ULIST_NODE;
  DCL 1 P BASED(TP) LIKE ULIST_NODE;

  ALLOCATE N SET(NP);
  N.NEXT = NULL();
  N.PREV = L.TAIL;
  N.ITEM = ITEM;
  IF L.TAIL = NULL() THEN L.HEAD = NP;
  ELSE DO;
    TP = L.TAIL;
    P.NEXT = NP;
  END;
  L.TAIL = NP;
  L.COUNT = L.COUNT + 1;
END ULIST_APPEND;
```

`ULIST_APPEND` links the new node after the old tail. `P` is a second view for `TP`, so the
old tail's `NEXT` pointer is updated without duplicating declarations. `ULIST_DELETE` walks
`HEAD`/`NEXT`, frees each node, then the header; it uses the same based-view pattern.

A growable `UVector` uses a based array:

```pli
DCL 1 UVECTOR,
    2 COUNT FIXED BIN(31),
    2 CAP FIXED BIN(31),
    2 DATA POINTER;

UVECTOR_GROW: PROCEDURE(UV, NEW_CAP);
  DCL UV POINTER;
  DCL NEW_CAP FIXED BIN(31);
  DCL DP POINTER;
  DCL OLD_DP POINTER;
  DCL I FIXED BIN(31);
  DCL 1 V BASED(UV) LIKE UVECTOR;
  DCL ITEMS(1) POINTER BASED(DP);
  DCL OLD_ITEMS(1) POINTER BASED(OLD_DP);

  ALLOCATE ITEMS(NEW_CAP) SET(DP);
  OLD_DP = V.DATA;
  DO I = 1 TO V.COUNT;
    ITEMS(I) = OLD_ITEMS(I);
  END;
  IF OLD_DP ^= NULL() THEN FREE OLD_ITEMS;
  V.DATA = DP;
  V.CAP = NEW_CAP;
END UVECTOR_GROW;
```

`UVECTOR_GROW` is O(n); call sites double the capacity (`NEW_CAP = MAX(4, V.CAP * 2)`).
Access is O(1) after setting a local `DP = V.DATA` and declaring
`DCL ITEMS(1) POINTER BASED(DP);`. Both snippets compile with the pinned compiler
(P32, P34, P35).

### 4.6 Strings

```pli
DCL 1 USTRING,
    2 LEN FIXED BIN(31),
    2 CAP FIXED BIN(31),
    2 DATA POINTER;

USTRING_FROM_UTF8: PROCEDURE(TEXT) RETURNS(POINTER);
  DCL TEXT CHAR(*) VARYING;
  DCL US POINTER;
  DCL DP POINTER;
  DCL N FIXED BIN(31);
  DCL I FIXED BIN(31);
  DCL 1 S BASED(US) LIKE USTRING;
  DCL CHARS(1) CHAR(1) BASED(DP);

  N = LENGTH(TEXT);
  ALLOCATE S SET(US);
  S.LEN = N;
  S.CAP = MAX(N, 1);
  ALLOCATE CHARS(S.CAP) SET(DP);
  S.DATA = DP;
  DO I = 1 TO N;
    CHARS(I) = SUBSTR(TEXT, I, 1);
  END;
  RETURN(US);
END USTRING_FROM_UTF8;
```

`USTRING_FROM_UTF8` allocates the handle and `MAX(N,1)` bytes as a `CHAR(1)` based array, then
copies the bytes. `USTRING_COPY_TO` walks `LEN`/`DATA` and appends to the caller's
`CHAR(*) VARYING`; `USTRING_DELETE` frees the data block, then the handle. The allocation/copy
pattern is compile-checked and round-trips UTF-8 bytes (Appendix A, P31). The snippet omits
`ON ERROR`/`UERROR_SET` for brevity; API boundaries add them (§4.7).

### 4.7 Error handling

```pli
UOBJECT_NEW: PROCEDURE(PARENT) RETURNS(POINTER);
  DCL PARENT POINTER;
  DCL H POINTER;
  ON ERROR BEGIN;
    CALL UERROR_SET(UERR_INTERNAL);
    REVERT ERROR;
    RETURN(NULL());
  END;
  /* allocate; on failure: */
  CALL UERROR_SET(UERR_OUT_OF_MEMORY);
  RETURN(NULL());
END UOBJECT_NEW;
```

`ONCODE()` is a flag in this compiler. Use explicit error codes. Always `REVERT` before
returning from an ON-unit to avoid leaking the handler into the caller.

### 4.8 Main application / event loop

```pli
HELLO: PROCEDURE OPTIONS(MAIN);
  DCL APP POINTER;
  DCL LBL POINTER;
  DCL RC FIXED BIN(31);
  APP = UAPPLICATION_NEW();
  LBL = ULABEL_NEW('Hello, Ut!');
  CALL UWIDGET_SHOW(LBL);
  RC = UAPPLICATION_EXEC(APP);
END HELLO;
```

`UAPPLICATION_EXEC` returns 0 on normal quit, a negative `UERR_*` on failure. The event loop is
described in §3.3; it calls `PAL_WAIT_EVENT`, dispatches, processes timers and posted events,
and checks the quit flag.

### 4.9 Generated constants

Generated API includes use package-scope `INITIAL` constants, not `%DECLARE`/`%ACTIVATE`:

```pli
/* include/gen_pal_ids.inc — GENERATED, do not edit */
DCL UEVENT_NONE       FIXED BIN(31) INITIAL(0);
DCL UEVENT_PAINT      FIXED BIN(31) INITIAL(1);
DCL UEVENT_RESIZE     FIXED BIN(31) INITIAL(2);

/* include/gen_utcore_ids.inc — GENERATED, do not edit */
DCL UOBJECT_SIG_DESTROYED FIXED BIN(31) INITIAL(1);
DCL UERR_NONE         FIXED BIN(31) INITIAL(0);
DCL UERR_OUT_OF_MEMORY FIXED BIN(31) INITIAL(-1);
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
    gen_utcore_ids.inc gen_utcore_api.inc gen_utcore_types.inc
    gen_utgui_ids.inc gen_utgui_api.inc gen_utgui_types.inc
    gen_utwidgets_ids.inc gen_utwidgets_api.inc gen_utwidgets_types.inc
    gen_utmodelview_ids.inc gen_utmodelview_api.inc gen_utmodelview_types.inc
    gen_pal_ids.inc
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
    pal.pli pal_types.pli pal_event.pli
    headless/  pal_headless.pli
    wayland/   pal_wayland.pli pal_wayland_shim.c pal_wayland_shim.h
    cocoa/     pal_cocoa.pli pal_cocoa_shim.m pal_cocoa_shim.h
    win32/     pal_win32.pli pal_win32_shim.c pal_win32_shim.h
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
- Optional modules depend on `utcore` (and their third-party C library).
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

| Area | Public procedures (representative) | Notes |
|---|---|---|
| Object | `UOBJECT_NEW`, `UOBJECT_DELETE`, `UOBJECT_PARENT`, `UOBJECT_SET_PARENT`, `UOBJECT_CHILDREN`, `UOBJECT_TAG`, `UOBJECT_SET_OBJECT_NAME`, `UOBJECT_OBJECT_NAME` | Parent/child ownership; type tag validation. |
| Signals | `UOBJECT_CONNECT`, `UOBJECT_DISCONNECT`, `UOBJECT_DISCONNECT_ALL`, `UOBJECT_EMIT` | Slot pool; direct connections only in v1. |
| Properties | `UOBJECT_PROPERTY_GET`, `UOBJECT_PROPERTY_SET`, `UOBJECT_PROPERTY_NAMES` | `UVariant` values; property bag. |
| Strings | `USTRING_FROM_UTF8`, `USTRING_DELETE`, `USTRING_LENGTH`, `USTRING_COPY_TO`, `USTRING_TO_UTF8`, `USTRING_APPEND`, `USTRING_COMPARE` | UTF-8 bytes; embedded NUL supported in handle. |
| Variant | `UVARIANT_NEW_INT`, `UVARIANT_NEW_FLOAT`, `UVARIANT_NEW_BOOL`, `UVARIANT_NEW_STRING`, `UVARIANT_NEW_POINTER`, `UVARIANT_TYPE`, `UVARIANT_INT`, `UVARIANT_STRING`, `UVARIANT_DELETE` | Tagged struct; no union. |
| Containers | `ULIST_NEW`, `ULIST_DELETE`, `ULIST_COUNT`, `ULIST_AT`, `ULIST_APPEND`, `ULIST_REMOVE`, `ULIST_CLEAR`; `UVECTOR_*`; `UMAP_*` (v1.1) | Opaque handles; linked list / growable array. |
| Geometry | `UPOINT_*`, `USIZE_*`, `URECT_*` | Value types via `LIKE`; out-params for compound results. |
| Events | `UEVENT_TYPE`, `UEVENT_X`, `UEVENT_Y`, `UEVENT_KEY`, `UEVENT_MODIFIERS`, `UEVENT_ACCEPT`, `UEVENT_IGNORE` | Accessors over the PAL event; no public struct layout. |
| Application | `UAPPLICATION_NEW`, `UAPPLICATION_DELETE`, `UAPPLICATION_EXEC`, `UAPPLICATION_QUIT`, `UAPPLICATION_PROCESS_EVENTS` | One application per process. |
| Timers | `UTIMER_NEW`, `UTIMER_DELETE`, `UTIMER_START`, `UTIMER_STOP`, `UTIMER_SET_INTERVAL`, `UTIMER_SET_SINGLE_SHOT`, `UTIMER_ACTIVE` | GUI-thread timer list; no OS timer handles. |
| Errors/memory | `UERROR_LAST`, `UERROR_TEXT`, `UERROR_SET`, `UMEM_STATS` | Error codes; allocation counters. |

### 6.2 utgui

| Area | Public procedures (representative) | Notes |
|---|---|---|
| Color | `UCOLOR_RGB`, `UCOLOR_RGBA`, `UCOLOR_RED`, `UCOLOR_GREEN`, `UCOLOR_BLUE`, `UCOLOR_ALPHA` | 0xAARRGGBB; value struct. |
| Font | `UFONT_NEW`, `UFONT_DELETE`, `UFONT_FAMILY`, `UFONT_SET_FAMILY`, `UFONT_POINT_SIZE`, `UFONT_SET_POINT_SIZE`, `UFONT_WEIGHT`, `UFONT_SET_WEIGHT`, `UFONT_ITALIC`, `UFONT_SET_ITALIC` | Handle; platform font owned by backend/shim. |
| Pen/Brush | `UPEN_NEW`, `UPEN_DELETE`, `UPEN_SET_COLOR`, `UPEN_SET_WIDTH`, `UBRUSH_NEW`, `UBRUSH_DELETE`, `UBRUSH_SET_COLOR` | Value/handle; v1 solid only. |
| Image | `UIMAGE_NEW`, `UIMAGE_DELETE`, `UIMAGE_WIDTH`, `UIMAGE_HEIGHT`, `UIMAGE_STRIDE`, `UIMAGE_BITS`, `UIMAGE_FILL`, `UIMAGE_SAVE_PPM` | 32-bit ARGB; PPM for golden tests. |
| Painter | `UPAINTER_BEGIN`, `UPAINTER_END`, `UPAINTER_SET_PEN`, `UPAINTER_SET_BRUSH`, `UPAINTER_SET_FONT`, `UPAINTER_SET_CLIP_RECT`, `UPAINTER_TRANSLATE`, `UPAINTER_FILL_RECT`, `UPAINTER_DRAW_RECT`, `UPAINTER_DRAW_LINE`, `UPAINTER_DRAW_IMAGE`, `UPAINTER_DRAW_TEXT` | Software raster for primitives; text via shim. |
| Raster | Internal: `RASTER_FILL_RECT`, `RASTER_LINE`, `RASTER_BLEND`, `RASTER_BLIT` | No public API; tested via painter. |
| Text | `UTEXT_WIDTH`, `UTEXT_HEIGHT`, `UTEXT_ASCENT`, `UTEXT_DESCENT` | Calls `PAL_TEXT_MEASURE`; UTF-8. |

### 6.3 utwidgets

| Group | Public procedures (representative) | Notes |
|---|---|---|
| Base | `UWIDGET_NEW`, `UWIDGET_DELETE`, `UWIDGET_SHOW`, `UWIDGET_HIDE`, `UWIDGET_SET_VISIBLE`, `UWIDGET_VISIBLE`, `UWIDGET_SET_GEOMETRY`, `UWIDGET_GEOMETRY`, `UWIDGET_SET_ENABLED`, `UWIDGET_ENABLED`, `UWIDGET_SET_FONT`, `UWIDGET_FONT`, `UWIDGET_SET_EVENT_HANDLER`, `UWIDGET_UPDATE`, `UWIDGET_CLOSE` | Top-level if parent is `NULL()`; children paint into the parent. |
| Leaves | `ULABEL_*`, `UPUSHBUTTON_*`, `UCHECKBOX_*`, `URADIOBUTTON_*`, `ULINEEDIT_*`, `UTEXTEDIT_*`, `UCOMBOBOX_*`, `USPINBOX_*`, `USLIDER_*`, `UPROGRESSBAR_*` | Each has `_NEW`, getters/setters, signal constants. |
| Containers | `UFRAME_*`, `UGROUPBOX_*`, `UTABWIDGET_*`, `USPLITTER_*`, `USCROLLAREA_*` | Child clipping/scrolling; v1 basic. |
| Top-level | `UMAINWINDOW_*`, `UDIALOG_*`, `UMESSAGEBOX_*`, `UFILEDIALOG_*` | `UFILEDIALOG` v1: simple path prompt/list; native dialog v2. |
| Layouts | `ULAYOUT_*`, `UBOXLAYOUT_*`, `UGRIDLAYOUT_*`, `UFORMLAYOUT_*` | See §6.4. |
| Menus/actions | `UACTION_*`, `UMENU_*`, `UMENUBAR_*`, `UTOOLBAR_*`, `USTATUSBAR_*` | In-window menus in v1; native menus v2. |

Signals (representative): `UPUSHBUTTON_SIG_CLICKED`, `UCHECKBOX_SIG_TOGGLED`,
`ULINEEDIT_SIG_TEXT_CHANGED`, `ULINEEDIT_SIG_RETURN_PRESSED`, `UCOMBOBOX_SIG_CURRENT_INDEX_CHANGED`,
`USLIDER_SIG_VALUE_CHANGED`, `UACTION_SIG_TRIGGERED`, `UWIDGET_SIG_DESTROYED`.

### 6.4 Layouts

- `ULAYOUT` is an abstract handle with a type tag (`BOX`, `GRID`, `FORM`).
- `ULAYOUT_ADD_WIDGET(layout, widget, stretch)`, `ULAYOUT_ADD_LAYOUT(layout, child, stretch)`,
  `ULAYOUT_SET_CONTENTS_MARGINS(layout, l, t, r, b)`, `ULAYOUT_SET_SPACING(layout, n)`,
  `ULAYOUT_ACTIVATE(layout)`, `ULAYOUT_SIZE_HINT(layout, w, h)`,
  `ULAYOUT_MINIMUM_SIZE(layout, w, h)`.
- Box layout: distribute extra space by stretch; honor minimum/maximum sizes; support
  horizontal/vertical.
- Grid layout: row/column hints from `ULAYOUT_ADD_WIDGET(layout, widget, row, col, row_span,
  col_span)`; column widths are the max of child size hints; extra space distributed by
  stretch.
- Form layout: two-column grid with label/field pairs.
- v1 has no constraint solver, no baseline alignment, no RTL mirroring. Document.

### 6.5 Model/view (basic)

- `UABSTRACTITEMMODEL` is an interface handle; v1 ships concrete models only:
  `USTRINGLISTMODEL` and `USTANDARDITEMMODEL`.
- `UMODELINDEX` is a value struct: `{ row, column, internal }`; `UMODELINDEX_ROW`,
  `UMODELINDEX_COLUMN`, `UMODELINDEX_IS_VALID`.
- `ULISTVIEW`, `UTABLEVIEW`: paint rows/columns, handle selection, emit
  `SIG_SELECTION_CHANGED`; no editing in v1.
- Custom models (callbacks for `rowCount`, `data`, `setData`) are v2; they would require
  slot-pool callbacks per model operation.

### 6.6 Optional modules (Phase 7)

| Module | v1 scope | Dependency |
|---|---|---|
| `utnetwork` | `UTcpSocket` (connect/read/write/close), `UNetworkAccessManager` HTTP GET (no TLS) | PAL sockets (POSIX/WinSock) |
| `utsq` | `USqlDatabase` (open/close), `USqlQuery` (exec/fetch) | sqlite3 C library |
| `utxml` | `UXmlDocument` (parse string, traverse elements) | expat C library |
| `utopengl` | OpenGL widget and context management | PAL GL |
| `utprint` | Printer abstraction, page size, resolution, print | PAL printing |

Optional modules are included in the v1.0 release; if a dependency is unavailable, CI skips
the module and records the skip.

---

## 7. PAL contract

### 7.1 Event types

`UEVENT_NONE`, `UEVENT_PAINT`, `UEVENT_RESIZE`, `UEVENT_CLOSE`, `UEVENT_KEY_PRESS`,
`UEVENT_KEY_RELEASE`, `UEVENT_MOUSE_MOVE`, `UEVENT_MOUSE_PRESS`, `UEVENT_MOUSE_RELEASE`,
`UEVENT_WHEEL`, `UEVENT_FOCUS_IN`, `UEVENT_FOCUS_OUT`, `UEVENT_TIMER`, `UEVENT_COMMAND`,
`UEVENT_QUIT`.

### 7.2 PAL event struct

The PAL event is a fixed-layout struct shared by the backend and the shim. Public code uses
accessors, not the layout.

```pli
DCL 1 PAL_EVENT,
    2 TYPE FIXED BIN(31),
    2 PAD1 FIXED BIN(31),
    2 WINDOW POINTER,
    2 X FIXED BIN(31),
    2 Y FIXED BIN(31),
    2 WIDTH FIXED BIN(31),
    2 HEIGHT FIXED BIN(31),
    2 KEY FIXED BIN(31),
    2 MODIFIERS FIXED BIN(31),
    2 BUTTON FIXED BIN(31),
    2 COMMAND FIXED BIN(31),
    2 RESERVED(4) FIXED BIN(31);
```

A backend declares a local view inside the procedure that owns the locator:
`DCL 1 E BASED(EP) LIKE PAL_EVENT;`.

Expected size: 64 bytes on 64-bit targets. The C shim has a matching struct and
`_Static_assert(sizeof(PalEvent) == 64, ...)`. A PL/I test asserts
`DECLARESIZE(:PAL_EVENT:) = 64` (verified syntax); field offsets are checked with the C
`offsetof` assertions and, where practical, `OFFSETDIFF` on `OFFSET` values. Keep both in sync.

### 7.3 PAL procedures (PL/I API)

```pli
DCL PAL_INIT ENTRY(POINTER) RETURNS(POINTER);
DCL PAL_CREATE_WINDOW ENTRY(POINTER, FIXED BIN(31), FIXED BIN(31),
                            FIXED BIN(31), FIXED BIN(31), FIXED BIN(31))
    RETURNS(POINTER);
DCL PAL_SHOW_WINDOW ENTRY(POINTER);
DCL PAL_HIDE_WINDOW ENTRY(POINTER);
DCL PAL_SET_TITLE ENTRY(POINTER, CHAR(*) VARYING);
DCL PAL_PRESENT ENTRY(POINTER, POINTER, FIXED BIN(31), FIXED BIN(31),
                      FIXED BIN(31));
DCL PAL_POLL_EVENT ENTRY(POINTER) RETURNS(FIXED BIN(31));
DCL PAL_WAIT_EVENT ENTRY(POINTER, FIXED BIN(31)) RETURNS(FIXED BIN(31));
DCL PAL_NOW_MS ENTRY() RETURNS(FIXED BIN(63));
DCL PAL_QUIT ENTRY();
DCL PAL_DESTROY_WINDOW ENTRY(POINTER);
DCL PAL_TEXT_MEASURE ENTRY(POINTER, POINTER, FIXED BIN(31),
                           POINTER, POINTER, POINTER, POINTER);
DCL PAL_TEXT_DRAW ENTRY(POINTER, FIXED BIN(31), FIXED BIN(31), FIXED BIN(31),
                        FIXED BIN(31), FIXED BIN(31), POINTER, FIXED BIN(31),
                        POINTER, FIXED BIN(31));
```

Exact signatures are in `specs/pal.json`. The backend implements these procedures; the
application links exactly one backend.

### 7.4 Backends

| Backend | File(s) | Responsibilities |
|---|---|---|
| Headless | `platform/headless/pal_headless.pli` | In-memory window/surface; scripted event injection; PPM present; no shim. |
| Wayland | `platform/wayland/pal_wayland.pli` + `pal_wayland_shim.c` | `wl_display`, `wl_shm`, `xdg_shell`, seat/pointer/keyboard; shim generates protocol stubs and enqueues events. |
| Cocoa | `platform/cocoa/pal_cocoa.pli` + `pal_cocoa_shim.m` | `NSApplication`, `NSWindow`, `NSView` subclass; delegate methods enqueue; CoreText text. |
| Win32 | `platform/win32/pal_win32.pli` + `pal_win32_shim.c` | Window class/WndProc, DIB present, GDI/DirectWrite text, DPI awareness. |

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

**Win32 specifics**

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

### Phase 0 — Toolchain & Platform Bindings (2 weeks)
- Set up PL/I compiler (Enterprise PL/I) + platform SDKs (Wayland headers, WinAPI). Define EXTERNAL ENTRY bindings for PAL.
- PL/I `EXTERNAL ENTRY` declarations + `OPTIONS(ASSEMBLER)` linkage if needed.

### Phase 1 — Core Object Model (3 weeks)
- UObject struct with parent/children list, object name, property bag (UVariant map).
- Manual meta-object: signal/slot id tables (compile-time generated by a small preprocessor `utmoc` reading `/*SIGNAL*/`/`/*SLOT*/` comments — optional; simpler: registration at runtime).
- `CONNECT`, `DISCONNECT`, `EMIT`.
- Event loop: `UAPPLICATION_EXEC()` calls platform bindings to pump events and invoke PL/I callbacks via registered function pointers.

### Phase 2 — Geometry & Painting (2 weeks)
- UPoint, USize, URect, UColor, UFont, UPen, UBrush, UPixmap, UImage.
- UPainter wrapping platform paint calls.

### Phase 3 — Widgets (4 weeks)
- UWidget base: geometry, show/hide, paintEvent, key/mouse events, layout.
- Leaf widgets: ULabel, UPushButton, UCheckBox, URadioButton, ULineEdit, UTextEdit, UComboBox, USpinBox, USlider, UProgressBar.
- Containers: UFrame, UGroupBox, UTabWidget, USplitter, UScrollArea.
- Top-level: UMainWindow, UDialog, UMessageBox, UFileDialog.

### Phase 4 — Layouts (2 weeks)
- ULayout abstract + UBoxLayout, UGridLayout, UFormLayout; size hints via PAL.

### Phase 5 — Application, Menus, Actions (2 weeks)
- UAction, UMenu, UMenuBar, UToolBar, UStatusBar, UDockWidget (deferred for v1; basic main window + menus/toolbars only).

### Phase 6 — Model/View (3 weeks) [Qt3→Qt4+ feature, present in latest → include]
- UAbstractItemModel, UStringListModel, UStandardItemModel, UListView, UTreeView, UTableView, delegates.

### Phase 7 — Networking/SQL/Xml (optional, 3 weeks)
- Only features present in latest Qt: QtNetwork (UNetworkAccessManager), USql (USqlDatabase), UXml (UXmlDocument) — via POSIX sockets/WinSock and file I/O.

### Phase 8 — Testing & Docs (2 weeks)
- Unit tests per module; example apps (hello world, calculator, MDI→tabbed).
- Documentation: PL/I usage guide.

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

Qt implements its own equivalents (exceptions, RTTI, containers, string handling, memory,
signals). Ut instead uses PL/I's built-in facilities, including the planned modern builtins
(see pli-llvm modern-features plan): `SHA2DIGEST256`, `UUID4`, `ADDDAYS`, `DAYSDIFF`,
`ISLEAP`, `LASTDAY`, `WEEKDAY`, `HEXENCODE`, `HEXENCODE8`, `MEMUVALID8`. Do not reimplement
crypto, date/time, or hex encoding; call these builtins. Defer JSON typed structures (Wave 2)
— use string-based JSON via hex/text until available.

- **Error/exception handling**: PL/I `ON`-blocks (`ON ERROR`, `ON ENDFILE`, `ON CONDITION`,
  `ON FIXEDOVERFLOW`, `ON ZERODIVIDE`, `ON SUBSCRIPTRANGE`, `ON STRINGRANGE`, `ON CONVERSION`,
  `ON OVERFLOW`, `ON UNDERFLOW`, `ON SIZE`, `ON STRINGSIZE`) for all control flow and error
  recovery. No custom exception framework.
- **Memory**: `ALLOCATE`/`FREE`, `AREA`/`HEAP`, `BASED`/`POINTER`, `ADDR`, `NULL()`,
  `DIM`, `LBOUND`/`UBOUND` for arrays.
- **Strings**: PL/I native `CHARACTER`/`VARYING` strings, `SUBSTR`, `INDEX`, `LENGTH`,
  `TRIM`, `TRANSLATE`, `VERIFY`, `REPEAT`, `COPY`; use `PICTURE`/`FORMAT` where applicable.
  Avoid reimplementing string classes beyond a thin handle wrapper.
- **Data conversion**: `CONVERSION` condition + `CHAR`/`FIXED`/`FLOAT`/`DECIMAL` built-ins;
  `HEX`/`UNSPEC`.
- **I/O**: PL/I `GET`/`PUT`, `READ`/`WRITE`, `OPEN`/`CLOSE`, stream/record I/O instead of
  reimplementing file handling.
- **Concurrency**: PL/I `TASK`/`EVENT`/`WAIT`/`POST` and `MULTITASK` rather than
  reimplementing threading primitives.
- **Metaprogramming**: `PREPROCESSOR` statements (`%DECLARE`, `%IF`, `%DO`, `%REPLACE`,
  `%INCLUDE`) for compile-time code generation instead of external moc.
- **Introspection**: `%SIZE`, `%OFFSET`, `%LENGTH`, `%SUBSTR` built-ins for compile-time
  reflection.

Only reimplement what PL/I lacks (GUI, windowing, 2D rasterization, layout algorithms,
platform event loop).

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
