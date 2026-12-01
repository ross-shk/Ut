# Generator design (`tools/utpligen`)

The generator is the only writer of generated files. It reads `specs/*.json`, validates
against `specs/spec.schema.json`, runs semantic lint, and emits PL/I declarations,
introspection packages, the scalar slot pool, API docs, and a manifest. It never writes
hand-written code, tests, shims, or build files.

## Bootstrap order (§4.6)

1. `specs/spec.schema.json` — hand-written, versioned (`schemaVersion: 1`).
2. `tools/utpligen.py` + `tools/utpli/*.py` — stdlib-only validator and emitters.
3. `specs/pal.json` → PAL includes and meta package.
4. `specs/utcore.json` → IDs/API/types/slots/meta.
5. Future modules in dependency order.

## Layout

| Module | Role |
|---|---|
| `specio.py` | Strict JSON loading (duplicate keys are errors), spec discovery, SHA-256 identity. |
| `validate.py` | JSON Schema subset validator + lint rules L001–L033. |
| `model.py` | Cross-module symbol table, type resolution, dependency order, naming rules. |
| `emit.py` | Deterministic PL/I emitters and `build/gen_manifest.json`. |
| `docgen.py` | `docs/api/*.md`, index, types, signals pages. |
| `cli.py` | `lint`, `generate`, `check`, `docs`, `inspect`, `symbols`. |

## Determinism

Modules are sorted by name; types, procedures, signals, properties, and constants by
name (signals also by ID). Output is UTF-8 with LF endings, one leading space per PL/I
line, and two-space Markdown indentation. No timestamps, usernames, hostnames, or
absolute paths appear in generated output. Every header carries the spec SHA-256 and a
hash of the generator sources; re-running on unchanged inputs is byte-identical.

## CLI contract

| Command | Purpose | Exit |
|---|---|---|
| `lint --specs specs` | Schema + semantic lint | 1 on error |
| `generate --specs specs --out .` | Write code + manifest | 2 on generation error |
| `check --specs specs --out build/gen-check` | Regenerate to a temp tree and compare manifest files | 3 on drift |
| `docs --specs specs --out docs/api` | Generate API docs | 2 on generation error |
| `inspect --specs specs/<m>.json --procedure NAME` | Print one item as JSON | 1 if not found |
| `symbols --specs specs --format json` | Print the symbol table | 1 on error |

`check` never edits the working tree and compares only files listed in the manifest;
hand-written files are never diffed against generated output.

## Lint coverage in v1

Implemented: L001–L009, L011–L016, L019–L033 (L020 via `check`, L028 existence
check; compilation is a separate gate step). Partially implemented: L010 field type
resolution (only `string` fields are rejected), L017 callback-context analysis,
L018 generated-aggregate-`ENTRY` scan (the emitter never emits one). Warnings (L032)
do not block the gate. Every diagnostic carries rule ID, file, JSON pointer, and fix.

## Schema deviation: `PAL_*` names

Appendix A requires `^U[A-Z0-9_]+$` for procedures, but §3.9 documents `PAL_INIT`,
`PAL_POLL_EVENT`, etc. The schema therefore permits `^(U|PAL)[A-Z0-9_]+$` for
`procedure.name`, and L021 applies the `PAL_*` exception only to the `pal` module.
PAL constants remain `U*`, events `UEVENT_*`. This is recorded in
`AI-IMPLEMENTATION.md` §3.9, §3.12, and Appendix A.

## Empty-table rule (compiler ADR-104)

`SELECT` requires at least one `WHEN` arm. Emitted `*_NAME` procedures for empty
categories return `''` directly rather than emitting an empty SELECT. This was
discovered while compiling `src/pal/gen_pal_meta.pli` and is covered by the
compile gate.

## Slot pool

`src/utcore/gen_utslots.pli` is generated once (default 256 slots, `--slots N`).
It exports `USLOT_ALLOC`, `USLOT_FREE`, `USLOT_SET`, `USLOT_INVOKE`, and
`USLOT_MAX_GET`. Slots are scalar `ENTRY(POINTER, POINTER, POINTER) VARIABLE`
declarations — never arrays or structure members (ADR-171). Callbacks must be
package-level or external procedures.
