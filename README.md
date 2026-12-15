# Ut — Qt 3–style procedural API in PL/I

Ut is a Qt 3–inspired application framework whose object, widget, layout,
painting, and model logic is implemented in PL/I. It has no C++, `moc`, Qt
runtime dependency, or Qt ABI. A minimal C/Objective-C platform abstraction
layer (PAL) handles native OS integration.

## Project status

Source availability does not imply runtime readiness. The latest recorded
headless run has one known model/view failure, so the full CI gate is not green.
Native GUI execution is limited to the documented Win32 evidence; Cocoa,
Wayland, and X11 still lack native runtime verification.

The [capability matrix](docs/capabilities.md) is the authoritative record of
implementation, build, and runtime evidence. A `stable` label in a spec describes
API compatibility intent, not feature completeness or release readiness.

## Modules

| Module | Purpose |
|---|---|
| [`utcore`](docs/api/utcore.md) | Objects, UTF-8 strings, containers, variants, signals, timers, and the application event loop |
| [`utgui`](docs/api/utgui.md) | Brushes, colors, fonts, images, painters, pens, and text metrics |
| [`utwidgets`](docs/api/utwidgets.md) | Windows, controls, layouts, dialogs, menus, and message boxes |
| [`utmodelview`](docs/api/utmodelview.md) | Item models, list/table/tree views, selection models, and sort/filter proxies; one runtime test is currently compiler-blocked |
| [`utnetwork`](docs/api/utnetwork.md) | TCP sockets and experimental blocking plain-HTTP GET; HTTPS/TLS is not supported |
| [`utsq`](docs/api/utsq.md) | Experimental SQLite databases and queries |
| [`utxml`](docs/api/utxml.md) | XML document parsing and element traversal |
| [`utopengl`](docs/api/utopengl.md) | Experimental OpenGL widget and context scaffold; native rendering is unverified |
| [`utprint`](docs/api/utprint.md) | Experimental printer abstraction; document output is unverified |
| [`pal`](docs/api/pal.md) | PL/I platform API and native C/Objective-C OS shims |

The generated module references list complete signatures, ownership rules,
return values, and platform constraints. The JSON files in [`specs/`](specs/)
are the API source of truth.

## Quick start

### Prerequisites

- Python 3.9 or newer.
- The `pli` compiler. Add it to `PATH`, or set `PLI_BIN` to its absolute path.
- A C toolchain and SQLite development library; these are also required by the
  headless build.
- For native backends:
  - **macOS/Cocoa:** Xcode Command Line Tools.
  - **Linux/Wayland:** Wayland client headers, `wayland-scanner`, and
    `wayland-protocols`.
  - **Linux/X11:** X11 development headers.
  - **Windows/Win32:** MinGW-w64 and SQLite. The build links `user32`, `gdi32`,
    and Winsock.

### Build and run with the headless backend

```bash
# Only needed when pli is not on PATH.
export PLI_BIN=/path/to/pli

# Build all modules and examples, then run every example.
python3 tools/build.py --backend headless --examples

./build/examples/simple_gui
```

The headless backend exercises application logic without displaying a native
window. To build without compiling the examples, omit `--examples`. To perform
only PL/I syntax checks, use `--check`; this is not an object build or runtime
test.

### Win32 build

```powershell
# Only needed when pli is not on PATH.
$env:PLI_BIN = "C:\path\to\pli.exe"

python3 tools/build.py --backend win32 --examples
.\build\examples\simple_gui.exe
```

All backends write example binaries to `build/examples/`. Backend-specific
objects are kept separate under `build/obj/<backend>-<config>/`. A native Win32
`simple_gui` window has been verified; this does not establish complete native
child-control or input support.

### Tests and CI

```bash
python3 tools/run_tests.py --backend headless

./ci/check.sh          # Full gate
./ci/check_spec.sh     # Spec-focused subset
```

Set `PLI_BIN` first if `pli` is not on `PATH`. The full gate currently stops at
the known model/view runtime failure documented in the capability matrix.

## Writing a program

A typical Ut program:

1. Includes the generated ID and API headers for each module it uses.
2. Creates objects with `UType_New()` constructors and checks nullable results.
3. Calls package-level procedures and connects scalar callback entry variables.
4. Releases owned objects with their documented destructors, respecting
   parent ownership and borrowed return values.

### Minimal console program

```pli
/* minimal console program using utcore only. */
minimal: procedure options(main);
  %xinclude gen_utcore_ids;
  %xinclude gen_utcore_api;

  dcl obj pointer;

  on error begin; put skip list('fail minimal'); stop; end;

  obj = UObject_New(null());
  if obj = null() then do;
    put skip list('fail UObject_New');
    stop;
  end;

  put skip list('uobject tag:', UObject_Tag(obj));

  call UObject_Delete(obj);
  put skip list('pass minimal');
end minimal;
```

Strings are UTF-8 bytes: `UString_Length` returns a byte count, not a character
count. Callback slots are scalar `ENTRY(POINTER, POINTER, POINTER) VARIABLE`
values; use package-level procedures rather than nested procedures.

### GUI program

This example creates a window, vertical layout, label, and button. With the
headless backend it exercises the same PL/I logic without a visible window.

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

More complete programs are in [`examples/`](examples/), including
[`hello.pli`](examples/hello.pli),
[`calculator.pli`](examples/calculator.pli), and
[`listview.pli`](examples/listview.pli). The build driver compiles and runs every
example for the selected backend; it does not currently provide a single-example
build option.

## Repository layout

- [`specs/`](specs/) — module contracts and the spec schema.
- [`include/`](include/) — generated ID, API, and type headers; do not edit these
  files directly.
- [`src/`](src/) — PL/I module implementations and generated metadata.
- [`platform/`](platform/) — headless, Cocoa, Wayland, Win32, and X11 PAL
  adapters and native shims.
- [`tests/`](tests/) — headless runtime tests, native checks, and blocked
  compiler reproductions.
- [`tools/`](tools/) — generator, build and test drivers, packaging, and CI
  helpers.

## Documentation

- [Programming guide](docs/programming.md) — PL/I language and API usage.
- [Usage guide](docs/usage.md) — build and test workflow.
- [Install layout](docs/install.md) — submodule and package layout.
- [Generated API references](docs/api/) — complete per-module contracts.
- [Capability matrix](docs/capabilities.md) — current implementation and
  verification evidence.
- [Architecture and phase plan](PLAN.md).
- [Generator and agent workflow](AI-IMPLEMENTATION.md).
- [Corrective phases and blockers](plans/REFINEMENT.md).

## Development conventions

PL/I keywords, types, and builtins are lowercase. Internal constants such as
`USLOT_*` and environment variables such as `PLI_BIN` remain uppercase; public
API identifiers follow `UType_Method`. Run
`python3 tools/check_lowercase.py` to verify keyword style.

Public API changes start in `specs/`; generated sources and headers must be
regenerated rather than hand-edited. The v1.0 entry in
[`docs/release.md`](docs/release.md) is a historical snapshot, not a claim that
every module or backend is currently release-ready.
