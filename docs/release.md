# Ut v1.0 release

Status: historical v1.0 release snapshot, not current readiness evidence. The
counts and green-gate claims below belong to that snapshot. Current status is in
`docs/capabilities.md`; the current model/view gate is blocked by the optimized
varying-string compiler issue in `docs/compiler-issues.md`.

## Gate status

- Spec lint, generated drift, docs drift: green.
- Lowercase and forbidden-token gates: green.
- Compile: all generated and hand-written `.pli` files pass `pli --fsyntax-only`.
- Tests: 89 test files (see `tools/run_tests.py`).
- Examples: 9 examples.
- Stress suite: 4/4 pass in 2.58 s.
- Packaging manifests: 10/10 valid.
- Checksums: 102 files verified.
- Self-hosting generator: compiles and passes output parity.
- Package manager: resolve and install validated for all 10 modules.

## Platform matrix

See `ci/matrix.md`. Headless runtime tests are the PR gate; real-backend smoke tests
remain a release gate on Linux, macOS, and Windows.

## Open compiler issues at the historical snapshot

The snapshot recorded no open blocking bugs. This is superseded for current work
by the two open, not-yet-upstreamed issues in `docs/compiler-issues.md`:
`MAXLENGTH` support and stale optimized varying-string results.
