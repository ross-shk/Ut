# Compiler issues log

Open compiler bugs are recorded here with: issue URL, compiler version, host triple,
minimal repro, expected vs actual, affected modules/phases, and the regression test that
will unblock the phase (`AI-IMPLEMENTATION.md` §9.9). No silent workarounds are allowed.

## Status: two open issues, neither filed upstream yet

The bootstrap infrastructure uses only constructs already verified in `PLAN.md` §2.2
and this workspace (`docs/compiler-baseline.md`). The limitations in `PLAN.md` §2.3
are design constraints, not unresolved implementation blockers for the infrastructure.

## To file when a phase is blocked

```
### <short title>
- Issue: <URL>
- Compiler: <pli --version> on <host triple>
- Repro (<=30 lines):
  <exact command and source>
- Expected: <reference-conformant behavior>
- Actual: <diagnostic or crash>
- Affected: <modules/phases>
- Unblock test: tests/t_<module>_<name>.pli (currently BLOCKED/skipped)
```

An agent that hits a new limitation writes a minimal repro, links the issue here,
adds a `BLOCKED` test, and gates the affected phase. It does not change the public
API or add a permanent workaround to product code.

### MAXLENGTH is not a function procedure

- Issue: (not yet filed)
- Compiler: `pli v0.9-28-g349e16b` on `arm64-apple-darwin27.2.0`
- Repro: `tests/blocked/max_length.pli`
- Command: `pli --fsyntax-only tests/blocked/max_length.pli`
- Expected: MAXLENGTH returns the declared maximum length of a varying string.
- Actual: `'MAXLENGTH' is not a function procedure`
- Affected: checked-buffer UString APIs (Phase 5.3 blocked part).
- Unblock test: `tests/blocked/max_length.pli` (BLOCKED; not in normal test arrays).

### Optimized calls can return stale varying strings

- Issue: (not yet filed)
- Compiler: `pli v0.9-28-g349e16b` on `arm64-apple-darwin27.2.0`
- Repro: `tests/blocked/string_result_effects.pli` (29 lines)
- Command: `pli tests/blocked/string_result_effects.pli -o build/string_result_effects && ./build/string_result_effects`; use an output path inside the workspace.
- Expected: prints `PASS string result effects` after changing the stored string from empty to `col1`.
- Actual: the default optimized build prints `FAIL stale string result`; adding diagnostics can also change the result. `pli --no-memory-effects` prints the expected PASS line. This confirms an optimizer/memory-effects defect; the exact internal compiler pass is not established.
- Affected: the default `t_utmodelview_view_header_data` run returns a stale empty string from `UTableView_Header_Data` at its `tv get h0` check; later list/tree cases need rerunning after a compiler fix. Checked-buffer work remains independently blocked by MAXLENGTH.
- Unblock test: run the repro with default optimization and require its PASS line, then run `python3 tools/run_tests.py --backend headless --test t_utmodelview_view_header_data --workers 1` without extra compiler flags.
- Constraint: do not adopt `--no-memory-effects`, temporary string copies, or test-only call suppression as a silent product workaround.
