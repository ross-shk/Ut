# Module: utwidgets

## Scope
Owns base widget, push buttons, labels, radio buttons, line edits, text edits, combo boxes, spin boxes, sliders, progress bars, container widgets (frame, group box, tab widget, splitter, scroll area), and dialogs (dialog, message box, file dialog). Depends on utcore and utgui.

## Spec
`specs/utwidgets.json`.

## Tests
`tests/t_utwidgets_*.pli`.

## Style
- PL/I keywords, types, and builtins are lowercase in all hand-written and generated code; identifiers, quoted strings, comments, and preprocessor lines keep their case.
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
