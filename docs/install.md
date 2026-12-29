# Ut package layout

Ut is distributed as independently downloadable submodules. Each submodule
ships its spec, generated headers, implementation, API documentation, and
tests.

## Layout

- `specs/<module>.json`: module specification and public API contract.
- `include/<module>_{ids,api,types}.inc`: generated constants, procedure
  declarations, and types. Do not edit these by hand.
- `src/<module>/`: hand-written implementation plus generated metadata.
- `docs/api/<module>.md`: generated API reference.
- `tests/t_<module>_*.pli`: module tests.

## Dependencies

`packaging/manifests/<module>.json` declares each submodule's dependencies.
To validate them and check package checksums:

```sh
python3 tools/package.py --check
python3 tools/package.py --verify-checksums
```

The `ut-all` meta-package pulls in every submodule. Circular dependencies are
not allowed.

## Version mapping

A manifest's `version` is the package release version, while
`specs/<module>.json` records the public module API version in `version`. If
they differ, the manifest must declare `moduleVersion` with the exact spec
version. When `moduleVersion` is omitted, the two versions must match.

`tools/package.py --check` validates this mapping, agreement between the
registry and manifests, and coverage of spec dependencies. It also checks the
`ut-all` meta-package against the registry, even though `ut-all` has no spec of
its own.
