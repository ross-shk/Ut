# Ut — Qt 3–style procedural API in PL/I

Ut is a Qt 3–inspired application framework whose object, widget, layout,
painting, and model logic is implemented in PL/I. It has no C++, `moc`, Qt
runtime dependency, or Qt ABI. A minimal C/Objective-C platform abstraction
layer (PAL) handles native OS integration.

## Install

### Prebuilt macOS package

The v0.1 release provides prebuilt headless and Cocoa static libraries for
macOS on Apple silicon (arm64). No prebuilt Linux, Windows, or Intel macOS
packages are published; see [Building from Source](#building-from-source) for
other platforms.

With `pli` on `PATH`, install into the current directory:

```bash
curl -fsSL https://github.com/ross-shk/Ut/releases/download/v0.1/install.sh | sh
```

The macOS-only installer copies generated headers into `./include/` and static
libraries into `./lib/headless/` and `./lib/cocoa/`. It does not install the
examples. The headless package does not require Xcode Command Line Tools;
linking the Cocoa backend does:

```bash
xcode-select --install
```

Set `UT_PREFIX` or pass `--prefix` to install into `<path>/include/` and
`<path>/lib/` instead:

```bash
curl -fsSL https://github.com/ross-shk/Ut/releases/download/v0.1/install.sh | sh -s -- --prefix "$HOME/.local"
```

The compile commands below assume the default current-directory installation.
For a custom prefix, pass its header and library locations to `pli` explicitly.

## Quick Start

Run these commands from an Ut source checkout after using the default install
location; the checkout supplies the example sources.

### Headless smoke test

```bash
pli examples/uobject_basic.pli -o uobject_basic \
  -L ./lib/headless -lutall_headless
./uobject_basic
```

A successful run prints `PASS uobject_basic`.

### macOS Cocoa demo

Link the demo and Cocoa shim statically:

```bash
SDK=$(xcrun --show-sdk-path)
SV=$(xcrun --show-sdk-version)

pli examples/ut_demo.pli -o ut_demo \
  ./lib/cocoa/libutall_cocoa.a -lSystem -lobjc \
  --extra "-arch,arm64,-platform_version,macos,$SV,$SV,-syslibroot,$SDK" \
  -Wl,-framework -Wl,Cocoa -Wl,-framework -Wl,Foundation \
  -Wl,-framework -Wl,AppKit -Wl,-framework -Wl,CoreFoundation \
  -Wl,-framework -Wl,CoreGraphics
```

The resulting executable needs macOS system libraries and frameworks, but no
separate Ut dynamic library to bundle.

## Project status

A local full-gate run on 2026-12-16 passed: all 91 headless runtime tests, all
9 examples, and 29/29 PL/I syntax checks for each of the five backends. These
results supersede the earlier headless failure totals in the capability matrix.

Source availability and a green headless gate do not imply native GUI readiness.
Native GUI execution evidence remains limited to the documented Windows
`simple_gui` run; Cocoa, Wayland, and X11 still lack native runtime verification.

The [capability matrix](docs/capabilities.md) records implementation and
platform-specific evidence. A `stable` label in a spec describes API
compatibility intent, not feature completeness or release readiness.

## Modules

| Module | Purpose |
|---|---|
| [`utcore`](docs/api/utcore.md) | Objects, UTF-8 strings, containers, variants, signals, timers, and the application event loop |
| [`utgui`](docs/api/utgui.md) | Brushes, colors, fonts, images, painters, pens, and text metrics |
| [`utwidgets`](docs/api/utwidgets.md) | Windows, controls, layouts, dialogs, menus, and message boxes |
| [`utmodelview`](docs/api/utmodelview.md) | Item models, list/table/tree views, selection models, and sort/filter proxies |
| [`utnetwork`](docs/api/utnetwork.md) | TCP sockets and experimental blocking plain-HTTP GET; HTTPS/TLS is not supported |
| [`utsq`](docs/api/utsq.md) | Experimental SQLite databases and queries |
| [`utxml`](docs/api/utxml.md) | XML document parsing and element traversal |
| [`utopengl`](docs/api/utopengl.md) | Experimental OpenGL widget and context scaffold; native rendering is unverified |
| [`utprint`](docs/api/utprint.md) | Experimental printer abstraction; document output is unverified |
| [`pal`](docs/api/pal.md) | PL/I platform API and native C/Objective-C OS shims |

The generated module references list complete signatures, ownership rules,
return values, and platform constraints. The JSON files in [`specs/`](specs/)
are the API source of truth.

## Building from Source

### Prerequisites

- Python 3.9 or newer.
- The `pli` compiler, either on `PATH` or named by the `PLI_BIN` environment
  variable.
- A C toolchain and SQLite development library; these are also required by the
  headless source build.
- For native backends:
  - **macOS/Cocoa:** Xcode Command Line Tools.
  - **Linux/Wayland:** Wayland client headers, `wayland-scanner`, and
    `wayland-protocols`.
  - **Linux/X11:** X11 development headers.
  - **Windows:** MinGW-w64 and SQLite. The build links `user32`, `gdi32`,
    and Winsock.

### Build and run with the headless backend

```bash
python3 tools/build.py --backend headless --examples
./build/examples/simple_gui
```

`--check` runs `pli -fsyntax-only` on the PL/I sources selected for the chosen
backend; it does not build objects or run tests. Omit `--examples` to build
objects without compiling the examples.

`--examples` compiles every example and then runs each one with a 30-second
timeout. A compile error, nonzero exit, or `FAIL` output fails the build. An
interactive demo that keeps running is reported as a timeout warning, not a
failure.

### Run ut_demo.pli

`ut_demo.pli` is one of the examples built by `--examples`. To build all
examples and then launch this demo yourself:

```bash
python3 tools/build.py --backend headless --examples
./build/examples/ut_demo
```

For a native macOS window (Cocoa):

```bash
python3 tools/build.py --backend cocoa --examples
./build/examples/ut_demo
```

The demo runs until its event loop exits. Close the Cocoa window to exit; with
the headless backend, use Ctrl+C. A normal exit prints `PASS ut_demo`.

### Windows build

```powershell
python3 tools/build.py --backend win --examples
.\build\examples\simple_gui.exe
```

All backends write example binaries to `build/examples/`, so rebuild after
switching backends. Backend-specific objects are kept separate under
`build/obj/<backend>-<config>/`. A native Windows `simple_gui` window has been
verified; this does not establish complete native child-control or input
support.

### Tests and CI

```bash
python3 tools/run_tests.py --backend headless

./ci/check.sh          # Full gate
./ci/check_spec.sh     # Spec-focused subset
```

The full gate currently passes locally. GitHub Actions runs it on Ubuntu,
macOS, and Windows, using the headless backend for runtime tests on all three;
these jobs are not native GUI smoke tests.

## Writing a program

A typical Ut program:

1. Includes the generated ID and API headers for each module it uses.
2. Creates objects with `UType_New()` constructors and checks nullable results.
3. Calls package-level procedures and connects scalar callback entry variables.
4. Releases owned objects with their documented destructors, respecting
   parent ownership and borrowed return values.

### GUI program

This example creates a window with a grid layout, name entry, greeting
button, checkboxes, combo box, slider, and status bar. With the headless
backend it exercises the same PL/I logic without a visible window.

<!-- ut-example-source: examples/ut_demo.pli -->
```pli
/* examples/ut_demo.pli — simple interactive Ut GUI demo. */
UT_DEMO_STATE: package exports(UT_DEMO_INIT, UT_DEMO_GREET,
    UT_DEMO_TOGGLED, UT_DEMO_SLIDER, UT_DEMO_STYLE,
    UT_DEMO_CLEAR);

  dcl ULineEdit_Text entry(pointer) returns(char(*) varying) external;
  dcl ULineEdit_Set_Text entry(pointer, char(*) varying)
      returns(fixed bin(31)) external;
  dcl ULabel_Set_Text entry(pointer, char(*) varying)
      returns(fixed bin(31)) external;
  dcl UCheckbox_Is_Checked entry(pointer) returns(fixed bin(31))
      external;
  dcl UCheckbox_Set_Checked entry(pointer, fixed bin(31)) external;
  dcl USlider_Value entry(pointer) returns(fixed bin(31)) external;
  dcl USlider_Set_Value entry(pointer, fixed bin(31)) external;
  dcl UComboBox_Current_Index entry(pointer) returns(fixed bin(31))
      external;
  dcl UComboBox_Set_Text entry(pointer, char(*) varying)
      returns(fixed bin(31)) external;
  dcl UComboBox_Set_Current_Index entry(pointer, fixed bin(31))
      external;
  dcl UStatusBar_Show_Message entry(pointer, char(*) varying)
      external;

  dcl NAME_EDIT pointer static;
  dcl OUTPUT_LABEL pointer static;
  dcl EXCITED_BOX pointer static;
  dcl LEVEL_SLIDER pointer static;
  dcl STATUS_BAR pointer static;
  dcl STYLE_COMBO pointer static;
  dcl SHOUT_BOX pointer static;

  UT_DEMO_INIT: procedure(N, O, C, S, B, Y, H);
    dcl N pointer;
    dcl O pointer;
    dcl C pointer;
    dcl S pointer;
    dcl B pointer;
    dcl Y pointer;
    dcl H pointer;
    NAME_EDIT = N;
    OUTPUT_LABEL = O;
    EXCITED_BOX = C;
    LEVEL_SLIDER = S;
    STATUS_BAR = B;
    STYLE_COMBO = Y;
    SHOUT_BOX = H;
  end UT_DEMO_INIT;

  UT_DEMO_REFRESH: procedure;
    dcl NAME char(80) varying;
    dcl MSG char(160) varying;
    dcl I fixed bin(31);
    dcl N fixed bin(31);
    dcl STYLE fixed bin(31);
    dcl EXCITED fixed bin(31);

    NAME = ULineEdit_Text(NAME_EDIT);

    if UCheckbox_Is_Checked(SHOUT_BOX) = 1 then
      NAME = uppercase(NAME);

    do while (length(NAME) > 0);
      if substr(NAME, length(NAME), 1) ^= ' ' then leave;
      NAME = substr(NAME, 1, length(NAME) - 1);
    end;

    if NAME = '' then NAME = 'world';

    STYLE = UComboBox_Current_Index(STYLE_COMBO);
    if STYLE = 1 then
      MSG = 'Hi, ' || NAME;
    else if STYLE = 2 then
      MSG = 'Howdy, ' || NAME;
    else
      MSG = 'Hello, ' || NAME;

    EXCITED = UCheckbox_Is_Checked(EXCITED_BOX);
    if EXCITED = 1 then
      MSG = MSG || '!';
    else
      MSG = MSG || '.';

    if EXCITED = 1 then do;
      N = USlider_Value(LEVEL_SLIDER);
      do I = 1 to N;
        MSG = MSG || '!';
      end;
    end;

    if STYLE = 1 then
      call UComboBox_Set_Text(STYLE_COMBO, 'Hi');
    else if STYLE = 2 then
      call UComboBox_Set_Text(STYLE_COMBO, 'Howdy');
    else
      call UComboBox_Set_Text(STYLE_COMBO, 'Hello');

    call ULabel_Set_Text(OUTPUT_LABEL, MSG);
    call UStatusBar_Show_Message(STATUS_BAR, 'Greeting updated');
  end UT_DEMO_REFRESH;

  UT_DEMO_GREET: procedure(R, S, A);
    dcl R pointer;
    dcl S pointer;
    dcl A pointer;
    call UT_DEMO_REFRESH();
  end UT_DEMO_GREET;

  UT_DEMO_TOGGLED: procedure(R, S, A);
    dcl R pointer;
    dcl S pointer;
    dcl A pointer;
    call UT_DEMO_REFRESH();
  end UT_DEMO_TOGGLED;

  UT_DEMO_SLIDER: procedure(R, S, A);
    dcl R pointer;
    dcl S pointer;
    dcl A pointer;
    call UT_DEMO_REFRESH();
  end UT_DEMO_SLIDER;

  UT_DEMO_STYLE: procedure(R, S, A);
    dcl R pointer;
    dcl S pointer;
    dcl A pointer;
    call UT_DEMO_REFRESH();
  end UT_DEMO_STYLE;

  UT_DEMO_CLEAR: procedure(R, S, A);
    dcl R pointer;
    dcl S pointer;
    dcl A pointer;
    call ULineEdit_Set_Text(NAME_EDIT, 'Ada Lovelace');
    call UCheckbox_Set_Checked(EXCITED_BOX, 1);
    call UCheckbox_Set_Checked(SHOUT_BOX, 0);
    call USlider_Set_Value(LEVEL_SLIDER, 2);
    call UComboBox_Set_Current_Index(STYLE_COMBO, 0);
    call UComboBox_Set_Text(STYLE_COMBO, 'Hello');
    call UT_DEMO_REFRESH();
  end UT_DEMO_CLEAR;

end UT_DEMO_STATE;

UT_DEMO: procedure options(MAIN);
  %xinclude gen_utcore_ids;
  %xinclude gen_utcore_api;
  %xinclude gen_utwidgets_ids;
  %xinclude gen_utwidgets_api;

  dcl UT_DEMO_INIT entry(pointer, pointer, pointer, pointer,
      pointer, pointer, pointer) external;
  dcl UT_DEMO_GREET entry(pointer, pointer, pointer) external;
  dcl UT_DEMO_TOGGLED entry(pointer, pointer, pointer) external;
  dcl UT_DEMO_SLIDER entry(pointer, pointer, pointer) external;
  dcl UT_DEMO_STYLE entry(pointer, pointer, pointer) external;
  dcl UT_DEMO_CLEAR entry(pointer, pointer, pointer) external;

  dcl APP pointer;
  dcl W pointer;
  dcl LAYOUT pointer;
  dcl HEADER pointer;
  dcl NAME_LABEL pointer;
  dcl NAME_EDIT pointer;
  dcl GREET_BUTTON pointer;
  dcl EXCITED_BOX pointer;
  dcl SHOUT_BOX pointer;
  dcl STYLE_LABEL pointer;
  dcl STYLE_COMBO pointer;
  dcl LEVEL_LABEL pointer;
  dcl LEVEL_SLIDER pointer;
  dcl OUTPUT_LABEL pointer;
  dcl CLEAR_BUTTON pointer;
  dcl STATUS_BAR pointer;
  dcl GREET_CB entry(pointer, pointer, pointer) variable;
  dcl TOGGLE_CB entry(pointer, pointer, pointer) variable;
  dcl SLIDER_CB entry(pointer, pointer, pointer) variable;
  dcl STYLE_CB entry(pointer, pointer, pointer) variable;
  dcl CLEAR_CB entry(pointer, pointer, pointer) variable;

  on error begin;
    put skip list('FAIL ut_demo');
    stop;
  end;

  APP = UApplication_New();
  if APP = null() then do;
    put skip list('FAIL app');
    stop;
  end;

  W = UMainWindow_New();
  if W = null() then do;
    put skip list('FAIL window');
    stop;
  end;
  call UMainWindow_Set_Window_Title(W, 'Ut GUI Demo');
  call UWidget_Set_Geometry(W, 100, 80, 520, 440);

  STATUS_BAR = UMainWindow_Status_Bar(W);
  if STATUS_BAR = null() then do;
    put skip list('FAIL status bar');
    stop;
  end;
  call UStatusBar_Show_Message(STATUS_BAR, 'Ready');

  LAYOUT = UGridlayout_New(W);
  if LAYOUT = null() then do;
    put skip list('FAIL layout');
    stop;
  end;
  call ULayout_Set_Contents_Margins(LAYOUT, 12, 12, 12, 12);
  call ULayout_Set_Spacing(LAYOUT, 6);

  HEADER = ULabel_New(W);
  if HEADER = null() then do;
    put skip list('FAIL header');
    stop;
  end;
  call ULabel_Set_Text(HEADER, 'Welcome to the Ut GUI demo');
  call UGridlayout_Add_Widget(LAYOUT, HEADER, 0, 0, 1, 1);

  NAME_LABEL = ULabel_New(W);
  if NAME_LABEL = null() then do;
    put skip list('FAIL name label');
    stop;
  end;
  call ULabel_Set_Text(NAME_LABEL, 'Your name:');
  call UGridlayout_Add_Widget(LAYOUT, NAME_LABEL, 1, 0, 1, 1);

  NAME_EDIT = ULineEdit_New(W);
  if NAME_EDIT = null() then do;
    put skip list('FAIL line edit');
    stop;
  end;
  call ULineEdit_Set_Text(NAME_EDIT, 'Ada Lovelace');
  call UGridlayout_Add_Widget(LAYOUT, NAME_EDIT, 2, 0, 1, 1);

  GREET_BUTTON = UPushButton_New(W);
  if GREET_BUTTON = null() then do;
    put skip list('FAIL button');
    stop;
  end;
  call UPushButton_Set_Text(GREET_BUTTON, 'Say hello');
  call UGridlayout_Add_Widget(LAYOUT, GREET_BUTTON, 3, 0, 1, 1);

  EXCITED_BOX = UCheckbox_New(W);
  if EXCITED_BOX = null() then do;
    put skip list('FAIL checkbox');
    stop;
  end;
  call UCheckbox_Set_Text(EXCITED_BOX, 'Excited');
  call UCheckbox_Set_Checked(EXCITED_BOX, 1);
  call UGridlayout_Add_Widget(LAYOUT, EXCITED_BOX, 4, 0, 1, 1);

  SHOUT_BOX = UCheckbox_New(W);
  if SHOUT_BOX = null() then do;
    put skip list('FAIL shout checkbox');
    stop;
  end;
  call UCheckbox_Set_Text(SHOUT_BOX, 'Shout (uppercase)');
  call UCheckbox_Set_Checked(SHOUT_BOX, 0);
  call UGridlayout_Add_Widget(LAYOUT, SHOUT_BOX, 5, 0, 1, 1);

  STYLE_LABEL = ULabel_New(W);
  if STYLE_LABEL = null() then do;
    put skip list('FAIL style label');
    stop;
  end;
  call ULabel_Set_Text(STYLE_LABEL, 'Greeting style');
  call UGridlayout_Add_Widget(LAYOUT, STYLE_LABEL, 6, 0, 1, 1);

  STYLE_COMBO = UComboBox_New(W);
  if STYLE_COMBO = null() then do;
    put skip list('FAIL style combo');
    stop;
  end;
  call UComboBox_Add_Item(STYLE_COMBO, 'Hello');
  call UComboBox_Add_Item(STYLE_COMBO, 'Hi');
  call UComboBox_Add_Item(STYLE_COMBO, 'Howdy');
  call UComboBox_Set_Current_Index(STYLE_COMBO, 0);
  call UComboBox_Set_Text(STYLE_COMBO, 'Hello');
  call UGridlayout_Add_Widget(LAYOUT, STYLE_COMBO, 7, 0, 1, 1);

  LEVEL_LABEL = ULabel_New(W);
  if LEVEL_LABEL = null() then do;
    put skip list('FAIL level label');
    stop;
  end;
  call ULabel_Set_Text(LEVEL_LABEL, 'Excitement level');
  call UGridlayout_Add_Widget(LAYOUT, LEVEL_LABEL, 8, 0, 1, 1);

  LEVEL_SLIDER = USlider_New(W);
  if LEVEL_SLIDER = null() then do;
    put skip list('FAIL slider');
    stop;
  end;
  call USlider_Set_Range(LEVEL_SLIDER, 0, 5);
  call USlider_Set_Value(LEVEL_SLIDER, 2);
  call UGridlayout_Add_Widget(LAYOUT, LEVEL_SLIDER, 9, 0, 1, 1);

  OUTPUT_LABEL = ULabel_New(W);
  if OUTPUT_LABEL = null() then do;
    put skip list('FAIL output label');
    stop;
  end;
  call ULabel_Set_Text(OUTPUT_LABEL, 'Hello, Ada Lovelace!!!');
  call UGridlayout_Add_Widget(LAYOUT, OUTPUT_LABEL, 11, 0, 1, 1);

  CLEAR_BUTTON = UPushButton_New(W);
  if CLEAR_BUTTON = null() then do;
    put skip list('FAIL clear button');
    stop;
  end;
  call UPushButton_Set_Text(CLEAR_BUTTON, 'Reset demo');
  call UGridlayout_Add_Widget(LAYOUT, CLEAR_BUTTON, 10, 0, 1, 1);

  call ULayout_Activate(LAYOUT);

  call UT_DEMO_INIT(NAME_EDIT, OUTPUT_LABEL, EXCITED_BOX,
      LEVEL_SLIDER, STATUS_BAR, STYLE_COMBO, SHOUT_BOX);

  GREET_CB = UT_DEMO_GREET;
  TOGGLE_CB = UT_DEMO_TOGGLED;
  SLIDER_CB = UT_DEMO_SLIDER;
  STYLE_CB = UT_DEMO_STYLE;
  CLEAR_CB = UT_DEMO_CLEAR;

  if UObject_Connect(GREET_BUTTON, UPushButton_Sig_Clicked,
      GREET_BUTTON, GREET_CB) ^= UErr_None then do;
    put skip list('FAIL connect button');
    stop;
  end;
  if UObject_Connect(NAME_EDIT, ULineEdit_Sig_Return_Pressed,
      NAME_EDIT, GREET_CB) ^= UErr_None then do;
    put skip list('FAIL connect line edit');
    stop;
  end;
  if UObject_Connect(EXCITED_BOX, UCheckbox_Sig_Toggled,
      EXCITED_BOX, TOGGLE_CB) ^= UErr_None then do;
    put skip list('FAIL connect checkbox');
    stop;
  end;
  if UObject_Connect(LEVEL_SLIDER, USlider_Sig_Value_Changed,
      LEVEL_SLIDER, SLIDER_CB) ^= UErr_None then do;
    put skip list('FAIL connect slider');
    stop;
  end;
  if UObject_Connect(SHOUT_BOX, UCheckbox_Sig_Toggled,
      SHOUT_BOX, TOGGLE_CB) ^= UErr_None then do;
    put skip list('FAIL connect shout');
    stop;
  end;
  if UObject_Connect(STYLE_COMBO,
      UComboBox_Sig_Current_Index_Changed,
      STYLE_COMBO, STYLE_CB) ^= UErr_None then do;
    put skip list('FAIL connect style');
    stop;
  end;
  if UObject_Connect(CLEAR_BUTTON, UPushButton_Sig_Clicked,
      CLEAR_BUTTON, CLEAR_CB) ^= UErr_None then do;
    put skip list('FAIL connect clear');
    stop;
  end;

  call UMainWindow_Show(W);

  put skip list('ut_demo running (close window or press Ctrl+C to exit)');
  if UApplication_Exec(APP) ^= 0 then do;
    put skip list('FAIL exec');
    stop;
  end;

  call UMainWindow_Delete(W);
  call UApplication_Delete(APP);
  put skip list('PASS ut_demo');
end UT_DEMO;
```

Strings are UTF-8 bytes: `UString_Length` returns a byte count, not a character
count. Callback slots are scalar `ENTRY(POINTER, POINTER, POINTER) VARIABLE`
values; use package-level procedures rather than nested procedures.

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
- [`platform/`](platform/) — headless, Cocoa, Wayland, Windows, and X11 PAL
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
