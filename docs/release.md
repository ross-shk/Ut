# Ut v1.0 release

Status: released. All PR-gate checks are green on the local host.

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

## Open compiler issues

See `docs/compiler-issues.md`: no open blocking bugs.
