# Refined Ut improvement plan

## Review result

The previous plan was directionally sound, but too broad in places and had three important feasibility problems:

1. **Receiver-lifetime safety should not wait for an ABI revision.** A minimal corrective patch can be made now, with the fuller lifecycle redesign reserved for the next major release.
2. **The proposed checked-buffer implementation is currently blocked.** A probe against the pinned compiler rejects `MAXLENGTH` as an unknown function. The earlier snippet must therefore be treated as a blocked target, not ready implementation guidance.
3. **A second confirmed compiler issue blocks one model/view result.** Default optimization can return a stale varying string across a package call after based storage is mutated. The 29-line `tests/blocked/string_result_effects.pli` repro fails normally and passes with `--no-memory-effects`. Do not adopt that flag or temporary string copies as a product workaround. The exact internal compiler pass is not established.

The plan also needs tighter boundaries around type hierarchy work, schema metadata, package versioning, and optional modules.

### Measured review findings and precedence

- The renamed serial model/view suite passes 29/30 tests. Only `t_utmodelview_view_header_data` fails, at `tv get h0`. The failing result is compiler-blocked, not evidence that model/view is release-ready.
- Every signal-capable concrete model must begin with the complete utcore-compatible object-header prefix: tag, parent, child/sibling links, first connection, and name. Constructors register the object; concrete destructors disconnect inbound/outbound connections and unregister it before freeing model storage. `UObject_Delete` must not receive a non-core model pointer in place of its concrete destructor.
- Generated signal argument fields are alphabetical. Every overlay must use the generated template or the identical field order, regardless of source-spec parameter order. Tests must use the actual connection and selection APIs, not assumptions inherited from old failures.
- Receiver-lifetime coverage now includes direct and queued delivery, sender cancellation with a live receiver, exactly-once destruction, parent-owned children, 300 create/connect/delete cycles, and unchanged `UMem_Stats` object/byte counts. The pool has 256 entries; these cycles exercise reuse but do not directly inspect slot counters.
- Documentation validation is a required gate, not a warning-only script. The compiler-repository links explicitly identified in root `AGENTS.md` are a narrow exemption; other missing local links and anchors are errors. Complete programs are syntax-checked, while explicitly marked noninteractive examples run headless.
- Current naming is `UType_Method`, `UObject_Sig_Destroyed`, `UObj_Tag_Object`, and `UErr_None`. Keep internal `USLOT_*`, structure fields, generated `*_ARGS` templates, and the documented PAL naming exceptions. Update specs and both generators before regenerating public names; do not restore the old all-capital public API.

Phase completion requires measured exit criteria, not merely the presence of code. Concrete destruction/classification safety precedes ABI 3 tag renumbering. Package version mapping, clean-install consumers, optional-component completion, and native runtime evidence remain later work, not completed release claims.

---

## 1. Corrections to the previous plan

| Previous direction                                                                      | Refined direction                                                                                                                      |
| --------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------- |
| Handle all lifetime work in the next major                                              | Immediately add inbound/outbound disconnection after the current `destroyed` emission; redesign reentrant destruction later            |
| Introduce `base` metadata and a general `UObject_Is_A` hierarchy during identity repair | Defer the general hierarchy. First audit tag ranges and concrete destructor dispatch so renumbering cannot break deletion or painting  |
| Put `implementation` status in the public API schema                                    | Keep specs focused on API contracts. Put implementation/readiness evidence in the capability matrix and release evidence               |
| Fix OpenGL/printing quick-start success checks                                          | Remove them from the working quick start until they perform meaningful operations. Do not make stubs appear functional                 |
| Treat all truncating string APIs as unsound                                             | Allow explicitly documented caller-sized truncation for convenience APIs. Treat hidden truncation in network/data APIs as unacceptable |
| Use `MAXLENGTH` for checked buffers                                                     | Gate that implementation on a compiler fix and a `BLOCKED` regression test                                                             |
| Require package version = spec version                                                  | Make equality the default, but allow an explicit documented `moduleVersion` mapping if packages are versioned independently            |
| Require package dependencies = spec dependencies                                        | Require coverage of spec dependencies, while allowing explicit build/link-only dependencies such as PAL                                |
| Add `ut-stable`, backend packages, schema v2, and hierarchy work immediately            | Keep the first corrective release small. Introduce packaging and hierarchy changes only after their prerequisites are proven           |

---

# Phase 0 — Establish the baseline and record blockers

**Size:** S

## Actions

1. Start from a reviewed clean worktree. Preserve and separately review the existing modified sources.
2. Record current lint, drift, compile, test, package, and checksum results.
3. Resolve generated-slot drift deliberately through the generator, not by overwriting existing work.
4. Freeze new public APIs and new `stable` claims until Phases 1–3 are complete.
5. Record the confirmed `MAXLENGTH` compiler issue:

   - minimal probe;
   - exact compiler version and command;
   - expected versus actual behavior;
   - affected checked-buffer APIs;
   - regression test that will unblock them.

The probe currently fails with:

```text
'MAXLENGTH' is not a function procedure

```

Place the repro under a location such as `tests/blocked/` so the current harness does not accidentally compile it as a passing test. Link it from `docs/compiler-issues.md`. Do not add it to normal spec `tests` arrays while it cannot compile.

6. Audit all tag-based classification before proposing new numeric tags. The current range checks are not only in deletion:

   - `src/utwidgets/uwidget.pli:381`
   - `src/utwidgets/uwidget.pli:4868`
   - `src/utwidgets/uwidget.pli:4944`

### Current ABI 2 audit result

The deletion check treats every child whose tag is at least 20 as a widget; the
other two checks use the same rule during recursive painting. Replacing these
with a list of widget tag equality checks is not safe while tags collide across
modules:

| Tags | Collision |
| --- | --- |
| 40–47 | utwidgets text/input/container types collide with model/view models, views, and selection models |
| 50–51 | utwidgets dialogs collide with utxml document/element handles |
| 10 | utcore `UList` collides with utgui `UFont` |

Model/view list, table, and tree views are allocated through `WIDGET_ALLOC`, but
their public destructors also remove a `VIEW_REG_HEAD` record before calling
`UWidget_Delete`. Parent deletion through the base widget path therefore cannot
prove concrete view cleanup. Models are registered with utcore and have their
own destructors, but their numeric tags alone do not distinguish them from
widgets.

The non-breaking prerequisite is an allocation/registration design that records
which module owns each handle and dispatches to that module's concrete
destructor without a utcore dependency on downstream modules. It must use
scalar PL/I `ENTRY` variables or another verified PL/I mechanism; aggregate
`ENTRY` members and unverified based-callback layouts are not permitted. Until
that design and its deletion/painting tests exist, retain the current ABI 2 tags
and do not claim Phase 3.1 complete.

## Exit criteria

- Clean, repeatable baseline.
- `MAXLENGTH` issue and blocked repro recorded.
- All tag-range and concrete-destructor call sites inventoried.
- No implementation relies on an unverified compiler feature.

---

# Phase 1 — Land non-breaking correctness and honesty fixes

**Size:** M  
**Compatibility:** No numeric ID or public signature changes

## 1.1 Patch receiver disconnection now

The current `UObject_Delete` begins at `src/utcore/uobject.pli:109`, emits `destroyed`, and then proceeds toward detach/unregister/free. Preserve that ordering for the corrective patch, but disconnect all remaining inbound and outbound connections immediately afterward:

```pli
 allocate UA set(AP);
 UA.OBJECT = H;
 call UObject_Emit(H, UObject_Sig_Destroyed, AP);
 free UA;

 call UObject_Disconnect_All(H);

 /* Existing detach, unregister, property cleanup, and free follow. */

```

This retains current destruction behavior while ensuring that `UObject_Disconnect_All`:

- releases the outgoing connection nodes;
- removes connections where the object is a receiver;
- prevents later emissions from retaining stale receiver pointers.

Do not attempt a complete reentrancy redesign in this patch.

### Required regression tests

- Delete a receiver, then emit directly: callback count must remain zero.
- Delete a receiver with a queued emission pending: processing must not invoke it.
- Delete a sender with queued emissions: existing sender cancellation must discard them.
- `destroyed` must still be delivered exactly once.
- Repeated create/connect/delete cycles must exercise slot reuse and return `UMem_Stats`
  object/byte counts to baseline. Direct slot-pool counters require a separate assertion.
- Deleting a parent must not leave connections to deleted children.

## 1.2 Align current metadata with current behavior

Where behavior is already intentional and tested, correct the spec rather than the code:

- `UObject_Delete` accepts `NULL()` as a no-op and specifies `nullable: true` at
  `specs/utcore.json:187`.
- Clarify parent-owned constructor lifetime: a caller may explicitly delete a child before its parent, but must not use it after the parent has destroyed it.
- Document existing caller-sized string truncation where it is intentional.
- Mark HTTP body retrieval, printing, and OpenGL as experimental until their data/error behavior is complete.

These are documentation corrections, not silent semantic changes.

## 1.3 Repair examples and capability claims

- Correct the SQL success check.
- Fix the usage guide’s duplicate declarations.
- Fix the HTTP example’s local string type and missing includes.
- Replace external HTTPS usage with a local HTTP example or remove it from the runnable quick start.
- Remove printing and OpenGL from the working quick start until they produce meaningful results.
- Pass a `UWidget*`, not a `ULayout*`, to `UMainWindow_Set_Central_Widget`.
- Publish `docs/capabilities.md` with separate columns for:

  - implementation state;
  - headless runtime evidence;
  - native build evidence;
  - native runtime evidence;
  - API stability.

## 1.4 Complete current packages

Add the omitted utcore sources and module C shims identified in the review. Reconcile versions and regenerate checksums only after all package changes are complete.

Do not introduce a new package hierarchy in this phase.

## Exit criteria

- Receiver-lifetime regression tests pass.
- Current README and usage examples compile against the current API.
- No working quick-start example depends on a stub.
- Packages contain all current implementation files.
- Spec lint, generated drift, docs drift, and package checks pass.

---

# Phase 2 — Add documentation and test gates before changing the ABI

**Size:** M  
**Purpose:** prevent corrected documents from drifting again.

## 2.1 Consolidate documentation ownership

- `PLAN.md`: architecture, invariants, phases, compiler policy.
- `AI-IMPLEMENTATION.md`: spec/generator/testing/agent workflow.
- `specs/`: public behavioral contracts.
- `docs/api/`: generated reference.
- `docs/capabilities.md`: implementation and verification status.
- `docs/release.md`: immutable evidence for one release.
- `IMPLEMENTATION.md`: short current guide or explicit historical pointer.
- Module `AGENTS.md`: current invariants and known issues, not chronological phase logs.

Repair missing PLAN references instead of preserving links to nonexistent sections.

## 2.2 Fix generated links at the generator level

Update `tools/utpli/docgen.py` so type and error links resolve through `Model.find_type` and dependency search order:

- local type → `#type`
- dependency type → `utcore.md#type` or the appropriate module
- dependency error → `utcore.md#uerr_*`

Do not patch generated Markdown manually.

## 2.3 Add `tools/check_docs.py`

The checker should:

- validate Markdown fences and JSON blocks;
- compare the embedded schema structurally with `specs/spec.schema.json`;
- validate local files and anchors;
- detect unresolved generated links;
- compile every complete documented program;
- run suitable programs headless;
- reject `FAIL` output and nonzero status;
- compare marked documentation blocks with their source files in `examples/`.

Use a source marker for copied code:

```markdown
<!-- ut-example-source: examples/simple_gui.pli -->

```

Network examples must use a local fixture server, never a public website.

## 2.4 Add semantic-quality checks

For every `stable` procedure require:

- meaningful semantics, not just a repeated summary;
- parameter and return descriptions;
- nullability and ownership;
- documented result convention;
- error behavior;
- thread and blocking behavior;
- behavioral tests.

Keep `implementation` and verification evidence out of the public API schema. `stability` remains an API promise; the capability matrix records implementation readiness.

## Exit criteria

- Zero unresolved local/generated links.
- Zero failing complete documentation programs.
- No stable entry with empty or tautological contract text.
- No references to nonexistent PLAN sections.

---

# Phase 3 — Repair global identity in the next major ABI

**Size:** M  
**Compatibility:** ABI 2 → 3

## 3.1 Gate renumbering on destruction/classification safety

Before assigning new tags:

1. Specify and prototype the module-aware registration/destructor mechanism from the Phase 0 audit. Verify the PL/I callback representation in a standalone probe before changing product code; do not introduce aggregate `ENTRY` members or a downstream dependency in utcore.
2. Replace the three tag-range checks only after that mechanism can distinguish colliding ABI 2 tags by registered ownership.
3. Prove that parent deletion invokes the correct concrete cleanup for:

   - base objects;
   - ordinary widgets;
   - main windows/dialogs;
   - list/table/tree views;
   - non-widget child objects.
4. Add memory-baseline tests for every concrete child type.
5. Do not introduce a general generated `UObject_Is_A` hierarchy until its dependency direction and destructor dispatch are designed. A generated utcore dependency on downstream widget/model modules would create a cycle.

If concrete destruction cannot yet be made independent of numeric ranges, stop this phase and fix that design first.

## 3.2 Make tags globally unique

Change L009 to enforce global uniqueness across all specs.

Use deterministic migration:

1. Preserve utcore tags.
2. Process other modules in dependency order and types by name.
3. Preserve the first existing occurrence where possible.
4. Reassign later collisions to the smallest unused positive tag at or above 100.
5. Generate the old→new mapping for the migration guide.

No range-based classification may remain.

## 3.3 Generate globally unique signal IDs

Keep the existing local `signal.id`, public procedure signatures, connection nodes, and slot pool. Generate runtime IDs as:

```text
runtime_signal_id = owner_tag * 256 + local_signal_id

```

Add to `tools/utpli/model.py`:

```python
def signal_runtime_id(model, module: str, signal) -> int:
    owner_module, owner = model.find_type(signal["owner"], module)
    if owner is None or owner_module != module:
        raise ValueError(f"invalid local signal owner: {signal['owner']}")

    local_id = signal["id"]
    if not 1 <= local_id <= 255:
        raise ValueError(
            f"{signal['owner']}.{signal['name']}: "
            "local signal ID must be in 1..255"
        )
    return owner["tag"] * 256 + local_id

```

Use this function in `tools/utpli/emit.py` instead of emitting `signal["id"]` directly.

Also update:

- `tools/utpligen.pli`;
- generated metadata and API docs;
- generator parity tests;
- migration tables;
- tests that currently hard-code signal `1`.

Document both local and runtime IDs. Replace hard-coded tag/signal values in implementation code with generated constants.

## 3.4 Identity acceptance tests

- `destroyed` and `clicked` do not invoke each other.
- Equal local IDs on different classes remain independent.
- Direct and queued delivery use the same identity rules.
- Wrong-tag handles are rejected without dereferencing arbitrary memory.
- Python and self-hosted PL/I generators emit identical values.
- Global uniqueness is enforced by lint, not only reviewed manually.

## Exit criteria

- No colliding tags or runtime signal IDs.
- No tag-range classification remains.
- Concrete deletion and painting work for every affected type.
- The ABI migration contains complete generated mappings.

---

# Phase 4 — Complete the lifecycle and ownership model

**Size:** M  
**Compatibility:** Next major, because destruction/reentrancy semantics become stricter

With the Phase 1 safety patch already in place, define the full target lifecycle:

1. Mark the object `DELETING` in the registry.
2. Reject recursive deletion and new connections.
3. Cancel queued emissions from the object.
4. Delete children using their concrete destruction paths.
5. Emit `destroyed` while the handle remains valid.
6. Disconnect all inbound and outbound connections.
7. Detach from parent/layout registries.
8. Unregister and free properties.
9. Free the object.

Use registry lifecycle state:

```text
LIVE → DELETING → unregistered

```

Do not add structure-member `ENTRY` variables or another unsupported mechanism.

Also:

- reject parent/child cycles in `UObject_Set_Parent`;
- validate sender and receiver registration before connecting;
- specify which operations are legal from a `destroyed` callback;
- test deletion of another receiver during emission;
- test recursive deletion and queued/direct interactions.

The final specification must replace the ambiguous phrase “after connections are freed” with the precise ordering above.

---

# Phase 5 — Improve public contracts without over-expanding the schema

**Size:** L  
**Compatibility:** Schema v2 and next-major API cleanup

## 5.1 Limit schema additions to API behavior

Add only fields with a clear contract purpose:

| Field               | Purpose                                                  |
| ------------------- | -------------------------------------------------------- |
| `direction`         | `in`, `out`, or `inout` for by-reference PL/I parameters |
| `resultKind`        | `status`, `bool`, `count`, `value`, or `enum`            |
| `blocking`          | `none`, `may`, or `always`                               |
| `ownership: parent` | Parent owns when non-null; otherwise the caller owns     |

Do not add `implementation`; that belongs to capability evidence. Keep truncation rules in normative semantics unless a second contract proves that a separate field is necessary.

For migration:

- schema v2 may permit the new fields initially;
- lint must require them for all `stable` entries;
- do not guess output parameters during automatic migration;
- retain v1 support for one migration cycle;
- update both generators and parity tests.

## 5.2 Standardize result conventions

Use:

- `UErr_None`/negative errors for status APIs;
- explicit `1`/`0` for Boolean queries;
- named result constants for tri-state operations such as row/no row/error;
- direct errors or reply-object errors for worker-thread operations.

New fallible actions should use status returns. Existing Boolean operations may remain only when their error behavior is explicit and tested.

## 5.3 Split string work into blocked and unblocked parts

### Proceed now

- Replace fixed `CHAR(1024) VARYING` UString storage with the dynamic based-byte-array design already described in `PLAN.md`.
- Add exact-length byte construction for native buffers.
- Preserve embedded NULs.
- Test large strings and allocation failure.
- Document intentional caller-sized truncation in convenience APIs.

### Blocked until compiler support changes

A generic checked `CHAR(*) VARYING` output function that must inspect the caller’s maximum using `MAXLENGTH`.

Do not merge the earlier `MAXLENGTH` snippet. Keep the affected API experimental or retain documented legacy behavior until the blocked regression test passes. Do not claim this phase complete while the blocker remains.

### Independently required

Network and data APIs must not silently truncate at 8192/4096 bytes. They need explicit length/error semantics even if the general UString convenience API retains documented truncation.

## 5.4 Correct thread metadata

Until thread-local error storage exists:

- global last-error state is GUI-thread-only;
- worker errors are returned directly or stored on an operation/reply object;
- `any` is reserved for pure or synchronized functions;
- blocking network operations are marked `worker` or otherwise given an explicit nonblocking design.

---

# Phase 6 — Prove packages and CI on the delivered tree

**Size:** M–L

## Packaging

Extend `tools/package.py --check` to verify:

- every `src/<module>/*.{pli,c,m}` implementation file;
- generated ids/api/types includes;
- spec and generated module documentation;
- spec-referenced tests;
- package/spec version mapping;
- coverage of spec dependencies;
- separately documented build/link dependencies;
- checksums for every manifested file.

Introduce PAL/backend packages only after their file ownership is clear. The PAL spec’s lack of a type dependency does not eliminate the application’s link-time PAL requirement.

Add a clean-install consumer test:

1. install into a fresh directory;
2. compile using only installed files and tools;
3. link the selected backend;
4. run a headless consumer;
5. repeat for `ut-all` and each independently supported module.

Do not add `ut-stable` until at least one meaningful stable set exists.

## CI

Separate these states explicitly:

1. PL/I syntax check.
2. PL/I object compilation.
3. Native C/Objective-C compilation.
4. Headless runtime tests.
5. Native backend runtime smoke.
6. Documentation program execution.
7. Clean-package consumer build.

Implement actual compiler installation with a pinned archive and checksum, or declare a pinned self-hosted toolchain. Do not call a missing-compiler check an installer.

Keep backend status accurate: a successful scaffold build is not a native backend runtime pass.

---

# Phase 7 — Complete optional components one at a time

**Size:** L per component

| Component         | Required stable milestone                                                                                                                                                                             |
| ----------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **utnetwork**     | Explicit HTTPS rejection or TLS support; HTTP status and error reporting; exact body lengths; timeouts; large/chunked/failure tests against a local server; supported-platform socket implementations |
| **utsq**          | SQLite error reporting, checked text handling, query lifetime, allocation checks, clean-package linking                                                                                               |
| **utxml**         | Malformed input, entity/encoding policy, ownership, large documents, failure-path tests                                                                                                               |
| **utprint**       | Real page/document pipeline, meaningful headless output, native print smoke; tests must verify output                                                                                                 |
| **utopengl**      | Real context/current/proc-address behavior and a native rendering smoke                                                                                                                               |
| **Wayland/Windows** | Actual native PAL implementation and runtime conformance                                                                                                                                              |
| **Cocoa/X11**     | Native build plus window/event/paint/text/close runtime evidence                                                                                                                                      |

Native adapters must use explicit lengths, check allocations, define buffer ownership, and avoid C→PL/I calls.

Do not start all of these simultaneously. Core correctness and one real GUI vertical slice take priority.

---

# Phase 8 — Release only against evidence

**Size:** M

Choose the product version during release preparation; do not hard-code it prematurely in examples. Record its mapping to:

- ABI 3;
- schema v2;
- generator version;
- each module version;
- each backend capability level.

Generate migration tables for tags, runtime signal IDs, signatures, ownership, and thread behavior.

A release candidate must have:

- all corrective and next-major gates green;
- no stable stubs;
- no broken documentation links;
- no failing documented programs;
- no unresolved release-blocking compiler issue;
- clean-package consumer builds;
- memory baselines returning to zero delta;
- exact commit/compiler/backend evidence;
- a coherent changelog and migration guide.

---

## Revised implementation order

1. Baseline, blocker registration, and tag/destructor audit.
2. Non-breaking receiver-disconnection patch and regression tests.
3. Truthful capability documentation, examples, manifests, and checksums.
4. Documentation/link/example/semantic gates.
5. Concrete destructor/classification repair.
6. Global tags and generated signal IDs in the next major.
7. Full lifecycle/reentrancy model.
8. Schema v2 and unblocked string/error/thread improvements.
9. Clean-install and native CI evidence.
10. Optional modules/backends, one vertical slice at a time.
11. Coordinated release.

This refinement keeps the plan aligned with the project’s goals while ensuring that **each phase is implementable under the current compiler, dependency graph, and spec-driven workflow**.
