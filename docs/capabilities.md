# Ut capability matrix

This matrix distinguishes source presence from measured behavior. `PL/I syntax`
is not an object build, a native link, or a native GUI run. Backend rows refer
to the backend adapter; module rows use the headless PAL unless stated otherwise.
The API-stability column is the promise recorded in the specs, not proof that the
implementation is complete.

| Module / backend | Implementation state | Headless runtime evidence | Native build evidence | Native runtime evidence | API stability |
|---|---|---|---|---|---|
| utcore | implemented | 20/20 passed, including receiver-lifetime regression | PL/I syntax checked | not exercised | stable |
| utgui | implemented | covered by headless suite | PL/I syntax checked | not exercised | stable |
| utwidgets | implemented; software-rendered controls with mouse/keyboard routing, combo drop-downs, and slider drag | covered by headless suite (95/95 total) | PL/I syntax checked; linked and run on Windows | `ut_demo` verified on Windows (dropdown select, slider drag, keyboard, close) | stable |
| utmodelview | implemented | 30/30 passed in headless suite | PL/I syntax checked | not exercised | stable |
| utnetwork | experimental HTTP/TLS behavior | lifetime smoke only; no HTTP response or TLS proof | PL/I syntax checked; C shim linked in tests | not exercised | GET experimental; socket/error contracts still need review |
| utsq | experimental | covered by headless suite | PL/I syntax checked; C shim linked in tests | not exercised | experimental |
| utxml | implemented | covered by headless suite | PL/I syntax checked | not exercised | stable |
| utopengl | experimental | partial scaffold tests; no rendering proof | PL/I syntax checked | not exercised | experimental |
| utprint | experimental | partial scaffold tests; no document-output proof | PL/I syntax checked | not exercised | experimental |
| ut-all | meta-package | covered by headless suite (95/95) | no independent native build | Windows static-link `ut_demo` check | mixed; see modules |
| backend: headless | implemented | runtime gate: 95/95 passed | PL/I syntax checked (29/29); test executables linked | n/a | stable |
| backend: wayland | native shim (palwl_*): wl_seat pointer/keyboard/motion/button input, resize client dimensions, shm present stride fix, close/quit events, PAL_INJECT_EVENT; `palwl_text_draw` still a stub | n/a | PL/I syntax checked (29/29); C shim not compiled on Windows host (needs Linux Wayland headers) | not exercised (no native Linux/Wayland testing run) | experimental |
| backend: cocoa | native shim (palc_*): PalContentView mouse/key/drag input, window delegate close/resize, poll/wait loop, NSFont text measure/draw, PAL_INJECT_EVENT | n/a | PL/I syntax checked (29/29); Objective-C shim not compiled on Windows host | not exercised (no native macOS testing run) | experimental |
| backend: windows | native shim (palw_*): event loop/quit/close, char keys, resize dimensions, left-drag motion with mouse capture, PAL_INJECT_EVENT, GDI text/raster | n/a | 29/29 PL/I syntax checks, MinGW object builds, and native shim tests passed | `simple_gui` and interactive `ut_demo` (dropdown select, slider drag, typing, close) verified | experimental |
| backend: x11 | native shim (palx_*): event queue/pump and poll/wait, WM_DELETE_WINDOW close, button/drag/key input, cached present, Xlib core-font text measure/draw, PAL_INJECT_EVENT | n/a | PL/I syntax checked (29/29); C shim not compiled on Windows host (needs X11 headers) | not exercised (no native Linux/X11 testing run) | experimental |

On 2026-12-08, the Windows shim compiled with MinGW GCC 12.2.0 under
`-Wall -Wextra -Werror`. `tools/check_win_gui.py` passed native assertions for
initial-window titles, queued-event cleanup at destruction, padded-stride raster
presentation, and cross-thread quit wakeups. It also linked and ran
`examples/simple_gui.pli`, found a visible top-level window titled
`Simple Ut GUI` measuring 416 by 339 pixels, and observed a clean exit after
5.44 seconds. These checks do not establish native child controls or complete
input behavior.

On 2026-12-27, `tools/check_win_gui.py` was extended to cover `ut_demo` and
passed against MinGW GCC 12.2.0: native shim assertions passed, `simple_gui`
passed, and `ut_demo` showed a visible `Ut GUI Demo` window with idle CPU use of
0.016s over a 1.0s idle interval, repainted new state on a checkbox click, typed
into and refreshed the greeting after a `WM_CHAR` plus "Say hello" click, and
closed its native window with exit code 0 and `PASS ut_demo` on `WM_CLOSE`.
Headless `run_tests.py` passed 93/93 tests including new
`t_utcore_uapplication_events` and `t_utwidgets_input_events`. Widgets remain
software-rendered into the top-level PAL window, not native child HWNDs.
After form-grid layout and control styling cleanup later the same day,
`check_win_gui.py` passed again with `0.000s` idle CPU over 1.0s, and a static
link of `examples/ut_demo.pli` against the repackaged `lib/win/libutall_win.a`
passed the same interactive check.

Later on 2026-12-27, combo drop-down selection (stored item strings, in-window
popup overlay with highlight, Escape/outside-click dismissal, and synced combo
text) and continuous mouse-drag slider tracking were added and committed along
with cross-platform PAL input/event updates:

- Headless `run_tests.py --backend headless` passed 95/95 tests, including new
  `t_utwidgets_combo_dropdown` and `t_utwidgets_slider_drag`, and
  `t_utmodelview` passed 30/30 (the previously recorded stale-string failure
  in `t_utmodelview_view_header_data` no longer reproduces; `MAXLENGTH` and
  other compiler notes remain recorded in `docs/compiler-issues.md`).
- On Windows, `check_win_gui.py` passed with `0.000s` idle CPU over 1.0s, combo
  drop-down open/select of `Howdy`, and left-button slider drag via posted
  `WM_MOUSEMOVE` messages, followed by clean `WM_CLOSE` shutdown. All five
  backends pass `build.py --check` (29/29 PL/I syntax files each), generated
  file and docs drift checks, spec lint, and checksum verification.
- Native macOS, Linux/X11, and Linux/Wayland execution was **not run** (per
  request and host limits): the Cocoa Objective-C and X11/Wayland C shims were
  not compiled on this Windows host, and Wayland `palwl_text_draw` remains an
  unimplemented stub (`palwl_text_measure` falls back to `len * 8`). Wayland
  keyboard translation is a built-in US evdev map rather than xkb keymap
  decoding. Native runs on macOS and Linux hosts are still required before
  treating those backends as runtime-verified.

The `stable` labels describe compatibility intent, not a release-readiness
claim while optional behavior is unimplemented. Historical release claims are
snapshots in `docs/release.md`; current status belongs here.
