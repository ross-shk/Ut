# Ut — Qt 3–style procedural API in PL/I

Ut is a Qt 3–inspired application framework whose object, widget, layout, painting,
and model logic is implemented in PL/I. It has no C++, `moc`, Qt dependency, or Qt
ABI; a minimal C/Objective-C platform abstraction shim handles native OS integration.

## Current status

The [capability matrix](docs/capabilities.md) is the source of truth for implementation
and runtime readiness. Source presence and syntax checks do not prove native GUI
behavior. In particular, HTTP/TLS, OpenGL, and printing remain experimental, and the
matrix records the current model/view headless failure and native runtime gaps.

The v1.0 entry in `docs/release.md` is a historical snapshot, not a claim that every
module or backend is currently release-ready.

## Modules

| Module | Purpose |
|---|---|
| `utcore` | Objects, strings, lists, maps, vectors, variants, timers, application event loop |
| `utgui` | 2D painting: brushes, colors, fonts, images, painter, pens, text metrics |
| `utwidgets` | Widgets: windows, buttons, labels, layouts, dialogs, menus, message boxes |
| `utmodelview` | List/table/tree views, item and selection models, sort/filter proxy |
| `utnetwork` | Experimental HTTP client (`UNetworkAccessManager`) and TCP sockets |
| `utsq` | Experimental SQL databases and queries |
| `utxml` | XML document parsing and element traversal |
| `utopengl` | Experimental OpenGL widget and context |
| `utprint` | Experimental printer abstraction |
| `pal` | PL/I platform API plus the native C/Objective-C OS shim |

## Quick start

### Prerequisites

- The `pli` compiler. Set `PLI_BIN` to its executable or add it to `PATH`.
- macOS: Xcode Command Line Tools for the Cocoa backend.
- Linux: Wayland or X11 development headers.
- Windows: MinGW-w64 (`x86_64-w64-mingw32-gcc`) for the Win32 C shim. The Win32
  backend links `-luser32 -lgdi32`.

Run the commands below from the repository root.

### Build and run the examples

On macOS, choose the Cocoa backend. For a display-independent build on any supported
Unix-like host, choose headless:

```bash
export PLI_BIN=/path/to/pli

python3 tools/build.py --backend cocoa --examples
# Or, with no display required:
python3 tools/build.py --backend headless --examples
```

On Windows, use PowerShell:

```powershell
# Optional when pli is already on PATH.
$env:PLI_BIN = "$env:USERPROFILE\pli\pli.exe"

python tools/build.py --backend win32 --examples
```

`--examples` compiles and runs all nine programs in `examples/`. Executables are
written to `build/examples/`; backend objects are kept in `build/obj/<backend>-debug/`.
Win32 GUI examples open native windows and exit automatically. `simple_gui` and
`xt_demo` remain visible for about 5 and 8 seconds, respectively.

Run one example directly:

```bash
# headless / macOS / Linux
./build/examples/simple_gui
```

```powershell
# Windows (native Win32 GUI)
.\build\examples\simple_gui.exe
```

### Test and validate

```bash
# Headless runtime suite
python3 tools/run_tests.py --backend headless

# Full CI gate and spec-only subset
./ci/check.sh
./ci/check_spec.sh
```

### Build a single example manually

Build the backend objects first. On macOS, with `pli` on `PATH`:

```bash
export PLI_INCLUDE_PATH=include

pli examples/hello.pli \
  build/obj/cocoa-debug/*.o build/obj/cocoa-debug/libpal_cocoa.dylib \
  -o build/examples/hello
./build/examples/hello
```

On Windows, build the objects with `python tools/build.py --backend win32`, set
`PLI_BIN` as shown above, and then run:

```powershell
$env:PLI_INCLUDE_PATH = (Resolve-Path "include").Path

# Adjust these MinGW library paths for your installation.
$libdir1 = "C:/ProgramData/chocolatey/lib/mingw/tools/install/mingw64/opt/lib"
$libdir2 = "C:/ProgramData/chocolatey/lib/mingw/tools/install/mingw64/x86_64-w64-mingw32/lib"

# Link every PL/I object plus the native C shim objects.
$objects = @(
  Get-ChildItem -Filter "*.obj" -Path "build\obj\win32-debug"
  Get-ChildItem -Filter "*shim.o" -Path "build\obj\win32-debug"
) | ForEach-Object { $_.FullName }

& $env:PLI_BIN examples\hello.pli @objects `
  -L $libdir1 -L $libdir2 -lsqlite3 -lws2_32 -luser32 -lgdi32 `
  -o build\examples\hello.exe
.\build\examples\hello.exe
```

## Writing a program

Every Ut program follows the same pattern:

1. Include the generated ID and API headers for each module, such as
   `%xinclude gen_utcore_ids;` and `%xinclude gen_utcore_api;`.
2. Create objects with `UType_New()` constructors and check nullable results for
   `null()`.
3. Operate on objects with `UType_Method()` procedures.
4. Release owned objects with their `UType_Delete()` procedures.

### Minimal console program

```pli
/* minimal console program using utcore only. */
minimal: procedure options(main);
  %xinclude gen_utcore_ids;
  %xinclude gen_utcore_api;

  dcl obj pointer;

  on error begin; put skip list('fail minimal'); stop; end;

  obj = UObject_New(null());
  if obj = null() then do; put skip list('fail UObject_New'); stop; end;

  put skip list('uobject tag:', UObject_Tag(obj));

  call UObject_Delete(obj);
  put skip list('pass minimal');
end minimal;
```

### GUI program

This example creates a window, layout, label, and button:

<!-- ut-example-source: examples/simple_gui.pli -->
```pli
/* examples/simple_gui.pli — window with layout, label, and button. */
simple_gui: procedure options(main);
  %xinclude gen_utcore_ids;
  %xinclude gen_utcore_api;
  %xinclude gen_utwidgets_ids;
  %xinclude gen_utwidgets_api;

  dcl app pointer;
  dcl w pointer;
  dcl bl pointer;
  dcl l pointer;
  dcl b pointer;
  dcl i fixed bin(31);

  on error begin; put skip list('fail simple_gui'); stop; end;

  app = UApplication_New();
  if app = null() then do; put skip list('fail app'); stop; end;

  w = UMainWindow_New();
  if w = null() then do; put skip list('fail window'); stop; end;
  call UMainWindow_Set_Window_Title(w, 'Simple Ut GUI');

  bl = UBoxlayout_New(w);
  if bl = null() then do; put skip list('fail layout'); stop; end;

  l = ULabel_New(w);
  if l = null() then do; put skip list('fail label'); stop; end;
  call ULabel_Set_Text(l, 'Click the button below');
  call ULayout_Add_Widget(bl, l, 0);

  b = UPushButton_New(w);
  if b = null() then do; put skip list('fail button'); stop; end;
  call UPushButton_Set_Text(b, 'Click Me');
  call ULayout_Add_Widget(bl, b, 0);

  call ULayout_Activate(bl);
  call UMainWindow_Set_Central_Widget(w, l);
  call UWidget_Set_Geometry(w, 100, 100, 400, 300);
  call UMainWindow_Show(w);

  put skip list('simple_gui running (window shows for 5 seconds)');
  do i = 1 to 50;
    call UApplication_Process_Events(app, 100);
  end;
  call UApplication_Quit(app);
  if UApplication_Exec(app) ^= 0 then do;
    put skip list('fail exec'); stop;
  end;
  call UMainWindow_Delete(w);
  call UApplication_Delete(app);
  put skip list('pass simple_gui');
end simple_gui;
```

### SQL

```pli
/* open a database and run a query. */
sql_demo: procedure options(main);
  %xinclude gen_utsq_ids;
  %xinclude gen_utsq_api;

  dcl db pointer;
  dcl qry pointer;

  on error begin; put skip list('fail sql_demo'); stop; end;

  db = USqlDatabase_Open('mydb.sqlite');
  if db = null() then do; put skip list('fail open'); stop; end;

  qry = USqlQuery_New(db);
  if qry = null() then do; put skip list('fail query'); stop; end;

  if USqlQuery_Exec(qry, 'select name from users') ^= 1 then do;
    put skip list('fail exec');
  end;

  do while (USqlQuery_Next(qry) = 1);
    put skip list('row:', USqlQuery_Column_Text(qry, 0));
  end;

  call USqlQuery_Delete(qry);
  call USqlDatabase_Close(db);
  put skip list('pass sql_demo');
end sql_demo;
```

### XML

```pli
/* parse an XML document and walk elements. */
xml_demo: procedure options(main);
  %xinclude gen_utxml_ids;
  %xinclude gen_utxml_api;

  dcl doc pointer;
  dcl root pointer;
  dcl el pointer;
  dcl count fixed bin(31);

  on error begin; put skip list('fail xml_demo'); stop; end;

  doc = UXmlDocument_Parse('<root><item id="1">one</item><item id="2">two</item></root>');
  if doc = null() then do; put skip list('fail parse'); stop; end;

  root = UXmlDocument_Root_Element(doc);
  put skip list('root:', UXmlElement_Name(root));

  count = UXmlElement_Child_Count(root);
  put skip list('children:', count);

  el = UXmlElement_First_Child(root);
  do while (el ^= null());
    put skip list('  child:', UXmlElement_Name(el), 'attr id=', UXmlElement_Attribute(el, 'id'));
    el = UXmlElement_Next_Sibling(el);
  end;

  call UXmlDocument_Delete(doc);
  put skip list('pass xml_demo');
end xml_demo;
```

### Painting

```pli
/* draw on an image and save as PPM. */
paint_demo: procedure options(main);
  %xinclude gen_utgui_ids;
  %xinclude gen_utgui_api;

  dcl img pointer;
  dcl painter pointer;
  dcl pen pointer;
  dcl color fixed bin(31);

  on error begin; put skip list('fail paint_demo'); stop; end;

  img = UImage_New(200, 100);
  if img = null() then do; put skip list('fail image'); stop; end;

  painter = UPainter_Begin(img);
  color = UColor_Rgb(255, 0, 0);
  pen = UPen_New(color, 2);
  call UPainter_Set_Pen(painter, pen);
  call UPainter_Draw_Line(painter, 10, 10, 190, 90);
  call UPainter_End(painter);

  if UImage_Save_Ppm(img, '/tmp/out.ppm') ^= 0 then do;
    put skip list('fail save');
  end;

  call UPen_Delete(pen);
  call UImage_Delete(img);
  put skip list('pass paint_demo');
end paint_demo;
```

## API overview

The table below lists representative entry points, not complete interfaces. See the
generated references in `docs/api/` for full signatures and contracts.

| Module | Representative procedures |
|---|---|
| `utcore` | `UObject_New`, `UObject_Connect`, `UApplication_Exec`, `UString_From_Utf8`, `UList_Append`, `UMap_Set`, `UVector_At`, `UTimer_Start` |
| `utgui` | `UColor_Rgb`, `UFont_New`, `UImage_New`, `UPainter_Begin`, `UPainter_Draw_Line`, `UPen_New`, `UBrush_New` |
| `utwidgets` | `UMainWindow_New`, `ULabel_Set_Text`, `UPushButton_Click`, `UBoxlayout_New`, `UGridlayout_New`, `UDialog_Exec`, `UMenu_Add_Action` |
| `utmodelview` | `UStandardItemModel_New`, `UStringListModel_Append`, `UListView_Set_Model`, `UTableView_Set_Model`, `UItemSelectionModel_Select_Row`, `USortFilterProxyModel_New` |
| `utnetwork` | `UNetworkAccessManager_Get`, `UTcpSocket_Connect`, `UTcpSocket_Read`, `UTcpSocket_Write` |
| `utsq` | `USqlDatabase_Open`, `USqlQuery_New`, `USqlQuery_Exec`, `USqlQuery_Next`, `USqlQuery_Column_Text` |
| `utxml` | `UXmlDocument_Parse`, `UXmlDocument_Root_Element`, `UXmlElement_Name`, `UXmlElement_First_Child`, `UXmlElement_Next_Sibling` |
| `utopengl` | `UOpenGLWidget_New`, `UOpengl_Make_Current`, `UOpengl_Swap_Buffers`, `UOpengl_Get_Proc_Address` |
| `utprint` | `UPrinter_New`, `UPrinter_Set_Page_Size`, `UPrinter_Set_Resolution`, `UPrinter_Print` |

## Documentation

- [Programming guide](docs/programming.md) — PL/I language and API reference
- [Usage guide](docs/usage.md) — build and test workflow
- [Install layout](docs/install.md) — package setup and dependencies
- `docs/api/` — generated module references
- [Implementation workflow](AI-IMPLEMENTATION.md) — specs, generator, CI, and agent workflow
- [Architecture plan](PLAN.md) — architecture and phases
- [Refinement plan](plans/REFINEMENT.md) — corrective phases and blockers

## Style

PL/I keywords, types, and builtins are lowercase. Internal constants (for example,
`USLOT_*`) and environment variables (for example, `PLI_BIN`) stay uppercase; public
API identifiers follow `UType_Method`. Run `python3 tools/check_lowercase.py`
(included in `ci/check.sh`) to verify keyword style.
