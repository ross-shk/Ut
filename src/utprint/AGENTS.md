# Module: utprint

## Scope
Printing support: printer handles, page size, resolution, print execution, and abort.

## Spec
specs/utprint.json.

## Tests
tests/t_utprint_*.pli.

## Style
- PL/I code stays within columns 2-72 (non-blank lines start at column 2+). Keywords, types, and builtins are lowercase; public API types/procedures use StartWithCapitals; locals, parameters, fields, and labels are lowercase; constants and fixed `PAL_*`/`USLOT_*`/metadata names keep their canonical spelling. Quoted strings, comments, and preprocessor arguments keep their case.
- Run python3 tools/check_lowercase.py (included in ci/check.sh) before committing.
