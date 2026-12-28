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
- PL/I keywords, types, and builtins are lowercase in all hand-written and generated code; identifiers, quoted strings, comments, and preprocessor lines keep their case.
- Run `python3 tools/check_lowercase.py` (included in `ci/check.sh`) before committing.
