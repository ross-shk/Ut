# Module: utwidgets

## Scope
Owns base widget, push buttons, labels, radio buttons, line edits, text edits, combo boxes, spin boxes, sliders, progress bars, container widgets (frame, group box, tab widget, splitter, scroll area), and dialogs (dialog, message box, file dialog). Depends on utcore and utgui.

## Spec
`specs/utwidgets.json`.

## Tests
`tests/t_utwidgets_*.pli`.

## Style
- PL/I code stays within columns 2-72 (non-blank lines start at column 2+). Keywords, types, and builtins are lowercase; public API types/procedures use StartWithCapitals; locals, parameters, fields, and labels are lowercase; constants and fixed `PAL_*`/`USLOT_*`/metadata names keep their canonical spelling. Quoted strings, comments, and preprocessor arguments keep their case.
- Run `python3 tools/check_lowercase.py` (included in `ci/check.sh`) before committing.

## Phase 4
- Layouts are implemented in `uwidget.pli`: `UBoxlayout_New`, `UGridlayout_New`, `UFormlayout_New`, `ULAYOUT_*`, and `UGridlayout_Add_Widget`.
- External entry declarations do not support optional parameters in this compiler; layout constructors and add-widget calls use the required signatures documented in the spec.

## Phase 5
- Application, actions, menus, menu bars, toolbars, status bars, and main windows implemented in `uwidget.pli`/`uapplication.pli`.
- Main-window owned menus, status bars, and toolbars are cleaned up by `UWidget_Delete`.

## Phase 6
- Container widgets: `UFRAME_*`, `UGROUPBOX_*`, `UTABWIDGET_*`, `USPLITTER_*`, `USCROLLAREA_*`.
- Dialogs: `UDIALOG_*`, `UMESSAGEBOX_*`, `UFILEDIALOG_*`.
- `UTabWidget_Set_Current_Index` emits `UTabWidget_Sig_Current_Changed` with an index args struct.
- `UMessageBox_Question`/`INFORMATION`/`WARNING`/`CRITICAL` are convenience constructors that run modally and self-delete.

## Qt 5 expansion (Task 9)
- `ULineEdit` cursor and selection positions are **UTF-8 byte offsets** (never code-point indices). `Set_Cursor_Position` rejects positions outside `[0, byteLength]` (`0` return) and snaps in-range interior continuation positions backward to the character boundary; `Set_Selection(start, len)` accepts negative `len` (selects leftward from `start`, cursor at `start + len`), clamps to `[0, byteLength]`, snaps endpoints to UTF-8 boundaries, and leaves cursor at the selection end (`start + len` clamped). `Deselect` keeps cursor position. `Selection_Start` returns `-1` when no text is selected.
- Per-line-edit extra state (cursor, selection, max length, echo mode, modified flag, placeholder, and bounded undo/redo stacks) lives in a package-private linked side table keyed by owner handle (`ULE_STATE_TMPL`), freed in `WIDGET_FREE` alongside child cleanup. `ULE_STATE_GET` lazily initializes `CURSOR` to `length(text)` on first creation so legacy programmatic text plus subsequent typing appends at the end (preserving `t_utwidgets_input_events`).
- Undo/redo stacks are bounded to **32 snapshots** each (oldest shifted out when full). Typing, backspace/delete (including selection replacement and UTF-8 character boundaries), and `Set_Max_Length` truncation push undo snapshots and clear redo. Programmatic `ULineEdit_Set_Text` truncates to 256 bytes on UTF-8 boundary, clears undo/redo history, resets `MODIFIED` to `0`, moves cursor to byte length, and still emits `textChanged` (legacy contract). Key editing is dispatched through `LE_KEY_EDIT` from `WIDGET_INPUT_HANDLER`; read-only blocks key edits, `Undo`, and `Redo`.
- Echo modes (`UEcho_Normal`, `UEcho_No_Echo`, `UEcho_Password`, `UEcho_Password_Echo_On_Edit`) affect only raster display text (`LE_ECHO_DISPLAY`); stored text is unchanged. Password modes draw one `*` per UTF-8 code point (capped at 64). Placeholder is drawn in place of text when text is empty under normal echo. `UEcho_Password_Echo_On_Edit` renders as password masking in software paint (no transient last-character reveal timer).
- `UComboBox` item insert/remove/clear/find/max-count operate on the existing `CITEM_*` linked list with per-combo `ITEM_COUNT`/`CURRENT_INDEX`/`TEXT` fields. `Insert_Item` before/at `currentIndex` shifts `currentIndex` silently (no signal); first item inserted sets index `0` and text without emitting (same as `Add_Item`). `Remove_Item` before `currentIndex` shifts index silently; removing at `currentIndex` updates to `min(index, newCount - 1)` (or `-1`, `''` when emptied) and emits `currentIndexChanged` once. `Max_Count = 0` means unlimited; setting a smaller positive max trims tail items. `UComboBox_Set_Model` is intentionally **not** added because `UComboBox` stores items in the private `CITEM_*` list rather than a model.
- `USpinBox` prefix/suffix/single-step/keyboard-tracking and `UProgressBar` text-visible/format/inverted-appearance live in a second side table (`UWEXTRA_TMPL`, also holding widget tool/status/what's-this tips, freed in `WIDGET_FREE`). `USpinBox_Text_From_Value` formats any passed value as `prefix || decimal(value) || suffix` independent of current value. Progress format default is `'%v/%m'`; expansion supports `%v` (value), `%m` (maximum), `%%` (literal `%`), leaves other `%x` and trailing `%` literal, and bounds output to 256 bytes. `UProgressBar_Format` returns the **expanded** text (per spec, not raw template); `UProgressBar_Reset` resets value to minimum without altering format/textVisible/inverted flags.
- `UWidget_Has_Focus` checks package focus tracking updated by mouse hit-testing (`FOCUSED_WIDGET`) and line-edit focus (`FOCUSED_EDIT`). `UWidget_Is_Visible_To(w, anc)` ignores `anc`'s own visibility when `anc` is on `w`'s ancestor chain, and otherwise checks `w` and all its ancestors. `UWidget_Update_Rect` validates non-negative width/height and triggers a root repaint (Ut's software pipeline has no sub-rectangle invalidation).
