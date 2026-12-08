# Ut implementation guide

This file is a navigation point, not a second architecture specification. Earlier
versions contained prototype assumptions and duplicated API examples; those are
historical and must not be used as current implementation instructions.

## Current sources of truth

- [`PLAN.md`](PLAN.md) — Qt-inspired design, PL/I architecture, verified compiler
  baseline, PAL boundary, and phase gates.
- [`plans/REFINEMENT.md`](plans/REFINEMENT.md) — prioritized corrective work and
  measured blockers for the current implementation.
- [`AI-IMPLEMENTATION.md`](AI-IMPLEMENTATION.md) — spec-first workflow, generator
  parity, test and documentation gates, and release process.
- `specs/*.json` — public names, signatures, ownership, errors, and behavioral
  contracts. Generated files must be regenerated, never edited directly.
- [`docs/capabilities.md`](docs/capabilities.md) — current implementation and
  runtime evidence. Source presence and syntax checks are not native runtime proof.
- [`docs/compiler-issues.md`](docs/compiler-issues.md) — open compiler blockers and
  their minimal repros.

## Working rule

Use the current `UType_Method` public naming scheme, with `<Owner>_Sig_<Name>`,
`UObj_Tag_<Type>`, and `UErr_<Name>`. Internal `USLOT_*`, generated `*_ARGS`
templates, PAL `PAL_*`, and `UEVENT_*` names retain their documented conventions.
Memory counters are private `UMEM_*` state accessed through `UMem_Stats`, not
public constants.

Implement Qt-like ownership, object lifetimes, signals, events, widgets, layouts,
and models using verified PL/I features. The only native code is the small polled
C/Objective-C PAL shim; it never calls PL/I. Do not reintroduce C++ or Qt, direct
C-to-PL/I callbacks, aggregate `ENTRY` variables, unsupported compiler constructs,
or time-based phase estimates.

For each change, read the relevant module guide and spec, make the spec change
first when the public contract changes, implement and test the behavior, regenerate
sources and documentation, and run `ci/check.sh`. If a verified compiler limitation
blocks the design, record a minimal repro and leave the phase blocked rather than
silently adopting a workaround.
