# Ut — Qt 3–style procedural GUI in PL/I

A Qt 3–inspired widget toolkit implemented entirely in PL/I. No C++, no `moc`, no Qt ABI — only a minimal C/Objective-C platform abstraction layer (PAL).

## Overview

- **Language**: PL/I (`pli` compiler at `~/.local/bin/pli`)
- **Modules**: `utcore`, `utgui`, `utwidgets`, `utmodelview`, `utnetwork`, `utsq`, `utxml`, `utopengl`, `utprint`
- **Backends**: headless, cocoa (macOS), wayland, win32, x11
- **Callbacks**: scalar `ENTRY(POINTER, POINTER, POINTER) VARIABLE` slots (`USLOT_*`)
- **Specs** in `specs/` are the source of truth; generated code in `include/gen_*` and `src/*/gen_*`

## Quick Start

### Prerequisites

- `pli` compiler (`/Users/yarro/.local/bin/pli`, set `PLI_BIN` or add to PATH)
- macOS: Xcode Command Line Tools (cocoa backend)
- Linux: Wayland/X11 development headers

### Build & Run

```bash
export PLI_BIN=/Users/yarro/.local/bin/pli

# Build all modules + examples for a backend
python3 tools/build.py --backend cocoa --examples

# Run an example (cocoa = native macOS window)
./build/examples/simple_gui

# Or headless (no display needed)
python3 tools/build.py --backend headless --examples
./build/examples/simple_gui
```

### Run Tests

```bash
python3 tools/run_tests.py --backend headless
```

## Writing Your First GUI Program

Every Ut GUI program follows the same pattern:

1. Include the generated ID and API headers for `utcore` and `utwidgets`
2. Create a `UAPPLICATION`
3. Create widgets (`UMAINWINDOW`, `ULABEL`, `UPUSHBUTTON`, etc.)
4. Add widgets to a layout (`UBOXLAYOUT`) and activate it
5. Show the window, run the event loop with `UAPPLICATION_PROCESS_EVENTS` (or `UAPPLICATION_EXEC`)
6. Clean up with `DELETE` calls

### Minimal Example (`examples/hello.pli`)

```pli
/* examples/hello.pli — minimal Ut hello-world window. */
HELLO: procedure options(MAIN);
  %XINCLUDE 'gen_utcore_ids.inc';
  %XINCLUDE 'gen_utcore_api.inc';
  %XINCLUDE 'gen_utwidgets_ids.inc';
  %XINCLUDE 'gen_utwidgets_api.inc';

  dcl APP pointer;
  dcl W pointer;
  dcl L pointer;

  on error begin; put skip list('FAIL hello'); stop; end;

  APP = UAPPLICATION_NEW();
  if APP = null() then do; put skip list('FAIL app'); stop; end;

  W = UMAINWINDOW_NEW();
  if W = null() then do; put skip list('FAIL window'); stop; end;
  call UMAINWINDOW_SET_WINDOW_TITLE(W, 'Hello Ut');

  L = ULABEL_NEW(W);
  if L = null() then do; put skip list('FAIL label'); stop; end;
  call ULABEL_SET_TEXT(L, 'Hello, world!');

  call UMAINWINDOW_SET_CENTRAL_WIDGET(W, L);
  call UMAINWINDOW_SHOW(W);

  call UAPPLICATION_QUIT(APP);
  if UAPPLICATION_EXEC(APP) ^= 0 then do; put skip list('FAIL exec'); stop; end;

  call UMAINWINDOW_DELETE(W);
  call UAPPLICATION_DELETE(APP);
  put skip list('PASS hello');
end HELLO;
```

### Layout Example (`examples/simple_gui.pli`)

```pli
/* examples/simple_gui.pli — window with layout, label, and button. */
SIMPLE_GUI: procedure options(MAIN);
  %XINCLUDE 'gen_utcore_ids.inc';
  %XINCLUDE 'gen_utcore_api.inc';
  %XINCLUDE 'gen_utwidgets_ids.inc';
  %XINCLUDE 'gen_utwidgets_api.inc';

  dcl APP pointer;
  dcl W pointer;
  dcl BL pointer;
  dcl L pointer;
  dcl B pointer;

  on error begin; put skip list('FAIL simple_gui'); stop; end;

  APP = UAPPLICATION_NEW();
  if APP = null() then do; put skip list('FAIL app'); stop; end;

  W = UMAINWINDOW_NEW();
  if W = null() then do; put skip list('FAIL window'); stop; end;
  call UMAINWINDOW_SET_WINDOW_TITLE(W, 'Simple Ut GUI');

  BL = UBOXLAYOUT_NEW(W);
  if BL = null() then do; put skip list('FAIL layout'); stop; end;

  L = ULABEL_NEW(W);
  if L = null() then do; put skip list('FAIL label'); stop; end;
  call ULABEL_SET_TEXT(L, 'Click the button below');
  call ULAYOUT_ADD_WIDGET(BL, L, 0);

  B = UPUSHBUTTON_NEW(W);
  if B = null() then do; put skip list('FAIL button'); stop; end;
  call UPUSHBUTTON_SET_TEXT(B, 'Click Me');
  call ULAYOUT_ADD_WIDGET(BL, B, 0);

  call ULAYOUT_ACTIVATE(BL);
  call UMAINWINDOW_SET_CENTRAL_WIDGET(W, BL);
  call UWIDGET_SET_GEOMETRY(W, 100, 100, 400, 300);
  call UMAINWINDOW_SHOW(W);

  put skip list('simple_gui running (window shows for 5 seconds)');
  call UAPPLICATION_PROCESS_EVENTS(APP, 5000);
  call UAPPLICATION_QUIT(APP);
  if UAPPLICATION_EXEC(APP) ^= 0 then do; put skip list('FAIL exec'); stop; end;

  call UMAINWINDOW_DELETE(W);
  call UAPPLICATION_DELETE(APP);
  put skip list('PASS simple_gui');
end SIMPLE_GUI;
```

### Building a Single Example

```bash
export PLI_BIN=/Users/yarro/.local/bin/pli
export PLI_INCLUDE_PATH=include

pli examples/hello.pli \
  build/obj/cocoa-debug/*.o build/obj/cocoa-debug/libpal_cocoa.dylib \
  -o build/examples/hello
./build/examples/hello
```

## Key APIs

| Procedure | Description |
|---|---|
| `UAPPLICATION_NEW()` | Create application object |
| `UAPPLICATION_PROCESS_EVENTS(APP, ms)` | Process events with timeout (ms) |
| `UAPPLICATION_EXEC(APP)` | Blocking event loop (use PROCESS_EVENTS on macOS cocoa) |
| `UAPPLICATION_QUIT(APP)` | Quit the event loop |
| `UMAINWINDOW_NEW()` | Create a main window |
| `UMAINWINDOW_SET_WINDOW_TITLE(W, title)` | Set window title |
| `UMAINWINDOW_SET_CENTRAL_WIDGET(W, widget)` | Set central widget |
| `UMAINWINDOW_SHOW(W)` | Show the window |
| `ULABEL_NEW(parent)` | Create a label |
| `ULABEL_SET_TEXT(L, text)` | Set label text |
| `UPUSHBUTTON_NEW(parent)` | Create a push button |
| `UPUSHBUTTON_SET_TEXT(B, text)` | Set button text |
| `UBOXLAYOUT_NEW(parent)` | Create a vertical box layout |
| `ULAYOUT_ADD_WIDGET(layout, widget, stretch)` | Add widget to layout |
| `ULAYOUT_ACTIVATE(layout)` | Activate/layout the layout |
| `UWIDGET_SET_GEOMETRY(W, x, y, w, h)` | Set widget position and size |

## Other Examples

- `examples/xt_demo.pli` — full demo with labels, buttons, checkboxes, combo box, slider
- `examples/tabs.pli` — tab widget demo
- `examples/listview.pli` — list view demo
- `examples/calculator.pli` — calculator demo
- `examples/spec_inspector.pli` — spec introspection demo

## Documentation

- `docs/programming.md` — PL/I language & API reference
- `docs/usage.md` — build & test workflow
- `docs/install.md` — setup details
- `docs/api/` — generated module references
- `AI-IMPLEMENTATION.md` — spec schema, generator, CI, agent workflow
- `PLAN.md` — architecture and phase plan

## CI Gate

```bash
./ci/check.sh          # full gate
./ci/check_spec.sh     # spec subset
```

v1.0 released: all modules, all backends, v2 features (self-hosting PL/I generator, queued connections, native menu-bar toggling, X11 backend, ABI evolution, package manager and registry).
