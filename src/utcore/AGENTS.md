# Module: utcore

## Scope
Owns the opaque object header, parent/child links, object names, the global signal/slot
contract, and UTF-8 byte strings. Does not own widgets, painting, or PAL backends.

## Spec
`specs/utcore.json`. Public procedures, types, signals, properties, and constants are
defined there. Do not add a public procedure without a spec entry and a test.

## Dependencies
- `platform/pal` — PAL is dependency-free; utcore event loop and timers call PAL
  clock/event primitives (`PAL_NOW_MS`, `PAL_POLL_EVENT`, `PAL_WAIT_EVENT`), and
  argument access uses `src/utcore/ucore_shim.c`.
- Platform: linux, macos, windows, headless.

## Invariants
- Handles are opaque `POINTER`s with a private based layout; never export layout fields.
- Based views are declared inside each procedure with the locator in scope.
- Signals use the generated scalar slot pool (`USLOT_*`); never an aggregate `ENTRY`.
- `UObject_Emit` saves the next connection pointer before invoking a callback.
- Constructors that can fail are nullable and document `NULL()`.
- Generated constants (`gen_utcore_ids.inc`) are read-only; use local copies if needed.
- Error codes are explicit `UErr_*`; GUI-thread procedures stay on the event loop.
- Destruction cancels queued sends and deletes children, emits `destroyed` once,
  disconnects inbound and outbound connections, then detaches, unregisters, and frees.

## Public procedures
See `docs/api/utcore.md`. Exemplars: `UObject_New`, `UString_From_Utf8`.

## Tests
`tests/t_utcore_*.pli`. Run:
```bash
python3 tools/run_tests.py --backend headless --filter utcore
```

## Build
```bash
python3 tools/build.py --target host --backend headless --config debug
```

## Known issues
- `MAXLENGTH` is rejected by the pinned compiler, blocking checked-buffer APIs.
- Default optimization can return a stale varying string after based storage is
  mutated, currently blocking one model/view result. Both repros and their
  constraints are recorded in `docs/compiler-issues.md`; neither is filed upstream.

## Phase 7
- `UCore_Set_Alloc_Fail` added for allocation-failure injection testing; `UObject_New`
  (and other constructors) check `UALLOC_FAIL_COUNT` before allocating, set
  `UErr_Out_Of_Memory`, and return `NULL()` on injected failure.
- `UObject_Delete` disconnects inbound and outbound connections immediately after
  the `destroyed` emission and before detach/unregister/free.
- ON ERROR handling around `ALLOCATE` in constructors converts PL/I conditions to
  `UErr_Out_Of_Memory` and returns `NULL()`.

## Style
- PL/I code stays within columns 2-72 (non-blank lines start at column 2+). Keywords, types, and builtins are lowercase; public API types/procedures use StartWithCapitals; locals, parameters, fields, and labels are lowercase; constants and fixed `PAL_*`/`USLOT_*`/metadata names keep their canonical spelling. Quoted strings, comments, and preprocessor arguments keep their case.
- Run `python3 tools/check_lowercase.py` (included in `ci/check.sh`) before committing.

## Qt 5 expansion (Tasks 0-5)
- `UString` storage is dynamic: private record holds byte length, capacity, and a pointer to a based `CHAR(1)` array allocated through `UCore_Alloc_Bytes`/`UCore_Free_Bytes`, so OOM injection covers string buffers. Growth checks addition overflow before doubling; on allocation failure the original string is unchanged. All offsets are UTF-8 byte offsets (byte-oriented mutation can split sequences by design). Slice/trim/case/split/join results are owned `UString*` handles (or owned `UList*` of owned `UString*` for split) rather than new varying-string returns; trim and case conversion are ASCII-only. `UString_Count`/`Replace` reject empty needles; `Index_Of` returns -1 on no match with a written empty-needle boundary rule.
- `UList`/`UVector` editing functions validate indexes and never free borrowed elements: `Take_*` detaches and returns the borrowed pointer, `Mid` is a shallow same-type container of the same borrowed pointers, and capacity failure leaves the original container unchanged. `UMap_Keys`/`Values` return owned `UList*` containers in key order holding borrowed `UString*` values (deleting the list never deletes map strings). `UVariant_To_Int/Float/Bool` use a non-null caller-owned ok pointer and reject overflow/non-finite conversions; `UVariant_To_String` returns owned `UString*` or `NULL()`.
- `UTimer_Remaining` returns -1 for inactive/null timers and 0 for due/overdue active timers using `PAL_NOW_MS`; repeating overruns emit once and reschedule rather than replaying missed ticks. `UTimer_Timeout_Connect` is a convenience over existing scalar `USLOT_*` machinery with receiver-death cleanup and `UErr_No_Slot` propagation. `UApplication_Argument_Count`/`Argument_At` read captured argv through `src/utcore/ucore_shim.c` (CRT argv on Windows, crt_externs on macOS, /proc/self/cmdline on Linux).
- `src/utcore/ugeometry.pli` is an implementation-only package (no new public type): `UPoint`/`USize`/`URect` functions use generated value layouts via `like` overlays, 64-bit intermediates, half-open `URect_Contains`, positive-area `Intersects`, and Qt integer `Center`; outputs are written only after all checks pass (input/output aliasing allowed), returning `UErr_Out_Of_Range` on overflow and `UErr_Invalid_Argument` on NULL pointers.

