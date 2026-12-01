# Module: utsq

## Scope
Owns SQL database and query wrappers around sqlite3.

## Spec
`specs/utsq.json`.

## Tests
`tests/t_utsq_*.pli`.

## Style
- PL/I keywords, types, and builtins are lowercase in all hand-written and generated code; identifiers, quoted strings, comments, and preprocessor lines keep their case.
- Run `python3 tools/check_lowercase.py` (included in `ci/check.sh`) before committing.
