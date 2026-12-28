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
- PL/I code stays within columns 2-72 (non-blank lines start at column 2+). Keywords, types, and builtins are lowercase; public API types/procedures use StartWithCapitals; locals, parameters, fields, and labels are lowercase; constants and fixed `PAL_*`/`USLOT_*`/metadata names keep their canonical spelling. Quoted strings, comments, and preprocessor arguments keep their case.
- Run `python3 tools/check_lowercase.py` (included in `ci/check.sh`) before committing.

## Qt 5 expansion (Tasks 6-7)
- `UPainter` targets a `UImage*` software pixel buffer only (see `UPainter_Begin`); there is no native-window painter surface, so every Task 6 primitive is software-rendered and no native primitive silently no-ops on a separate backend path. `UPainter_Save`/`Restore` preserve pen/brush/font references, clip rect and enabled flag, opacity, and all six affine coefficients (`M11`, `M12`, `M21`, `M22`, `TRANS_X`, `TRANS_Y` in `USAVE_REC`, 104-byte nodes tracked through `UCore_Alloc_Bytes`); `M12`/`M21` stay 0 because only translate/scale are offered. Logical coordinates map through `m11*x+trans_x`, `m22*y+trans_y`; point-array primitives accept at most 65536 points (`-3` above), return `-5` when a transformed coordinate magnitude exceeds 1e8 without rolling back earlier segments, and blend opacity with integer 0-255 arithmetic (exact write at 1, untouched at 0).
- `UImage` private header was extended tail-only after `BITS2` with `DPR` (default 1.0, positive finite) and `DPM_X`/`DPM_Y` (default 0, nonnegative), propagated through Copy/Scaled/Mirrored. `UImage_Pixel_Color` returns an owned 16-byte `UColor*` via `UCore_Alloc_Bytes` (free with `UColor_Delete`); out-of-range access returns `NULL()` with `UErr_Invalid_Argument`. Scaling is nearest-neighbor with `UAspect_Ignore/Keep/Keep_Expanding` constants; dimensions/pixel counts are guarded with 64-bit arithmetic (64 Mi pixel cap). Packed pixels are `0xRRGGBB` (alpha fixed 255), so `UImage_Has_Alpha` returns 0.
- Golden images live in `tests/golden/` (existing repo convention, e.g. `utgui_basic.ppm`). `t_utgui_draw_primitives` renders each scene, writes `build/utgui_draw_*.ppm` via `UImage_Save_Ppm` (ASCII P3), and byte-compares against `tests/golden/utgui_draw_{lines,polyline,polygon,ellipse,rounded_rect}.ppm`. Regenerating goldens requires visual review before committing.

