# Ut: PL/I UI Toolkit — Implementation Plan

## Goal

A lean, Qt v3–style procedural UI library written in PL/I, wrapping low-level desktop APIs directly (Wayland on Linux, Cocoa on macOS, WinAPI on Windows, POSIX). No C++ backend/shim, no virtual functions, no moc. Toolkit semantics retained at API level only; features absent from latest Qt (Qt 6) are excluded.

## Qt → Ut naming map

This project was renamed from **Qt-PLI** to **Ut**. All `Q`-prefixed identifiers, module names,
file names, and tool names became `U`-prefixed. When reading Qt documentation or older drafts,
apply this mapping:

| Old (Qt) | New (Ut) | Examples |
|---|---|---|
| Product name | Ut | Qt-PLI → Ut |
| API prefix | U | `QWIDGET_SHOW` → `UWIDGET_SHOW`, `QLABEL_SET_TEXT` → `ULABEL_SET_TEXT` |
| Handle types | U | `QObject` → `UObject`, `QWidget` → `UWidget`, `QString` → `UString` |
| Module/package | ut | `qtcore` → `utcore`, `qtgui` → `utgui`, `qtwidgets` → `utwidgets` |
| Meta-package | ut-all | `qt-all` → `ut-all` |
| Generator tool | utpligen | `qtpligen` → `utpligen` |
| Slot pool package | UTSLOTS | `QTSLOTS` → `UTSLOTS`, `QSLOT_*` → `USLOT_*` |
| Error codes | UERR_* | `QERR_NONE` → `UERR_NONE`, `QERR_OUT_OF_MEMORY` → `UERR_OUT_OF_MEMORY` |
| Type tags | UOBJ_TAG_* | `QOBJ_TAG_OBJECT` → `UOBJ_TAG_OBJECT` |
| Events | UEVENT_* | `QEVENT_PAINT` → `UEVENT_PAINT`, `QEVENT_QUIT` → `UEVENT_QUIT` |
| Memory counters | UMEM_* | `QMEM_LIVE_OBJECTS` → `UMEM_LIVE_OBJECTS` |
| Signal constants | U*_SIG_* | `QPUSHBUTTON_SIG_CLICKED` → `UPUSHBUTTON_SIG_CLICKED` |
| Source files | u*.pli | `qobject.pli` → `uobject.pli`, `qwidget.pli` → `uwidget.pli` |
| Generated files | gen_ut* | `gen_qtcore_ids.inc` → `gen_utcore_ids.inc`, `gen_qtslots.pli` → `gen_utslots.pli` |
| Include files | ut*.inc | `qtpli.inc` → `utpli.inc` |
| Test files | t_ut* | `t_qtcore_qobject_new` → `t_utcore_uobject_new` |
| Preprocessor | utmoc | `qtmoc` → `utmoc` |

**Qt class names in exclusion/scope lists** (e.g., `QCanvas`, `QWorkspace`, `QNetworkAccessManager`)
are also written with the `U` prefix in Ut docs (e.g., `UCanvas`, `UWorkspace`) to maintain
consistency, even though they refer to Qt features Ut does not implement.

**Qt framework references** (Qt 3, Qt 6, Qt Core, Qt GUI, etc.) and **Qt module names**
(Qt Widgets, Qt Network, etc.) remain unchanged — they refer to the actual Qt project.

## Constraints & source of truth

- **PL/I syntax/semantics**: `pl_i_zos_6_2_language_reference.txt` (Enterprise PL/I for z/OS 6.2) is the source of truth. Use reference-conformant PL/I only — no workarounds. If the compiler rejects correct code, file a compiler bug rather than altering source.
- **Target compiler**: desktop-capable PL/I compiler (local `pli-llvm` project). Targets: Linux/macOS/Windows. Pure z/OS deployment out of scope for v1.
- **Qt base**: Qt v3 design; only features present in Qt 6 are included (see `docs/qt6-modules.md` for the Qt 6 module list).
- **Architecture**: flat procedural API (`UWIDGET_SHOW`, `ULABEL_SETTEXT`, …) over opaque `POINTER` handles; Platform Abstraction Layer (PAL) via `EXTERNAL ENTRY` bindings; no vtables, no templates, no inheritance in data; events via registered `ENTRY` callbacks; memory via `ALLOCATE`/`FREE`/`BASED`/`POINTER`.

## Native PL/I features (do not reimplement)

Use PL/I built-ins instead of reimplementing toolkit equivalents: `ON`-blocks for error handling; `ALLOCATE`/`FREE`/`AREA`/`HEAP` for memory; native `CHARACTER`/`VARYING` strings + `SUBSTR`/`INDEX`/`LENGTH`/`TRIM`/`TRANSLATE`/`VERIFY`/`REPEAT`/`COPY`; `CONVERSION`/`CHAR`/`FIXED`/`FLOAT`/`DECIMAL`/`HEX`/`UNSPEC` for conversion; `GET`/`PUT`/`READ`/`WRITE`/`OPEN`/`CLOSE` for I/O; `TASK`/`EVENT`/`WAIT`/`POST` for concurrency; `%DECLARE`/`%IF`/`%DO`/`%REPLACE`/`%INCLUDE` for metaprogramming; `%SIZE`/`%OFFSET`/`%LENGTH`/`%SUBSTR` for introspection.

Planned modern builtins to call rather than reimplement: `SHA2DIGEST256`, `UUID4`, `ADDDAYS`, `DAYSDIFF`, `ISLEAP`, `LASTDAY`, `WEEKDAY`, `HEXENCODE`, `HEXENCODE8`, `MEMUVALID8` (see pli-llvm modern-features plan; JSON typed structures deferred to Wave 2).

Only reimplement what PL/I lacks: GUI, windowing, 2D rasterization, layout algorithms, platform event loop.

## Submodules (separately downloadable)

| Submodule | Contents | Depends on |
|---|---|---|
| `utcore` | UObject, signals/slots, strings, variants, containers, timers, events, app/event loop | (none) |
| `utgui` | geometry, colors, fonts, painting, images | utcore |
| `utwidgets` | UWidget + controls, layouts, dialogs, menus | utcore, utgui |
| `utmodelview` | basic item models + views (list/table) | utcore, utwidgets |
| `utnetwork` | sockets, HTTP get | utcore |
| `utsq` | database query | utcore |
| `utxml` | DOM parse | utcore |
| `utopengl` | basic GL context helper | utcore, utgui, utwidgets |
| `utprint` | printing support | utcore, utgui |

Meta-package `ut-all` pulls everything; `manifest.json` per submodule; dependency resolution at install; circular deps forbidden.

## Lean scope: dropped/deferred

Dropped for v1 (rarely used toolkit features): `UWhatsThis`, advanced `UToolTip`, `UDockWidget`/`UMainWindow` docking, `UMdiArea`/MDI (tabbed interfaces instead), `UWizard`, `UCalendarWidget`, advanced `UFontDialog`/`UColorDialog`, `UFileSystemModel`, `USortFilterProxyModel`, `UGraphicsView`/Scene/Items, `UOpenGLWidget` beyond basic context helper, `UStateMachine`/`UScxml`, `UWebEngine`/WebView, `UPrinter`/print preview, `USessionManager`, advanced clipboard/drag-drop, accessibility (UAccessible), i18n/`UTranslator`, style sheets (USS), advanced `UCompleter`/`UValidator`.

Core retained: application, events, geometry, painting, basic widgets, layouts, menus/actions, basic dialogs, timers, basic model/view (list/table), networking (HTTP get), SQL (query), XML (DOM parse), containers, strings.

Excluded Qt 3 features absent in Qt 6: `UCanvas`, `UWorkspace`, `UMultiLineEdit`, `UIconSet`, `UPtrList`/`UPtrVector`/`UDict` family, old `SIGNAL`/`SLOT` macros, `UStyle` v1, `UTextCodec` legacy, `USocket`.

## Module layout

```
src/
  utcore/
    uobject.pli ustring.pli uvariant.pli upoint.pli usize.pli urect.pli
    utimer.pli uevent.pli containers.pli uapplication.pli
  utgui/
    uwidget.pli upainter.pli ucolor.pli ufont.pli
  utwidgets/
    upushbutton.pli ulabel.pli ulineedit.pli umainwindow.pli umenubar.pli
    utoolbar.pli ustatusbar.pli udialog.pli umessagebox.pli ulayout.pli
    uboxlayout.pli ugridlayout.pli
  utmodelview/ utnetwork/ utsq/ utxml/ utopengl/ utprint/ (implemented in v1.0)
  platform/
    pal.pli wayland.pli winapi.pli cocoa.pli raster.pli text.pli
  tests/
    t_*.pli
specs/
  utcore.json utwidgets.json … (+ spec.schema.json)
tools/
  utpligen (spec -> PL/I boilerplate generator)
ci/
  check_spec.sh
```

## Phases

**Phase 0 — Toolchain & Platform Bindings**: desktop PL/I compiler + SDKs (Wayland/Cocoa/WinAPI/POSIX); PAL `EXTERNAL ENTRY` bindings; utcore spec + generator before utcore code.
**Phase 1 — Core Object Model**: opaque handles, type tags, parent/children, properties, `CONNECT`/`DISCONNECT`/`EMIT`, event loop.
**Phase 2 — Geometry & Painting**: UPoint/USize/URect/UColor/UFont/UPen/UBrush/UPixmap/UImage; UPainter over PAL.
**Phase 3 — Widgets**: UWidget base + ULabel/UPushButton/UCheckBox/URadioButton/ULineEdit/UTextEdit/UComboBox/USpinBox/USlider/UProgressBar; UFrame/UGroupBox/UTabWidget/USplitter/UScrollArea; UMainWindow/UDialog/UMessageBox/UFileDialog.
**Phase 4 — Layouts**: UBoxLayout/UGridLayout/UFormLayout.
**Phase 5 — Application/Menus/Actions**: UAction/UMenu/UMenuBar/UToolBar/UStatusBar.
**Phase 6 — Model/View**: basic models + list/table views.
**Phase 7 — Network/SQL/XML**: sockets/WinSock, HTTP get, SQL query, DOM parse.
**Phase 8 — Testing & Docs**: unit tests printing PASS, examples (hello world, calculator, tabbed interface), generated API reference.

## AI-first / self-implementing workstream

- `specs/<submodule>.json` is the source of truth for each public API (procedures, signatures, signals, properties, semantics).
- `tools/utpligen` generates registration/dispatch boilerplate from spec; committed boilerplate must match generator output (CI diff-check).
- `ci/check_spec.sh` validates spec vs `spec.schema.json` and regenerates/diffs boilerplate + docs; fails CI on drift.
- Every public procedure has a self-checking test (`tests/t_*.pli` printing PASS).
- v1: generator/checker in an external scripting language (Python/shell). v2: rewrite generator in PL/I using utcore (self-hosting); PL/I build driver candidate.

## Validation

- CI: `check_spec.sh` clean (no drift), all `tests/t_*.pli` compile and print PASS, specs validate against schema, regenerated docs match committed docs.
- Adding a widget: edit spec → run generator → implement hand-written body → add test. No manual boilerplate.

## Open question (resolved: v1 external tooling)

Generator/CI tooling language: external scripting language for v1 (recommended, no bootstrap chicken-and-egg); PL/I self-hosting deferred to v2.
