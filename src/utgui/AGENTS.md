# Module: utgui

## Scope
Owns geometry value templates, colors, fonts, pens, brushes, images, painters, and text metrics.

## Spec
`specs/utgui.json`. Public procedures, types, and constants are defined there.

## Dependencies
- `utcore` — value types and object base.

## Invariants
- Colors are packed `FIXED BIN(31)` integers with component accessors.
- Images own their pixel buffers; delete frees them.
- Painters are temporary handles ended with `UPainter_End`.
- Text measurement uses `PAL_TEXT_MEASURE`.

## Tests
`tests/t_utgui_*.pli`. Run:
```bash
python3 tools/run_tests.py --backend headless --filter utgui
```

## Style
- PL/I keywords, types, and builtins are lowercase in all hand-written and generated code; identifiers, quoted strings, comments, and preprocessor lines keep their case.
- Run `python3 tools/check_lowercase.py` (included in `ci/check.sh`) before committing.
