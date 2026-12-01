# Module: utwidgets

## Scope
Owns base widget, push buttons, and labels. Depends on utcore and utgui.

## Spec
`specs/utwidgets.json`.

## Tests
`tests/t_utwidgets_*.pli`.

## Style
- PL/I keywords, types, and builtins are lowercase in all hand-written and generated code; identifiers, quoted strings, comments, and preprocessor lines keep their case.
- Run `python3 tools/check_lowercase.py` (included in `ci/check.sh`) before committing.

## Phase 4
- Layouts are implemented in `uwidget.pli`: `UBOXLAYOUT_NEW`, `UGRIDLAYOUT_NEW`, `UFORMLAYOUT_NEW`, `ULAYOUT_*`, and `UGRIDLAYOUT_ADD_WIDGET`.
- External entry declarations do not support optional parameters in this compiler; layout constructors and add-widget calls use the required signatures documented in the spec.
