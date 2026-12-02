# Module: utprint

## Scope
Printing support: printer handles, page size, resolution, print execution, and abort.

## Spec
specs/utprint.json.

## Tests
tests/t_utprint_*.pli.

## Style
- PL/I keywords, types, and builtins are lowercase in all hand-written and generated code; identifiers, quoted strings, comments, and preprocessor lines keep their case.
- Run python3 tools/check_lowercase.py (included in ci/check.sh) before committing.
