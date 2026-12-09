# Ut — Qt 3–style procedural API in PL/I

A Qt 3–inspired application framework whose object, widget, layout, painting, and
model logic is implemented in PL/I. It has no C++, `moc`, Qt dependency, or Qt ABI;
a minimal C/Objective-C platform abstraction shim handles native OS integration.
Current feature readiness is recorded in the [capability matrix](docs/capabilities.md).

## Modules

| Module | Purpose |
|---|---|
| `utcore` | Objects, strings, lists, maps, vectors, variants, timers, application event loop |
| `utgui` | 2D painting: brushes, colors, fonts, images, painter, pens, text metrics |
| `utwidgets` | Widgets: windows, buttons, labels, layouts, dialogs, menus, message boxes |
| `utmodelview` | Model/view: list/table/tree views, standard item model, selection models, sort/filter proxy |
| `utnetwork` | Experimental HTTP client (`UNetworkAccessManager`) and TCP sockets |
| `utsq` | SQL databases and queries |
| `utxml` | XML document parsing and element traversal |
| `utopengl` | Experimental OpenGL widget and context |
| `utprint` | Experimental printer abstraction |
| `pal` | PL/I platform API plus the native C/Objective-C OS shim |

## Quick Start

### Prerequisites

- `pli` compiler (`/Users/yarro/.local/bin/pli`, set `PLI_BIN` or add to PATH)
- macOS: Xcode Command Line Tools (cocoa backend)
- Linux: Wayland/X11 development headers
- Windows: MinGW-w64 (x86_64-w64-mingw32-gcc) for the Win32 C shim; the Win32
  backend links `-luser32 -lgdi32`.

### Build

```bash
export PLI_BIN=/Users/yarro/.local/bin/pli

# Build all modules + examples for a backend
python3 tools/build.py --backend cocoa --examples

# Or headless (no display needed)
python3 tools/build.py --backend headless --examples

### Windows build (native Win32 GUI)

```powershell
$env:PLI_BIN = "C:\Users\yarro\.local\bin\pli.exe"

# Build all modules + examples for the Win32 backend
python3 tools/build.py --backend win32 --examples
```

Win32 binaries are placed under `build/examples/win32/` (rather than `build/examples/`)
because the headless and Win32 builds use different object files.

### Run an example

```bash
# headless / macOS / Linux
./build/examples/simple_gui

# Windows (native Win32 GUI)
.\build\examples\win32\simple_gui.exe
```

### Run tests

```bash
python3 tools/run_tests.py --backend headless
```

### CI gate

```bash
./ci/check.sh          # full gate
./ci/check_spec.sh     # spec subset
```

## Writing Your First Program

Every Ut program follows the same pattern:

1. Include generated ID and API headers for the modules you use (`%xinclude gen_<module>_ids` and `gen_<module>_api.inc`)
2. Create objects with `*_New()` constructors
3. Call procedures on them
4. Clean up with `*_Delete()`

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

### GUI program (window + layout + label + button)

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

### SQL (utsq)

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

### HTTP (utnetwork)

HTTP is experimental, not a runnable quick-start feature. The current smoke test
checks manager and socket lifetimes; it does not prove HTTP status, exact body
lengths, or TLS behavior. See [the capability matrix](docs/capabilities.md) and
`tests/t_utnetwork_basic.pli`. A future executable example must use a local
fixture server and check the response, never a public website.

### XML (utxml)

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

### Painting (utgui)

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

### OpenGL and printing

OpenGL and printing are experimental, not working quick-start features. Their
current tests cover only partial scaffolds: they do not prove native rendering or
a printed document. See the [capability matrix](docs/capabilities.md) and the
completion requirements in `plans/REFINEMENT.md` Phase 7 before relying on them.

### Building a single example

```bash
export PLI_BIN=/Users/yarro/.local/bin/pli
export PLI_INCLUDE_PATH=include

pli examples/hello.pli \
  build/obj/cocoa-debug/*.o build/obj/cocoa-debug/libpal_cocoa.dylib \
  -o build/examples/hello
./build/examples/hello
```

#### Windows (single example)

```powershell
$env:PLI_BIN = "C:\Users\yarro\.local\bin\pli.exe"
$env:PLI_INCLUDE_PATH = "include"

# MinGW library paths
$libdir1 = "C:/ProgramData/chocolatey/lib/mingw/tools/install/mingw64/opt/lib"
$libdir2 = "C:/ProgramData/chocolatey/lib/mingw/tools/install/mingw64/x86_64-w64-mingw32/lib"

# Gather all built objects (skip utmodelview which has a pre-existing compiler error)
$objs = Get-ChildItem -Filter "*.obj" -Path "build\obj\win32-debug"
$objs += Get-ChildItem -Filter "*.o" -Path "build\obj\win32-debug"

pli examples\hello.pli @($objs | ForEach-Object { $_.FullName }) `
  -L $libdir1 -L $libdir2 -lsqlite3 -lws2_32 -luser32 -lgdi32 `
  -o build\examples\win32\hello.exe
.\build\examples\win32\hello.exe
```

## Key APIs by module

### utcore — core foundation

| Procedure | Description |
|---|---|
| `UApplication_New()` | Create application object |
| `UApplication_Process_Events(app, ms)` | Process events with timeout (ms) |
| `UApplication_Exec(app)` | Blocking event loop |
| `UApplication_Quit(app)` | Quit the event loop |
| `UObject_New(parent)` | Create an object |
| `UObject_Delete(obj)` | Delete an object |
| `UObject_Tag(obj)` | Get object type tag |
| `UObject_Connect(obj, signal, slot, func)` | Connect a signal to a callback |
| `UObject_Emit(obj, signal, args)` | Emit a signal |
| `UString_From_Utf8(text)` | Create a UString from UTF-8 |
| `UString_Length(str)` | Get byte length |
| `UString_To_Utf8(str)` | Convert to UTF-8 string |
| `UList_New()` / `UList_Append()` / `UList_Count()` | Linked list |
| `UMap_New()` / `UMap_Set()` / `UMap_Get()` | String→pointer map |
| `UVector_New()` / `UVector_Append()` / `UVector_At()` | Dynamic array |
| `UVariant_New_Int(n)` / `UVariant_Int(v)` | Typed variant |
| `UTimer_New(interval, single_shot)` / `UTimer_Start()` | Timer |

### utgui — 2D painting

| Procedure | Description |
|---|---|
| `UColor_Rgb(r, g, b)` / `UColor_Rgba(r, g, b, a)` | Make a color value |
| `UFont_New(family, point_size)` / `UFont_Delete(f)` | Font |
| `UImage_New(w, h)` / `UImage_Delete(img)` / `UImage_Save_Ppm(img, path)` | Raster image |
| `UPainter_Begin(img)` / `UPainter_End(p)` | Begin/end painting |
| `UPainter_Draw_Line(p, x1, y1, x2, y2)` / `UPainter_Draw_Rect(...)` / `UPainter_Draw_Text(...)` | Drawing primitives |
| `UPen_New(color, width)` / `UPen_Delete(p)` / `UBrush_New(color)` / `UBrush_Delete(b)` | Pen and brush |

### utwidgets — GUI widgets

| Procedure | Description |
|---|---|
| `UMainWindow_New()` / `UMainWindow_Show(w)` / `UMainWindow_Set_Window_Title(w, t)` | Main window |
| `UMainWindow_Set_Central_Widget(w, widget)` | Set central widget |
| `ULabel_New(parent)` / `ULabel_Set_Text(l, t)` | Label |
| `UPushButton_New(parent)` / `UPushButton_Set_Text(b, t)` / `UPushButton_Click(b)` | Push button |
| `UBoxlayout_New(parent)` / `ULayout_Add_Widget(layout, widget, stretch)` / `ULayout_Activate(layout)` | Vertical box layout |
| `UGridlayout_New(parent)` / `ULayout_Add_Widget(layout, widget, row, col, rowspan, colspan)` | Grid layout |
| `UFormlayout_New(parent)` | Form layout |
| `UCheckbox_New(parent)` / `UCheckbox_Set_Checked(c, v)` | Checkbox |
| `URadioButton_New(parent)` / `URadioButton_Set_Checked(r, v)` | Radio button |
| `UComboBox_New(parent)` / `UComboBox_Add_Item(cb, text)` | Combo box |
| `ULineEdit_New(parent)` / `ULineEdit_Set_Text(e, t)` | Single-line text edit |
| `UTextEdit_New(parent)` / `UTextEdit_Append(e, t)` | Multi-line text edit |
| `USlider_New(parent)` / `USlider_Set_Range(s, min, max)` | Slider |
| `USpinBox_New(parent)` / `USpinBox_Set_Range(s, min, max)` | Spin box |
| `UProgressBar_New(parent)` / `UProgressBar_Set_Value(pb, v)` | Progress bar |
| `UTabWidget_New(parent)` / `UTabWidget_Add_Tab(tab, widget, text)` | Tab widget |
| `UListView_New(parent)` / `UTableView_New(parent)` / `UTreeView_New(parent)` | Item views |
| `UDialog_New(parent)` / `UDialog_Exec(d)` / `UDialog_Accept(d)` / `UDialog_Reject(d)` | Dialog |
| `UFileDialog_Get_Open_File_Name(d, ...)` / `UFileDialog_Get_Save_File_Name(d, ...)` | File dialog |
| `UMessageBox_Information(parent, title, text, buttons)` / `UMessageBox_Question(...)` | Message box |
| `UMainWindow_Menu_Bar(w)` / `UMenu_New(title)` / `UMenu_Add_Action(menu, action)` | Menus |
| `UAction_New(text)` / `UAction_Set_Checked(a, v)` / `UAction_Trigger(a)` | Action |
| `UWidget_New(parent)` / `UWidget_Set_Geometry(w, x, y, w, h)` / `UWidget_Show(w)` / `UWidget_Hide(w)` | Base widget |

### utmodelview — model/view

| Procedure | Description |
|---|---|
| `UStandardItemModel_New(rows, cols)` / `UStandardItemModel_Set_Data(model, row, col, text)` | Editable item model |
| `UStringListModel_New()` / `UStringListModel_Append(model, text)` | String list model |
| `UListView_New(parent)` / `UListView_Set_Model(view, model)` | List view |
| `UTableView_New(parent)` / `UTableView_Set_Model(view, model)` | Table view |
| `UTreeView_New(parent)` / `UTreeView_Set_Model(view, model)` | Tree view |
| `UItemSelectionModel_New(view)` / `UItemSelectionModel_Select_Row(sel, row)` | Selection model |
| `USortFilterProxyModel_New()` / `USortFilterProxyModel_Set_Source_Model(proxy, source)` | Sort/filter proxy |

### utnetwork — network

| Procedure | Description |
|---|---|
| `UNetworkAccessManager_New()` | HTTP access manager |
| `UNetworkAccessManager_Get(nam, url)` | HTTP GET, returns body |
| `UTcpSocket_New()` / `UTcpSocket_Connect(sock, host, port)` | TCP socket |
| `UTcpSocket_Write(sock, data)` / `UTcpSocket_Read(sock, n)` | Socket I/O |
| `UTcpSocket_Close(sock)` / `UTcpSocket_Delete(sock)` | Close/delete |

### utsq — SQL

| Procedure | Description |
|---|---|
| `USqlDatabase_Open(path)` | Open a database |
| `USqlDatabase_Close(db)` / `USqlDatabase_Is_Open(db)` | Close/check |
| `USqlQuery_New(db)` | Create a query |
| `USqlQuery_Exec(qry, sql)` | Execute SQL |
| `USqlQuery_Next(qry)` | Advance to next row |
| `USqlQuery_Column_Text(qry, col)` / `USqlQuery_Column_Count(qry)` | Read column |

### utxml — XML

| Procedure | Description |
|---|---|
| `UXmlDocument_Parse(xml)` / `UXmlDocument_New()` / `UXmlDocument_Delete(doc)` | Parse/delete document |
| `UXmlDocument_Root_Element(doc)` | Get root element |
| `UXmlElement_Name(el)` / `UXmlElement_Text(el)` / `UXmlElement_Attribute(el, name)` | Element info |
| `UXmlElement_Child_Count(el)` / `UXmlElement_First_Child(el)` / `UXmlElement_Next_Sibling(el)` | Traverse children |

### utopengl — OpenGL

| Procedure | Description |
|---|---|
| `UOpenGLWidget_New(parent)` | OpenGL widget |
| `UOpengl_Make_Current(widget)` / `UOpengl_Context_Current(widget)` | Context |
| `UOpengl_Swap_Buffers(widget)` | Swap buffers |
| `UOpengl_Get_Proc_Address(name)` | Get OpenGL function pointer |

### utprint — printing

| Procedure | Description |
|---|---|
| `UPrinter_New()` / `UPrinter_Delete(p)` | Printer |
| `UPrinter_Set_Page_Size(p, w, h)` / `UPrinter_Page_Size(p, w, h)` | Page size |
| `UPrinter_Set_Resolution(p, dpi)` / `UPrinter_Resolution(p)` | Resolution |
| `UPrinter_Print(p)` | Print |
| `UPrinter_Abort(p)` | Abort |

## Documentation

- `docs/programming.md` — PL/I language & API reference
- `docs/usage.md` — build & test workflow
- `docs/install.md` — setup details
- `docs/api/` — generated module references
- `docs/capabilities.md` — current implementation and verification evidence
- `AI-IMPLEMENTATION.md` — spec schema, generator, CI, agent workflow
- `PLAN.md` — architecture and phase plan
- `plans/REFINEMENT.md` — current corrective phases and blockers

## Style

PL/I keywords, types, and builtins are lowercase. Internal constants (for example,
`USLOT_*`) and environment variables (for example, `PLI_BIN`) stay uppercase; public
API identifiers follow `UType_Method`. Run `python3 tools/check_lowercase.py`
(included in `ci/check.sh`) to verify keyword style.

The v1.0 entry in `docs/release.md` is a historical snapshot, not a claim that every
module or backend is currently release-ready. Current headless evidence and native
runtime gaps are listed in `docs/capabilities.md`.
