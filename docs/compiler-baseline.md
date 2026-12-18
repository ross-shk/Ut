# Compiler baseline — local `pli`

Recorded on 2026-12-01 from the compiler used to bootstrap this workspace.
`PLAN.md` §2.2–2.3 remains the authoritative verified/blocked construct table;
this file records the exact toolchain and the constructs exercised by the v1
infrastructure.

## Toolchain identity

```
pli v0.9-28-g349e16b (LLVM 23.1.3, arm64-apple-darwin27.2.0,
                     runtime 302832 bytes, sysroot 18580018 bytes)
```

- Compiler path used locally: `/Users/yarro/.pli/bin/pli` (not on default `PATH`;
  set `PLI_BIN` or extend `PATH` when running `ci/check.sh`).
- The `pli_rtplat.bc` target-triple warning on link (`arm64-apple-macosx26.2.0`
  vs `arm64-apple-darwin27.2.0`) is harmless and appears on every link.
- CI installs `pli v1.0a` (LLVM 23.1.3) by default through `ci/install-pli.sh`.
  The bootstrap uses repository-pinned archive hashes and supports Linux x86_64,
  macOS arm64, and Windows x86_64. `PLI_VERSION` selects a pinned release;
  `PLI_HOME` changes the `build/toolchain/` install location and
  `PLI_RELEASE_BASE` selects a release mirror. An existing compatible `PLI_BIN`
  is still supported.

## Verified in this workspace

| Construct | Where exercised | Result |
|---|---|---|
| `PACKAGE ... EXPORTS(...)` with hand-written procedures | `platform/pal.pli`, `src/utcore/*.pli` | Compiles and links from separate files. |
| Cross-file `EXTERNAL ENTRY` calls between packages | tests → generated API → implementations | Links and runs. |
| Scalar slot pool: package-scope `ENTRY(...) VARIABLE`, `SELECT` assign/invoke | `src/utcore/gen_utslots.pli` (256 slots) | `pli --fsyntax-only` passes. |
| `DCL 1 X BASED(P) LIKE T` and inline based views | `src/utcore/uobject.pli`, `ustring.pli` | Compiles and runs. |
| `ALLOCATE based SET(p)` / `FREE based` | object, string, window allocation | Runs; no leaks observed in bootstrap tests. |
| `CHAR(n) VARYING` in a based structure, returned as `CHAR(*) VARYING` | objectName, string bytes | Compiles and runs. |
| `RECURSIVE` on a self-calling procedure | `UObject_Delete` | Required; without it the compiler reports a recursion error. |
| `%XINCLUDE` inside a `PROCEDURE` body | generated `.inc` files in tests/examples | Resolves from `include/` by walking up from the source. |
| Directives at top level before `PROCEDURE` | probed | Rejected (`expected ':'`); keep `%XINCLUDE` inside a procedure. |
| `SELECT` with no `WHEN` arm | probed via generated meta | Rejected (ADR-104); empty name tables emit `RETURN('')` instead. |
| `pli --fsyntax-only` on one file at a time | `tools/build.py --check` | Passes on every generated and hand-written `.pli`. |

## Known limitations that shape the design

See `PLAN.md` §2.3 for the complete table and evidence. The ones that directly
constrained this infrastructure:

- No aggregate `ENTRY` variables (ADR-171) → generated scalar `USLOT_*` pool.
- `PROCEDURE` parameter lists take names only → attributes declared in the body.
- `PTR` is non-standard → `POINTER` only; forbidden-token gate enforces it.
- `ENTRY('name')` invalid and `OPTIONS(ASM)` ignored → `EXTERNAL('name')` with
  `OPTIONS(LINKAGE(SYSTEM))` at the C boundary.
- `VALUE` rejected on static storage → generated package-scope constants use `INITIAL`.
- `ONCODE()` is a flag, not a code; `PUT LIST` cannot print `POINTER`.
- `BASED(locator)` views must be declared where the locator is in scope.
- C must never call PL/I with pointer parameters → PAL is polled.

No product code works around a limitation: each is either avoided by design or
tracked in `docs/compiler-issues.md`.
