# Ut — Qt 3–style procedural API in PL/I

A Qt 3–inspired application framework implemented entirely in PL/I. No C++, no `moc`, no Qt ABI — only a minimal C/Objective-C platform abstraction layer (PAL). Build desktop GUI apps, SQL/HTTP clients, XML parsers, OpenGL views, and print pipelines from PL/I source.

## Modules

| Module | Purpose |
|---|---|
| `utcore` | Objects, strings, lists, maps, vectors, variants, timers, application event loop |
| `utgui` | 2D painting: brushes, colors, fonts, images, painter, pens, text metrics |
| `utwidgets` | Widgets: windows, buttons, labels, layouts, dialogs, menus, message boxes |
| `utmodelview` | Model/view: list/table/tree views, standard item model, selection models, sort/filter proxy |
| `utnetwork` | HTTP client (`unetworkaccessmanager`), TCP sockets |
| `utsq` | SQL databases and queries |
| `utxml` | XML document parsing and element traversal |
| `utopengl` | OpenGL widget and context |
| `utprint` | Printer abstraction |
| `pal` | Platform abstraction (C/ObjC shim; PL/I never calls native code directly) |

## Quick Start

### Prerequisites

- `pli` compiler (`/Users/yarro/.local/bin/pli`, set `PLI_BIN` or add to PATH)
- macOS: Xcode Command Line Tools (cocoa backend)
- Linux: Wayland/X11 development headers

### Build

```bash
export PLI_BIN=/Users/yarro/.local/bin/pli

# Build all modules + examples for a backend
python3 tools/build.py --backend cocoa --examples

# Or headless (no display needed)
python3 tools/build.py --backend headless --examples
```

### Run an example

```bash
./build/examples/simple_gui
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

1. Include generated ID and API headers for the modules you use (`%xinclude 'gen_<module>_ids.inc'` and `gen_<module>_api.inc`)
2. Create objects with `*_new()` constructors
3. Call procedures on them
4. Clean up with `*_delete()`

### Minimal console program

```pli
/* minimal console program using utcore only. */
minimal: procedure options(main);
  %xinclude 'gen_utcore_ids.inc';
  %xinclude 'gen_utcore_api.inc';

  dcl obj pointer;

  on error begin; put skip list('fail minimal'); stop; end;

  obj = uobject_new(null());
  if obj = null() then do; put skip list('fail uobject_new'); stop; end;

  put skip list('uobject tag:', uobject_tag(obj));

  call uobject_delete(obj);
  put skip list('pass minimal');
end minimal;
```

### GUI program (window + layout + label + button)

```pli
/* examples/simple_gui.pli — window with layout, label, and button. */
simple_gui: procedure options(main);
  %xinclude 'gen_utcore_ids.inc';
  %xinclude 'gen_utcore_api.inc';
  %xinclude 'gen_utwidgets_ids.inc';
  %xinclude 'gen_utwidgets_api.inc';

  dcl app pointer;
  dcl w pointer;
  dcl bl pointer;
  dcl l pointer;
  dcl b pointer;

  on error begin; put skip list('fail simple_gui'); stop; end;

  app = uapplication_new();
  if app = null() then do; put skip list('fail app'); stop; end;

  w = umainwindow_new();
  if w = null() then do; put skip list('fail window'); stop; end;
  call umainwindow_set_window_title(w, 'Simple Ut GUI');

  bl = uboxlayout_new(w);
  if bl = null() then do; put skip list('fail layout'); stop; end;

  l = ulabel_new(w);
  if l = null() then do; put skip list('fail label'); stop; end;
  call ulabel_set_text(l, 'Click the button below');
  call ulayout_add_widget(bl, l, 0);

  b = upushbutton_new(w);
  if b = null() then do; put skip list('fail button'); stop; end;
  call upushbutton_set_text(b, 'Click Me');
  call ulayout_add_widget(bl, b, 0);

  call ulayout_activate(bl);
  call umainwindow_set_central_widget(w, bl);
  call uwidget_set_geometry(w, 100, 100, 400, 300);
  call umainwindow_show(w);

  put skip list('simple_gui running (window shows for 5 seconds)');
  call uapplication_process_events(app, 5000);
  call uapplication_quit(app);
  if uapplication_exec(app) ^= 0 then do; put skip list('fail exec'); stop; end;

  call umainwindow_delete(w);
  call uapplication_delete(app);
  put skip list('pass simple_gui');
end simple_gui;
```

### SQL (utsq)

```pli
/* open a database and run a query. */
sql_demo: procedure options(main);
  %xinclude 'gen_utsq_ids.inc';
  %xinclude 'gen_utsq_api.inc';

  dcl db pointer;
  dcl qry pointer;

  on error begin; put skip list('fail sql_demo'); stop; end;

  db = usqldatabase_open('mydb.sqlite');
  if db = null() then do; put skip list('fail open'); stop; end;

  qry = usqlquery_new(db);
  if qry = null() then do; put skip list('fail query'); stop; end;

  if usqlquery_exec(qry, 'select name from users') ^= 0 then do;
    put skip list('fail exec');
  end;

  do while (usqlquery_next(qry) = 1);
    put skip list('row:', usqlquery_column_text(qry, 0));
  end;

  call usqlquery_delete(qry);
  call usqldatabase_close(db);
  put skip list('pass sql_demo');
end sql_demo;
```

### HTTP (utnetwork)

```pli
/* perform an HTTP GET. */
http_demo: procedure options(main);
  %xinclude 'gen_utnetwork_ids.inc';
  %xinclude 'gen_utnetwork_api.inc';

  dcl nam pointer;
  dcl body char(*) varying;

  on error begin; put skip list('fail http_demo'); stop; end;

  nam = unetworkaccessmanager_new();
  if nam = null() then do; put skip list('fail nam'); stop; end;

  body = unetworkaccessmanager_get(nam, 'https://example.com');
  put skip list('body length:', ustring_length(ustring_from_utf8(body)));

  call unetworkaccessmanager_delete(nam);
  put skip list('pass http_demo');
end http_demo;
```

### XML (utxml)

```pli
/* parse an XML document and walk elements. */
xml_demo: procedure options(main);
  %xinclude 'gen_utxml_ids.inc';
  %xinclude 'gen_utxml_api.inc';

  dcl doc pointer;
  dcl root pointer;
  dcl el pointer;
  dcl count fixed bin(31);

  on error begin; put skip list('fail xml_demo'); stop; end;

  doc = uxmldocument_parse('<root><item id="1">one</item><item id="2">two</item></root>');
  if doc = null() then do; put skip list('fail parse'); stop; end;

  root = uxmldocument_root_element(doc);
  put skip list('root:', uxmlelement_name(root));

  count = uxmlelement_child_count(root);
  put skip list('children:', count);

  el = uxmlelement_first_child(root);
  do while (el ^= null());
    put skip list('  child:', uxmlelement_name(el), 'attr id=', uxmlelement_attribute(el, 'id'));
    el = uxmlelement_next_sibling(el);
  end;

  call uxmldocument_delete(doc);
  put skip list('pass xml_demo');
end xml_demo;
```

### Painting (utgui)

```pli
/* draw on an image and save as PPM. */
paint_demo: procedure options(main);
  %xinclude 'gen_utgui_ids.inc';
  %xinclude 'gen_utgui_api.inc';

  dcl img pointer;
  dcl painter pointer;
  dcl pen pointer;
  dcl color fixed bin(31);

  on error begin; put skip list('fail paint_demo'); stop; end;

  img = uimage_new(200, 100);
  if img = null() then do; put skip list('fail image'); stop; end;

  painter = upainter_begin(img);
  color = ucolor_rgb(255, 0, 0);
  pen = upen_new(color, 2);
  call upainter_set_pen(painter, pen);
  call upainter_draw_line(painter, 10, 10, 190, 90);
  call upainter_end(painter);

  if uimage_save_ppm(img, '/tmp/out.ppm') ^= 0 then do;
    put skip list('fail save');
  end;

  call upen_delete(pen);
  call uimage_delete(img);
  put skip list('pass paint_demo');
end paint_demo;
```

### OpenGL (utopengl)

```pli
opengl_demo: procedure options(main);
  %xinclude 'gen_utopengl_ids.inc';
  %xinclude 'gen_utopengl_api.inc';

  dcl widget pointer;
  dcl context pointer;

  on error begin; put skip list('fail opengl_demo'); stop; end;

  widget = uopenglwidget_new(null());
  if widget = null() then do; put skip list('fail widget'); stop; end;

  if uopengl_make_current(widget) ^= 0 then do;
    put skip list('fail make current');
  end;

  call uopengl_swap_buffers(widget);
  call uopengl_context_current(widget);

  put skip list('pass opengl_demo');
end opengl_demo;
```

### Printing (utprint)

```pli
print_demo: procedure options(main);
  %xinclude 'gen_utprint_ids.inc';
  %xinclude 'gen_utprint_api.inc';

  dcl printer pointer;

  on error begin; put skip list('fail print_demo'); stop; end;

  printer = uprinter_new();
  if printer = null() then do; put skip list('fail printer'); stop; end;

  call uprinter_set_page_size(printer, 612, 792);
  call uprinter_set_resolution(printer, 300);

  if uprinter_print(printer) ^= 0 then do;
    put skip list('fail print');
  end;

  call uprinter_delete(printer);
  put skip list('pass print_demo');
end print_demo;
```

### Building a single example

```bash
export PLI_BIN=/Users/yarro/.local/bin/pli
export PLI_INCLUDE_PATH=include

pli examples/hello.pli \
  build/obj/cocoa-debug/*.o build/obj/cocoa-debug/libpal_cocoa.dylib \
  -o build/examples/hello
./build/examples/hello
```

## Key APIs by module

### utcore — core foundation

| Procedure | Description |
|---|---|
| `uapplication_new()` | Create application object |
| `uapplication_process_events(app, ms)` | Process events with timeout (ms) |
| `uapplication_exec(app)` | Blocking event loop |
| `uapplication_quit(app)` | Quit the event loop |
| `uobject_new(parent)` | Create an object |
| `uobject_delete(obj)` | Delete an object |
| `uobject_tag(obj)` | Get object type tag |
| `uobject_connect(obj, signal, slot, func)` | Connect a signal to a callback |
| `uobject_emit(obj, signal, args)` | Emit a signal |
| `ustring_from_utf8(text)` | Create a UString from UTF-8 |
| `ustring_length(str)` | Get byte length |
| `ustring_to_utf8(str)` | Convert to UTF-8 string |
| `ulist_new()` / `ulist_append()` / `ulist_count()` | Linked list |
| `umap_new()` / `umap_set()` / `umap_get()` | String→pointer map |
| `uvector_new()` / `uvector_append()` / `uvector_at()` | Dynamic array |
| `uvariant_new_int(n)` / `uvariant_int(v)` | Typed variant |
| `utimer_new(interval, single_shot)` / `utimer_start()` | Timer |

### utgui — 2D painting

| Procedure | Description |
|---|---|
| `ucolor_rgb(r, g, b)` / `ucolor_rgba(r, g, b, a)` | Make a color value |
| `ufont_new(family, point_size)` / `ufont_delete(f)` | Font |
| `uimage_new(w, h)` / `uimage_delete(img)` / `uimage_save_ppm(img, path)` | Raster image |
| `upainter_begin(img)` / `upainter_end(p)` | Begin/end painting |
| `upainter_draw_line(p, x1, y1, x2, y2)` / `upainter_draw_rect(...)` / `upainter_draw_text(...)` | Drawing primitives |
| `upen_new(color, width)` / `upen_delete(p)` / `ubrush_new(color)` / `ubrush_delete(b)` | Pen and brush |

### utwidgets — GUI widgets

| Procedure | Description |
|---|---|
| `umainwindow_new()` / `umainwindow_show(w)` / `umainwindow_set_window_title(w, t)` | Main window |
| `umainwindow_set_central_widget(w, widget)` | Set central widget |
| `ulabel_new(parent)` / `ulabel_set_text(l, t)` | Label |
| `upushbutton_new(parent)` / `upushbutton_set_text(b, t)` / `upushbutton_click(b)` | Push button |
| `uboxlayout_new(parent)` / `ulayout_add_widget(layout, widget, stretch)` / `ulayout_activate(layout)` | Vertical box layout |
| `ugridlayout_new(parent)` / `ulayout_add_widget(layout, widget, row, col, rowspan, colspan)` | Grid layout |
| `uformlayout_new(parent)` | Form layout |
| `ucheckbox_new(parent)` / `ucheckbox_set_checked(c, v)` | Checkbox |
| `uradiobutton_new(parent)` / `uradiobutton_set_checked(r, v)` | Radio button |
| `ucombobox_new(parent)` / `ucombobox_add_item(cb, text)` | Combo box |
| `ulineedit_new(parent)` / `ulineedit_set_text(e, t)` | Single-line text edit |
| `utextedit_new(parent)` / `utextedit_append(e, t)` | Multi-line text edit |
| `uslider_new(parent)` / `uslider_set_range(s, min, max)` | Slider |
| `uspinbox_new(parent)` / `uspinbox_set_range(s, min, max)` | Spin box |
| `uprogressbar_new(parent)` / `uprogressbar_set_value(pb, v)` | Progress bar |
| `utabwidget_new(parent)` / `utabwidget_add_tab(tab, widget, text)` | Tab widget |
| `ulistview_new(parent)` / `utableview_new(parent)` / `utreeview_new(parent)` | Item views |
| `udialog_new(parent)` / `udialog_exec(d)` / `udialog_accept(d)` / `udialog_reject(d)` | Dialog |
| `ufiledialog_get_open_file_name(d, ...)` / `ufiledialog_get_save_file_name(d, ...)` | File dialog |
| `umessagebox_information(parent, title, text, buttons)` / `umessagebox_question(...)` | Message box |
| `umainwindow_menu_bar(w)` / `umenu_new(title)` / `umenu_add_action(menu, action)` | Menus |
| `uaction_new(text)` / `uaction_set_checked(a, v)` / `uaction_trigger(a)` | Action |
| `uwidget_new(parent)` / `uwidget_set_geometry(w, x, y, w, h)` / `uwidget_show(w)` / `uwidget_hide(w)` | Base widget |

### utmodelview — model/view

| Procedure | Description |
|---|---|
| `ustandarditemmodel_new(rows, cols)` / `ustandarditemmodel_set_data(model, row, col, text)` | Editable item model |
| `ustringlistmodel_new()` / `ustringlistmodel_append(model, text)` | String list model |
| `ulistview_new(parent)` / `ulistview_set_model(view, model)` | List view |
| `utableview_new(parent)` / `utableview_set_model(view, model)` | Table view |
| `utreeview_new(parent)` / `utreeview_set_model(view, model)` | Tree view |
| `uitemselectionmodel_new(view)` / `uitemselectionmodel_select_row(sel, row)` | Selection model |
| `usortfilterproxymodel_new()` / `usortfilterproxymodel_set_source_model(proxy, source)` | Sort/filter proxy |

### utnetwork — network

| Procedure | Description |
|---|---|
| `unetworkaccessmanager_new()` | HTTP access manager |
| `unetworkaccessmanager_get(nam, url)` | HTTP GET, returns body |
| `utcpsocket_new()` / `utcpsocket_connect(sock, host, port)` | TCP socket |
| `utcpsocket_write(sock, data)` / `utcpsocket_read(sock, n)` | Socket I/O |
| `utcpsocket_close(sock)` / `utcpsocket_delete(sock)` | Close/delete |

### utsq — SQL

| Procedure | Description |
|---|---|
| `usqldatabase_open(path)` | Open a database |
| `usqldatabase_close(db)` / `usqldatabase_is_open(db)` | Close/check |
| `usqlquery_new(db)` | Create a query |
| `usqlquery_exec(qry, sql)` | Execute SQL |
| `usqlquery_next(qry)` | Advance to next row |
| `usqlquery_column_text(qry, col)` / `usqlquery_column_count(qry)` | Read column |

### utxml — XML

| Procedure | Description |
|---|---|
| `uxmldocument_parse(xml)` / `uxmldocument_new()` / `uxmldocument_delete(doc)` | Parse/delete document |
| `uxmldocument_root_element(doc)` | Get root element |
| `uxmlelement_name(el)` / `uxmlelement_text(el)` / `uxmlelement_attribute(el, name)` | Element info |
| `uxmlelement_child_count(el)` / `uxmlelement_first_child(el)` / `uxmlelement_next_sibling(el)` | Traverse children |

### utopengl — OpenGL

| Procedure | Description |
|---|---|
| `uopenglwidget_new(parent)` | OpenGL widget |
| `uopengl_make_current(widget)` / `uopengl_context_current(widget)` | Context |
| `uopengl_swap_buffers(widget)` | Swap buffers |
| `uopengl_get_proc_address(name)` | Get OpenGL function pointer |

### utprint — printing

| Procedure | Description |
|---|---|
| `uprinter_new()` / `uprinter_delete(p)` | Printer |
| `uprinter_set_page_size(p, w, h)` / `uprinter_page_size(p, w, h)` | Page size |
| `uprinter_set_resolution(p, dpi)` / `uprinter_resolution(p)` | Resolution |
| `uprinter_print(p)` | Print |
| `uprinter_abort(p)` | Abort |

## Documentation

- `docs/programming.md` — PL/I language & API reference
- `docs/usage.md` — build & test workflow
- `docs/install.md` — setup details
- `docs/api/` — generated module references
- `AI-IMPLEMENTATION.md` — spec schema, generator, CI, agent workflow
- `PLAN.md` — architecture and phase plan

## Style

PL/I keywords, types, and builtins are lowercase. Constants (e.g. `USLOT_*`) and environment variables (e.g. `PLI_BIN`) stay uppercase. Run `python3 tools/check_lowercase.py` (included in `ci/check.sh`) to verify.

v1.0 released: all modules, all backends, v2 features (self-hosting PL/I generator, queued connections, native menu-bar toggling, X11 backend, ABI evolution, package manager and registry).
