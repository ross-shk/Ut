# GUI examples and Qt 6 C++ reference equivalents

Ut ships six main-window GUI examples. Each one has a standalone Qt 6 Widgets C++
equivalent in [`examples/qt_reference/`](../examples/qt_reference/) built with
MSVC `cl.exe` (no Qt-specific Ut code, no `moc` needed), and reference screenshots
captured from both implementations on Windows.

| Example | Window title | Demonstrates | Ut source | Qt 6 C++ source |
| --- | --- | --- | --- | --- |
| `hello` | `Hello Ut` | Minimal `UMainWindow` with a label central widget | [hello.pli](../examples/hello.pli) | [hello.cpp](../examples/qt_reference/hello.cpp) |
| `simple_gui` | `Simple Ut GUI` | Grid layout, push button signal, label update, auto-quit | [simple_gui.pli](../examples/simple_gui.pli) | [simple_gui.cpp](../examples/qt_reference/simple_gui.cpp) |
| `calculator` | `Calculator` | 16-button calculator with grid layout and integer arithmetic | [calculator.pli](../examples/calculator.pli) | [calculator.cpp](../examples/qt_reference/calculator.cpp) |
| `listview` | `List View Demo` | `UListView` with a `UStringListModel` and row selection | [listview.pli](../examples/listview.pli) | [listview.cpp](../examples/qt_reference/listview.cpp) |
| `tabs` | `Tab Demo` | `UTabWidget` with three pages and clickable tab headers | [tabs.pli](../examples/tabs.pli) | [tabs.cpp](../examples/qt_reference/tabs.cpp) |
| `ut_demo` | `Ut GUI Demo` | Line edit, buttons, checkboxes, combo box, slider, status bar | [ut_demo.pli](../examples/ut_demo.pli) | [ut_demo.cpp](../examples/qt_reference/ut_demo.cpp) |

Ut renders its controls in software into one native PAL window; they are not
native child HWNDs. Native window execution on Windows is verified with
[`tools/check_win_gui.py`](../tools/check_win_gui.py) and the screenshots below.
macOS, Wayland, and X11 native runs are still unverified (see the
[capability matrix](capabilities.md)).

## Side-by-side screenshots

All screenshots are unedited window captures taken on Windows at 150% display
scaling. `*_after.png` images are captured after interaction:

- `simple_gui`: click `Click Me` (Ut receives posted `WM_LBUTTONDOWN`/`WM_LBUTTONUP`).
- `calculator`: click `7`, `+`, `5`, `=` to compute `12`.
- `listview`: click row 4 (`Epsilon`).
- `tabs`: click the `Page 2` header.
- `ut_demo`: toggle `Shout (uppercase)` and refresh (Ut also clicks `Say hello`).

### hello

| Qt 6 C++ reference | Ut |
| --- | --- |
| ![Qt hello](screenshots/qt-reference/hello.png) | ![Ut hello](screenshots/ut-fixed/hello.png) |

### simple_gui

| State | Qt 6 C++ reference | Ut |
| --- | --- | --- |
| Initial | ![Qt simple_gui](screenshots/qt-reference/simple_gui.png) | ![Ut simple_gui](screenshots/ut-fixed/simple_gui.png) |
| After clicking `Click Me` | ![Qt simple_gui after](screenshots/qt-reference/simple_gui_after.png) | ![Ut simple_gui after](screenshots/ut-fixed/simple_gui_after.png) |

`simple_gui` exits on its own after about five seconds and prints
`pass simple_gui` (required by the native CI check).

### calculator

| State | Qt 6 C++ reference | Ut |
| --- | --- | --- |
| Initial | ![Qt calculator](screenshots/qt-reference/calculator.png) | ![Ut calculator](screenshots/ut-fixed/calculator.png) |
| After `7 + 5 =` | ![Qt calculator after](screenshots/qt-reference/calculator_after.png) | ![Ut calculator after](screenshots/ut-fixed/calculator_after.png) |

### listview

| State | Qt 6 C++ reference | Ut |
| --- | --- | --- |
| Initial (row 2 `Gamma` selected) | ![Qt listview](screenshots/qt-reference/listview.png) | ![Ut listview](screenshots/ut-fixed/listview.png) |
| After selecting `Epsilon` | ![Qt listview after](screenshots/qt-reference/listview_after.png) | ![Ut listview after](screenshots/ut-fixed/listview_after.png) |

### tabs

| State | Qt 6 C++ reference | Ut |
| --- | --- | --- |
| Initial (`Page 1`) | ![Qt tabs](screenshots/qt-reference/tabs.png) | ![Ut tabs](screenshots/ut-fixed/tabs.png) |
| After switching to `Page 2` | ![Qt tabs after](screenshots/qt-reference/tabs_after.png) | ![Ut tabs after](screenshots/ut-fixed/tabs_after.png) |

### ut_demo

| State | Qt 6 C++ reference | Ut |
| --- | --- | --- |
| Initial | ![Qt ut_demo](screenshots/qt-reference/ut_demo.png) | ![Ut ut_demo](screenshots/ut-fixed/ut_demo.png) |
| After interaction | ![Qt ut_demo after](screenshots/qt-reference/ut_demo_after.png) | ![Ut ut_demo after](screenshots/ut-fixed/ut_demo_after.png) |

## Building and running on Windows

With `PLI_BIN` set to `pli.exe` and MinGW-w64 `gcc` on `PATH`, `tools/build.py`
compiles the examples for the native `win` backend into `build/examples/`:

```powershell
$env:PLI_BIN = "C:\path\to\pli.exe"
python tools/build.py --target host --backend win --config debug --examples
.\build\examples\ut_demo.exe
```

Or build one example against a prebuilt `lib\win\libutall_win.a` archive as shown
in [README](../README.md):

```powershell
pli examples\hello.pli -o hello.exe `
  .\lib\win\libutall_win.a -L .\lib\win -luser32 -lgdi32 -lsqlite3 -lws2_32
.\hello.exe
```

Close a window with the close button (or `WM_CLOSE`) to exit cleanly. On a
normal exit:

- `hello`, `listview`, `tabs`, and `calculator` print a `...: ... complete` or
  `hello: window shown and closed` message and return exit code 0.
- `ut_demo` prints `PASS ut_demo` and returns exit code 0.

Do not pass `libutall_win.a` built before these fixes: it lacks the layout,
central-widget, container, tab-widget, and list-view corrections described
below. Rebuild it with `tools/package_windows.py` (which runs
`build.build_objects("win", "release")` and archives the release objects).

## Building and running the Qt C++ references

The C++ sources use standard Qt 6 Widgets classes and `QObject::connect` lambdas,
so they compile directly with MSVC `cl.exe` without running `moc`. Given a Qt 6
MSVC 64-bit installation prefix such as `build/qt-ref/qt`:

```bat
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat"
set QTDIR=C:\Users\Nick\Development\Ut\build\qt-ref\qt
cl /nologo /MD /std:c++17 /Zc:__cplusplus /permissive- /EHsc /utf-8 ^
  /I"%QTDIR%\include" /I"%QTDIR%\include\QtCore" ^
  /I"%QTDIR%\include\QtGui" /I"%QTDIR%\include\QtWidgets" ^
  examples\qt_reference\hello.cpp ^
  /link "%QTDIR%\lib\Qt6Core.lib" "%QTDIR%\lib\Qt6Gui.lib" ^
        "%QTDIR%\lib\Qt6Widgets.lib" "%QTDIR%\lib\Qt6EntryPoint.lib" shell32.lib
set PATH=%QTDIR%\bin;%PATH%
set QT_QPA_PLATFORM_PLUGIN_PATH=%QTDIR%\plugins\platforms
hello.exe
```

Pass `--after` to a Qt reference executable to apply its sample post-interaction
state via a `QTimer::singleShot` (for example `calculator.exe --after` displays
`12`). The script [`tools/capture_gui_examples.py`](../tools/capture_gui_examples.py)
automates compiling both sets, capturing screenshots with matching per-window
DPI awareness, driving Ut interactions with real window messages, and checking
clean exit codes:

```bash
PLI_BIN=/path/to/pli.exe CC=/path/to/gcc.exe \
  python tools/capture_gui_examples.py --qt-dir /path/to/qt6-msvc
```

## Library bugs fixed so these examples work

The examples originally failed for several independent library-level reasons,
not just example code:

- Same-parent reparenting in `UObject_Set_Parent` (`src/utcore/uobject.pli`)
  unlinked `next_sibling` before comparing parents, orphaning sibling widgets
  from the child list. Setting a child created on the window as the main-window
  central widget dropped sibling controls from painting and lifetime cleanup.
- `UMainWindow_Set_Central_Widget` did not reparent or size the central widget
  to the window client area; central widgets stayed at size 0 (or overlapped
  other children). It now reparents, shows, and fits the central widget above
  the main-window status strip on set, show, and paint.
- `UWidget_Delete` emitted signal `1` (`Clicked` on buttons, `Current_Changed`
  on tab widgets) on every widget deletion and did not disconnect signals or
  clean layout registrations. Deleting a window could therefore invoke stale
  button/tab callbacks, and deleting an activated layout left a dangling
  layout pointer in the root-layout registry.
- Layout items added to a layout were not parented to the layout's owner widget
  (`UGridlayout_Add_Widget`/`ULayout_Add_Widget`), so children could be missing
  from the widget paint tree. They now reparent to the layout's parent widget.
- Container widgets (`UFrame`, `UGroupBox`, `UTabWidget`, `USplitter`,
  `UScrollArea`) used a private struct layout incompatible with base widget
  fields (overwriting `visible` and child links). They now use the common
  widget allocation and extra-state side table.
- `UTabWidget` did not position pages below the tab bar, switch page visibility
  on tab change, or paint tab headers. It now lays out pages below a 28-pixel
  header strip, shows only the current page, paints tab headers, and switches
  pages on header mouse clicks.
- `UListView` had no main-window size hint, row painting, or row-click handling
  in `uwidget.pli`. It now reports a default size, draws rows and the selection
  highlight, and updates the current row on mouse press.
- `UWidget_Show` on a top-level widget did not register the paint handler (only
  `UMainWindow_Show` did).
- In `examples/ut_demo.pli` cleanup, `ULayout_Delete` was briefly called twice
  on the same layout, causing heap corruption (`STATUS_HEAP_CORRUPTION`) on
  close; it is now called once. `examples/calculator.pli` also had a 2-argument
  `SUBSTR` call, which this compiler rejects; it now uses the 3-argument form.

Regression tests covering these fixes live in
[`tests/t_utwidgets_close_no_signals.pli`](../tests/t_utwidgets_close_no_signals.pli),
[`tests/t_utwidgets_tabwidget_pages.pli`](../tests/t_utwidgets_tabwidget_pages.pli),
and [`tests/t_utmodelview_listview_gui.pli`](../tests/t_utmodelview_listview_gui.pli).
Type tags in `specs/utmodelview.json` were also moved to 60–67 so
`UObj_Tag_ListView` (63) no longer collides with `UObj_Tag_Slider` (43), which
previously made `UListView` behave like a slider in widget tag dispatch.
