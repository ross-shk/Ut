# Module: utcore

## Scope
Owns the opaque object header, parent/child links, object names, the global signal/slot
contract, and UTF-8 byte strings. Does not own widgets, painting, or PAL backends.

## Spec
`specs/utcore.json`. Public procedures, types, signals, properties, and constants are
defined there. Do not add a public procedure without a spec entry and a test.

## Dependencies
- `platform/pal` — PAL is dependency-free; utcore does not call it yet.
- Platform: linux, macos, windows, headless.

## Invariants
- Handles are opaque `POINTER`s with a private based layout; never export layout fields.
- Based views are declared inside each procedure with the locator in scope.
- Signals use the generated scalar slot pool (`USLOT_*`); never an aggregate `ENTRY`.
- `UOBJECT_EMIT` saves the next connection pointer before invoking a callback.
- Constructors that can fail are nullable and document `NULL()`.
- Generated constants (`gen_utcore_ids.inc`) are read-only; use local copies if needed.
- Error codes are explicit `UERR_*`; GUI-thread procedures stay on the event loop.

## Public procedures
See `docs/api/utcore.md`. Exemplars: `UOBJECT_NEW`, `USTRING_FROM_UTF8`.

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
- (none)

## Phase 7
- `UCORE_SET_ALLOC_FAIL` added for allocation-failure injection testing; `UOBJECT_NEW`
  (and other constructors) check `UALLOC_FAIL_COUNT` before allocating, set
  `UERR_OUT_OF_MEMORY`, and return `NULL()` on injected failure.
- `UOBJECT_DELETE` now emits the `destroyed` signal after children and connections are
  freed (previously before).
- ON ERROR handling around `ALLOCATE` in constructors converts PL/I conditions to
  `UERR_OUT_OF_MEMORY` and returns `NULL()`.

## Style
- PL/I keywords, types, and builtins are lowercase in all hand-written and generated code; identifiers, quoted strings, comments, and preprocessor lines keep their case.
- Run `python3 tools/check_lowercase.py` (included in `ci/check.sh`) before committing.
