# Ut install layout

Ut is distributed as independently downloadable submodules. Each submodule contains its
spec, generated headers, implementation, API documentation, and tests.

## Layout

- `specs/<module>.json` — module specification.
- `include/gen_<module>_{ids,api,types}.inc` — generated constants and declarations.
- `src/<module>/` — implementation and generated metadata.
- `docs/api/<module>.md` — generated API documentation.
- `tests/t_<module>_*.pli` — module tests.

## Dependencies

Dependencies are declared in `packaging/manifests/<module>.json` and validated with:

```sh
python3 tools/package.py --check
python3 tools/package.py --verify-checksums
```

`ut-all` pulls every submodule. Circular dependencies are forbidden.

## Version mapping

A manifest's `version` is the package release version; `specs/<module>.json`
uses `version` for the public module API contract. When they differ, the
manifest must declare `moduleVersion` with the exact spec version. If
`moduleVersion` is omitted, package and spec versions must be equal.

`tools/package.py --check` validates this mapping, registry/manifest version
agreement, and coverage of spec dependencies. It also checks the ut-all
meta-package against the registry, but ut-all has no independent module spec.
