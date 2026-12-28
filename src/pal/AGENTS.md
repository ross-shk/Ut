# Module: pal (PL/I-side contract)

## Scope
The PL/I PAL API (`PAL_*`) that the toolkit uses for windows, events, text, and
presentation. The implementation scaffold lives in `platform/pal.pli`; real OS shims
live under `platform/<backend>/`. The shim never calls PL/I — PAL is polled.

## Spec
`specs/pal.json`. `PAL_*` procedure names are the documented naming exception;
constants use `U*` and events `UEVENT_*`. Public changes start in the spec.

## Dependencies
- none (PAL types are standalone).
- Platform: linux, macos, windows, headless.

## Invariants
- `platform/pal.pli` defines the headless scaffold only; no OS libraries are linked in v1.
- C interop uses `OPTIONS(LINKAGE(SYSTEM))` and `EXTERNAL('ExactName')`; never `OPTIONS(ASM)`
  or `ENTRY('name')`.
- Event IDs come from `gen_pal_ids.inc`; never hard-code a duplicate in product code.
- Headless timing is a deterministic counter, not wall-clock time.

## Public procedures
See `docs/api/pal.md` (13 procedures).

## Tests
`tests/t_pal_*.pli`. Run:
```bash
python3 tools/run_tests.py --backend headless --filter pal
```

## Build
```bash
python3 tools/build.py --target host --backend headless --config debug
```

## Known issues
- Backends `wayland` and `windows` are not implemented; the headless scaffold
  records state and returns immediately for poll/wait/present/draw. Real X11 and Cocoa backends are implemented.

## Style
- PL/I code stays within columns 2-72 (non-blank lines start at column 2+). Keywords, types, and builtins are lowercase; public API types/procedures use StartWithCapitals; locals, parameters, fields, and labels are lowercase; constants and fixed `PAL_*`/`USLOT_*`/metadata names keep their canonical spelling. Quoted strings, comments, and preprocessor arguments keep their case.
- Run `python3 tools/check_lowercase.py` (included in `ci/check.sh`) before committing.
