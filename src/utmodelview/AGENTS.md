# Module: utmodelview

## Scope
Owns item models and model/view widgets. Depends on utcore, utgui, and utwidgets.

## Spec
`specs/utmodelview.json`.

## Tests
`tests/t_utmodelview_*.pli`.

## Style
- PL/I keywords, types, and builtins are lowercase in all hand-written and generated code; identifiers, quoted strings, comments, and preprocessor lines keep their case.
- Run `python3 tools/check_lowercase.py` (included in `ci/check.sh`) before committing.

## Phase 6
- Basic model/view implemented: string list and standard item models, list/table views, selection models, and model index helpers.
