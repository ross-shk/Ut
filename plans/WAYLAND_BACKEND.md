# Plan: Add and test a Linux Wayland backend

**Owner:** platform  
**Related spec:** `specs/pal.json` (already lists `linux` and `headless`; `PAL_INJECT_EVENT` since 1.1.0)  
**Reference implementations:**
- `platform/x11/pal_x11.pli` + `platform/x11/pal_x11_shim.c` — thin PL/I binding pattern and `desc_len`/`desc_data`/`desc_to_c` string crossing. **Caveat:** the x11 shim's event functions are stubs (`palx_poll_event` returns 0; no queue, no inject). PLAN.md §7.4: "event delivery is incomplete".
- `platform/win/pal_win_shim.c` — the real event-model reference: enqueue/dequeue/purge queue, quit flag + wakeup, poll/wait loop, present guards. This is the pattern the Wayland shim's event machinery follows.

**PAL contract:** poll-based; the C shim owns OS callbacks and never calls PL/I (PLAN.md §2.5, §3.3, §4.3)

---

## Goal

A working Linux Wayland backend adapter for Ut that:

1. Compiles (PL/I syntax + object build) with `tools/build.py --backend wayland`.
2. Links the `libwayland-client` C shim (plus generated `xdg-shell` protocol code) and the PL/I PAL package.
3. Runs the PAL contract smoke tests (`t_pal_basic`, `t_pal_inject`) against `--backend wayland` on a Linux host with a Wayland compositor.
4. Runs a Ut example (`examples/hello.pli`, prints `pass hello`) natively against a Wayland compositor and exits cleanly.
5. Is integrated into `ci/check.sh` and `docs/capabilities.md` so its status is measured, not assumed.

Out of scope for v1: queued connections, native menu-bar integration, `xdg-shell` decorations beyond a bare surface, multi-monitor, input methods (`wl_seat` keyboard/pointer beyond enqueue of close/resize/paint is optional), tablet/touch, fractional scaling.

---

## Host limitation (read first)

This worktree is on **Windows (windows)**. `pli` is on PATH (else set `PLI_BIN`) and Python 3.9 is available, so PL/I syntax checks run here. However:

- The C shim (`pal_wayland_shim.c`) requires `libwayland-client` + `wayland-protocols` + `wayland-scanner` — not present on this host. `build.py --check` (PL/I syntax only) is safe here; a full object build is not.
- Native Wayland tests and the `hello.pli` native run require a Linux host with a Wayland compositor (`$WAYLAND_DISPLAY`; Weston/Mutter/KWin, or `weston --headless` for CI).

PL/I binding syntax-check and spec/generator checks **can** be done here; C shim compile + native runtime evidence **must** be done on a Linux host. Mark native evidence as "requires Linux host" until then.

---

## Current state (verified against the repo)

`platform/wayland/pal_wayland.pli` is a headless-like scaffold (128 lines):

- Package `PAL` exports 13 of 14 PAL procedures — **missing `PAL_INJECT_EVENT`** (not in `EXPORTS`, no body). Headless `platform/pal.pli` has all 14; windows and x11 bindings also export only 13, so Wayland is the first native backend to implement injection.
- Every body is a no-op: `PAL_CREATE_WINDOW` allocates an opaque `UWIN` header and returns it; `PAL_POLL_EVENT`/`PAL_WAIT_EVENT` return 0; `PAL_PRESENT`/`PAL_TEXT_DRAW` do nothing; `PAL_NOW_MS` returns 0.
- **No C shim:** `platform/wayland/pal_wayland_shim.c` does not exist.
- No Wayland-specific tests exist.

The build driver already accepts `--backend wayland`, and `ci/check.sh` already runs `tools/build.py --backend wayland --check` (ci/check.sh:65). Baseline: **29/29 PL/I files OK** for wayland (matches `docs/capabilities.md`).

The existing `t_pal_basic.pli` / `t_pal_inject.pli` declare PAL procedures `EXTERNAL` directly and link against whatever backend objects are passed, so they run unchanged against the Wayland backend once it implements all 14 procedures — no duplication needed.

`src/pal/gen_pal_meta.pli` is generated from `specs/pal.json`; since no PAL spec change is needed, no utpligen-generated files are touched.

### Discovered constraints that shape the design (do not skip)

1. **Symbol prefix collision.** The windows shim already exports `palw_*` (`palw_init`, `palw_create_window`, …) and cocoa uses `palc_*`, x11 `palx_*`. The Wayland shim must use a distinct prefix: **`palwl_*`**.
2. **Event record layout drift (critical).** PLAN.md §7.2 defines a canonical 64-byte `PAL_EVENT` (`TYPE, PAD1, WINDOW, X, Y, WIDTH, HEIGHT, KEY, MODIFIERS, BUTTON, COMMAND, RESERVED(4)`), but **no implementation uses it**. Headless `pal.pli`, the windows shim's `pal_event_output`, and `src/utcore/uapplication.pli`'s dispatch view all use the de-facto 6-field payload: `TYPE@0, PAD@4, WINDOW@8, X@16, Y@20, KEY@24, BUTTON@28` (32 bytes), inside a 64-byte caller buffer (`EV_BUF char(64)` in tests, `buf char(64)` in `uapplication.pli`). If the Wayland shim wrote the §7.2 canonical layout, utcore dispatch would read `KEY`/`BUTTON` at the wrong offsets. **Decision:** v1 uses the de-facto 6-field layout for ABI compatibility; caller storage stays 64 bytes. Add `_Static_assert(sizeof(palwl_event_output) == 32)` + `offsetof` checks matching the headless/windows layout, and record the §7.2-vs-implementation drift as a follow-up (fixing it requires a coordinated change across utcore, headless, windows, and the spec — out of scope here).
3. **Stride semantics inconsistency.** The x11 shim treats `stride` as pixels-per-row (multiplies by 4); the windows shim treats it as bytes (`stride < width*4` guard). `t_pal_basic` passes `stride=2, width=2` with a 16-byte buffer, which only fits the x11 (pixels) convention. **Decision:** Wayland follows the x11 convention — stride is pixels per row, row bytes = `stride*4`, guard `stride >= width`. Record the inconsistency; do not "fix" windows here.
4. **`xdg-shell` is not a pkg-config module.** It ships as XML under `$(pkg-config --variable=pkgdatadir wayland-protocols)/stable/xdg-shell/xdg-shell.xml` and must be converted with `wayland-scanner client-header` / `wayland-scanner private-code`. Only `-lwayland-client` is linked. The earlier draft's `pkg-config --cflags wayland-client xdg-shell` check was wrong; the corrected commands are in "Verification commands".
5. **`tools/build.py` has no wayland wiring.** `backend_link_args` handles windows/x11/cocoa only (no wayland branch → shim would fail to link); `compile_c` only adds pkg-config cflags for `platform/x11` sources and never passes `-Wall -Wextra -Werror`; nothing generates the `xdg-shell` protocol code. `build.py` must be extended (Phase 1b). The x11 pattern (pkg-config with silent fallback) is the template.
6. **No-display behavior.** `wl_display_connect(NULL)` returns NULL without a compositor. The shim must tolerate this (init returns success, `palwl_create_window` returns NULL, all other calls are NULL-safe no-ops), mirroring the x11 shim's NULL-display guards. Contract tests are gated on a compositor being present; without one they fail at `PAL_CREATE_WINDOW`, which is honest evidence, not a crash.
7. **xdg-shell handshake is mandatory.** A bare surface never maps without: `xdg_wm_base` `ping`→`pong`, `xdg_surface` `configure`→`xdg_surface_ack_configure`, an initial `wl_surface_commit` after the first configure, and `xdg_toplevel` `close`→enqueue `UEVENT_CLOSE`. `configure` carries the compositor-suggested size → enqueue `UEVENT_RESIZE`.
8. **Blocking wait pattern.** `wl_display_dispatch()` blocks and must not be used inside `palwl_wait_event`. Use the non-blocking pattern: `poll()` on `wl_display_get_fd()` + a self-pipe (or `eventfd`) for quit wakeup, then `wl_display_read_events()` + `wl_display_dispatch_pending()`, then dequeue from the internal queue. `palwl_quit` writes to the pipe so a blocked wait wakes immediately (windows uses a posted thread message for the same purpose).

---

## Design

Follow the X11 binding pattern for the PL/I side and the Windows shim pattern for the event machinery, one file at a time.

### Layering (PLAN.md §3.1)
```
PL/I application -> utpublic -> PAL -> pal_wayland.pli -> pal_wayland_shim.c (+ xdg-shell-protocol.c) -> libwayland-client -> Wayland compositor
```

### C shim (`platform/wayland/pal_wayland_shim.c`)
- Owns `wl_display`, `wl_registry`, `wl_compositor`, `xdg_wm_base`, `wl_surface`, `xdg_surface`, `xdg_toplevel`, `wl_shm`, `wl_shm_pool`, `wl_buffer` objects.
- Owns all Wayland listeners (`wl_registry_listener`, `xdg_wm_base_listener` (ping→pong), `xdg_surface_listener` (configure→ack + `UEVENT_RESIZE`), `xdg_toplevel_listener` (close→`UEVENT_CLOSE`, configure size), `wl_buffer_listener` (release for pool reuse)). Listeners **only enqueue** `palwl_event` records into the internal queue; they never call PL/I.
- Exports (prefix `palwl_`, avoiding the windows `palw_*` collision): `palwl_init`, `palwl_create_window`, `palwl_show_window`, `palwl_hide_window`, `palwl_set_title`, `palwl_present`, `palwl_poll_event`, `palwl_wait_event`, `palwl_now_ms`, `palwl_quit`, `palwl_destroy_window`, `palwl_text_measure`, `palwl_text_draw`, **`palwl_inject_event`** (14th export; appends to the same internal queue the listeners use).
- Window struct: Wayland handles + width/height/title + a flag set (mapped, closing). The PL/I side keeps no `UWIN` layout view of shim memory; the handle is fully opaque (unlike the scaffold, which maps its own `UWIN`). `palwl_destroy_window` purges queued events for that window (windows `purge_events_for_window` pattern) before destroying Wayland objects.
- Event record: de-facto 6-field payload (`type, pad, window, x, y, key, button`), `_Static_assert(sizeof(payload) == 32)` and `offsetof` checks; caller storage is 64 bytes and is zero-filled before the payload copy (tests allocate `char(64)`; keeps the buffer compatible with the §7.2 canonical size without adopting its field offsets).
- Presentation: `memfd_create` + `ftruncate` → `wl_shm_create_pool` → `wl_shm_pool_create_buffer`, format `WL_SHM_FORMAT_XRGB8888` (PLAN.md §7.4; pixels are `0xAARRGGBB` little-endian = wl_shm ARGB byte order, so an opaque XRGB buffer needs no conversion), copy rows honoring `stride*4` bytes per row, `wl_surface_attach` + `wl_surface_damage` + `wl_surface_commit`. Keep a `wl_buffer` release listener so the pool/buffer can be freed safely after the compositor releases it. Guards: NULL pixels, `width/height <= 0`, `stride < width` → no-op return (same guard style as windows `palw_present`).
- String crossing: PL/I `CHAR(*) VARYING` arrives length-prefixed (4-byte length then bytes), as proven by `palx_create_window`'s `desc_to_c`. Reuse the same `desc_len`/`desc_data`/`desc_to_c` helpers.
- Wait loop: `poll()` on `wl_display_get_fd()` + self-pipe for quit wakeup; `wl_display_read_events()` + `wl_display_dispatch_pending()`; then dequeue. `palwl_poll_event`: `wl_display_dispatch_pending()` then dequeue (never blocks).
- Text: stub `palwl_text_measure` (`desc_len * 8`, deterministic like headless/x11) and `palwl_text_draw` (no-op) until utgui raster/PAL text work lands; mark experimental.
- Compile with `-Wall -Wextra -Werror`. Grep check: no PL/I entry variable is passed to C (no C→PL/I calls).

### Generated protocol code (build-time, not committed)
`build.py` runs `wayland-scanner client-header` and `wayland-scanner private-code` on `$(pkg-config --variable=pkgdatadir wayland-protocols)/stable/xdg-shell/xdg-shell.xml` into `build/gen-wayland/`, compiles `xdg-shell-protocol.c`, and adds `build/gen-wayland` to the shim's include path. These are third-party generated build outputs (like `build/gen-check`), not utpligen-generated sources, so nothing is hand-edited or committed. Alternative recorded for later: commit pinned generated files if a host lacks `wayland-scanner`.

### PL/I binding (`platform/wayland/pal_wayland.pli`)
- `package exports(...)` listing **all 14** PAL procedures (add `PAL_INJECT_EVENT`).
- `dcl palwl_* entry(...) options(linkage(system)) external('palwl_*');` declarations, including `palwl_inject_event entry(fixed bin(31), pointer, fixed bin(31), fixed bin(31), fixed bin(31), fixed bin(31))`.
- Thin wrapper procedures forwarding to the C shim, exactly like `pal_x11.pli`; `PAL_INJECT_EVENT` forwards to `palwl_inject_event`.
- Drop the scaffold's `UWIN` based views entirely — the shim owns window state; the handle is opaque (this is what x11/windows bindings do).
- Lowercase PL/I keywords/types/builtins (CI `check_lowercase.py`); no `OPTIONS(ASM)`, no `PTR`, no `ENTRY('...')`.

### Build driver changes (`tools/build.py`)
- `backend_link_args`: add a `wayland` branch — `pkg-config --libs wayland-client` with silent fallback to `-lwayland-client` (same pattern as the x11 branch).
- `compile_c`: for `platform/wayland` sources add `pkg-config --cflags wayland-client`, `-I build/gen-wayland`, and `-Wall -Wextra -Werror` (the windows evidence used these flags manually; wiring them in keeps the gate automatic). Also compile the generated `build/gen-wayland/xdg-shell-protocol.c` (no warning flags on generated code; keep `-w` or omit `-Werror` for it).
- `ensure_c_objects`: for backend `wayland`, run the `wayland-scanner` generation step first (skip silently with a clear message when `pkg-config`/`wayland-scanner` is absent, so `--check` on Windows stays unaffected — `--check` only runs PL/I syntax anyway).

### Spec
No `specs/pal.json` change required: `PAL_INJECT_EVENT` is already declared with `since: "1.1.0"` and `platforms: ["linux", ...]`. The wayland backend must implement it. No new `UPAL_*` constants required for v1. No generated files change.

### Tests
Reuse existing contract tests unchanged; add Wayland-specific tests:

- `tests/t_pal_basic.pli` — run with `--backend wayland` (init/create/show/present/poll/wait/now/quit/destroy).
- `tests/t_pal_inject.pli` — run with `--backend wayland` (inject + poll `UEVENT_PAINT`). **First native backend to run this test**; it exercises `palwl_inject_event` and the shim queue end-to-end.
- `tests/t_pal_wayland_present.pli` — present a small raster and verify the shim accepts non-null pixels/valid dimensions and rejects NULL/zero/stride-too-small without crashing (guards against NULL deref; mirrors the windows present-guard evidence).
- Optional: `tests/native/wayland_pal_shim_test.c` — a C-only harness (pattern: `tests/native/win_pal_shim_test.c`) that links the shim without PL/I and asserts enqueue/inject/dequeue ordering, quit wakeup, and the `_Static_assert` layout checks. Useful when the PL/I toolchain is the thing under suspicion.

Tests print `PASS <name>` per the harness convention (`run_tests.py` checks for `PASS <name>` and absence of `FAIL`). **Do not run the full suite with `--backend wayland`**: most tests assume the deterministic headless clock/queue. Use `--test`/`--filter t_pal`.

`examples/hello.pli` native run under `--backend wayland` (requires Wayland compositor); expected output `pass hello`. Note `build.py --examples` runs **all** examples and executes each with a 30 s timeout — all need the compositor.

---

## Phases

### Phase 0 — Baseline and environment audit
**Size:** S

1. Confirm `PLI_BIN` (or `pli` on PATH) and `python3 tools/utpligen.py lint --specs specs` passes.
2. Confirm `ci/check.sh` reaches the wayland compile check (line 65); baseline is 29/29 files OK.
3. On the Linux host: verify dependencies and record versions:
   `pkg-config --modversion wayland-client wayland-protocols`, `pkg-config --variable=pkgdatadir wayland-protocols`, `wayland-scanner --version` (or `pkg-config --variable=wayland_scanner wayland-scanner`), and confirm `stable/xdg-shell/xdg-shell.xml` exists under the protocols datadir.
4. Confirm a Wayland compositor (Weston/Mutter/KWin, or `weston --headless`) is available for native runtime testing.
5. Record current `docs/capabilities.md` wayland row: "scaffold / incomplete native integration; PL/I syntax checked only" — update only after measured evidence exists.

Exit criteria: clean baseline recorded; Linux host has `libwayland-client` + `wayland-protocols` + `wayland-scanner` + a Wayland compositor.

### Phase 1a — C shim
**Size:** M (must be done on Linux host)

Create `platform/wayland/pal_wayland_shim.c`:

1. Skeleton: `wl_display_connect`, registry bind for `wl_compositor`, `xdg_wm_base`, `wl_shm`; NULL-display tolerant.
2. `palwl_create_window`: create `wl_surface` + `xdg_surface` + `xdg_toplevel`, set title, perform the initial commit/configure handshake; store in window struct; return opaque pointer (NULL without display).
3. `palwl_show_window` / `palwl_hide_window`: commit with buffer / attach NULL + commit (unmap); show enqueues `UEVENT_PAINT` like windows.
4. `palwl_set_title`: `xdg_toplevel_set_title`.
5. `palwl_present`: `wl_shm` pool/buffer from PL/I pixels (XRGB8888, stride = pixels/row), attach + damage + commit; buffer release listener frees the pool.
6. `palwl_poll_event`: dispatch pending (non-blocking) + dequeue.
7. `palwl_wait_event`: `poll()` on the Wayland fd + self-pipe quit wakeup with deadline; read/dispatch; dequeue.
8. `palwl_now_ms`: `clock_gettime(CLOCK_MONOTONIC)`.
9. `palwl_quit`: set quit flag; write the wakeup pipe (windows cross-thread quit pattern).
10. `palwl_destroy_window`: purge queued events for the window, destroy `xdg_toplevel`/`xdg_surface`/`wl_surface`, free struct.
11. `palwl_inject_event`: append to the internal queue (same enqueue helper the listeners use).
12. `palwl_text_measure` / `palwl_text_draw`: deterministic stubs (8 px/byte measure, no-op draw).
13. `_Static_assert(sizeof(payload) == 32)` + `offsetof` checks matching the de-facto layout; zero-fill the 64-byte caller buffer before copying the payload.
14. Compile with `-Wall -Wextra -Werror`; grep confirms no PL/I entry variable is passed to C (no C→PL/I calls).

Exit criteria: `gcc -c -Wall -Wextra -Werror platform/wayland/pal_wayland_shim.c -I build/gen-wayland $(pkg-config --cflags wayland-client)` passes; event queue is listener-only.

### Phase 1b — build.py wayland wiring
**Size:** S

1. Add the wayland branch to `backend_link_args` (pkg-config with `-lwayland-client` fallback).
2. Extend `compile_c` with wayland cflags + `-Wall -Wextra -Werror` for `platform/wayland/*.c`; compile the generated `xdg-shell-protocol.c` without `-Werror`.
3. Add the `wayland-scanner` generation step (into `build/gen-wayland/`) to `ensure_c_objects` for backend `wayland`.

Exit criteria: `python3 tools/build.py --target host --backend wayland --config debug` builds PL/I objects + shim + generated protocol code on the Linux host; Windows `--check` unaffected.

### Phase 2 — PL/I PAL binding
**Size:** S

Rewrite `platform/wayland/pal_wayland.pli`:

1. Replace scaffold with x11-style binding: declare each `palwl_*` entry `EXTERNAL` and wrap it; drop the `UWIN` views.
2. Add `PAL_INJECT_EVENT` to `EXPORTS` and body (forward to `palwl_inject_event`).
3. Lowercase keywords; no `OPTIONS(ASM)`, no `PTR`, no `ENTRY('...')`.

Exit criteria: `python3 tools/build.py --target host --backend wayland --config debug --check` reports all PL/I files OK with zero failures (runs on Windows), and `python3 tools/check_lowercase.py` stays green.

### Phase 3 — PAL contract tests
**Size:** S (Linux host with compositor for native run)

1. `python3 tools/run_tests.py --backend wayland --test t_pal_basic` and `--test t_pal_inject`.
2. Add `tests/t_pal_wayland_present.pli`; run with `--backend wayland`.
3. Optional: build and run `tests/native/wayland_pal_shim_test.c` standalone.
4. Harness reports `FAIL 0` for the three tests.

Exit criteria: `t_pal_basic`, `t_pal_inject`, `t_pal_wayland_present` all print `PASS`.

### Phase 4 — Example smoke test + documentation
**Size:** S (Linux host for native run)

1. `python3 tools/build.py --target host --backend wayland --config debug --examples` builds and runs the examples under the compositor; verify `hello` prints `pass hello` and exits 0.
2. Update `docs/capabilities.md` wayland row with measured evidence (native build + native runtime, compositor and library versions). Do not claim readiness while the headless gate is red.

Exit criteria: `hello.pli` runs natively under Wayland; `docs/capabilities.md` reflects measured state.

### Phase 5 — CI integration and full gate
**Size:** S

1. Confirm `ci/check.sh` wayland compile check passes (already present).
2. Optionally add `python3 tools/run_tests.py --backend wayland --filter t_pal` to `ci/check.sh`, gated on Linux + a running compositor (e.g. `test -n "$WAYLAND_DISPLAY"` or `weston --headless`); otherwise syntax/object only.
3. Run `./ci/check.sh` fully on the Linux host; confirm no regressions in headless/cocoa/windows/x11.

Exit criteria: `ci/check.sh` green; wayland status in `docs/capabilities.md` is evidence-backed.

---

## Files to create / modify

| File | Action |
|---|---|
| `platform/wayland/pal_wayland_shim.c` | create (C shim, libwayland-client + generated xdg-shell) |
| `platform/wayland/pal_wayland.pli` | rewrite (x11-style binding + `PAL_INJECT_EVENT`; drop `UWIN` views) |
| `tools/build.py` | edit (`backend_link_args` wayland branch, `compile_c` wayland cflags + warnings, `ensure_c_objects` wayland-scanner step) |
| `tests/t_pal_wayland_present.pli` | create (wayland-specific present test) |
| `tests/native/wayland_pal_shim_test.c` | create, optional (C-only shim harness) |
| `docs/capabilities.md` | edit (wayland row: measured evidence) |
| `ci/check.sh` | optional edit (wayland contract tests gated on compositor) |
| `specs/pal.json` | no change (`PAL_INJECT_EVENT` already present) |
| `tests/t_pal_basic.pli`, `tests/t_pal_inject.pli` | no change (run unchanged with `--backend wayland`) |

No utpligen-generated files are touched; `build/gen-wayland/` outputs are build artifacts, not sources.

---

## Verification commands

Linux host:
```bash
export PLI_BIN=/path/to/pli
python3 tools/utpligen.py lint --specs specs
python3 tools/utpligen.py check --specs specs --out build/gen-check

# Dependency audit (xdg-shell is NOT a pkg-config module)
pkg-config --modversion wayland-client wayland-protocols
pkg-config --variable=pkgdatadir wayland-protocols      # xdg-shell.xml lives under .../stable/xdg-shell/
pkg-config --variable=wayland_scanner wayland-scanner   # or: command -v wayland-scanner

# Protocol generation (build.py does this automatically after Phase 1b)
WLPROT=$(pkg-config --variable=pkgdatadir wayland-protocols)
wayland-scanner client-header "$WLPROT/stable/xdg-shell/xdg-shell.xml" build/gen-wayland/xdg-shell-client-protocol.h
wayland-scanner private-code  "$WLPROT/stable/xdg-shell/xdg-shell.xml" build/gen-wayland/xdg-shell-protocol.c

# Shim compile (standalone check; build.py wires the same flags)
gcc -c -Wall -Wextra -Werror platform/wayland/pal_wayland_shim.c \
    -I build/gen-wayland $(pkg-config --cflags wayland-client) -o /tmp/palwl.o

# PL/I + objects
python3 tools/build.py --target host --backend wayland --config debug --check
python3 tools/build.py --target host --backend wayland --config debug

# Contract tests (compositor required: WAYLAND_DISPLAY or weston --headless)
python3 tools/run_tests.py --backend wayland --test t_pal_basic
python3 tools/run_tests.py --backend wayland --test t_pal_inject
python3 tools/run_tests.py --backend wayland --test t_pal_wayland_present

# Examples (native run needs $WAYLAND_DISPLAY)
python3 tools/build.py --target host --backend wayland --config debug --examples
./ci/check.sh
```

Windows host (this machine):
```bash
python3 tools/utpligen.py lint --specs specs
python3 tools/build.py --target host --backend wayland --config debug --check   # PL/I syntax only
python3 tools/check_lowercase.py
```

---

## Risks and traps (do not rediscover)

- **No C→PL/I calls:** PL/I entry variables are not C function pointers; passing one to C hangs. Wayland listeners must only enqueue `palwl_event` records; PL/I polls via `PAL_POLL_EVENT`/`PAL_WAIT_EVENT`. (PLAN.md §2.3, §3.3)
- **Symbol collision:** `palw_*` is already the windows shim's prefix; `palc_*` is cocoa's. Use `palwl_*` for Wayland or the backends can never coexist in one link audit and grep-based checks get misleading hits.
- **Event layout drift:** PLAN.md §7.2's 64-byte canonical `PAL_EVENT` is not what headless/windows/utcore use. The de-facto payload is 32 bytes (`type,pad,window,x,y,key,button`) in a 64-byte caller buffer. Writing the canonical offsets breaks `UApplication_Exec` dispatch. v1 uses the de-facto layout; aligning everything to §7.2 is a separate follow-up.
- **Stride convention:** x11 shim treats stride as pixels/row, windows as bytes. Wayland follows x11 (pixels/row; `t_pal_basic`'s 2×2×16-byte call requires it). Guard `stride >= width`.
- **`wl_*` request functions are `static inline`:** not exported symbols; link against `libwayland-client` and use the generated xdg-shell client header (PLAN.md §2.5).
- **`xdg-shell` is XML, not a library:** no `pkg-config xdg-shell`. Generate with `wayland-scanner client-header`/`private-code` from the wayland-protocols datadir; link only `-lwayland-client`.
- **Handshake required:** no `configure`→`ack_configure` + initial commit = surface never maps; missing `ping`→`pong` = compositor kills the client. Toplevel `close` must enqueue `UEVENT_CLOSE`, not exit.
- **Blocking dispatch:** never call `wl_display_dispatch()` inside `PAL_WAIT_EVENT`; use `poll()` + `wl_display_read_events()` + `wl_display_dispatch_pending()`. Quit needs a wakeup fd (self-pipe/eventfd) or the wait hangs.
- **No-display tolerance:** `wl_display_connect` may fail; shim must be NULL-safe everywhere (x11 shim pattern). Tests are compositor-gated; failing `PAL_CREATE_WINDOW` without a display is honest evidence.
- **String crossing:** PL/I `CHAR(*) VARYING` is length-prefixed (4-byte length + bytes); reuse the x11 `desc_len`/`desc_data`/`desc_to_c` convention.
- **Lowercase PL/I:** `check_lowercase.py` fails on uppercase keywords/types/builtins.
- **Windows host:** C shim and native Wayland tests cannot be built/run here. Mark native evidence as "requires Linux host".

---

## Definition of done

- `platform/wayland/pal_wayland_shim.c` compiles with `-Wall -Wextra -Werror` against `libwayland-client` + generated `xdg-shell` code.
- `tools/build.py` builds the wayland backend end-to-end (PL/I objects + shim + generated protocol code + `-lwayland-client` link) on the Linux host.
- `platform/wayland/pal_wayland.pli` implements all 14 PAL procedures including `PAL_INJECT_EVENT` (via `palwl_inject_event`).
- `tools/build.py --backend wayland --check` reports all PL/I files OK (also on Windows).
- `tools/run_tests.py --backend wayland` passes `t_pal_basic`, `t_pal_inject`, `t_pal_wayland_present` (Linux host with compositor).
- `examples/hello.pli` builds and runs natively under a Wayland compositor, printing `pass hello`.
- `docs/capabilities.md` wayland row shows measured native build + native runtime evidence.
- `./ci/check.sh` is green on the Linux host with no regressions to headless/cocoa/windows/x11.
