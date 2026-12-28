# Module: utmodelview

## Scope
Owns item models and model/view widgets. Depends on utcore, utgui, and utwidgets.

## Spec
`specs/utmodelview.json`.

## Tests
`tests/t_utmodelview_*.pli`.

## Style
- PL/I code stays within columns 2-72 (non-blank lines start at column 2+). Keywords, types, and builtins are lowercase; public API types/procedures use StartWithCapitals; locals, parameters, fields, and labels are lowercase; constants and fixed `PAL_*`/`USLOT_*`/metadata names keep their canonical spelling. Quoted strings, comments, and preprocessor arguments keep their case.
- Run `python3 tools/check_lowercase.py` (included in `ci/check.sh`) before committing.

## Phase 6
- Basic model/view implemented: string list and standard item models, list/table views, selection models, and model index helpers.

## Phase 7
- `UStringListModel_Header_Data`, `UStandardItemModel_Header_Data`, `UStandardItemModel_Set_Header_Data` added for header data support (v1.2.0).
- `UHeader_Horizontal` (0) and `UHeader_Vertical` (1) orientation constants added.
- `USTANDARDITEMMODEL` struct extended with `HORIZ_HEADERS`, `VERT_HEADERS`, `HORIZ_COUNT`, `VERT_COUNT` fields; `UStandardItemModel_New` initializes them, `UStandardItemModel_Delete` frees them.
- `UStringListModel_Header_Data` returns empty string (string list models do not store header data in v1.2.0).
- Header arrays grow lazily on first `SET_HEADER_DATA` call (capacity 4, doubling).

## Phase 8
- `UTreeView` handle type added (tag 46, destructor `UTreeView_Delete`, parentOwned: true) for hierarchical data (v1.3.0).
- `UTreeView_New`, `UTreeView_Delete`, `UTreeView_Set_Model`, `UTreeView_Model`, `UTreeView_Row_Count`, `UTreeView_Current_Row`, `UTreeView_Set_Current_Row`, `UTreeView_Data`, `UTreeView_Selection_Model` implemented following the list view pattern (single-column view over standard item / string list models).
- `selectionChanged` signal added for `UTreeView` (id 1, param currentRow, args template `UTREEVIEW_SELECTION_CHANGED_ARGS`).
- View registration uses the shared `VIEW_REG_HEAD` linked list; tag set to `UObj_Tag_TreeView`.
- `UTreeView_Set_Current_Row` clamps out-of-range rows to -1 and emits `selectionChanged`.

## Phase 9
- Selection mode support added for `UItemSelectionModel` (v1.4.0).
- `USelection_Single` (0), `USelection_Multi` (1), `USelection_Extended` (2) constants added.
- `UItemSelectionModel_Set_Selection_Mode`, `UItemSelectionModel_Selection_Mode` implemented.
- `UItemSelectionModel` struct extended with `SELECTION_MODE` field; `UItemSelectionModel_New` initializes it to `USelection_Single`.
- Test `t_utmodelview_selection_mode` covers default mode, set/get single/multi/extended.

## Phase 10
- Selection management added for `UItemSelectionModel` (v1.5.0).
- `UItemSelectionModel` struct extended with `SELECTED_COUNT`, `SELECTED_CAP`, `SELECTED_ROWS` fields; `UItemSelectionModel_New` initializes them, `UItemSelectionModel_Delete` frees `SELECTED_ROWS`.
- `UItemSelectionModel_Select_Row`, `UItemSelectionModel_Deselect_Row`, `UItemSelectionModel_Clear_Selection`, `UItemSelectionModel_Has_Selection`, `UItemSelectionModel_Selected_Count` implemented.
- In `USelection_Single` mode, selecting a row clears the existing selection first.
- Selected rows stored in a growable `FIXED BIN(31)` based array (capacity 4, doubling).
- Test `t_utmodelview_selection_management` covers select/deselect/clear/has/count in multi and single modes.

## Phase 11
- Sorting support added for item models (v1.6.0).
- `UStringListModel_Sort` sorts string list rows in ascending lexicographic order using insertion sort on the growable `CHAR(256) VARYING` items array.
- `UStandardItemModel_Sort` sorts model rows by a 0-based column index, swapping row elements in the row-major `CHAR(256) VARYING` items array; no-op for out-of-range column or 0/1 rows.
- Test `t_utmodelview_sort` covers empty/single/multi-row string list sort and standard item model sort by column 0 and column 1, plus out-of-range column no-op.

## Phase 12
- Model change notification signals added for item models (v1.7.0).
- `UStringListModel` signals: `dataChanged` (id 1, top/bottom/left/right), `rowsInserted` (id 2, first/last/parent), `rowsRemoved` (id 3, first/last/parent), `modelReset` (id 4, no params).
- `UStandardItemModel` signals: same set, IDs 1-4, same params.
- `UStringListModel_Set_Data` emits dataChanged(row, row, 0, 0).
- `UStringListModel_Insert_Row` emits rowsInserted(row, row, NULL()).
- `UStringListModel_Remove_Row` emits rowsRemoved(row, row, NULL()).
- `UStringListModel_Clear` emits modelReset with null args.
- `UStandardItemModel_Set_Data` emits dataChanged(row, row, column, column).
- `UStandardItemModel_Insert_Row` emits rowsInserted(row, row, NULL()).
- `UStandardItemModel_Remove_Row` emits rowsRemoved(row, row, NULL()).
- `UStandardItemModel_Clear` emits modelReset with null args.
- `UStandardItemModel_Sort` emits modelReset with null args.
- Test `t_utmodelview_signals` covers all four signal types on both models, verifying emission and parameter values via a SIGNAL_TEST package with static counters shared with callbacks.

## Phase 13
- Column change and header change signals added for item models (v1.8.0).
- `UStandardItemModel` signals: `columnsInserted` (id 5, first/last/parent), `columnsRemoved` (id 6, first/last/parent), `headerDataChanged` (id 7, orientation/first/last).
- `UStringListModel` signal: `headerDataChanged` (id 7, orientation/first/last).
- `UStandardItemModel_Insert_Column` emits columnsInserted(first=column, last=column, parent=NULL()).
- `UStandardItemModel_Remove_Column` emits columnsRemoved(first=column, last=column, parent=NULL()).
- `UStandardItemModel_Set_Header_Data` emits headerDataChanged(orientation, section, section).
- Test `t_utmodelview_column_header_signals` covers columnsInserted, columnsRemoved, and headerDataChanged on UStandardItemModel, verifying emission and parameter values via a SIGNAL_TEST package with static counters shared with callbacks.

## Phase 14
- Selection change signal added for `UItemSelectionModel` (v1.9.0).
- `UItemSelectionModel` signal: `selectionChanged` (id 1, firstRow/lastRow).
- `UItemSelectionModel_Select_Row` emits selectionChanged(first=row, last=row).
- `UItemSelectionModel_Deselect_Row` emits selectionChanged(first=row, last=row).
- `UItemSelectionModel_Clear_Selection` emits selectionChanged(first=-1, last=-1).
- Test `t_utmodelview_selection_signals` covers select/deselect/clear signal emission and parameter values via a SIGNAL_TEST package with static counters shared with callbacks.

## Phase 15
- `currentChanged` signal added for `UItemSelectionModel` (v1.10.0).
- `UItemSelectionModel` signal: `currentChanged` (id 2, currentRow/currentColumn/previousRow/previousColumn).
- `UItemSelectionModel_Set_Current` saves previous row/column, returns early if unchanged, otherwise updates and emits currentChanged(currentRow, currentColumn, previousRow, previousColumn) conditionally (no re-emit when row/column are identical).
- Test `t_utmodelview_current_changed_signals` covers setCurrent signal emission and parameter values (first call previous=-1,-1; subsequent calls track previous; repeated same-values does not re-emit) via a SIGNAL_TEST package with static counters shared with callbacks.

## Phase 16
- `currentRowChanged` and `currentColumnChanged` signals added for `UItemSelectionModel` (v1.11.0).
- `UItemSelectionModel` signals: `currentRowChanged` (id 3, currentRow), `currentColumnChanged` (id 4, currentColumn).
- `UItemSelectionModel_Set_Current` saves previous row/column, returns early if unchanged, otherwise updates and emits: `currentRowChanged(currentRow)` when row changes, `currentColumnChanged(currentColumn)` when column changes, and `currentChanged(currentRow, currentColumn, previousRow, previousColumn)` (all conditional on actual change).
- Test `t_utmodelview_current_row_column_changed_signals` covers: both change on first call, no re-emit on identical values, row-only change emits currentRowChanged only, column-only change emits currentColumnChanged only — via a SIGNAL_TEST package with static counters shared with callbacks.

## Phase 17
- `toggleRow` added for `UItemSelectionModel` (v1.12.0).
- `UItemSelectionModel` procedure: `UItemSelectionModel_Toggle_Row(selection, row)` — toggles selection state of a row independently of selection mode. Emits selectionChanged(first=row, last=row) on every toggle.
- Implementation: if row is in SELECTED_ROWS → remove it (deselect); otherwise → add it (grow array if needed). Selection mode is ignored (unlike selectRow which clears others in single mode).
- Test `t_utmodelview_toggle_row` covers: toggle select (not→selected), toggle deselect (selected→not), multi-row toggle, re-add after removal — verifying both selection state (count/has) and selectionChanged signal emission via a SIGNAL_TEST package with static counters shared with callbacks.

## Phase 18
- `selectedIndexes` added for `UItemSelectionModel` (v1.13.0).
- `UItemSelectionModel` procedure: `UItemSelectionModel_Selected_Indexes(selection)` returns(pointer) — returns an allocated null-terminated array of UModelIndex* pointers, one per selected row. Returns NULL() when no rows are selected. Each UModelIndex has row set to the selected row, column 0, and internal NULL(). Caller frees each UModelIndex and the array.
- Implementation: iterate SELECTED_ROWS array, allocate a UMODELINDEX struct for each row, store pointers in a null-terminated array.
- Test `t_utmodelview_selected_indexes` covers: empty selection returns NULL(), selected rows return correct indexes with proper row values, clear selection returns NULL() again — verifying both index contents and proper memory management.

## Phase 19
- `selectAll` and `isRowSelected` added for `UItemSelectionModel` (v1.14.0).
- `UItemSelectionModel` procedure: `UItemSelectionModel_Select_All(selection)` — selects all rows in the model. Emits selectionChanged(first=0, last=count-1). In single selection mode, only the first row is selected (RCNT clamped to 1). Replaces the entire selection (clears existing, then adds all rows).
- `UItemSelectionModel` procedure: `UItemSelectionModel_Is_Row_Selected(selection, row)` returns(fixed bin(31)) — returns 1 if the given row is in the SELECTED_ROWS array, 0 otherwise. Returns 0 for null selection or null SELECTED_ROWS.
- `UItemSelectionModel_Select_All` determines model row count via UObject_Tag dispatch: UObj_Tag_StringListModel → UStringListModel_Row_Count, UObj_Tag_StandardItemModel → UStandardItemModel_Row_Count. Returns early if model is null, tag is unrecognized, or row count <= 0.
- Test `t_utmodelview_select_all` covers: isRowSelected for selected/unselected/out-of-range rows, selectAll from partial selection, selectAll from empty selection, single-mode selectAll (only row 0 selected) — verifying both selection state and proper memory management.

## Phase 20
- `selectRows` and `deselectRows` range selection added for `UItemSelectionModel` (v1.15.0).
- `UItemSelectionModel` procedure: `UItemSelectionModel_Select_Rows(selection, first, last)` — selects all rows from first to last inclusive. In single selection mode, clears the existing selection first and selects only the first row in the range. Emits selectionChanged(first=first, last=last).
- `UItemSelectionModel` procedure: `UItemSelectionModel_Deselect_Rows(selection, first, last)` — removes all rows from first to last inclusive from the selection. Emits selectionChanged(first=first, last=last).
- Implementation: validates first/last (swaps if inverted, clamps negative first to 0), grows the SELECTED_ROWS array if needed (capacity 4, doubling), compacts the array on deselect (removing rows in range, preserving order).
- Test `t_utmodelview_select_rows` covers: multi-mode selectRows (count, isRowSelected for in/out of range, signal firstRow/lastRow), multi-mode deselectRows (count, remaining rows), single-mode selectRows (only first row selected) — verifying both selection state and selectionChanged signal emission via a SIGNAL_TEST package with static counters shared with callbacks.

## Phase 21
- `setHeaderData` added for `UStringListModel` (v1.16.0), completing header data support started in v1.2.0.
- `UStringListModel` struct extended with `HORIZ_HEADERS`, `VERT_HEADERS`, `HORIZ_COUNT`, `VERT_COUNT` fields; `UStringListModel_New` initializes them, `UStringListModel_Delete` frees header arrays.
- `UItemSelectionModel` procedure: `UStringListModel_Set_Header_Data(model, section, orientation, text)` returns(fixed bin(31)) — sets header text for a section/orientation. Returns 1 on success, 0 on null model or negative section. Header arrays grow lazily on first call (capacity 4, doubling). Emits headerDataChanged(orientation, section, section).
- `UStringListModel_Header_Data` updated from stub (always returned '') to return stored header data, following the same bounds-checked pattern as UStandardItemModel_Header_Data.
- Test `t_utmodelview_header_data` extended to cover: string list model set/get header data for horizontal and vertical orientations, out-of-range section returns empty, headerDataChanged signal emission on UStringListModel with correct orientation/first/last parameters — via a SIGNAL_TEST package with static counters shared with callbacks.

## Phase 22
- View data modification added for list/table/tree views (v1.17.0).
- `UListView_Set_Data(view, row, text)` returns(fixed bin(31)) — sets data for a row through the view's model. Dispatches on model tag: UObj_Tag_StringListModel → UStringListModel_Set_Data(model, row, text); UObj_Tag_StandardItemModel → UStandardItemModel_Set_Data(model, row, 0, text). Returns 1 on success, 0 on null view/model, out-of-range row, or unrecognized model type.
- `UTableView_Set_Data(view, row, column, text)` returns(fixed bin(31)) — sets data for a cell through the view's model. Dispatches on model tag: UObj_Tag_StandardItemModel → UStandardItemModel_Set_Data(model, row, column, text). Returns 1 on success, 0 on null view/model, out-of-range row/column, or unrecognized model type.
- `UTreeView_Set_Data(view, row, text)` returns(fixed bin(31)) — sets data for a row through the view's model. Dispatches on model tag: UObj_Tag_StringListModel → UStringListModel_Set_Data(model, row, text); UObj_Tag_StandardItemModel → UStandardItemModel_Set_Data(model, row, 0, text). Returns 1 on success, 0 on null view/model, out-of-range row, or unrecognized model type.
- All three use FIND_VIEW to locate the view registration record, read VR.MODEL, then delegate to the model's setData which emits dataChanged. Views use UObject_Tag dispatch to support both string list and standard item models.
- Test `t_utmodelview_view_set_data` covers: list view setData on string list model (set/read back/unchanged row/out-of-range/null view), table view setData on standard item model (set/read back/unchanged cells/out-of-range row/column/null view), tree view setData on string list model (set/read back/unchanged row/out-of-range/null view) — verifying data flows through the view to the model and back.

## Phase 23
- View row insert/remove added for list/table/tree views (v1.18.0).
- `UListView_Insert_Row(view, row, text)` returns(fixed bin(31)) — inserts a row at position through the view's model. Dispatches on model tag: UObj_Tag_StringListModel → UStringListModel_Insert_Row(model, row, text); UObj_Tag_StandardItemModel → UStandardItemModel_Insert_Row(model, row). Returns 1 on success, 0 on null view/model, invalid row, or unrecognized model type. Emits rowsInserted via the model's insertRow.
- `UListView_Remove_Row(view, row)` returns(fixed bin(31)) — removes a row through the view's model. Dispatches on model tag: UObj_Tag_StringListModel → UStringListModel_Remove_Row(model, row); UObj_Tag_StandardItemModel → UStandardItemModel_Remove_Row(model, row). Returns 1 on success, 0 on failure. Emits rowsRemoved via the model's removeRow.
- `UTableView_Insert_Row(view, row)` returns(fixed bin(31)) — inserts a row of empty cells through the view's model. Only USTANDARDITEMMODEL → UStandardItemModel_Insert_Row(model, row).
- `UTableView_Remove_Row(view, row)` returns(fixed bin(31)) — removes a row from a table view. Only USTANDARDITEMMODEL → UStandardItemModel_Remove_Row(model, row).
- `UTreeView_Insert_Row(view, row, text)` returns(fixed bin(31)) — same dispatch as UListView_Insert_Row.
- `UTreeView_Remove_Row(view, row)` returns(fixed bin(31)) — same dispatch as UListView_Remove_Row.
- All six use FIND_VIEW to locate the view registration record, read VR.MODEL, then delegate to the model's insertRow/removeRow which emits rowsInserted/rowsRemoved. Views use UObject_Tag dispatch to support both string list and standard item models.
- Test `t_utmodelview_view_insert_remove` covers: list view insert/remove on string list model (insert/read back/shift/remove/count/out-of-range/null view), list view insert/remove on standard item model, table view insert/remove on standard item model, tree view insert/remove on string list model — verifying row insertion/removal flows through the view to the model and back.

## Phase 24
- View column insert/remove added for table views (v1.19.0).
- `UTableView_Insert_Column(view, column)` returns(fixed bin(31)) — inserts a column of empty cells at position through the view's model. Dispatches on model tag: UObj_Tag_StandardItemModel → UStandardItemModel_Insert_Column(model, column). Returns 1 on success, 0 on null view/model, invalid column, or unrecognized model type. Emits columnsInserted via the model's insertColumn.
- `UTableView_Remove_Column(view, column)` returns(fixed bin(31)) — removes a column through the view's model. Dispatches on model tag: UObj_Tag_StandardItemModel → UStandardItemModel_Remove_Column(model, column). Returns 1 on success, 0 on failure. Emits columnsRemoved via the model's removeColumn.
- Both use FIND_VIEW to locate the view registration record, read VR.MODEL, then delegate to the model's insertColumn/removeColumn which emits columnsInserted/columnsRemoved. Only standard item models support column operations.
- Test `t_utmodelview_view_insert_remove_column` covers: table view insertColumn/removeColumn on standard item model (insert/read back/shift/remove/count/column count/out-of-range/null view) — verifying column insertion/removal flows through the view to the model and back.

## Phase 25
- View header data added for list/table/tree views (v1.20.0).
- `UListView_Header_Data(view, section, orientation)` returns(char(*) varying) — returns header data for the given section and orientation through the view's model. Dispatches on model tag: UObj_Tag_StringListModel → UStringListModel_Header_Data(model, section, orientation); UObj_Tag_StandardItemModel → UStandardItemModel_Header_Data(model, section, orientation). Returns empty string on null view/model, out-of-range section, or unrecognized model type.
- `UListView_Set_Header_Data(view, section, orientation, text)` returns(fixed bin(31)) — sets header data for the given section and orientation through the view's model. Dispatches on model tag: UObj_Tag_StringListModel → UStringListModel_Set_Header_Data(model, section, orientation, text); UObj_Tag_StandardItemModel → UStandardItemModel_Set_Header_Data(model, section, orientation, text). Returns 1 on success, 0 on null view/model, negative section, or unrecognized model type. Emits headerDataChanged via the model's setHeaderData.
- `UTableView_Header_Data(view, section, orientation)` returns(char(*) varying) — same dispatch as UListView_Header_Data for table views.
- `UTableView_Set_Header_Data(view, section, orientation, text)` returns(fixed bin(31)) — same dispatch as UListView_Set_Header_Data for table views.
- `UTreeView_Header_Data(view, section, orientation)` returns(char(*) varying) — same dispatch as UListView_Header_Data for tree views.
- `UTreeView_Set_Header_Data(view, section, orientation, text)` returns(fixed bin(31)) — same dispatch as UListView_Set_Header_Data for tree views.
- All six use FIND_VIEW to locate the view registration record, read VR.MODEL, then delegate to the model's headerData/setHeaderData. Views use UObject_Tag dispatch to support both string list and standard item models.
- Test `t_utmodelview_view_header_data` covers: table view header data on standard item model (get empty/set/read back/overwrite/out-of-range/negative set/null view), list view header data on string list model (get empty/set/read back/out-of-range/negative set/null view), tree view header data on string list model (get empty/set/read back/out-of-range/negative set/null view) — verifying header data flows through the view to the model and back.

## Phase 26
- View data retrieval consistency (v1.21.0).
- `UListView_Data(view, row)` returns(char(*) varying) — returns data for a row through the view's model, delegating to `UStringListModel_Data(model, row)` or `UStandardItemModel_Data(model, row, 0)`. No longer directly accesses internal model fields (SL.ITEMS).
- `UTableView_Data(view, row, column)` returns(char(*) varying) — returns data for a cell through the view's model, delegating to `UStandardItemModel_Data(model, row, column)` or `UStringListModel_Data(model, row)` (only column 0). No longer directly accesses internal model fields (SM.ITEMS, SL.ITEMS2).
- `UTreeView_Data(view, row)` returns(char(*) varying) — returns data for a row through the view's model, delegating to `UStringListModel_Data(model, row)` or `UStandardItemModel_Data(model, row, 0)`. No longer directly accesses internal model fields (SL.ITEMS).
- All three use FIND_VIEW to locate the view registration record, read VR.MODEL, then delegate to the model's data() method. Views use UObject_Tag dispatch to support both string list and standard item models.
- Test `t_utmodelview_view_data` covers: list view data on string list model (model set/read back through view/original data/out-of-range/negative/null view), table view data on standard item model (model set/read back through view/original cells/out-of-range row/column/negative/null view), tree view data on string list model (model set/read back through view/original data/out-of-range/negative/null view) — verifying data flows through the view to the model's data() and back.

## Phase 27
- View current row/column retrieval consistency (v1.22.0).
- `UListView_Current_Row(view)` returns(fixed bin(31)) — returns the current row through the view's selection model, delegating to `UItemSelectionModel_Current_Row(VR.SELECTION)`. No longer reads the view's internal `VR.CURRENT_ROW` field directly. Returns -1 on null view or null selection model.
- `UTableView_Current_Row(view)` returns(fixed bin(31)) — same delegation pattern for table views.
- `UTableView_Current_Column(view)` returns(fixed bin(31)) — returns the current column through the view's selection model, delegating to `UItemSelectionModel_Current_Column(VR.SELECTION)`. Returns -1 on null view or null selection model.
- `UTreeView_Current_Row(view)` returns(fixed bin(31)) — same delegation pattern for tree views.
- All four use FIND_VIEW to locate the view registration record, check VR.SELECTION is non-null, then delegate to the selection model's current row/column getter. This ensures a single source of truth: setting current through the selection model directly (via UItemSelectionModel_Set_Current) is visible through the view's getter, and vice versa.
- Test `t_utmodelview_view_current` covers: list view set/read back/current default/out-of-range/cross-check/null view, table view set/read back current row+column/default/out-of-range/cross-check/null view, tree view set/read back/current default/out-of-range/cross-check/null view — verifying current row/column flows through the view's selection model and back.

## Phase 28
- View selection delegation added for list/table/tree views (v1.23.0).
- `UListView_Select_Row(view, row)` returns(fixed bin(31)) — adds a row to the view's selection through its selection model. Creates the selection model lazily if null. Returns 1 on success, 0 if the view is null. Emits selectionChanged via the selection model.
- `UListView_Deselect_Row(view, row)` returns(fixed bin(31)) — removes a row from the view's selection through its selection model. Returns 1 on success, 0 if the view is null or no selection model exists.
- `UListView_Clear_Selection(view)` returns void — clears all selected rows through the view's selection model. Creates the selection model lazily if null.
- `UListView_Select_All(view)` returns(fixed bin(31)) — selects all rows in the model through the view's selection model. Creates the selection model lazily if null. Returns 1 on success, 0 if the view is null.
- `UListView_Is_Row_Selected(view, row)` returns(fixed bin(31)) — returns 1 if the given row is in the view's selection, 0 otherwise. Returns 0 if the view is null or no selection model exists.
- `UListView_Selected_Count(view)` returns(fixed bin(31)) — returns the number of selected rows. Returns 0 if the view is null or no selection model exists.
- The same six procedures are added for UTABLEVIEW and UTREEVIEW, following the identical pattern.
- All use FIND_VIEW to locate the view registration record, then delegate to the corresponding UITEMSELECTIONMODEL_* procedure on VR.SELECTION. Selection-model-modifying operations (SELECT_ROW, DESELECT_ROW, CLEAR_SELECTION, SELECT_ALL) create the selection model lazily if null; query operations (IS_ROW_SELECTED, SELECTED_COUNT) return defaults if no selection model exists.
- Test `t_utmodelview_view_selection` covers: list/table/tree view select/deselect/clear/selectAll/isRowSelected/selectedCount on string list and standard item models, default state, cross-check (set via selection model directly → read via view getter), null view — verifying selection flows through the view's selection model and back.

## Phase 29
- View current row/column SET consistency (v1.24.0).
- `UListView_Set_Current_Row(view, row)` returns void — sets the current row through the view's selection model. No longer writes `VR.CURRENT_ROW` directly; instead clamps row to valid range [-1, rowCount-1] in a local variable, creates the selection model lazily if null, then delegates to `UItemSelectionModel_Set_Current(VR.SELECTION, cr, -1)`. Emits the view's `selectionChanged` signal with the clamped row.
- `UTableView_Set_Current_Cell(view, row, column)` returns void — sets the current cell through the view's selection model. No longer writes `VR.CURRENT_ROW`/`VR.CURRENT_COL` directly; instead clamps row and column to valid ranges in local variables, creates the selection model lazily if null, then delegates to `UItemSelectionModel_Set_Current(VR.SELECTION, cr, cx)`. Emits the view's `selectionChanged` signal with the clamped values.
- `UTreeView_Set_Current_Row(view, row)` returns void — same delegation pattern as `UListView_Set_Current_Row` for tree views.
- All three use FIND_VIEW to locate the view registration record, clamp out-of-range values to -1, create the selection model lazily if null, then delegate to `UItemSelectionModel_Set_Current` on VR.SELECTION. This makes the design consistent with Phase 27 (getters read from the selection model): all current row/column state now lives in the selection model, and the view setters forward to it rather than maintaining a redundant copy in VR.
- Test `t_utmodelview_view_set_current` covers: list/table/tree view set current row/cell through view setter then read back through view getter, out-of-range row/column clamps to -1, negative row clamps to -1, cross-check (set via selection model directly → read via view getter and vice versa), null view (setter is a no-op) — verifying current row/column flows through the view's selection model and back in both directions.

## Phase 30
- View selection model setter added for list/table/tree views (v1.25.0).
- `UListView_Set_Selection_Model(view, selectionModel)` returns(fixed bin(31)) — sets the view's selection model to a caller-provided `UItemSelectionModel*`. Returns 1 on success, 0 if the view is null. The view does not take ownership of the selection model; callers manage its lifetime. After setting, all view selection operations (select/deselect/clear/selectAll/isRowSelected/selectedCount) and current row/column operations (setCurrentRow/setCurrentCell) flow through the custom selection model.
- `UTableView_Set_Selection_Model(view, selectionModel)` returns(fixed bin(31)) — same pattern for table views.
- `UTreeView_Set_Selection_Model(view, selectionModel)` returns(fixed bin(31)) — same pattern for tree views.
- All three use FIND_VIEW to locate the view registration record, then assign VR.SELECTION = SELECTIONMODEL. No lazy creation; the caller is responsible for providing a non-null selection model if they want selection functionality. A null selectionModel is stored as-is; subsequent view operations that create the model lazily (e.g. setCurrentRow) will overwrite it.
- Test `t_utmodelview_set_selection_model` covers: list/table/tree view set selection model then read back through getter (pointer equality), null view returns 0, operations flow through the custom selection model (selectRow → isRowSelected/selectedCount on both view and custom model agree), cross-check between view and custom model — verifying the view delegates to the caller-provided selection model.

## Phase 31
- View signals proxy model signals added for list/table/tree views (v1.26.0).
- When a model is set on a view via `UListView_Set_Model`, `UTableView_Set_Model`, or `UTreeView_Set_Model`, the view connects to the model's change notification signals internally. When the model emits `dataChanged`, `rowsInserted`, `rowsRemoved`, or `modelReset` (and for table views with standard item models: `columnsInserted`, `columnsRemoved`, `headerDataChanged`), the view re-emits the corresponding view-level signal. Switching models disconnects from the old model's signals and connects to the new model's signals.
- `UListView_Sig_Data_Changed` (id 2, top/bottom/left/right), `UListView_Sig_Rows_Inserted` (id 3, first/last/parent), `UListView_Sig_Rows_Removed` (id 4, first/last/parent), `UListView_Sig_Model_Reset` (id 5, no params) added to UListView.
- `UTableView_Sig_Data_Changed` (id 2), `UTableView_Sig_Rows_Inserted` (id 3), `UTableView_Sig_Rows_Removed` (id 4), `UTableView_Sig_Model_Reset` (id 5), `UTableView_Sig_Columns_Inserted` (id 6), `UTableView_Sig_Columns_Removed` (id 7), `UTableView_Sig_Header_Data_Changed` (id 8, orientation/first/last) added to UTableView.
- `UTreeView_Sig_Data_Changed` (id 2), `UTreeView_Sig_Rows_Inserted` (id 3), `UTreeView_Sig_Rows_Removed` (id 4), `UTreeView_Sig_Model_Reset` (id 5) added to UTreeView.
- All three SET_MODEL procedures check the model tag via UObject_Tag dispatch to connect to the correct signal IDs (USTRINGLISTMODEL_* vs USTANDARDITEMMODEL_*).
- Test `t_utmodelview_view_signals` covers: list view signals (dataChanged via setData, rowsInserted via insertRow, rowsRemoved via removeRow, modelReset via model clear), table view signals (all list view signals plus columnsInserted via insertColumn, columnsRemoved via removeColumn, headerDataChanged via setHeaderData), tree view signals (same as list view) — verifying view signals fire when the underlying model emits them.

## Phase 32
- `USortFilterProxyModel` proxy model added between source models and views (v1.27.0).
- `USortFilterProxyModel` handle type added (tag 47, destructor `USortFilterProxyModel_Delete`, parentOwned: false). Wraps a source model (`UStringListModel` or `UStandardItemModel`) and presents a filtered subset of its rows.
- `USortFilterProxyModel_New()` returns(handle, nullable=true) — creates a proxy with no source model and no filter.
- `USortFilterProxyModel_Delete(model)` — deletes the proxy and its mapping state; the source model is not deleted.
- `USortFilterProxyModel_Set_Source_Model(model, sourceModel)` returns(fixed bin(31)) — sets the source model, connects to its change notification signals internally, rebuilds the row mapping, and emits modelReset. Returns 1 on success, 0 if the proxy is null. Switching sources disconnects from the old source.
- `USortFilterProxyModel_Source_Model(model)` returns(pointer) — returns the source model pointer, or NULL() if none set.
- `USortFilterProxyModel_Row_Count(model)` returns(fixed bin(31)) — returns the number of source rows matching the current filter.
- `USortFilterProxyModel_Column_Count(model)` returns(fixed bin(31)) — returns the source model's column count (1 for string list models).
- `USortFilterProxyModel_Data(model, row, column)` returns(char(*) varying) — returns data at proxy row/column by mapping the proxy row through the filter to a source row, then delegating to the source model's data().
- `USortFilterProxyModel_Set_Filter_Regexp(model, pattern)` — sets the filter substring pattern (empty matches all rows), rebuilds the mapping.
- `USortFilterProxyModel_Filter_Regexp(model)` returns(char(*) varying) — returns the current filter pattern.
- `USortFilterProxyModel_Invalidate(model)` — rebuilds the row mapping by re-evaluating every source row against the filter, emits modelReset.
- Filter matching is case-sensitive substring matching by default; `USort_Filter_Case_Sensitive` (0) and `USort_Filter_Case_Insensitive` (1) constants added.
- Signal proxying: when the source model emits `dataChanged`, `rowsInserted`, `rowsRemoved`, or `modelReset`, the proxy rebuilds its mapping and re-emits the corresponding proxy-level signal with proxy row indices mapped from source row indices.
- Test `t_utmodelview_sort_filter_proxy` covers: create/no source (row/column count 0), set string list source (row count, column count, data 1:1 mapping), filter rows by substring pattern, dataChanged/rowsInserted/rowsRemoved/modelReset signal proxying with correct parameter values, standard item model source (multi-column data), filter on standard item model column 0, invalidate and rebuild — verifying the proxy correctly filters and proxies model signals.

## Phase 33
- Sorting support added to `USortFilterProxyModel` (v1.28.0). The proxy model now reorders its mapped rows by source data at a configurable sort column, in addition to the existing filter.
- `USortFilterProxyModel_Set_Sort(model, column, order)` returns(fixed bin(31)) — sets the sort column and order. Column -1 disables sorting. Column >= 0 is validated against the source model's column count; out-of-range columns are a no-op. Rebuilds the mapping (filter + sort) and emits modelReset. Returns 1 on success, 0 if the proxy is null.
- `USortFilterProxyModel_Sort_Column(model)` returns(fixed bin(31)) — returns the sort column, or -1 if sorting is disabled. Returns -1 if the proxy is null.
- `USortFilterProxyModel_Sort_Order(model)` returns(fixed bin(31)) — returns the current sort order (`USort_Ascending` or `USort_Descending`). Returns `USort_Ascending` if the proxy is null.
- `USort_Ascending` (0) and `USort_Descending` (1) constants added.
- Proxy struct extended with `SORT_COLUMN` and `SORT_ORDER` fields; initialized to -1 and `USort_Ascending` respectively in `USortFilterProxyModel_New`.
- `PM_REBUILD` calls `PM_SORT_MAP` after building the filter map when `SORT_COLUMN >= 0`. Sort validation rejects out-of-range columns per source model type (string list: only column 0; standard item model: columns 0..columnCount-1).
- `PM_SORT_MAP` sorts the proxy→source row mapping array using insertion sort (consistent with Phase 11 model sorting), comparing source data at the sort column via `PM_SOURCE_DATA` helper (dispatches on model tag). Ascending swaps when left > right; descending swaps when left < right.
- Sorting and filtering compose: `SET_FILTER_REGEXP` followed by `SET_SORT` yields filtered-then-sorted rows.
- Test `t_utmodelview_sort_filter_proxy_sort` covers: default sort state (column -1, order ascending), sort string list ascending/descending, sort column out-of-range no-op (no modelReset, column stays -1), sort standard item model by column 0 and column 1, sort combined with filter, null proxy defaults, sort emits modelReset — verifying the proxy correctly sorts mapped rows and emits modelReset on sort changes.

## Phase 34
- Filter case sensitivity control added to `USortFilterProxyModel` (v1.29.0). The existing `USort_Filter_Case_Sensitive` (0) and `USort_Filter_Case_Insensitive` (1) constants (added in v1.27.0) are now used by new get/set procedures.
- `USortFilterProxyModel_Set_Filter_Case_Sensitivity(model, caseSensitivity)` returns(fixed bin(31)) — sets whether filter matching is case-sensitive (USort_Filter_Case_Sensitive=0) or case-insensitive (USort_Filter_Case_Insensitive=1). Rebuilds the row mapping (filter + sort) and emits modelReset. Returns 1 on success, 0 if the proxy is null.
- `USortFilterProxyModel_Filter_Case_Sensitivity(model)` returns(fixed bin(31)) — returns the current filter case sensitivity. Returns USort_Filter_Case_Sensitive if the proxy is null.
- Proxy struct already has `CASE_SENS` field; `USortFilterProxyModel_New` initializes it to `USort_Filter_Case_Sensitive`. `PM_REBUILD` passes `P.CASE_SENS` to `PM_MATCHES_FILTER` which uses `INDEX` (case-sensitive) or `TRANSLATE`+`INDEX` (case-insensitive).
- Case sensitivity and sorting compose: case-insensitive filter followed by ascending sort yields filtered-then-sorted rows.
- Test `t_utmodelview_sort_filter_proxy_case` covers: default case sensitivity (case-sensitive), case-sensitive filter matches lowercase rows only, case-insensitive filter matches mixed-case rows, case change emits modelReset, case-insensitive filter combined with ascending sort, null proxy defaults — verifying the proxy correctly toggles case-sensitive substring matching and composes with sorting.

## Phase 35
- Fixed the `EXPORTS` list in `utmodelview.pli` to cover all 130 spec procedures — 23 procedures were missing (implemented but not exported, so callers could not link against them): `UListView_Set_Data`, `UListView_Insert_Row`, `UListView_Remove_Row`, `UListView_Header_Data`, `UListView_Set_Header_Data`, `UListView_Set_Selection_Model`, `UTableView_Set_Data`, `UTableView_Insert_Row`, `UTableView_Remove_Row`, `UTableView_Insert_Column`, `UTableView_Remove_Column`, `UTableView_Header_Data`, `UTableView_Set_Header_Data`, `UTableView_Set_Selection_Model`, `UTreeView_Set_Data`, `UTreeView_Insert_Row`, `UTreeView_Remove_Row`, `UTreeView_Header_Data`, `UTreeView_Set_Header_Data`, `UTreeView_Set_Selection_Model`, `UItemSelectionModel_Selected_Indexes`, `UItemSelectionModel_Toggle_Row`.
- After the fix: spec procedures (130) == exported procedures (130), no extras. All verification gates pass (lint, drift, compile 29/29 ×5, lowercase, checksums).

## Phase 36
- Completed the `include/utpli.inc` umbrella include to cover all 9 modules (previously only utcore, utgui, utwidgets). Added ids+types includes for: utmodelview, utnetwork, utopengl, utprint, utsq, utxml. Now every module's generated constants and value-type templates are available to application code through the single umbrella include.
- All 9 modules are 100% spec-complete: every spec procedure implemented, exported, and tested (utcore 76, utgui 54, utwidgets 171, utmodelview 130, utnetwork 9, utxml 10, utsq 10, utopengl 5, utprint 8 — 473 total).
- All verification gates pass (lint 10 modules, generate 41 files, drift check, docs synced, lowercase, compile 29/29 ×5, checksums 104 files).

## Qt 5 expansion — Task 8 (model/view roles, indexes, match/move, selection, proxy)
- Added `UItemRole_*` (Display=0, Decoration=1, Edit=2, Tool_Tip=3, Check_State=10, User=32), `UItemFlag_*` (Selectable=1, Editable=2, Drag_Enabled=4, Drop_Enabled=8, Checkable=16, Enabled=32), and `UMatch_*` (Exact=1, Case_Insensitive=2, Wrap=4, Recursive=8) constants, and 28 procedures.
- Struct tail appends (never reorder existing fields; inline overlays and static `like` templates must match):
  - `UItemSelectionModel` (`UISEL_MV` template): appended `SELECTED_COLS pointer`, `SELECTED_COL_COUNT fixed bin(31)`, `SELECTED_COL_CAP fixed bin(31)`. Initialized in `UItemSelectionModel_New`, buffer freed in `UItemSelectionModel_Delete`, count zeroed in `UItemSelectionModel_Clear_Selection`.
  - `USortFilterProxyModel` (`UPROXY_MV` template): appended `FILTER_KEY_COLUMN fixed bin(31)` (default 0) and `SORT_ROLE fixed bin(31)` (default `UItemRole_Display`). `PM_REBUILD` filters standard item models on `FILTER_KEY_COLUMN` instead of hardcoded column 0.
- Per-cell role metadata side table (`MV_META_HEAD` linked list of `UMV_META` nodes: NEXT, MODEL, ROW, COL, CHECK_STATE, HAS_TIP, TIP `char(256) varying`, CACHE_STR `pointer`): keyed by `(model, row, col)` so `Set_Data_Role(Check_State/Tool_Tip)` and `Data_Role` work without changing `UMODELITEM`/`USTRINGLIST` cell layouts. `MV_CLEAR_META(model)` frees the model's nodes (and `UString_Delete`s each `CACHE_STR`) on model `Delete` and `Clear`. `UVariant_Delete` never touches `CACHE_STR`, so there is no double free.
- Variant lifetime rule: string-returning `Data_Role` wraps a cached per-cell `UString*` (`CACHE_STR`) via `UVariant_New_String` (which borrows the `UString*`). Callers must read/convert the returned `UVariant` (`UVariant_To_String`, `UVariant_To_Int`) or delete the `UVariant` before the next call touching the same cell's role metadata, which refreshes `CACHE_STR`. `Tool_Tip` returns `NULL()` when unset (and other unhandled roles like Decoration/User return `NULL()`), whereas Display/Edit on a valid empty cell returns a non-null empty-string variant.
- Flat-model index semantics: `UAbstractItemModel_Index` returns an owned `UMODELINDEX` (`INTERNAL = model`, `allocate`-d; caller frees via `UModelIndex_Delete`) with `NULL()` + `UError_Set(-3)` (`UErr_Invalid_Argument`) on out-of-range row/column. `UAbstractItemModel_Parent` always returns `NULL()` (models here are flat lists/tables). `Has_Children` treats `NULL()` or invalid index as the root query (`rowCount > 0`) and returns 0 for valid cell indexes. `Match` and the proxy `Map_*` validators accept `INTERNAL = NULL()` or `INTERNAL = model` (proxy for `Map_From_Source`) and reject cross-model non-null `INTERNAL` pointers.
- `Set_Strings` deep-copies non-null `UString*` list items into the string list model and emits `modelReset` once (prevalidates: null list or any null item returns 0 with no mutation/signal). `Strings` returns a `UList*` of newly allocated `UString*` items (caller deletes each item and the list). `Remove_All` emits `modelReset` once only when count > 0.
- `Move_Row` (`to_row` is the final destination index in `[0, rowCount-1]`): no-op (returns 0, no signal) when `from = to` or out of range; otherwise moves rows (whole rows across all columns for `UStandardItemModel`) and emits `modelReset` once.
- Selection column functions (`Select_Columns`, `Deselect_Columns`, `Is_Column_Selected`, `Selected_Rows`, `Selected_Columns`) maintain a sorted/unique or append-unique integer column array alongside row selection; `Select_Columns`/`Deselect_Columns` emit `selectionChanged` once; `Clear_Selection` clears both. `Selected_Rows`/`Selected_Columns(sel, buf, cap)` return the total count and copy up to `cap` ints into `buf`.
