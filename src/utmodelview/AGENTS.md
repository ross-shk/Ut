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

## Phase 8
- `UTreeView` handle type added (tag 46, destructor `UTREEVIEW_DELETE`, parentOwned: true) for hierarchical data (v1.3.0).
- `UTREEVIEW_NEW`, `UTREEVIEW_DELETE`, `UTREEVIEW_SET_MODEL`, `UTREEVIEW_MODEL`, `UTREEVIEW_ROW_COUNT`, `UTREEVIEW_CURRENT_ROW`, `UTREEVIEW_SET_CURRENT_ROW`, `UTREEVIEW_DATA`, `UTREEVIEW_SELECTION_MODEL` implemented following the list view pattern (single-column view over standard item / string list models).
- `selectionChanged` signal added for `UTreeView` (id 1, param currentRow, args template `UTREEVIEW_SELECTION_CHANGED_ARGS`).
- View registration uses the shared `VIEW_REG_HEAD` linked list; tag set to `UOBJ_TAG_TREEVIEW`.
- `UTREEVIEW_SET_CURRENT_ROW` clamps out-of-range rows to -1 and emits `selectionChanged`.

## Phase 9
- Selection mode support added for `UItemSelectionModel` (v1.4.0).
- `USELECTION_SINGLE` (0), `USELECTION_MULTI` (1), `USELECTION_EXTENDED` (2) constants added.
- `UITEMSELECTIONMODEL_SET_SELECTION_MODE`, `UITEMSELECTIONMODEL_SELECTION_MODE` implemented.
- `UItemSelectionModel` struct extended with `SELECTION_MODE` field; `UITEMSELECTIONMODEL_NEW` initializes it to `USELECTION_SINGLE`.
- Test `t_utmodelview_selection_mode` covers default mode, set/get single/multi/extended.

## Phase 10
- Selection management added for `UItemSelectionModel` (v1.5.0).
- `UItemSelectionModel` struct extended with `SELECTED_COUNT`, `SELECTED_CAP`, `SELECTED_ROWS` fields; `UITEMSELECTIONMODEL_NEW` initializes them, `UITEMSELECTIONMODEL_DELETE` frees `SELECTED_ROWS`.
- `UITEMSELECTIONMODEL_SELECT_ROW`, `UITEMSELECTIONMODEL_DESELECT_ROW`, `UITEMSELECTIONMODEL_CLEAR_SELECTION`, `UITEMSELECTIONMODEL_HAS_SELECTION`, `UITEMSELECTIONMODEL_SELECTED_COUNT` implemented.
- In `USELECTION_SINGLE` mode, selecting a row clears the existing selection first.
- Selected rows stored in a growable `FIXED BIN(31)` based array (capacity 4, doubling).
- Test `t_utmodelview_selection_management` covers select/deselect/clear/has/count in multi and single modes.

## Phase 11
- Sorting support added for item models (v1.6.0).
- `USTRINGLISTMODEL_SORT` sorts string list rows in ascending lexicographic order using insertion sort on the growable `CHAR(256) VARYING` items array.
- `USTANDARDITEMMODEL_SORT` sorts model rows by a 0-based column index, swapping row elements in the row-major `CHAR(256) VARYING` items array; no-op for out-of-range column or 0/1 rows.
- Test `t_utmodelview_sort` covers empty/single/multi-row string list sort and standard item model sort by column 0 and column 1, plus out-of-range column no-op.

## Phase 12
- Model change notification signals added for item models (v1.7.0).
- `UStringListModel` signals: `dataChanged` (id 1, top/bottom/left/right), `rowsInserted` (id 2, first/last/parent), `rowsRemoved` (id 3, first/last/parent), `modelReset` (id 4, no params).
- `UStandardItemModel` signals: same set, IDs 1-4, same params.
- `USTRINGLISTMODEL_SET_DATA` emits dataChanged(row, row, 0, 0).
- `USTRINGLISTMODEL_INSERT_ROW` emits rowsInserted(row, row, NULL()).
- `USTRINGLISTMODEL_REMOVE_ROW` emits rowsRemoved(row, row, NULL()).
- `USTRINGLISTMODEL_CLEAR` emits modelReset with null args.
- `USTANDARDITEMMODEL_SET_DATA` emits dataChanged(row, row, column, column).
- `USTANDARDITEMMODEL_INSERT_ROW` emits rowsInserted(row, row, NULL()).
- `USTANDARDITEMMODEL_REMOVE_ROW` emits rowsRemoved(row, row, NULL()).
- `USTANDARDITEMMODEL_CLEAR` emits modelReset with null args.
- `USTANDARDITEMMODEL_SORT` emits modelReset with null args.
- Test `t_utmodelview_signals` covers all four signal types on both models, verifying emission and parameter values via a SIGNAL_TEST package with static counters shared with callbacks.

## Phase 13
- Column change and header change signals added for item models (v1.8.0).
- `UStandardItemModel` signals: `columnsInserted` (id 5, first/last/parent), `columnsRemoved` (id 6, first/last/parent), `headerDataChanged` (id 7, orientation/first/last).
- `UStringListModel` signal: `headerDataChanged` (id 7, orientation/first/last).
- `USTANDARDITEMMODEL_INSERT_COLUMN` emits columnsInserted(first=column, last=column, parent=NULL()).
- `USTANDARDITEMMODEL_REMOVE_COLUMN` emits columnsRemoved(first=column, last=column, parent=NULL()).
- `USTANDARDITEMMODEL_SET_HEADER_DATA` emits headerDataChanged(orientation, section, section).
- Test `t_utmodelview_column_header_signals` covers columnsInserted, columnsRemoved, and headerDataChanged on UStandardItemModel, verifying emission and parameter values via a SIGNAL_TEST package with static counters shared with callbacks.

## Phase 14
- Selection change signal added for `UItemSelectionModel` (v1.9.0).
- `UItemSelectionModel` signal: `selectionChanged` (id 1, firstRow/lastRow).
- `UITEMSELECTIONMODEL_SELECT_ROW` emits selectionChanged(first=row, last=row).
- `UITEMSELECTIONMODEL_DESELECT_ROW` emits selectionChanged(first=row, last=row).
- `UITEMSELECTIONMODEL_CLEAR_SELECTION` emits selectionChanged(first=-1, last=-1).
- Test `t_utmodelview_selection_signals` covers select/deselect/clear signal emission and parameter values via a SIGNAL_TEST package with static counters shared with callbacks.

## Phase 15
- `currentChanged` signal added for `UItemSelectionModel` (v1.10.0).
- `UItemSelectionModel` signal: `currentChanged` (id 2, currentRow/currentColumn/previousRow/previousColumn).
- `UITEMSELECTIONMODEL_SET_CURRENT` saves previous row/column, returns early if unchanged, otherwise updates and emits currentChanged(currentRow, currentColumn, previousRow, previousColumn) conditionally (no re-emit when row/column are identical).
- Test `t_utmodelview_current_changed_signals` covers setCurrent signal emission and parameter values (first call previous=-1,-1; subsequent calls track previous; repeated same-values does not re-emit) via a SIGNAL_TEST package with static counters shared with callbacks.

## Phase 16
- `currentRowChanged` and `currentColumnChanged` signals added for `UItemSelectionModel` (v1.11.0).
- `UItemSelectionModel` signals: `currentRowChanged` (id 3, currentRow), `currentColumnChanged` (id 4, currentColumn).
- `UITEMSELECTIONMODEL_SET_CURRENT` saves previous row/column, returns early if unchanged, otherwise updates and emits: `currentRowChanged(currentRow)` when row changes, `currentColumnChanged(currentColumn)` when column changes, and `currentChanged(currentRow, currentColumn, previousRow, previousColumn)` (all conditional on actual change).
- Test `t_utmodelview_current_row_column_changed_signals` covers: both change on first call, no re-emit on identical values, row-only change emits currentRowChanged only, column-only change emits currentColumnChanged only — via a SIGNAL_TEST package with static counters shared with callbacks.

## Phase 17
- `toggleRow` added for `UItemSelectionModel` (v1.12.0).
- `UItemSelectionModel` procedure: `UITEMSELECTIONMODEL_TOGGLE_ROW(selection, row)` — toggles selection state of a row independently of selection mode. Emits selectionChanged(first=row, last=row) on every toggle.
- Implementation: if row is in SELECTED_ROWS → remove it (deselect); otherwise → add it (grow array if needed). Selection mode is ignored (unlike selectRow which clears others in single mode).
- Test `t_utmodelview_toggle_row` covers: toggle select (not→selected), toggle deselect (selected→not), multi-row toggle, re-add after removal — verifying both selection state (count/has) and selectionChanged signal emission via a SIGNAL_TEST package with static counters shared with callbacks.

## Phase 18
- `selectedIndexes` added for `UItemSelectionModel` (v1.13.0).
- `UItemSelectionModel` procedure: `UITEMSELECTIONMODEL_SELECTED_INDEXES(selection)` returns(pointer) — returns an allocated null-terminated array of UModelIndex* pointers, one per selected row. Returns NULL() when no rows are selected. Each UModelIndex has row set to the selected row, column 0, and internal NULL(). Caller frees each UModelIndex and the array.
- Implementation: iterate SELECTED_ROWS array, allocate a UMODELINDEX struct for each row, store pointers in a null-terminated array.
- Test `t_utmodelview_selected_indexes` covers: empty selection returns NULL(), selected rows return correct indexes with proper row values, clear selection returns NULL() again — verifying both index contents and proper memory management.

## Phase 19
- `selectAll` and `isRowSelected` added for `UItemSelectionModel` (v1.14.0).
- `UItemSelectionModel` procedure: `UITEMSELECTIONMODEL_SELECT_ALL(selection)` — selects all rows in the model. Emits selectionChanged(first=0, last=count-1). In single selection mode, only the first row is selected (RCNT clamped to 1). Replaces the entire selection (clears existing, then adds all rows).
- `UItemSelectionModel` procedure: `UITEMSELECTIONMODEL_IS_ROW_SELECTED(selection, row)` returns(fixed bin(31)) — returns 1 if the given row is in the SELECTED_ROWS array, 0 otherwise. Returns 0 for null selection or null SELECTED_ROWS.
- `UITEMSELECTIONMODEL_SELECT_ALL` determines model row count via UOBJECT_TAG dispatch: UOBJ_TAG_STRINGLISTMODEL → USTRINGLISTMODEL_ROW_COUNT, UOBJ_TAG_STANDARDITEMMODEL → USTANDARDITEMMODEL_ROW_COUNT. Returns early if model is null, tag is unrecognized, or row count <= 0.
- Test `t_utmodelview_select_all` covers: isRowSelected for selected/unselected/out-of-range rows, selectAll from partial selection, selectAll from empty selection, single-mode selectAll (only row 0 selected) — verifying both selection state and proper memory management.

## Phase 20
- `selectRows` and `deselectRows` range selection added for `UItemSelectionModel` (v1.15.0).
- `UItemSelectionModel` procedure: `UITEMSELECTIONMODEL_SELECT_ROWS(selection, first, last)` — selects all rows from first to last inclusive. In single selection mode, clears the existing selection first and selects only the first row in the range. Emits selectionChanged(first=first, last=last).
- `UItemSelectionModel` procedure: `UITEMSELECTIONMODEL_DESELECT_ROWS(selection, first, last)` — removes all rows from first to last inclusive from the selection. Emits selectionChanged(first=first, last=last).
- Implementation: validates first/last (swaps if inverted, clamps negative first to 0), grows the SELECTED_ROWS array if needed (capacity 4, doubling), compacts the array on deselect (removing rows in range, preserving order).
- Test `t_utmodelview_select_rows` covers: multi-mode selectRows (count, isRowSelected for in/out of range, signal firstRow/lastRow), multi-mode deselectRows (count, remaining rows), single-mode selectRows (only first row selected) — verifying both selection state and selectionChanged signal emission via a SIGNAL_TEST package with static counters shared with callbacks.

## Phase 21
- `setHeaderData` added for `UStringListModel` (v1.16.0), completing header data support started in v1.2.0.
- `UStringListModel` struct extended with `HORIZ_HEADERS`, `VERT_HEADERS`, `HORIZ_COUNT`, `VERT_COUNT` fields; `USTRINGLISTMODEL_NEW` initializes them, `USTRINGLISTMODEL_DELETE` frees header arrays.
- `UItemSelectionModel` procedure: `USTRINGLISTMODEL_SET_HEADER_DATA(model, section, orientation, text)` returns(fixed bin(31)) — sets header text for a section/orientation. Returns 1 on success, 0 on null model or negative section. Header arrays grow lazily on first call (capacity 4, doubling). Emits headerDataChanged(orientation, section, section).
- `USTRINGLISTMODEL_HEADER_DATA` updated from stub (always returned '') to return stored header data, following the same bounds-checked pattern as USTANDARDITEMMODEL_HEADER_DATA.
- Test `t_utmodelview_header_data` extended to cover: string list model set/get header data for horizontal and vertical orientations, out-of-range section returns empty, headerDataChanged signal emission on UStringListModel with correct orientation/first/last parameters — via a SIGNAL_TEST package with static counters shared with callbacks.

## Phase 22
- View data modification added for list/table/tree views (v1.17.0).
- `ULISTVIEW_SET_DATA(view, row, text)` returns(fixed bin(31)) — sets data for a row through the view's model. Dispatches on model tag: UOBJ_TAG_STRINGLISTMODEL → USTRINGLISTMODEL_SET_DATA(model, row, text); UOBJ_TAG_STANDARDITEMMODEL → USTANDARDITEMMODEL_SET_DATA(model, row, 0, text). Returns 1 on success, 0 on null view/model, out-of-range row, or unrecognized model type.
- `UTABLEVIEW_SET_DATA(view, row, column, text)` returns(fixed bin(31)) — sets data for a cell through the view's model. Dispatches on model tag: UOBJ_TAG_STANDARDITEMMODEL → USTANDARDITEMMODEL_SET_DATA(model, row, column, text). Returns 1 on success, 0 on null view/model, out-of-range row/column, or unrecognized model type.
- `UTREEVIEW_SET_DATA(view, row, text)` returns(fixed bin(31)) — sets data for a row through the view's model. Dispatches on model tag: UOBJ_TAG_STRINGLISTMODEL → USTRINGLISTMODEL_SET_DATA(model, row, text); UOBJ_TAG_STANDARDITEMMODEL → USTANDARDITEMMODEL_SET_DATA(model, row, 0, text). Returns 1 on success, 0 on null view/model, out-of-range row, or unrecognized model type.
- All three use FIND_VIEW to locate the view registration record, read VR.MODEL, then delegate to the model's setData which emits dataChanged. Views use UOBJECT_TAG dispatch to support both string list and standard item models.
- Test `t_utmodelview_view_set_data` covers: list view setData on string list model (set/read back/unchanged row/out-of-range/null view), table view setData on standard item model (set/read back/unchanged cells/out-of-range row/column/null view), tree view setData on string list model (set/read back/unchanged row/out-of-range/null view) — verifying data flows through the view to the model and back.

## Phase 23
- View row insert/remove added for list/table/tree views (v1.18.0).
- `ULISTVIEW_INSERT_ROW(view, row, text)` returns(fixed bin(31)) — inserts a row at position through the view's model. Dispatches on model tag: UOBJ_TAG_STRINGLISTMODEL → USTRINGLISTMODEL_INSERT_ROW(model, row, text); UOBJ_TAG_STANDARDITEMMODEL → USTANDARDITEMMODEL_INSERT_ROW(model, row). Returns 1 on success, 0 on null view/model, invalid row, or unrecognized model type. Emits rowsInserted via the model's insertRow.
- `ULISTVIEW_REMOVE_ROW(view, row)` returns(fixed bin(31)) — removes a row through the view's model. Dispatches on model tag: UOBJ_TAG_STRINGLISTMODEL → USTRINGLISTMODEL_REMOVE_ROW(model, row); UOBJ_TAG_STANDARDITEMMODEL → USTANDARDITEMMODEL_REMOVE_ROW(model, row). Returns 1 on success, 0 on failure. Emits rowsRemoved via the model's removeRow.
- `UTABLEVIEW_INSERT_ROW(view, row)` returns(fixed bin(31)) — inserts a row of empty cells through the view's model. Only USTANDARDITEMMODEL → USTANDARDITEMMODEL_INSERT_ROW(model, row).
- `UTABLEVIEW_REMOVE_ROW(view, row)` returns(fixed bin(31)) — removes a row from a table view. Only USTANDARDITEMMODEL → USTANDARDITEMMODEL_REMOVE_ROW(model, row).
- `UTREEVIEW_INSERT_ROW(view, row, text)` returns(fixed bin(31)) — same dispatch as ULISTVIEW_INSERT_ROW.
- `UTREEVIEW_REMOVE_ROW(view, row)` returns(fixed bin(31)) — same dispatch as ULISTVIEW_REMOVE_ROW.
- All six use FIND_VIEW to locate the view registration record, read VR.MODEL, then delegate to the model's insertRow/removeRow which emits rowsInserted/rowsRemoved. Views use UOBJECT_TAG dispatch to support both string list and standard item models.
- Test `t_utmodelview_view_insert_remove` covers: list view insert/remove on string list model (insert/read back/shift/remove/count/out-of-range/null view), list view insert/remove on standard item model, table view insert/remove on standard item model, tree view insert/remove on string list model — verifying row insertion/removal flows through the view to the model and back.

## Phase 24
- View column insert/remove added for table views (v1.19.0).
- `UTABLEVIEW_INSERT_COLUMN(view, column)` returns(fixed bin(31)) — inserts a column of empty cells at position through the view's model. Dispatches on model tag: UOBJ_TAG_STANDARDITEMMODEL → USTANDARDITEMMODEL_INSERT_COLUMN(model, column). Returns 1 on success, 0 on null view/model, invalid column, or unrecognized model type. Emits columnsInserted via the model's insertColumn.
- `UTABLEVIEW_REMOVE_COLUMN(view, column)` returns(fixed bin(31)) — removes a column through the view's model. Dispatches on model tag: UOBJ_TAG_STANDARDITEMMODEL → USTANDARDITEMMODEL_REMOVE_COLUMN(model, column). Returns 1 on success, 0 on failure. Emits columnsRemoved via the model's removeColumn.
- Both use FIND_VIEW to locate the view registration record, read VR.MODEL, then delegate to the model's insertColumn/removeColumn which emits columnsInserted/columnsRemoved. Only standard item models support column operations.
- Test `t_utmodelview_view_insert_remove_column` covers: table view insertColumn/removeColumn on standard item model (insert/read back/shift/remove/count/column count/out-of-range/null view) — verifying column insertion/removal flows through the view to the model and back.

## Phase 25
- View header data added for list/table/tree views (v1.20.0).
- `ULISTVIEW_HEADER_DATA(view, section, orientation)` returns(char(*) varying) — returns header data for the given section and orientation through the view's model. Dispatches on model tag: UOBJ_TAG_STRINGLISTMODEL → USTRINGLISTMODEL_HEADER_DATA(model, section, orientation); UOBJ_TAG_STANDARDITEMMODEL → USTANDARDITEMMODEL_HEADER_DATA(model, section, orientation). Returns empty string on null view/model, out-of-range section, or unrecognized model type.
- `ULISTVIEW_SET_HEADER_DATA(view, section, orientation, text)` returns(fixed bin(31)) — sets header data for the given section and orientation through the view's model. Dispatches on model tag: UOBJ_TAG_STRINGLISTMODEL → USTRINGLISTMODEL_SET_HEADER_DATA(model, section, orientation, text); UOBJ_TAG_STANDARDITEMMODEL → USTANDARDITEMMODEL_SET_HEADER_DATA(model, section, orientation, text). Returns 1 on success, 0 on null view/model, negative section, or unrecognized model type. Emits headerDataChanged via the model's setHeaderData.
- `UTABLEVIEW_HEADER_DATA(view, section, orientation)` returns(char(*) varying) — same dispatch as ULISTVIEW_HEADER_DATA for table views.
- `UTABLEVIEW_SET_HEADER_DATA(view, section, orientation, text)` returns(fixed bin(31)) — same dispatch as ULISTVIEW_SET_HEADER_DATA for table views.
- `UTREEVIEW_HEADER_DATA(view, section, orientation)` returns(char(*) varying) — same dispatch as ULISTVIEW_HEADER_DATA for tree views.
- `UTREEVIEW_SET_HEADER_DATA(view, section, orientation, text)` returns(fixed bin(31)) — same dispatch as ULISTVIEW_SET_HEADER_DATA for tree views.
- All six use FIND_VIEW to locate the view registration record, read VR.MODEL, then delegate to the model's headerData/setHeaderData. Views use UOBJECT_TAG dispatch to support both string list and standard item models.
- Test `t_utmodelview_view_header_data` covers: table view header data on standard item model (get empty/set/read back/overwrite/out-of-range/negative set/null view), list view header data on string list model (get empty/set/read back/out-of-range/negative set/null view), tree view header data on string list model (get empty/set/read back/out-of-range/negative set/null view) — verifying header data flows through the view to the model and back.

## Phase 26
- View data retrieval consistency (v1.21.0).
- `ULISTVIEW_DATA(view, row)` returns(char(*) varying) — returns data for a row through the view's model, delegating to `USTRINGLISTMODEL_DATA(model, row)` or `USTANDARDITEMMODEL_DATA(model, row, 0)`. No longer directly accesses internal model fields (SL.ITEMS).
- `UTABLEVIEW_DATA(view, row, column)` returns(char(*) varying) — returns data for a cell through the view's model, delegating to `USTANDARDITEMMODEL_DATA(model, row, column)` or `USTRINGLISTMODEL_DATA(model, row)` (only column 0). No longer directly accesses internal model fields (SM.ITEMS, SL.ITEMS2).
- `UTREEVIEW_DATA(view, row)` returns(char(*) varying) — returns data for a row through the view's model, delegating to `USTRINGLISTMODEL_DATA(model, row)` or `USTANDARDITEMMODEL_DATA(model, row, 0)`. No longer directly accesses internal model fields (SL.ITEMS).
- All three use FIND_VIEW to locate the view registration record, read VR.MODEL, then delegate to the model's data() method. Views use UOBJECT_TAG dispatch to support both string list and standard item models.
- Test `t_utmodelview_view_data` covers: list view data on string list model (model set/read back through view/original data/out-of-range/negative/null view), table view data on standard item model (model set/read back through view/original cells/out-of-range row/column/negative/null view), tree view data on string list model (model set/read back through view/original data/out-of-range/negative/null view) — verifying data flows through the view to the model's data() and back.

## Phase 27
- View current row/column retrieval consistency (v1.22.0).
- `ULISTVIEW_CURRENT_ROW(view)` returns(fixed bin(31)) — returns the current row through the view's selection model, delegating to `UITEMSELECTIONMODEL_CURRENT_ROW(VR.SELECTION)`. No longer reads the view's internal `VR.CURRENT_ROW` field directly. Returns -1 on null view or null selection model.
- `UTABLEVIEW_CURRENT_ROW(view)` returns(fixed bin(31)) — same delegation pattern for table views.
- `UTABLEVIEW_CURRENT_COLUMN(view)` returns(fixed bin(31)) — returns the current column through the view's selection model, delegating to `UITEMSELECTIONMODEL_CURRENT_COLUMN(VR.SELECTION)`. Returns -1 on null view or null selection model.
- `UTREEVIEW_CURRENT_ROW(view)` returns(fixed bin(31)) — same delegation pattern for tree views.
- All four use FIND_VIEW to locate the view registration record, check VR.SELECTION is non-null, then delegate to the selection model's current row/column getter. This ensures a single source of truth: setting current through the selection model directly (via UITEMSELECTIONMODEL_SET_CURRENT) is visible through the view's getter, and vice versa.
- Test `t_utmodelview_view_current` covers: list view set/read back/current default/out-of-range/cross-check/null view, table view set/read back current row+column/default/out-of-range/cross-check/null view, tree view set/read back/current default/out-of-range/cross-check/null view — verifying current row/column flows through the view's selection model and back.

## Phase 28
- View selection delegation added for list/table/tree views (v1.23.0).
- `ULISTVIEW_SELECT_ROW(view, row)` returns(fixed bin(31)) — adds a row to the view's selection through its selection model. Creates the selection model lazily if null. Returns 1 on success, 0 if the view is null. Emits selectionChanged via the selection model.
- `ULISTVIEW_DESELECT_ROW(view, row)` returns(fixed bin(31)) — removes a row from the view's selection through its selection model. Returns 1 on success, 0 if the view is null or no selection model exists.
- `ULISTVIEW_CLEAR_SELECTION(view)` returns void — clears all selected rows through the view's selection model. Creates the selection model lazily if null.
- `ULISTVIEW_SELECT_ALL(view)` returns(fixed bin(31)) — selects all rows in the model through the view's selection model. Creates the selection model lazily if null. Returns 1 on success, 0 if the view is null.
- `ULISTVIEW_IS_ROW_SELECTED(view, row)` returns(fixed bin(31)) — returns 1 if the given row is in the view's selection, 0 otherwise. Returns 0 if the view is null or no selection model exists.
- `ULISTVIEW_SELECTED_COUNT(view)` returns(fixed bin(31)) — returns the number of selected rows. Returns 0 if the view is null or no selection model exists.
- The same six procedures are added for UTABLEVIEW and UTREEVIEW, following the identical pattern.
- All use FIND_VIEW to locate the view registration record, then delegate to the corresponding UITEMSELECTIONMODEL_* procedure on VR.SELECTION. Selection-model-modifying operations (SELECT_ROW, DESELECT_ROW, CLEAR_SELECTION, SELECT_ALL) create the selection model lazily if null; query operations (IS_ROW_SELECTED, SELECTED_COUNT) return defaults if no selection model exists.
- Test `t_utmodelview_view_selection` covers: list/table/tree view select/deselect/clear/selectAll/isRowSelected/selectedCount on string list and standard item models, default state, cross-check (set via selection model directly → read via view getter), null view — verifying selection flows through the view's selection model and back.

## Phase 29
- View current row/column SET consistency (v1.24.0).
- `ULISTVIEW_SET_CURRENT_ROW(view, row)` returns void — sets the current row through the view's selection model. No longer writes `VR.CURRENT_ROW` directly; instead clamps row to valid range [-1, rowCount-1] in a local variable, creates the selection model lazily if null, then delegates to `UITEMSELECTIONMODEL_SET_CURRENT(VR.SELECTION, cr, -1)`. Emits the view's `selectionChanged` signal with the clamped row.
- `UTABLEVIEW_SET_CURRENT_CELL(view, row, column)` returns void — sets the current cell through the view's selection model. No longer writes `VR.CURRENT_ROW`/`VR.CURRENT_COL` directly; instead clamps row and column to valid ranges in local variables, creates the selection model lazily if null, then delegates to `UITEMSELECTIONMODEL_SET_CURRENT(VR.SELECTION, cr, cx)`. Emits the view's `selectionChanged` signal with the clamped values.
- `UTREEVIEW_SET_CURRENT_ROW(view, row)` returns void — same delegation pattern as `ULISTVIEW_SET_CURRENT_ROW` for tree views.
- All three use FIND_VIEW to locate the view registration record, clamp out-of-range values to -1, create the selection model lazily if null, then delegate to `UITEMSELECTIONMODEL_SET_CURRENT` on VR.SELECTION. This makes the design consistent with Phase 27 (getters read from the selection model): all current row/column state now lives in the selection model, and the view setters forward to it rather than maintaining a redundant copy in VR.
- Test `t_utmodelview_view_set_current` covers: list/table/tree view set current row/cell through view setter then read back through view getter, out-of-range row/column clamps to -1, negative row clamps to -1, cross-check (set via selection model directly → read via view getter and vice versa), null view (setter is a no-op) — verifying current row/column flows through the view's selection model and back in both directions.

## Phase 30
- View selection model setter added for list/table/tree views (v1.25.0).
- `ULISTVIEW_SET_SELECTION_MODEL(view, selectionModel)` returns(fixed bin(31)) — sets the view's selection model to a caller-provided `UItemSelectionModel*`. Returns 1 on success, 0 if the view is null. The view does not take ownership of the selection model; callers manage its lifetime. After setting, all view selection operations (select/deselect/clear/selectAll/isRowSelected/selectedCount) and current row/column operations (setCurrentRow/setCurrentCell) flow through the custom selection model.
- `UTABLEVIEW_SET_SELECTION_MODEL(view, selectionModel)` returns(fixed bin(31)) — same pattern for table views.
- `UTREEVIEW_SET_SELECTION_MODEL(view, selectionModel)` returns(fixed bin(31)) — same pattern for tree views.
- All three use FIND_VIEW to locate the view registration record, then assign VR.SELECTION = SELECTIONMODEL. No lazy creation; the caller is responsible for providing a non-null selection model if they want selection functionality. A null selectionModel is stored as-is; subsequent view operations that create the model lazily (e.g. setCurrentRow) will overwrite it.
- Test `t_utmodelview_set_selection_model` covers: list/table/tree view set selection model then read back through getter (pointer equality), null view returns 0, operations flow through the custom selection model (selectRow → isRowSelected/selectedCount on both view and custom model agree), cross-check between view and custom model — verifying the view delegates to the caller-provided selection model.

## Phase 31
- View signals proxy model signals added for list/table/tree views (v1.26.0).
- When a model is set on a view via `ULISTVIEW_SET_MODEL`, `UTABLEVIEW_SET_MODEL`, or `UTREEVIEW_SET_MODEL`, the view connects to the model's change notification signals internally. When the model emits `dataChanged`, `rowsInserted`, `rowsRemoved`, or `modelReset` (and for table views with standard item models: `columnsInserted`, `columnsRemoved`, `headerDataChanged`), the view re-emits the corresponding view-level signal. Switching models disconnects from the old model's signals and connects to the new model's signals.
- `ULISTVIEW_SIG_DATA_CHANGED` (id 2, top/bottom/left/right), `ULISTVIEW_SIG_ROWS_INSERTED` (id 3, first/last/parent), `ULISTVIEW_SIG_ROWS_REMOVED` (id 4, first/last/parent), `ULISTVIEW_SIG_MODEL_RESET` (id 5, no params) added to UListView.
- `UTABLEVIEW_SIG_DATA_CHANGED` (id 2), `UTABLEVIEW_SIG_ROWS_INSERTED` (id 3), `UTABLEVIEW_SIG_ROWS_REMOVED` (id 4), `UTABLEVIEW_SIG_MODEL_RESET` (id 5), `UTABLEVIEW_SIG_COLUMNS_INSERTED` (id 6), `UTABLEVIEW_SIG_COLUMNS_REMOVED` (id 7), `UTABLEVIEW_SIG_HEADER_DATA_CHANGED` (id 8, orientation/first/last) added to UTableView.
- `UTREEVIEW_SIG_DATA_CHANGED` (id 2), `UTREEVIEW_SIG_ROWS_INSERTED` (id 3), `UTREEVIEW_SIG_ROWS_REMOVED` (id 4), `UTREEVIEW_SIG_MODEL_RESET` (id 5) added to UTreeView.
- All three SET_MODEL procedures check the model tag via UOBJECT_TAG dispatch to connect to the correct signal IDs (USTRINGLISTMODEL_* vs USTANDARDITEMMODEL_*).
- Test `t_utmodelview_view_signals` covers: list view signals (dataChanged via setData, rowsInserted via insertRow, rowsRemoved via removeRow, modelReset via model clear), table view signals (all list view signals plus columnsInserted via insertColumn, columnsRemoved via removeColumn, headerDataChanged via setHeaderData), tree view signals (same as list view) — verifying view signals fire when the underlying model emits them.

## Phase 32
- `USortFilterProxyModel` proxy model added between source models and views (v1.27.0).
- `USortFilterProxyModel` handle type added (tag 47, destructor `USORTFILTERPROXYMODEL_DELETE`, parentOwned: false). Wraps a source model (`UStringListModel` or `UStandardItemModel`) and presents a filtered subset of its rows.
- `USORTFILTERPROXYMODEL_NEW()` returns(handle, nullable=true) — creates a proxy with no source model and no filter.
- `USORTFILTERPROXYMODEL_DELETE(model)` — deletes the proxy and its mapping state; the source model is not deleted.
- `USORTFILTERPROXYMODEL_SET_SOURCE_MODEL(model, sourceModel)` returns(fixed bin(31)) — sets the source model, connects to its change notification signals internally, rebuilds the row mapping, and emits modelReset. Returns 1 on success, 0 if the proxy is null. Switching sources disconnects from the old source.
- `USORTFILTERPROXYMODEL_SOURCE_MODEL(model)` returns(pointer) — returns the source model pointer, or NULL() if none set.
- `USORTFILTERPROXYMODEL_ROW_COUNT(model)` returns(fixed bin(31)) — returns the number of source rows matching the current filter.
- `USORTFILTERPROXYMODEL_COLUMN_COUNT(model)` returns(fixed bin(31)) — returns the source model's column count (1 for string list models).
- `USORTFILTERPROXYMODEL_DATA(model, row, column)` returns(char(*) varying) — returns data at proxy row/column by mapping the proxy row through the filter to a source row, then delegating to the source model's data().
- `USORTFILTERPROXYMODEL_SET_FILTER_REGEXP(model, pattern)` — sets the filter substring pattern (empty matches all rows), rebuilds the mapping.
- `USORTFILTERPROXYMODEL_FILTER_REGEXP(model)` returns(char(*) varying) — returns the current filter pattern.
- `USORTFILTERPROXYMODEL_INVALIDATE(model)` — rebuilds the row mapping by re-evaluating every source row against the filter, emits modelReset.
- Filter matching is case-sensitive substring matching by default; `USORT_FILTER_CASE_SENSITIVE` (0) and `USORT_FILTER_CASE_INSENSITIVE` (1) constants added.
- Signal proxying: when the source model emits `dataChanged`, `rowsInserted`, `rowsRemoved`, or `modelReset`, the proxy rebuilds its mapping and re-emits the corresponding proxy-level signal with proxy row indices mapped from source row indices.
- Test `t_utmodelview_sort_filter_proxy` covers: create/no source (row/column count 0), set string list source (row count, column count, data 1:1 mapping), filter rows by substring pattern, dataChanged/rowsInserted/rowsRemoved/modelReset signal proxying with correct parameter values, standard item model source (multi-column data), filter on standard item model column 0, invalidate and rebuild — verifying the proxy correctly filters and proxies model signals.

## Phase 33
- Sorting support added to `USortFilterProxyModel` (v1.28.0). The proxy model now reorders its mapped rows by source data at a configurable sort column, in addition to the existing filter.
- `USORTFILTERPROXYMODEL_SET_SORT(model, column, order)` returns(fixed bin(31)) — sets the sort column and order. Column -1 disables sorting. Column >= 0 is validated against the source model's column count; out-of-range columns are a no-op. Rebuilds the mapping (filter + sort) and emits modelReset. Returns 1 on success, 0 if the proxy is null.
- `USORTFILTERPROXYMODEL_SORT_COLUMN(model)` returns(fixed bin(31)) — returns the sort column, or -1 if sorting is disabled. Returns -1 if the proxy is null.
- `USORTFILTERPROXYMODEL_SORT_ORDER(model)` returns(fixed bin(31)) — returns the current sort order (`USORT_ASCENDING` or `USORT_DESCENDING`). Returns `USORT_ASCENDING` if the proxy is null.
- `USORT_ASCENDING` (0) and `USORT_DESCENDING` (1) constants added.
- Proxy struct extended with `SORT_COLUMN` and `SORT_ORDER` fields; initialized to -1 and `USORT_ASCENDING` respectively in `USORTFILTERPROXYMODEL_NEW`.
- `PM_REBUILD` calls `PM_SORT_MAP` after building the filter map when `SORT_COLUMN >= 0`. Sort validation rejects out-of-range columns per source model type (string list: only column 0; standard item model: columns 0..columnCount-1).
- `PM_SORT_MAP` sorts the proxy→source row mapping array using insertion sort (consistent with Phase 11 model sorting), comparing source data at the sort column via `PM_SOURCE_DATA` helper (dispatches on model tag). Ascending swaps when left > right; descending swaps when left < right.
- Sorting and filtering compose: `SET_FILTER_REGEXP` followed by `SET_SORT` yields filtered-then-sorted rows.
- Test `t_utmodelview_sort_filter_proxy_sort` covers: default sort state (column -1, order ascending), sort string list ascending/descending, sort column out-of-range no-op (no modelReset, column stays -1), sort standard item model by column 0 and column 1, sort combined with filter, null proxy defaults, sort emits modelReset — verifying the proxy correctly sorts mapped rows and emits modelReset on sort changes.

## Phase 34
- Filter case sensitivity control added to `USortFilterProxyModel` (v1.29.0). The existing `USORT_FILTER_CASE_SENSITIVE` (0) and `USORT_FILTER_CASE_INSENSITIVE` (1) constants (added in v1.27.0) are now used by new get/set procedures.
- `USORTFILTERPROXYMODEL_SET_FILTER_CASE_SENSITIVITY(model, caseSensitivity)` returns(fixed bin(31)) — sets whether filter matching is case-sensitive (USORT_FILTER_CASE_SENSITIVE=0) or case-insensitive (USORT_FILTER_CASE_INSENSITIVE=1). Rebuilds the row mapping (filter + sort) and emits modelReset. Returns 1 on success, 0 if the proxy is null.
- `USORTFILTERPROXYMODEL_FILTER_CASE_SENSITIVITY(model)` returns(fixed bin(31)) — returns the current filter case sensitivity. Returns USORT_FILTER_CASE_SENSITIVE if the proxy is null.
- Proxy struct already has `CASE_SENS` field; `USORTFILTERPROXYMODEL_NEW` initializes it to `USORT_FILTER_CASE_SENSITIVE`. `PM_REBUILD` passes `P.CASE_SENS` to `PM_MATCHES_FILTER` which uses `INDEX` (case-sensitive) or `TRANSLATE`+`INDEX` (case-insensitive).
- Case sensitivity and sorting compose: case-insensitive filter followed by ascending sort yields filtered-then-sorted rows.
- Test `t_utmodelview_sort_filter_proxy_case` covers: default case sensitivity (case-sensitive), case-sensitive filter matches lowercase rows only, case-insensitive filter matches mixed-case rows, case change emits modelReset, case-insensitive filter combined with ascending sort, null proxy defaults — verifying the proxy correctly toggles case-sensitive substring matching and composes with sorting.

## Phase 35
- Fixed the `EXPORTS` list in `utmodelview.pli` to cover all 130 spec procedures — 23 procedures were missing (implemented but not exported, so callers could not link against them): `ULISTVIEW_SET_DATA`, `ULISTVIEW_INSERT_ROW`, `ULISTVIEW_REMOVE_ROW`, `ULISTVIEW_HEADER_DATA`, `ULISTVIEW_SET_HEADER_DATA`, `ULISTVIEW_SET_SELECTION_MODEL`, `UTABLEVIEW_SET_DATA`, `UTABLEVIEW_INSERT_ROW`, `UTABLEVIEW_REMOVE_ROW`, `UTABLEVIEW_INSERT_COLUMN`, `UTABLEVIEW_REMOVE_COLUMN`, `UTABLEVIEW_HEADER_DATA`, `UTABLEVIEW_SET_HEADER_DATA`, `UTABLEVIEW_SET_SELECTION_MODEL`, `UTREEVIEW_SET_DATA`, `UTREEVIEW_INSERT_ROW`, `UTREEVIEW_REMOVE_ROW`, `UTREEVIEW_HEADER_DATA`, `UTREEVIEW_SET_HEADER_DATA`, `UTREEVIEW_SET_SELECTION_MODEL`, `UITEMSELECTIONMODEL_SELECTED_INDEXES`, `UITEMSELECTIONMODEL_TOGGLE_ROW`.
- After the fix: spec procedures (130) == exported procedures (130), no extras. All verification gates pass (lint, drift, compile 29/29 ×5, lowercase, checksums).

## Phase 36
- Completed the `include/utpli.inc` umbrella include to cover all 9 modules (previously only utcore, utgui, utwidgets). Added ids+types includes for: utmodelview, utnetwork, utopengl, utprint, utsq, utxml. Now every module's generated constants and value-type templates are available to application code through the single umbrella include.
- All 9 modules are 100% spec-complete: every spec procedure implemented, exported, and tested (utcore 76, utgui 54, utwidgets 171, utmodelview 130, utnetwork 9, utxml 10, utsq 10, utopengl 5, utprint 8 — 473 total).
- All verification gates pass (lint 10 modules, generate 41 files, drift check, docs synced, lowercase, compile 29/29 ×5, checksums 104 files).
