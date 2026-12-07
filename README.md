# Ut — Qt 3–style procedural GUI in PL/I

A Qt 3–inspired widget toolkit implemented entirely in PL/I. No C++, no `moc`, no Qt ABI — only a minimal C/Objective-C platform abstraction layer (PAL).

## Quick Start

### Prerequisites
- PL/I compiler: `pli` at `/Users/yarro/.local/bin/pli` (set `PLI_BIN` or add to PATH)
- macOS: Xcode Command Line Tools (for Cocoa backend)
- Linux: Wayland/X11 development headers

### Build & Run the Demo
```bash
# Headless (no display needed)
python3 tools/build.py --backend headless --examples
./build/examples/xt_demo

# Cocoa (macOS GUI)
python3 tools/build.py --backend cocoa --examples
./build/examples/xt_demo_cocoa
```

The demo (`examples/xt_demo.pli`) shows:
- Labels, text field, buttons
- Checkboxes (Excited, Shout)
- Combo box (greeting style)
- Slider (excitement level)
- Live output label

### Run Tests
```bash
# Widget tests (headless)
python3 tools/run_tests.py --backend headless --filter t_utwidgets

# Full suite (pre-existing core/model-view failures expected; JSON import traceback is a tooling bug)
python3 tools/run_tests.py --backend headless
```

### One-liner Cocoa Build (after initial dylib build)
```sh
PLI_INCLUDE_PATH=include /Users/yarro/.local/bin/pli \
  examples/xt_demo.pli src/*/*.pli platform/cocoa/*.pli \
  build/obj/cocoa-debug/libpal_cocoa.dylib \
  -o build/examples/xt_demo_cocoa
```

## Architecture
- **Specs** in `specs/` are the source of truth; generated code in `include/gen_*` and `src/*/gen_*`
- **Modules**: `utcore`, `utgui`, `utwidgets`, `utmodelview`, `utnetwork`, `utsq`, `utxml`, `utopengl`, `utprint`
- **Backends**: headless, wayland, cocoa, win32, x11
- **PAL**: poll-based C/ObjC shim; PL/I never calls into native code
- **Callbacks**: scalar `ENTRY(POINTER, POINTER, POINTER) VARIABLE` slots (`USLOT_*`)

## Documentation
- `docs/programming.md` — language & API reference
- `docs/usage.md` — build & test workflow
- `docs/install.md` — setup details
- `docs/api/` — generated module references

## Status
v1.0 released: all modules, all backends, v2 features (self-hosting PL/I generator, queued connections, native menu-bar toggling, X11 backend, ABI evolution, package manager).