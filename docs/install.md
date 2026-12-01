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
