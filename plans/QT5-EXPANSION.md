# Qt 5 Function Expansion Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task in the current session. Steps use checkbox (`- [ ]`) syntax for tracking. Do not use subagents unless the owner explicitly requests them.

**Goal:** Extend existing Ut types with practical Qt 5-inspired functions, without adding public types, modules, frameworks, or unrelated Qt facilities.

**Architecture:** Add procedures to the existing `UString`, containers, variants, timers, application, geometry, painting, image, model/view, widget, TCP-socket, and network-manager surfaces. Preserve all existing signatures and behavior; implement new behavior spec-first and use existing handles, values, scalar `USLOT_*` callbacks, and the polled PAL. Internal storage may be repaired where required, but the public expansion consists only of functions and supporting constants.

**Tech Stack:** Existing PL/I modules, JSON specs, `tools/utpligen.py`, the pinned `pli` compiler, Python test/build/documentation tools, and existing native shims. No Qt, C++, `moc`, new public class hierarchy, new module, or new callback mechanism.

## Global Constraints

- This is a **plan only**. Do not implement these tasks until the owner asks for execution.
- Add functions only to types already present in `specs/*.json`. Do not add public types, modules, widgets, dialogs, scene graphs, document object models, animation systems, or platform frameworks.
- Specs are authoritative. Never hand-edit generated `include/<module>_{ids,api,types}.inc`, `src/*/gen_*`, or `build/gen_manifest.json`.
- Public names use `UType_Method`; errors use `UErr_*`; constants use existing generated-constant rules. PAL keeps `PAL_*` and `UEVENT_*` names.
- Handles remain opaque `POINTER`s. Strings remain UTF-8 with byte lengths. Indexes remain zero-based unless an existing Ut API explicitly uses another convention.
- Callbacks remain scalar `ENTRY(POINTER, POINTER, POINTER) VARIABLE` values through `USLOT_*`; no aggregate `ENTRY`, nested callback, or C-to-PL/I call.
- PL/I keywords, types, builtins, and options are lowercase. Parameters are declared in procedure bodies. Based views remain where their locator is in scope.
- Do not use `MAXLENGTH`, `ADDR(procedure)`, `FETCH`, `ALLOCATE BUF(n)` on scalar `CHAR`, or compiler workarounds. Use based `CHAR(1)` arrays for dynamic byte storage.
- Preserve existing numeric tags and signal IDs. New owner-local signal IDs, if unavoidable for timer/widget behavior, are allocated through the spec without renumbering old IDs.
- Constructors and functions returning owned handles document `NULL()` on failure. Existing borrowed container elements remain borrowed and are never deleted by container mutation.
- Native shims stay minimal, polled, and binary-safe. Native code never calls PL/I.
- Headless tests are deterministic and use local fixtures. Native build and runtime claims are recorded separately in `docs/capabilities.md`.
- Each task is a separate reviewable increment. Do not commit unless the owner explicitly asks.

---

## 1. Scope and priorities

### 1.1 What this plan includes

The expansion targets everyday library operations that are currently absent or too limited: searching and slicing strings, editing strings without fixed-capacity surprises, inserting and finding container elements, converting variants, inspecting timer state, transforming rectangles, saving and restoring painter state, manipulating images, accessing model roles, editing line-edit selections, and transferring exact-length socket data. These are function-level additions to existing types, not attempts to reproduce Qt's class catalogue.

Qt 5 remains the behavioral reference where its semantics translate naturally. For example, string search returns `-1` when no match exists, list insertion at `count` appends, inactive timer remaining time is `-1`, and image scaling can preserve or ignore aspect ratio.[^1^][^2^][^3^][^4^][^6^] Where Qt relies on C++ references, iterators, overloaded operators, implicit sharing, or undefined behavior for invalid input, Ut uses owned handles, explicit errors, and checked ranges instead.

### 1.2 Explicit exclusions

This plan excludes JSON document classes, regular-expression objects, save-file objects, command-line parser objects, standard-path objects, clipboard objects, MIME objects, dock widgets, completers, validators as separate objects, undo-stack objects, translators, accessibility trees, animation objects, Graphics View, SVG, QML/Quick, WebEngine, and any new module. It also excludes printing/OpenGL expansion and a reply-oriented network redesign. Those may be evaluated separately later, but none is a hidden dependency of this plan.

The network work is deliberately conservative: improve the existing `UTcpSocket` and `UNetworkAccessManager` procedures without adding `UNetworkRequest` or `UNetworkReply`. HTTP remains experimental; no TLS claim is introduced. Likewise, painter work adds immediate-mode functions on `UPainter` and does not add a `UPainterPath` type. Model/view work uses existing `UVariant` and `UModelIndex` rather than adding persistent indexes or delegates.

### 1.3 Priority table

| Priority | Existing type | Function groups | Reason |
| --- | --- | --- | --- |
| P0 | `UString` | Reserve, search, slice, insert, remove, replace, trim, split | Shared by nearly every module |
| P0 | `UList`, `UVector`, `UMap` | Insert, search, take, replace, move, keys, values | Basic container completeness |
| P0 | `UVariant` | Checked numeric/string/bool conversions | Needed by role-based model data |
| P0 | `UTimer` | Interval getter, remaining time, restart, single-shot | Deterministic event-driven applications |
| P1 | `UPoint`, `USize`, `URect` | Contains, intersect, unite, translate, adjust | Reusable layout and painting operations |
| P1 | `UPainter` | State stack, clip rect, opacity, lines, polygons, ellipses | Practical immediate-mode drawing |
| P1 | `UImage` | Copy, scale, mirror, fill, pixel access, metadata | Useful image manipulation without new types |
| P1 | `UAbstractItemModel` and concrete models | Roles, flags, index/parent, match, move, bulk string-list operations | More useful existing model/view API |
| P1 | Existing widgets | Line-edit state/selection, combo-box items, spin/progress formatting | Everyday application behavior |
| P2 | `UTcpSocket`, `UNetworkAccessManager` | Exact-length I/O, state/error queries, timeout and status | Repair bounded data behavior without a new architecture |

![Function-only expansion sequence](qt5-expansion-dependencies.svg)

---

## 2. File map and common delivery cycle

### 2.1 Existing files only

| Area | Modify | Add tests | Generated outputs, never hand-edited |
| --- | --- | --- | --- |
| Strings | `specs/utcore.json`, `src/utcore/ustring.pli` | `tests/t_utcore_ustring_search.pli`, `t_utcore_ustring_edit.pli`, `t_utcore_ustring_split.pli` | `include/utcore_*.inc`, `src/utcore/gen_utcore_meta.pli` |
| Containers/variants | `specs/utcore.json`, `src/utcore/ulist.pli`, `uvector.pli`, `umap.pli`, `uvariant.pli` | Focused `tests/t_utcore_*.pli` files | Same utcore generated outputs |
| Time/application | `specs/utcore.json`, `src/utcore/utimer.pli`, `uapplication.pli`, `platform/pal.pli` only if needed | `tests/t_utcore_timer_remaining.pli`, `t_utcore_timer_singleshot.pli` | utcore/PAL generated metadata |
| Geometry | `specs/utcore.json`, a focused existing utcore package or `uvariant.pli` is **not** appropriate; add `src/utcore/ugeometry.pli` as an implementation file only | `tests/t_utcore_geometry.pli` | utcore generated outputs |
| Painting/images | `specs/utgui.json`, `src/utgui/utgui.pli` | `tests/t_utgui_painter_state.pli`, `t_utgui_draw_primitives.pli`, `t_utgui_image_ops.pli` | utgui generated outputs |
| Model/view | `specs/utmodelview.json`, `src/utmodelview/utmodelview.pli` | `tests/t_utmodelview_roles.pli`, `t_utmodelview_index_parent.pli`, `t_utmodelview_match_move.pli` | utmodelview generated outputs |
| Widgets | `specs/utwidgets.json`, `src/utwidgets/uwidget.pli` | `tests/t_utwidgets_lineedit_state.pli`, `t_utwidgets_lineedit_selection.pli`, `t_utwidgets_item_controls.pli` | utwidgets generated outputs |
| Network | `specs/utnetwork.json`, `src/utnetwork/utnetwork.pli`, `utnetwork_shim.c` | `tests/t_utnetwork_socket_data.pli`, `t_utnetwork_state.pli`, `t_utnetwork_http_status.pli` | utnetwork generated outputs |
| Documentation | Relevant module guides, `PLAN.md` if phase references change, `docs/capabilities.md` | Add this plan to `GUIDES` in `tools/check_docs.py` when execution starts | `docs/api/` through doc generation |

Creating `src/utcore/ugeometry.pli` is an implementation-file organization decision, not a new public type or module. If build/package discovery does not include it automatically, update the existing source/package lists in the same task. All other implementations should stay in their current module files unless review size justifies another implementation-only split.

### 2.2 Required cycle for every function group

1. Inventory the existing spec and implementation to prevent duplicate names or accidental semantic changes.
2. Add the complete procedure entry: parameters, return ownership/nullability, errors, thread, platforms, stability, semantics, pre/postconditions, and named tests.
3. Write the smallest failing test, including null/range/error and ownership cases. Confirm it fails for the intended missing procedure or behavior.
4. Regenerate declarations with `python3 tools/utpligen.py generate --specs specs --out .`; implement the minimal behavior in the owning module.
5. Run `python3 tools/utpligen.py lint --specs specs` and `python3 tools/utpligen.py check --specs specs --out build/gen-check`.
6. Run the focused test with `python3 tools/run_tests.py --backend headless --test <name>`, then the full headless suite.
7. Run `python3 tools/check_lowercase.py`, `python3 tools/check_docs.py`, and `./ci/check_spec.sh`; run `./ci/check.sh` at phase boundaries.
8. Update generated API docs and capability evidence. Do not mark native behavior verified from headless results.

Expected final focused output contains `PASS <test-name>` and the full suite reports `FAIL 0`. The initial red test must fail because the new contract is absent, not because the fixture or test program is malformed.

---

## 3. Phase 0 — Baseline and internal prerequisites

### Task 0: Inventory existing functions and reproduce the baseline

**Size:** S  
**Files:** `specs/`, `docs/capabilities.md`, `build/test-results.json`  
**Produces:** A no-duplicate function inventory and recorded baseline  
**Consumes:** Current repository and `plans/REFINEMENT.md`

- [ ] Run `git status --short` and preserve unrelated work. Do not reset or overwrite it.
- [ ] Generate a procedure inventory from every JSON spec and check each proposed name against it. Expected: every name in this plan is absent; if one already exists, remove it from the expansion and test the existing contract instead.
- [ ] Run the commands below. Expected: lint/drift checks exit 0 and tests report `FAIL 0`; record actual totals rather than copying historical counts.

```bash
python3 tools/utpligen.py lint --specs specs
python3 tools/utpligen.py check --specs specs --out build/gen-check
python3 tools/run_tests.py --backend headless
python3 tools/check_lowercase.py
python3 tools/check_docs.py
```

- [ ] Record compiler-unavailable or known blocked failures exactly. Do not call a phase complete while its own tests are blocked.
- [ ] Add `plans/QT5-EXPANSION.md` to `GUIDES` in `tools/check_docs.py` during execution so links, fences, JSON, and complete PL/I examples are checked. Illustrative fragments must contain no `options(main)` and must be labeled as fragments.

**Exit criteria:** A reproducible baseline exists, no proposed function duplicates an existing one, and current corrective work remains separate from the function additions.

### Task 1: Repair internal string capacity without changing existing signatures

**Size:** M  
**Files:** `specs/utcore.json` only to align actual behavior, `src/utcore/ustring.pli`, `tests/t_utcore_ustring_append_compare.pli`, new `tests/t_utcore_ustring_alloc.pli`  
**Produces:** Dynamically sized UTF-8 storage used by both existing and new string functions  
**Consumes:** Task 0 and existing allocation-failure conventions

The current implementation stores text in a fixed `CHAR(1024) VARYING` member even though the spec describes growth. New slicing and replacement functions would make that mismatch more visible. Repair the private layout first: store byte length, capacity, and a pointer to a based `CHAR(1)` array. Preserve `UString_Length` byte semantics and all public signatures. Existing `UString_To_Utf8` remains subject to the documented compiler issue; new functions that return text should return owned `UString*` handles rather than adding more varying-string returns.

```pli
 /* Fragment: private growth leaves the original string */
 /* intact on failure. */
 USTRING_GROW: procedure(S, REQUIRED) returns(fixed bin(31));
   dcl S pointer;
   dcl REQUIRED fixed bin(31);
   dcl NEWP pointer;
   dcl I fixed bin(31);
   dcl 1 U based(S),
       2 TAG fixed bin(31),
       2 BYTE_COUNT fixed bin(31),
       2 CAPACITY fixed bin(31),
       2 DATA pointer;
   dcl NEWDATA(1) char(1) based(NEWP);
   dcl OLDDATA(1) char(1) based(U.DATA);
   if REQUIRED <= U.CAPACITY then return(0);
   allocate NEWDATA(REQUIRED) set(NEWP);
   do I = 1 to U.BYTE_COUNT;
     NEWDATA(I) = OLDDATA(I);
   end;
   if U.DATA ^= null() then free OLDDATA;
   U.DATA = NEWP;
   U.CAPACITY = REQUIRED;
   return(0);
 end USTRING_GROW;
```

- [ ] Write a failing test that appends beyond 1,024 bytes and verifies every byte. Expected red result: the current implementation returns its fixed-capacity error.
- [ ] Implement dynamic allocation and preserve content across repeated doubling. Check addition overflow before calculating required capacity. Expected: exact lengths and bytes pass at 0, 1, 1,024, 1,025, and larger boundaries.
- [ ] Inject allocation failure during growth. Expected: the old string is unchanged, `UErr_Out_Of_Memory` is returned, and repeated cleanup restores `UMem_Stats` baselines.
- [ ] Run every existing string test before adding any new string function. Expected: no regression in compare, copy, append, deletion, or UTF-8 byte length.

---

## 4. Phase 1 — Core function expansion

### Task 2: Extend `UString`

**Size:** L  
**Files:** `specs/utcore.json`, `src/utcore/ustring.pli`  
**Tests:** `t_utcore_ustring_search`, `t_utcore_ustring_slice`, `t_utcore_ustring_edit`, `t_utcore_ustring_split`  
**Consumes:** Task 1  
**Produces:** The following functions on the existing `UString` type

| Function | Contract summary |
| --- | --- |
| `UString_Is_Empty(s)` | 1 when byte length is zero; null input is invalid rather than silently empty |
| `UString_Clear(s)` | Set length to zero and retain capacity |
| `UString_Reserve(s, bytes)` | Ensure byte capacity; no length change |
| `UString_Chop(s, bytes)` | Remove up to `bytes` from end; negative input is invalid |
| `UString_Left(s, bytes)`, `_Right`, `_Mid` | Return owned `UString*`; clamp slice length; invalid position returns `NULL()` with invalid-argument error |
| `UString_Index_Of(s, needle, from)` | First byte offset or `-1`; empty needle follows a written boundary rule |
| `UString_Last_Index_Of(s, needle, from)` | Last byte offset at or before `from`, or `-1` |
| `UString_Contains(s, needle)` | 1/0 result with valid non-null handles |
| `UString_Starts_With`, `_Ends_With` | Byte-prefix/suffix tests; empty needle is true |
| `UString_Count(s, needle)` | Count non-overlapping occurrences; empty needle is rejected to avoid ambiguous infinity |
| `UString_Insert(s, pos, text)` | Insert borrowed `text` before byte position `pos`; `pos = length` appends |
| `UString_Remove_Range(s, pos, bytes)` | Remove a checked byte range and preserve order |
| `UString_Replace(s, before, after)` | Replace non-overlapping occurrences; empty `before` is rejected |
| `UString_Trimmed(s)` | Return owned copy without leading/trailing ASCII whitespace; do not claim full Unicode whitespace |
| `UString_To_Upper`, `_To_Lower` | First increment supports ASCII only and leaves non-ASCII bytes unchanged |
| `UString_Split(s, separator, keepEmpty)` | Return an owned `UList*` of owned `UString*` elements with explicit deletion ownership |
| `UString_Join(parts, separator)` | Join a `UList*` of borrowed `UString*` elements into an owned `UString*` |

Qt's string API supplies these familiar search, slice, mutation, and split operations, but Qt indexes UTF-16 code units while Ut indexes UTF-8 bytes.[^1^] The spec must therefore never copy Qt's character-index examples literally. All returned offsets are byte offsets, and mutating operations reject ranges that split a valid UTF-8 sequence only if the string is documented as valid UTF-8; otherwise the API is explicitly byte-oriented. The policy is explicitly byte-oriented: slicing and mutation may produce non-UTF-8 bytes, and callers that require valid text must use valid boundaries. No Unicode-validation abstraction is added in this plan.

```pli
 /* Fragment: insertion is checked before any bytes move. */
 if S = null() | TEXT = null() then return(-3);
 if POS < 0 | POS > S_LENGTH then return(-3);
 ADDED = UString_Length(TEXT);
 if ADDED > 2147483647 - S_LENGTH then return(-1);
 RC = USTRING_GROW(S, S_LENGTH + ADDED);
 if RC ^= 0 then return(RC);
 /* Move the tail backward, copy ADDED bytes, then update length. */
```

- [ ] Add search/slice tests first: empty haystack/needle, matches at both ends, no match, overlapping occurrences, UTF-8 multibyte content, and invalid `from` values. Expected: exact byte offsets and owned-result lifetime.
- [ ] Implement search and slice functions, then edit tests for insertion at zero/end, removal of all, replacement growth/shrink, self-replacement, and aliasing where source and destination are the same handle. Expected: no partial mutation on error.
- [ ] Implement trim/case functions with explicit ASCII scope. Expected: non-ASCII bytes survive unchanged and no Unicode-casing claim appears.
- [ ] Implement split/join with empty fields and separator-at-boundary cases. Expected: list ownership is documented and a failed element construction frees the complete partial result.
- [ ] Run all utcore and documentation gates.

### Task 3: Extend `UList`, `UVector`, `UMap`, and `UVariant`

**Size:** L  
**Files:** `src/utcore/ulist.pli`, `uvector.pli`, `umap.pli`, `uvariant.pli`, `specs/utcore.json`  
**Tests:** `t_utcore_ulist_edit`, `t_utcore_uvector_edit`, `t_utcore_umap_views`, `t_utcore_variant_convert`  
**Consumes:** Existing borrowed pointer semantics and Task 0  
**Produces:** Checked container editing/search and explicit variant conversion

Qt list/vector APIs provide insertion, replacement, movement, forward/backward search, removal by value, and subrange access.[^2^][^3^] Ut stores opaque pointers, so equality defaults to pointer identity; do not invoke arbitrary methods on elements or delete them. New functions validate indexes even where Qt assumes valid input. `Take` detaches and returns the borrowed element pointer, leaving its ownership unchanged. `Mid` returns a container of the same type containing the same borrowed pointers, never deep copies.

| Existing type | Functions to add |
| --- | --- |
| `UList` | `Prepend`, `Insert`, `Replace`, `Take_At`, `Take_First`, `Take_Last`, `First`, `Last`, `Index_Of`, `Last_Index_Of`, `Contains`, `Count_Item`, `Remove_One`, `Remove_All`, `Move`, `Swap_Items`, `Mid` |
| `UVector` | `Prepend`, `Insert`, `Replace`, `Take_At`, `First`, `Last`, `Index_Of`, `Last_Index_Of`, `Contains`, `Count_Item`, `Remove_One`, `Remove_All`, `Move`, `Swap_Items`, `Resize`, `Squeeze`, `Mid` |
| `UMap` | `Contains`, `Value_Or`, `Keys`, `Values`; retain existing `Clear` and `Count` unchanged |
| `UVariant` | `To_Int`, `To_Float`, `To_Bool`, `To_String`, each with an explicit success result; `Can_Convert` only for a fixed documented conversion matrix |

For `UVariant`, use `UVariant_To_Int(value, ok)` where `ok` is a non-null pointer to caller-owned `int32`, with the return value zero on failure and `ok` set to zero. `UVariant_To_Float` and `UVariant_To_Bool` follow the same pattern. `UVariant_To_String(value)` returns an owned `UString*` or `NULL()` on failure. Do not hide conversion failure in a successful default zero or empty string. Numeric conversions reject overflow and non-finite-to-integer conversion; string-to-number parsing accepts the complete trimmed ASCII representation only.

- [ ] Write table-driven container tests for empty/singleton boundaries, insertion at `count`, invalid negative/overflow indexes, forward/backward search, moves in both directions, and removal of all matches. Expected: pointer identity and order are exact.
- [ ] Implement list operations using existing links and vector operations using replacement-first allocation. Expected: no element is freed and capacity failure leaves the original container unchanged.
- [ ] Implement map keys/values in key order, returning owned `UList` containers of borrowed `UString*` values. Expected: deleting the result list does not delete map strings; deleting the map invalidates borrowed elements as documented.
- [ ] Implement variant conversions and tests for valid/invalid strings, signed limits, float precision, null input, and allocation failure. Expected: no silent truncation or undefined pointer output.
- [ ] Run all utcore gates and package checks if source lists changed.

### Task 4: Extend `UTimer` and `UApplication`

**Size:** M  
**Files:** `specs/utcore.json`, `src/utcore/utimer.pli`, `src/utcore/uapplication.pli`, `platform/pal.pli` only if event processing lacks a required query  
**Tests:** `t_utcore_timer_remaining`, `t_utcore_timer_restart`, `t_utcore_timer_singleshot`, `t_utcore_application_args`  
**Consumes:** Existing `PAL_NOW_MS`, deterministic headless wait/clock, scalar slots  
**Produces:** Timer inspection/restart/single-shot and application-argument convenience functions

Qt timers support restart, interval inspection, remaining time, and single-shot delivery; inactive or unknown remaining time is negative, while due timers report zero.[^4^] Add `UTimer_Interval`, `UTimer_Single_Shot`, `UTimer_Remaining`, `UTimer_Restart`, and `UTimer_Timeout_Connect`. The last function is a convenience wrapper over the existing scalar-slot machinery; it does not add a second callback registry. Use `UTimer_Timeout_Connect(timer, receiver, callback)` with explicit scalar slot ownership, because this plan does not assume that the existing private timer record has an object-header prefix.

`UTimer_Remaining` returns `-1` for inactive/null timers and zero for due/overdue active timers. Repeating timer overruns emit once and schedule the next interval rather than replaying every missed tick. Headless tests advance the deterministic clock, never sleep. `UApplication_Argument_Count` and `UApplication_Argument_At` expose already captured arguments. Keep the existing `UApplication_Process_Events` unchanged and cover it as a regression dependency, not a new function. Do not add a command-line parser object or implicit process exit.

```pli
 /* Fragment: distinguish inactive, due, and pending timers. */
 if TIMER = null() then return(-1);
 if T.ACTIVE2 = 0 then return(-1);
 NOW = PAL_NOW_MS();
 if NOW >= T.DEADLINE then return(0);
 return(T.DEADLINE - NOW);
```

- [ ] Add failing remaining/restart tests at start, before deadline, exact deadline, after overrun, after stop, and after single-shot firing. Expected: exact deterministic values and callback counts.
- [ ] Implement deadlines inside the private timer record and preserve existing start/stop/set-interval signatures. Expected: changing interval while running follows the current spec; if ambiguous, define and test whether it restarts before implementation.
- [ ] Implement single-shot connection with receiver deletion and slot exhaustion tests. Expected: no callback after receiver destruction and `UErr_No_Slot` propagates without arming a partial timer.
- [ ] Implement application argument access and run the existing bounded event-processing tests. Expected: invalid argument indexes return `NULL()`, and existing `UApplication_Process_Events(0)` still performs no work.

---

## 5. Phase 2 — Geometry, painting, and images

### Task 5: Extend existing `UPoint`, `USize`, and `URect` values

**Size:** M  
**Files:** `specs/utcore.json`, new implementation-only `src/utcore/ugeometry.pli`, package/build source lists  
**Tests:** `tests/t_utcore_geometry.pli`  
**Consumes:** Existing generated value layouts  
**Produces:** Checked arithmetic and common geometry queries

Add `UPoint_Translated`, `USize_Scaled`, `USize_Is_Empty`, `URect_Contains`, `URect_Intersects`, `URect_Intersected`, `URect_United`, `URect_Translated`, `URect_Adjusted`, `URect_Center`, and `URect_Normalize`. Values are passed through pointers to their existing generated layouts, with output pointers distinct from inputs unless in-place behavior is explicitly documented. Arithmetic overflow returns `UErr_Out_Of_Range` if that error exists; otherwise add the error constant through utcore's spec rather than reusing out-of-memory or invalid-argument incorrectly.

`URect_Contains` must define whether right/bottom edges are included; recommended semantics are half-open rectangles (`x <= px < x + width`, same for y), consistent with raster bounds. Empty rectangles intersect nothing. `United` returns the bounding rectangle and handles empty inputs explicitly. Normalize converts negative width/height to positive extents with overflow checks. No floating-point geometry type is added.

- [ ] Write failing tests for corners/edges, empty rectangles, disjoint/touching/intersecting rectangles, negative sizes, translation, scaling, and signed overflow. Expected: exact integer results and errors.
- [ ] Implement functions using the generated value field names, without editing generated includes. Expected: all tests pass and no layout assumptions diverge from the spec.
- [ ] Update build/package lists if `ugeometry.pli` is added. Expected: clean-install consumers link the new functions.

### Task 6: Extend `UPainter` with immediate-mode state and primitives

**Size:** L  
**Files:** `specs/utgui.json`, `src/utgui/utgui.pli`, existing native painting/PAL shims only as needed  
**Tests:** `t_utgui_painter_state`, `t_utgui_painter_clip`, `t_utgui_draw_primitives`, headless golden images under `tests/goldens/utgui/`  
**Consumes:** Existing `UPoint`, `URect`, `UColor`, `UPen`, `UBrush`, and painter implementation  
**Produces:** Painter state, clipping, opacity, and additional immediate drawing functions

Qt painter supports saved state, clipping, opacity, transforms, and richer primitives.[^5^] This functions-only plan adds `UPainter_Save`, `UPainter_Restore`, `UPainter_Set_Clip_Rect`, `UPainter_Clip_Enabled`, `UPainter_Set_Opacity`, `UPainter_Opacity`, `UPainter_Translate`, `UPainter_Scale`, `UPainter_Draw_Lines`, `UPainter_Draw_Polyline`, `UPainter_Draw_Polygon`, `UPainter_Draw_Ellipse`, and `UPainter_Draw_Rounded_Rect`. It does not add path or transform handle types.

The point-array functions accept `POINTER` to caller-owned arrays of existing `UPoint` values plus `int32 count`; the painter copies or consumes the data synchronously and never retains the pointer. Save/restore covers pen, brush, font, clip, opacity, and the six internal affine coefficients used by translate/scale. Restore with an empty stack returns `UErr_Invalid_State`. Non-finite opacity/scale and invalid counts return errors; zero count is a successful no-op.

- [ ] Write state tests that mutate every supported setting between save/restore and test underflow. Expected: exact restored state and no native resource leak over repeated cycles.
- [ ] Write clip and primitive tests with small deterministic canvases. Expected: pixels outside clip remain unchanged, polygon closure is explicit, polyline remains open, and line/ellipse bounds match the spec.
- [ ] Implement headless rendering first and review golden output. Expected: exact deterministic output; golden updates require visual review.
- [ ] Implement native rendering one backend at a time. Expected: native evidence identifies actual operations; unsupported native primitives remain experimental and return an explicit error rather than silently doing nothing.

### Task 7: Extend `UImage`

**Size:** L  
**Files:** `specs/utgui.json`, `src/utgui/utgui.pli`, existing image codec/native adapter if present  
**Tests:** `t_utgui_image_pixels`, `t_utgui_image_copy_scale`, `t_utgui_image_metadata`, `t_utgui_image_invalid`  
**Consumes:** Existing `UImage`, `UColor`, geometry functions, Task 6 golden-test pattern  
**Produces:** Pixel, copy, transform, scale, and metadata functions on `UImage`

Qt 5 image functionality includes explicit pixel access, copies, scaling with aspect-ratio modes, mirroring, byte/stride information, device pixel ratio, and dots-per-meter metadata.[^6^] Add `UImage_Is_Null`, `UImage_Rect`, `UImage_Bytes_Per_Line`, `UImage_Size_In_Bytes`, `UImage_Has_Alpha`, `UImage_Pixel_Color`, `UImage_Set_Pixel_Color`, `UImage_Fill`, `UImage_Copy`, `UImage_Scaled`, `UImage_Scaled_To_Width`, `UImage_Scaled_To_Height`, `UImage_Mirrored`, `UImage_Device_Pixel_Ratio`, `UImage_Set_Device_Pixel_Ratio`, `UImage_Dots_Per_Meter_X/Y`, and corresponding setters.

`UImage_Pixel_Color` returns an owned `UColor*`; out-of-range input returns `NULL()` and an error rather than Qt's undefined result. Copy returns an owned deep copy with the requested rectangle size and transparent pixels outside the source. Scaling returns `NULL()` for nonpositive output dimensions; aspect-ratio constants are generated constants, not new public types. Fast nearest-neighbor scaling is the first required mode; smooth scaling is added only with deterministic tested output.

- [ ] Write pixel/fill/copy tests on tiny known RGBA fixtures. Expected: exact channels, transparent out-of-source copy areas, and no source mutation.
- [ ] Implement scaling/mirroring and aspect-ratio tests for odd dimensions and extreme aspect ratios. Expected: exact nearest-neighbor pixels and documented integer rounding.
- [ ] Implement metadata and DPR tests. Expected: nonpositive/non-finite DPR is rejected, metadata does not alter pixel bytes, and byte count/stride overflow is checked.
- [ ] Add malformed image/load tests only if load/save functions already exist. Do not introduce a new codec framework as part of this task.

---

## 6. Phase 3 — Model/view and widget functions

### Task 8: Extend existing models, indexes, proxies, and selection models

**Size:** L  
**Files:** `specs/utmodelview.json`, `src/utmodelview/utmodelview.pli`  
**Tests:** `t_utmodelview_roles`, `t_utmodelview_index_parent`, `t_utmodelview_match`, `t_utmodelview_move`, `t_utmodelview_stringlist_bulk`, `t_utmodelview_proxy_options`  
**Consumes:** `UVariant` conversion, existing model signals, current selection behavior  
**Produces:** Role-aware data, index navigation, matching, movement, and convenience functions without delegates or persistent-index types

Qt models expose role-specific data, item flags, index/parent navigation, matching, and structural movement.[^7^] Add `UAbstractItemModel_Data_Role(model, index, role)` returning an owned `UVariant*`, `UAbstractItemModel_Set_Data_Role`, `UAbstractItemModel_Flags`, `UAbstractItemModel_Index`, `UAbstractItemModel_Parent`, `UAbstractItemModel_Has_Children`, and `UAbstractItemModel_Match`. Existing text data functions delegate to display/edit roles rather than maintaining separate values. Unsupported roles return `NULL()`; they do not become display text by accident.

Add `UStringListModel_Set_Strings`, `UStringListModel_Strings`, `UStringListModel_Contains`, and `UStringListModel_Remove_All`. Add `UStandardItemModel_Find_Items` returning an owned `UList*` of owned ordinary `UModelIndex*` values. Add `UStandardItemModel_Move_Row(model, from, to)` and `UStringListModel_Move_Row(model, from, to)`. Each validates the complete operation, mutates storage, and emits the existing `modelReset` once after completion so views discard stale ordinary indexes and selection according to their current reset behavior. No before/after signal family or persistent-index type is introduced.

`UItemSelectionModel` additions are `Select_Columns`, `Deselect_Columns`, `Is_Column_Selected`, `Selected_Rows`, and `Selected_Columns`, using existing ranges/indexes. `USortFilterProxyModel` additions are `Set_Filter_Text`, `Filter_Text`, `Set_Filter_Case_Sensitivity`, `Set_Filter_Key_Column`, `Set_Sort_Role`, `Map_To_Source`, and `Map_From_Source`. Invalid ordinary indexes return `NULL()`/error and no persistent-index behavior is implied.

- [ ] Write role/flags tests for display, edit, check state, tooltip, enabled, selectable, and editable states. Expected: unsupported roles are distinct from empty display strings.
- [ ] Write index/parent/match tests for roots, children, invalid indexes, recursive/nonrecursive search, wrap, and match limits. Expected: exact index identity and no infinite loop on empty models.
- [ ] Implement bulk string-list operations with the existing before/after or reset signals. Expected: one coherent notification per bulk operation and no partial list after allocation failure.
- [ ] Implement proxy mapping/options and selection column functions. Expected: source/proxy indexes round-trip only for visible mapped rows and sorting/filter changes emit the documented reset/layout behavior.
- [ ] Run every existing model/view test and record the known compiler-blocked varying-string issue without masking it.

### Task 9: Extend existing widgets with common editing and item-control functions

**Size:** L  
**Files:** `specs/utwidgets.json`, `src/utwidgets/uwidget.pli`, existing PAL/native input and clipboard shims only where a function cannot be headless-only  
**Tests:** `t_utwidgets_lineedit_state`, `t_utwidgets_lineedit_selection`, `t_utwidgets_lineedit_history`, `t_utwidgets_combobox_items`, `t_utwidgets_spin_progress`  
**Consumes:** Existing widget types and event routing  
**Produces:** Everyday line-edit, combo-box, spin-box, progress-bar, and widget-state functions

Qt line edits expose cursor/selection state, placeholder/read-only/echo behavior, maximum length, modification state, undo/redo availability, and editing notifications.[^8^] Add only functions on existing widgets: `ULineEdit_Cursor_Position`, `Set_Cursor_Position`, `Selection_Start`, `Selection_Length`, `Set_Selection`, `Selected_Text`, `Has_Selected_Text`, `Select_All`, `Deselect`, `Set_Placeholder_Text`, `Placeholder_Text`, `Set_Read_Only`, `Is_Read_Only`, `Set_Max_Length`, `Max_Length`, `Set_Echo_Mode`, `Echo_Mode`, `Is_Modified`, `Set_Modified`, `Undo`, `Redo`, `Undo_Available`, and `Redo_Available`. Cursor positions are UTF-8 code-point positions only if the existing editor has Unicode cursor support; otherwise explicitly use byte positions and prevent splitting valid sequences.

| Existing type | Additional functions |
| --- | --- |
| `UComboBox` | `Insert_Item`, `Remove_Item`, `Clear`, `Item_Text`, `Find_Text`, `Set_Max_Count`, `Max_Count`, `Set_Model` only if already supported by the same underlying implementation |
| `USpinBox` | `Set_Prefix/Suffix`, `Prefix/Suffix`, `Set_Single_Step`, `Single_Step`, `Set_Keyboard_Tracking`, `Keyboard_Tracking`, `Text_From_Value` |
| `UProgressBar` | `Set_Text_Visible`, `Text_Visible`, `Set_Format`, `Format`, `Set_Inverted_Appearance`, `Inverted_Appearance`, `Reset` |
| `UWidget` | `Has_Focus`, `Is_Visible_To`, `Set_Tool_Tip`, `Tool_Tip`, `Set_Status_Tip`, `Status_Tip`, `Set_Whats_This`, `Whats_This`, `Update_Rect` where absent |

Do not add separate validator, completer, action, undo-stack, dock, or style-sheet types. Line-edit undo/redo is internal text-edit history, cleared by programmatic `Set_Text` if that is the written contract. Clipboard cut/copy/paste functions are excluded unless the existing PAL already exposes clipboard operations; adding a native clipboard subsystem is outside this plan.

- [ ] Write line-edit state/selection tests for empty text, boundaries, negative selection length, max length, read-only behavior, echo display, modified reset, and signal counts. Expected: selection and cursor values are consistent after every edit.
- [ ] Implement internal undo/redo and tests for typing, deletion, selection replacement, branching after undo, and programmatic reset. Expected: exact text/cursor/selection restoration and bounded history cleanup.
- [ ] Implement combo-box item functions and tests for current-index adjustment after insert/remove, duplicate text search, maximum count, and clearing. Expected: existing current/text signals fire only for actual changes.
- [ ] Implement spin/progress functions with deterministic formatting. Expected: `%v`/`%m` placeholders or the chosen Ut format grammar are documented; unknown placeholders remain literal or produce an error consistently.
- [ ] Run headless widget tests and native examples for functions that affect visible rendering. Expected: no native claim from state-only headless tests.

---

## 7. Phase 4 — Binary-safe existing network functions

### Task 10: Extend `UTcpSocket` without adding request/reply types

**Size:** L  
**Files:** `specs/utnetwork.json`, `src/utnetwork/utnetwork.pli`, `src/utnetwork/utnetwork_shim.c`  
**Tests:** `t_utnetwork_socket_data`, `t_utnetwork_socket_state`, `t_utnetwork_socket_errors`, local loopback fixtures  
**Consumes:** Existing TCP handle and native shim  
**Produces:** Exact-length read/write and state/error functions on `UTcpSocket`

The current socket read path uses allocated memory but returns a varying string and stops on a zero byte. Replace that behavior only through new functions so existing signatures remain intact: `UTcpSocket_Write_Data(socket, data, length)`, `UTcpSocket_Read_Into(socket, buffer, capacity)`, `UTcpSocket_Bytes_Available`, `UTcpSocket_State`, `UTcpSocket_Error`, `UTcpSocket_Error_Text`, `UTcpSocket_Local_Port`, `UTcpSocket_Peer_Port`, and `UTcpSocket_Peer_Address`. `Write_Data` accepts arbitrary bytes and returns the count or a negative `UErr_*`; `Read_Into` writes at most capacity bytes and returns the exact count. Neither uses a terminator or exposes a borrowed internal buffer.

The native shim receives ordinary pointers and lengths, not PL/I varying-string descriptors. Nonblocking behavior is introduced only if the existing event loop can poll it; otherwise retain synchronous behavior and document that limitation. Do not add asynchronous socket signals, TLS, UDP, listeners, proxy objects, or reply objects in this task.

```c
/* C shim fragment: exact-length operations with no PL/I callback. */
#include <stdint.h>

int64_t utnet_write_data(int fd, const void *data, int64_t length);
int64_t utnet_read_into(int fd, void *buffer, int64_t capacity);
int utnet_bytes_available(int fd, int *available);
```

```pli
 /* Fragment: null data is valid only for a zero-length transfer. */
 if SOCKET = null() then return(-3);
 if LENGTH < 0 then return(-3);
 if DATA = null() & LENGTH > 0 then return(-3);
 if LENGTH = 0 then return(0);
 return(utnet_write_data(SV.FD, DATA, LENGTH));
```

- [ ] Write local tests for every byte value, embedded zeros, zero-length operations, short writes, buffer boundaries, closed peer, and invalid buffers. Expected: exact counts and content with no terminator dependence.
- [ ] Implement native pointer/length calls and checked PL/I wrappers. Expected: no descriptor introspection is used by the new path and errors remain distinguishable from legitimate zero-byte results through the written return convention.
- [ ] Implement state/error/address functions from actual native queries. Expected: closed/unconnected states and failing operations have deterministic error codes; unavailable peer data returns an error rather than an empty successful address.
- [ ] Run loopback tests on available native backends and update evidence separately. HTTP/TLS claims remain unchanged.

### Task 11: Add bounded status/timeout functions to `UNetworkAccessManager`

**Size:** M  
**Files:** Same network files and `tests/t_utnetwork_http_status.pli`, `tests/t_utnetwork_http_timeout.pli`  
**Consumes:** Task 10 pointer/length shim behavior  
**Produces:** `UNetworkAccessManager_Set_Timeout`, `_Timeout`, `_Last_Status`, `_Last_Error`, `_Last_Error_Text`, and `UNetworkAccessManager_Get_Into`

`Get_Into(manager, url, buffer, capacity)` returns the exact body byte count, `UErr_Buffer_Too_Small` when capacity is insufficient, or another explicit error. It writes no terminator and leaves the buffer contents unspecified on failure. `Last_Status` reports the most recent completed HTTP status or zero when no valid response exists; `Last_Error` distinguishes transport, timeout, malformed response, unsupported scheme, and buffer errors. This is intentionally a small extension to the existing synchronous manager, not a replacement for a future asynchronous design.

Timeout uses the existing monotonic PAL clock where the synchronous native operation permits it. If a blocking shim cannot enforce the timeout portably, do not expose a false guarantee: implement deadline-aware nonblocking connect/read in the shim first or leave timeout unsupported/experimental. Redirects, HTTPS, authentication, cookies, proxies, and streaming are out of scope.

- [ ] Write local HTTP fixtures for status codes, empty body, exact-capacity body, too-small capacity, malformed headers, connection close, unsupported HTTPS, and timeout. Expected: exact body bytes/status/error and no NUL truncation.
- [ ] Implement `Get_Into` and last-result queries without changing old `Get`. Expected: existing behavior remains available but experimental, while new code can distinguish errors from empty bodies.
- [ ] Implement timeout only with real deadline enforcement. Expected: local delayed response aborts at the documented boundary and the manager remains reusable for a subsequent request.

---

## 8. Sequence, first slice, and completion gates

### 8.1 Dependency and parallelization table

| Task | Dependencies | Notes |
| --- | --- | --- |
| 0 Baseline | None | Always first |
| 1 String storage | 0 | Must finish before string mutation |
| 2 String functions | 1 | Independent of containers after Task 1 |
| 3 Containers/variants | 0 | Variant conversion precedes model roles |
| 4 Timer/application | 0 | Independent of strings/containers |
| 5 Geometry | 0 | Independent core functions |
| 6 Painter | 5 for point/rect semantics | Headless first; native evidence per backend |
| 7 Images | 5; shares golden infrastructure with 6 | Can follow 6 or share its test setup |
| 8 Model/view | 3 | Serialize edits to the consolidated source |
| 9 Widgets | 0; 2 where text manipulation is reused | Serialize edits to `uwidget.pli` |
| 10 TCP functions | 0 | Local fixtures only |
| 11 HTTP functions | 10 | No TLS or new reply types |

Tasks touching different modules can be reviewed independently. Tasks 2/3/4/5 are the best first parallel group after baseline, but the no-subagent repository policy still applies unless the owner explicitly changes it. No task requires a new schema version; existing spec fields are sufficient. If a proposed output parameter or callback shape cannot be represented, adapt the function to existing `int32`/`pointer`/owned-handle conventions rather than expanding the schema for this plan.

### 8.2 First implementation slice

Start with **Tasks 0–4 only**: baseline, internal dynamic string storage, string functions, container/variant functions, and timer/application functions. This produces a coherent core-library increment without native GUI work. The first review should contain no painting, model/view, widget, or network edits, making generated drift and ownership regressions easier to isolate.

- [ ] Reproduce the baseline and verify every proposed core name is absent.
- [ ] Repair dynamic string storage and pass all existing string tests.
- [ ] Add search/slice/edit/split/join with exact byte semantics and allocation-failure tests.
- [ ] Add container editing/search and variant conversion with ownership tests.
- [ ] Add deterministic timer inspection/restart/single-shot and application conveniences.
- [ ] Regenerate, run focused/full headless tests, run docs/spec/style gates, and update core docs/package evidence.
- [ ] Stop for review before beginning geometry or GUI functions.

### 8.3 Final verification for each phase

Run the commands below from the repository root. `generate` updates derived files from specs; `check` uses a separate tree and must report that generated files match the manifest. Expected: every available command exits 0, focused tests print their exact PASS lines, and the full suite reports `FAIL 0`.

```bash
python3 tools/utpligen.py lint --specs specs
python3 tools/utpligen.py generate --specs specs --out .
python3 tools/utpligen.py check --specs specs --out build/gen-check
python3 tools/utpligen.py docs --specs specs --out docs/api
python3 tools/run_tests.py --backend headless
python3 tools/check_lowercase.py
python3 tools/check_docs.py
./ci/check_spec.sh
./ci/check.sh
```

Before calling any function group complete, inspect the diff for accidental generated edits, unrelated source changes, undocumented ownership, hidden truncation, fixed-size buffer assumptions, unsupported PL/I constructs, and package omissions. Update `docs/capabilities.md` with observed headless/native results only. The expansion is done when each approved function has a spec entry, implementation, named tests, generated declarations/docs, and honest evidence—not when a Qt function-name checklist has been copied.
