# Compiler issues log

Open compiler bugs are recorded here with: issue URL, compiler version, host triple,
minimal repro, expected vs actual, affected modules/phases, and the regression test that
will unblock the phase (`AI-IMPLEMENTATION.md` §9.9). No silent workarounds are allowed.

## Status: no open bugs filed as of 2026-12-01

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
