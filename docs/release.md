# Ut v1.0 release candidate

Status: release candidate. All PR-gate checks are green on the local host.

## Gate status

- Spec lint, generated drift, docs drift: green.
- Lowercase and forbidden-token gates: green.
- Compile: 25/25 files.
- Tests: 32/32 pass.
- Examples: 7/7 pass.
- Stress suite: 4/4 pass in 2.58 s.
- Packaging manifests: 10/10 valid.
- Checksums: 102 files verified.

## Platform matrix

See `ci/matrix.md`. Headless runtime tests are the PR gate; real-backend smoke tests
remain a release gate on Linux, macOS, and Windows.

## Open compiler issues

See `docs/compiler-issues.md`: no open blocking bugs.
