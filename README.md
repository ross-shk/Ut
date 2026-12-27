# Ut: a Qt 3-style API for PL/I

Ut is an application framework written in PL/I. It provides objects, windows,
controls, layouts, painting, database access, and other application tools. It
does not require C++, Qt, or Qt's `moc` compiler. Small C or Objective-C shims
connect it to the operating system.

The headless backend runs application logic without opening a window. It is
useful for tests and for learning the API.

## Current status

The headless test suite passes on Ubuntu, macOS, and Windows. A native Windows
`simple_gui` window has also been verified. Native GUI behavior on macOS,
Wayland, and X11 still needs runtime verification.

HTTP/TLS, SQLite, OpenGL, and printing are experimental. See the
[capability matrix](docs/capabilities.md) for platform details and known limits.
The v1.0 entry in `docs/release.md` is a historical release record, not a claim
that every module is ready for production.

## Install a prebuilt package

First install [pli v1.0a](https://github.com/ross-shk/pli-llvm/releases/tag/v1.0a) and make sure `pli` is on your `PATH`.

The v0.1 Ut package currently supports macOS on Apple Silicon and Windows x64. For other
systems, [build from source](#build-from-source).

### macOS

Run this command in the directory where you want to install Ut:

```bash
curl -fsSL https://github.com/ross-shk/Ut/releases/download/v0.1/install.sh | sh
```

To choose another directory:

```bash
curl -fsSL https://github.com/ross-shk/Ut/releases/download/v0.1/install.sh | sh -s -- --prefix "$HOME/.local"
```

Make sure to install Xcode Command Line Tools required by the Cocoa backend:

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
They copy headers to `include/` and static libraries to `lib/`. They do not
install the examples or change your `PATH`.

The commands below use the default current-directory installation. For a custom
prefix, pass its `include/` and `lib/` locations to `pli`.

## Run your first program

The [`ut_demo.pli`](examples/ut_demo.pli) example creates a visual window with
text fields, buttons, checkboxes, a drop-down list, and a slider. Enter a name
and choose the greeting options to see how the controls work together.

Keep an Ut source checkout for the example. After installing Ut into the
checkout's root directory, compile it for your platform.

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
pli examples/ut_demo.pli -o ut_demo.exe `
  .\lib\win\libutall_win.a -L .\lib\deps -luser32 -lgdi32 -lsqlite3 -lws2_32
```

Then just run the produced `ut_demo` executable.

Close the window to exit. A normal exit prints `PASS ut_demo`.

The example uses `UApplication_New` to start the application, creates controls
with constructors such as `ULabel_New` and `UPushButton_New`, and connects their
signals to PL/I callbacks. Read the source alongside the
[usage guide](docs/usage.md) to see how these pieces fit together.

Native GUI support is still experimental. Only the native Windows
`simple_gui` window has been verified so far; macOS and individual controls
need further runtime testing. For a simpler non-visual start, run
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
after about five seconds; `ut_demo` runs until you press Ctrl+C.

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
| `utcore` | Objects, UTF-8 strings, containers, signals, timers, and event loops |
| `utgui` | Colors, fonts, images, painters, pens, and text metrics |
| `utwidgets` | Windows, controls, layouts, dialogs, and menus |
| `utmodelview` | Item models, views, selections, and sort/filter proxies |
| `utnetwork` | TCP sockets and experimental blocking HTTP GET; no HTTPS/TLS |
| `utsq` | Experimental SQLite databases and queries |
| `utxml` | XML parsing and element traversal |
| `utopengl` | Experimental OpenGL scaffold; rendering is unverified |
| `utprint` | Experimental printer API; document output is unverified |

The JSON files in [`specs/`](specs/) define the public API. Generated headers
and API references come from those files and should not be edited by hand.

## Documentation

- [PL/I programming guide](docs/programming.md)
- [Ut usage guide](docs/usage.md)
- [Generated API references](docs/api/)
- [Capability matrix](docs/capabilities.md)
- [Architecture and development plan](PLAN.md)
- [Generator and contributor workflow](AI-IMPLEMENTATION.md)
