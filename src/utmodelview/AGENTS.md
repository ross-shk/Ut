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

## Phase 7
- `USTRINGLISTMODEL_HEADER_DATA`, `USTANDARDITEMMODEL_HEADER_DATA`, `USTANDARDITEMMODEL_SET_HEADER_DATA` added for header data support (v1.2.0).
- `UHEADER_HORIZONTAL` (0) and `UHEADER_VERTICAL` (1) orientation constants added.
- `USTANDARDITEMMODEL` struct extended with `HORIZ_HEADERS`, `VERT_HEADERS`, `HORIZ_COUNT`, `VERT_COUNT` fields; `USTANDARDITEMMODEL_NEW` initializes them, `USTANDARDITEMMODEL_DELETE` frees them.
- `USTRINGLISTMODEL_HEADER_DATA` returns empty string (string list models do not store header data in v1.2.0).
- Header arrays grow lazily on first `SET_HEADER_DATA` call (capacity 4, doubling).
