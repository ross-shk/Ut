# Ut: a Qt 5-style API for PL/I

Ut is an application framework written in PL/I. It provides objects, windows,
controls, layouts, painting, database access, and other application tools. It
does not require C++, Qt, or Qt's `moc` compiler. Small C or Objective-C shims
connect it to the operating system.

The headless backend runs application logic without opening a window. It is
useful for tests and for learning the API.

## Current status

<<<<<<< HEAD
The headless test suite passes on Ubuntu, macOS, and Windows. All six main-window
GUI examples (`hello`, `simple_gui`, `calculator`, `listview`, `tabs`, `ut_demo`)
are verified on native Windows, with Qt 6 C++ reference equivalents and
side-by-side screenshots in [GUI examples](docs/gui-examples.md). Native GUI
behavior on macOS, Wayland, and X11 still needs runtime verification.

HTTP/TLS, SQLite, OpenGL, and printing are experimental. See the
[capability matrix](docs/capabilities.md) for platform details and known limits.
The v1.0 entry in `docs/release.md` is a historical release record, not a claim
that every module is ready for production.

## Install a prebuilt package

First install [pli v1.0a](https://github.com/ross-shk/pli-llvm/releases/tag/v1.0a) and make sure `pli` is on your `PATH`.

The v0.1 Ut package currently supports macOS on Apple Silicon, Linux on x86_64,
and Windows x64. For other systems, [build from source](#build-from-source).

### Linux

Run this command in the directory where you want to install Ut:

```bash
curl -fsSL https://github.com/ross-shk/Ut/releases/download/v0.1/install.sh?v=2 | sh
```

To choose another directory:

```bash
curl -fsSL https://github.com/ross-shk/Ut/releases/download/v0.1/install.sh?v=2 | sh -s -- --prefix "$HOME/.local"
```

For native GUI programs, install a C compiler and the SQLite and GUI development
files (Debian/Ubuntu package names):

```bash
sudo apt-get install build-essential libsqlite3-dev libcairo2 libx11-dev
# For Wayland instead of (or alongside) X11:
sudo apt-get install libwayland-dev wayland-protocols
```

Building native GUI executables uses `tools/build_linux_gui.py` from the source
checkout (see [Run your first program](#run-your-first-program)), because plain
`pli` linking defaults to a static runtime that cannot load shared GUI libraries.

### macOS

Run this command in the directory where you want to install Ut:

```bash
curl -fsSL https://github.com/ross-shk/Ut/releases/download/v0.1/install.sh?v=2 | sh
```

To choose another directory:

```bash
curl -fsSL https://github.com/ross-shk/Ut/releases/download/v0.1/install.sh?v=2 | sh -s -- --prefix "$HOME/.local"
```

The Cocoa backend needs the Xcode Command Line Tools:

```bash
xcode-select --install
```

### Windows

Run this command in PowerShell, in the directory where you want to install Ut:

```powershell
iwr -UseBasicParsing https://github.com/ross-shk/Ut/releases/download/v0.1/install.ps1 | iex
```

To choose another directory:

```powershell
$env:UT_PREFIX = "$env:LOCALAPPDATA\Ut"
iwr -UseBasicParsing https://github.com/ross-shk/Ut/releases/download/v0.1/install.ps1 | iex
```

Both installers verify the package checksum when the release provides one.
They copy headers to `include\` and static libraries to `lib\`. They do not
install the examples or change your `PATH`.

The commands below use the default current-directory installation. For a custom
prefix, pass its `include\` and `lib\` locations to `pli`.

## Run your first program

The [`ut_demo.pli`](examples/ut_demo.pli) example creates a visual window with
text fields, buttons, checkboxes, a drop-down list, and a slider. Enter a name
and choose the greeting options to see how the controls work together.

Linux prebuilt packages include `tools/build_linux_gui.py` and the demo sources,
so the Linux commands below run directly in the install directory. For macOS and
Windows, use a source checkout with Ut installed into its root directory.

Linux (native GUI, run from the install directory or a source checkout):

X11:

```bash
python3 tools/build_linux_gui.py examples/ut_demo.pli -o ut_demo --backend x11
```

Wayland (run inside a Wayland session):

```bash
python3 tools/build_linux_gui.py examples/ut_demo.pli -o ut_demo --backend wayland
```

If you installed Ut with `--prefix` into another directory, pass that directory
with `--prefix`, for example `--prefix "$HOME/.local"`. The script links the
prebuilt `lib/<backend>/libutall_<backend>.a` library against shared system glibc,
X11 or Wayland, and SQLite so Cairo text rendering can load normally.

macOS:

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

Windows:

```powershell
pli examples\ut_demo.pli -o ut_demo.exe `
  .\lib\win\libutall_win.a -L .\lib\win -luser32 -lgdi32 -lsqlite3 -lws2_32
```

Run `./ut_demo` (`.\ut_demo.exe` on Windows), then close the window or press
Ctrl+C to exit.
A normal exit prints `PASS ut_demo`.

The example uses `UApplication_New` to start the application, creates controls
with constructors such as `ULabel_New` and `UPushButton_New`, and connects their
signals to PL/I callbacks. Read the source alongside the
[usage guide](docs/usage.md) to see how these pieces fit together.

<<<<<<< HEAD
Beyond the Windows checks noted above, native GUI behavior is still
experimental on other platforms. For a non-visual start that works anywhere, build
[`uobject_basic.pli`](examples/uobject_basic.pli) with the headless library.

## Build from source

You need:

- Python 3.9 or newer.
- `pli` on `PATH`, or its full path in the `PLI_BIN` environment variable.
- A C compiler and the SQLite development files, including for headless builds.
- Platform tools for native GUIs:
  - macOS: Xcode Command Line Tools.
  - Linux with Wayland: Wayland client headers, `wayland-scanner`, and
    `wayland-protocols`.
  - Linux with X11: X11 development headers.
  - Windows: MinGW-w64 and SQLite.

Build and run all examples with the headless backend:

```bash
python3 tools/build.py --backend headless --examples
./build/examples/simple_gui
```

On Windows, the executable is `.\build\examples\simple_gui.exe`. Headless
examples run the same logic without displaying a window. `simple_gui` exits
after about five seconds; `ut_demo` and the other window examples run until the
window is closed. See [GUI examples](docs/gui-examples.md) for all six examples,
Qt 6 C++ reference sources, and screenshots.

To check PL/I syntax without building or running programs:

```bash
python3 tools/build.py --backend headless --check
```

Example binaries go in `build/examples/`. Rebuild after changing backends.

## Tests

Run the headless runtime tests:

```bash
python3 tools/run_tests.py --backend headless
```

Run the full project checks with Bash (Git Bash works on Windows):

```bash
./ci/check.sh
```

GitHub Actions runs these checks on Ubuntu, macOS, and Windows. Native GUI runs
need separate verification.

## Modules

| Module | What it provides |
|---|---|
| `pal` | Platform layer: windows, event queue, clock, text, and theme queries |
| `ut-all` | Meta-package bundling all modules for installation; no API of its own |
| `utcore` | Objects, UTF-8 strings, variants, containers, geometry, errors, signals, timers, and event loops |
| `utgui` | Colors, fonts, images, pens, brushes, software painters, and text metrics |
| `utmodelview` | Item models, list/table/tree views, selections, and sort/filter proxies |
| `utnetwork` | TCP sockets and experimental blocking HTTP GET; no HTTPS/TLS |
| `utopengl` | Experimental OpenGL widget/context scaffold; rendering is unverified |
| `utprint` | Experimental printer handle API; document output is unverified |
| `utsq` | Experimental SQLite databases and queries |
| `utwidgets` | Windows, controls, layouts, dialogs, menus, actions, toolbars, and status bars |
| `utxml` | XML parsing and element traversal |

Every module in `specs/` has at least two examples in [`examples/`](examples/),
and the headless example run compiles and executes them all.

The JSON files in [`specs/`](specs/) define the public API. Generated headers
and API references come from those files and should not be edited by hand.

## Documentation

- [PL/I programming guide](docs/programming.md)
- [Ut usage guide](docs/usage.md)
- [Generated API references](docs/api/)
- [Capability matrix](docs/capabilities.md)
- [Architecture and development plan](PLAN.md)
- [Generator and contributor workflow](AI-IMPLEMENTATION.md)
