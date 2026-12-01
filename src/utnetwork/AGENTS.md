# Module: utnetwork

## Scope
Owns TCP sockets and basic HTTP GET.

## Spec
`specs/utnetwork.json`.

## Tests
`tests/t_utnetwork_*.pli`.

## Style
- PL/I keywords, types, and builtins are lowercase in all hand-written and generated code; identifiers, quoted strings, comments, and preprocessor lines keep their case.
- Run `python3 tools/check_lowercase.py` (included in `ci/check.sh`) before committing.
