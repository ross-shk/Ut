# Ut capability matrix

This matrix distinguishes source presence from measured behavior. `PL/I syntax`
is not an object build, a native link, or a native GUI run. Backend rows refer
to the backend adapter; module rows use the headless PAL unless stated otherwise.
The API-stability column is the promise recorded in the specs, not proof that the
implementation is complete.

| Module / backend | Implementation state | Headless runtime evidence | Native build evidence | Native runtime evidence | API stability |
|---|---|---|---|---|---|
| utcore | implemented | 35/35 utcore group tests passed, including receiver-lifetime, heap UString edit/slice, container/variant conversion, timer deadline/restart/connection, and argument-access tests | PL/I syntax checked; C shim linked in headless tests | not exercised | stable |
| utgui | implemented | 11/11 utgui group tests passed (incl. painter save/restore, clip, opacity, primitives, and UImage pixel/copy/scale/mirror/metadata); primitive scenes byte-compared against golden PPMs in `tests/golden/utgui_draw_*.ppm` (visually reviewed 2026-12-28) | PL/I syntax checked | not exercised | stable |
| utwidgets | implemented; software-rendered controls with mouse/keyboard routing, combo drop-downs, slider drag, and native-themed palette/shapes via `PAL_THEME_*` | 31/31 utwidgets group tests passed (incl. line-edit state/selection/history, combo item editing, spin/progress format, widget focus/tips, tab page switching, safe close deletion) | PL/I syntax checked; linked and run on Windows | `hello`, `simple_gui`, `calculator`, `tabs`, and `ut_demo` verified on native Windows with screenshots (clicks, dropdown select, slider drag, keyboard, close, native theme rendering) | stable |
| utmodelview | implemented | 38/38 passed in headless suite (incl. `t_utmodelview_listview_gui`) | PL/I syntax checked; linked and run on Windows | `listview` verified on native Windows (selection highlight, click select, clean close) | stable |
| utnetwork | TCP sockets with exact binary I/O/state/error functions; HTTP `Get_Into` with timeout/status/error queries plus legacy string-based HTTP GET | 6/6 utnetwork group tests passed on headless on Windows (lifetime smoke, loopback binary TCP, 64 KiB transfer, bounds, state/ports, clean EOF/RST, HTTP 200/204/404/500, binary NUL bodies, exact/short capacity, close-delimited body, malformed headers, unsupported scheme, enforced timeout and post-timeout reuse); no HTTPS proof | PL/I syntax checked; C shim linked and run in tests on Windows | TCP and scripted raw-HTTP loopback fixtures run on Windows (127.0.0.1 only); public hosts and TLS not exercised | TCP functions stable; HTTP GET/`Get_Into` experimental; plain HTTP only (no TLS) |
| utsq | experimental | covered by headless suite | PL/I syntax checked; C shim linked in tests | not exercised | experimental |
| utxml | implemented | covered by headless suite | PL/I syntax checked | not exercised | stable |
| utopengl | experimental | partial scaffold tests; no rendering proof | PL/I syntax checked | not exercised | experimental |
| utprint | experimental | partial scaffold tests; no document-output proof | PL/I syntax checked | not exercised | experimental |
| ut-all | meta-package | covered by headless suite (137/137 on Windows) | no independent native build | Windows static-link `ut_demo` check | mixed; see modules |
| backend: headless | implemented | runtime gate: 137/137 passed (zero failures/skips) | PL/I syntax checked (30/30); test executables linked | n/a | stable |
| backend: wayland | native shim (palwl_*): wl_seat pointer/keyboard/motion/button input, resize client dimensions, shm present stride fix, close/quit events, PAL_INJECT_EVENT, Adwaita light/dark `PAL_THEME_*`, runtime-loaded Cairo sans-serif `palwl_text_draw`/`palwl_text_measure` (fallback `len*8` measure / no-op draw without libcairo) | n/a | PL/I syntax checked (30/30); C shim passes `gcc -Wall -Wextra -Werror -fsyntax-only` against mock Wayland headers on Windows host (not compiled against real Wayland headers or linked) | not exercised (no native Linux/Wayland testing run) | experimental |
| backend: cocoa | native shim (palc_*): PalContentView mouse/key/drag input, window delegate close/resize, poll/wait loop, `systemFontOfSize` NSFont text measure/draw in theme text color, `PAL_THEME_*` from NSColor/controlAccentColor/effectiveAppearance, PAL_INJECT_EVENT | n/a | PL/I syntax checked (30/30); Objective-C shim not compiled on Windows host | not exercised (no native macOS testing run) | experimental |
| backend: windows | native shim (palw_*): event loop/quit/close, char keys, resize dimensions, left-drag motion with mouse capture, PAL_INJECT_EVENT, `PAL_THEME_*` from GetSysColor, GDI text/raster in Segoe UI with theme text color | n/a | 30/30 PL/I syntax checks, MinGW object builds, and native shim tests passed | all six GUI examples (`hello`, `simple_gui`, `calculator`, `listview`, `tabs`, `ut_demo`) verified with screenshots and clean close | experimental |
| backend: x11 | native shim (palx_*): event queue/pump and poll/wait, WM_DELETE_WINDOW close, button/drag/key input, cached present, Adwaita light/dark `PAL_THEME_*`, runtime-loaded Cairo sans-serif text measure/draw with Xlib core-font fallback, PAL_INJECT_EVENT | n/a | PL/I syntax checked (30/30); C shim passes `gcc -Wall -Wextra -Werror -fsyntax-only` against mock X11/dlfcn headers on Windows host (not compiled against real X11 headers or linked) | not exercised (no native Linux/X11 testing run) | experimental |

On 2026-12-08, the Windows shim compiled with MinGW GCC 12.2.0 under
`-Wall -Wextra -Werror`. `tools\check_win_gui.py` passed native assertions for
initial-window titles, queued-event cleanup at destruction, padded-stride raster
presentation, and cross-thread quit wakeups. It also linked and ran
`examples\simple_gui.pli`, found a visible top-level window titled
`Simple Ut GUI` measuring 416 by 339 pixels, and observed a clean exit after
5.44 seconds. These checks do not establish native child controls or complete
input behavior.

On 2026-12-27, `tools\check_win_gui.py` was extended to cover `ut_demo` and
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
link of `examples\ut_demo.pli` against the repackaged `lib\win\libutall_win.a`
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
  request and host limits). Wayland keyboard translation is a built-in US evdev
  map rather than xkb keymap decoding. Native runs on macOS and Linux hosts are
  still required before treating those backends as runtime-verified.

Later on 2026-12-27, native look-and-feel support was added for all backends
while keeping Ut's software-rendered widget architecture (controls are drawn
into the PAL window raster via `UPainter`, not native child HWNDs/NSViews/
GtkWidgets):

- Spec `specs/pal.json` adds experimental `PAL_THEME_COLOR(role)` (packed
  `0x00RRGGBB`) and `PAL_THEME_METRIC(metric)` (`UPAL_THEME_METRIC_FAMILY`,
  `_RADIUS`, `_DARK`) plus `UPAL_THEME_*` color roles and family IDs. All five
  PL/I backends (headless plus Win32, Cocoa, X11, Wayland) export them and all
  four native C/ObjC shims implement them: Win32 queries `GetSysColor` (and
  derives dark mode from window-background luminance); Cocoa queries
  `windowBackgroundColor`, `controlBackgroundColor`, `labelColor`,
  `controlAccentColor` (10.14+ with fallback), `separatorColor`, and
  `effectiveAppearance` (10.14+), converting to sRGB and alpha-compositing
  translucent colors over the window backdrop; X11 and Wayland use an Adwaita
  light/dark palette selected by case-insensitive `"dark"` in `GTK_THEME`.
- Linux text on both X11 and Wayland now loads `libcairo.so.2` at runtime via
  `dlopen`/`dlsym` and renders `"sans-serif"` 16px text in `PAL_THEME_COLOR`
  text color into the window raster (Cairo `x_advance` for measure on Wayland).
  Wayland `palwl_text_draw` is therefore implemented when libcairo is present,
  no longer an unconditional stub; when libcairo is absent it is a no-op draw
  and `palwl_text_measure` falls back to `len * (size > 8 ? size / 2 : 8)`. X11
  keeps its Xlib core-font path as fallback. `tools/build.py` adds `-ldl` to the
  X11 and Wayland link arguments.
- `uwidget.pli` paints buttons, line edits, combos, checkboxes, radio buttons,
  sliders, and progress bars with rounded theme shapes, system text colors via
  the PAL text hooks, an accent focus/popup border on line edits and combos, and
  a theme-highlighted combo popup selection row. SpinBox and ProgressBar
  constructors were fixed to use the full base-widget struct prefix and link
  into their parent widget so they lay out, paint, and free correctly.
- Verification on this Windows host: `run_tests.py --backend headless` 95/95,
  `tools\check_win_gui.py` all three checks (including `ut_demo` with updated
  accent/groove slider locator) pass, and `build.py --check` passes on all five
  backends. X11 and Wayland C shims pass `gcc -std=gnu11 -Wall -Wextra -Werror
  -fsyntax-only` against mock headers in `build\csyntax*` (this does not prove
  compilation against real Linux headers, linking with `-ldl` and `-lX11`/
  Wayland libs, or runtime `dlopen` of libcairo). The Cocoa Objective-C shim
  changes are **not compiled** here (no macOS SDK/clang toolchain on Windows).
  No native GUI execution on macOS or Linux was performed.

On 2026-12-28, first-slice Qt 5 utility expansion (Tasks 0–4 of
`plans/QT5-EXPANSION.md`, stopping at the plan's §8.2 review checkpoint before
geometry/GUI work) was implemented and verified on this Windows host:

- `UString` heap-backed storage repair plus 21 query/slice/search/edit/split/join
  procedures; 17 `UList`, 17 `UVector`, 4 `UMap` (sorted-key views), and 5
  `UVariant` conversion procedures; 5 `UTimer` deadline/connection procedures
  with slot-backed `UTimer_Timeout_Connect` integrated into
  `UApplication_Process_Events` and `UObject_Disconnect_All`; and
  `UApplication_Argument_Count` / `UApplication_Argument_At` backed by
  `src\utcore\ucore_shim.c` (CRT `__p___argv` array on Windows). Heap blocks for
  these paths use `UCore_Alloc_Bytes` / `UCore_Free_Bytes` so allocation-failure
  injection covers them.
- Measured: headless `run_tests.py --backend headless --workers 4` passed
  **108/108** (baseline 95 plus 13 new tests; default 8-worker run passed 107/108
  with one transient empty-output compile failure in `t_utcore_variant_pointer`
  that passed 1/1 when re-run alone and within the 34/34 `utcore` group).
  `build.py --check` passed 29/29 PL/I files on headless, Windows, Wayland, X11,
  and Cocoa. Spec lint (0 warnings), generated drift, API docs drift,
  `check_lowercase.py`, `check_docs.py`, `audit.py`, and package manifest/checksum
  checks all passed. `UTimer` PAL clock values are headless-clock measurements;
  native GUI execution was not run for these additions.
- Follow-on slices completed 2026-12-28 after user direction to proceed through
  the remaining plan tasks: Task 5 (`UPoint`/`USize`/`URect` value operations,
  half-open containment, canonical empty intersections, 64-bit intermediates),
  Task 6 (`UPainter` save/restore stack, clip enablement enforced on raster
  fill/line/image blits, software opacity blending, integer scale factor
  composition, and line/poly/ellipse/rounded-rect primitives), and Task 7
  (`UImage` pixel read/write via owned `UColor*` blocks, format/stride/size
  queries, sub-rectangle `Copy` with zero-filled out-of-bounds pixels,
  nearest-neighbor `Scaled` with Ignore/Keep/Keep_Expanding modes plus width/
  height convenience scalers, `Mirrored`, and DPR/DPM metadata propagated by
  copy/scale/mirror; `UColor_Delete` pairs with `UImage_Pixel_Color`).
  `UImage` pixels remain packed 24-bit RGB in 32-bit words without alpha
  (`UImage_Has_Alpha` returns 0). Measured on Windows: utcore 35/35, utgui 11/11,
  and utwidgets 23/23 group tests passed (`--workers 2`).
- Task 8 (`utmodelview`, implemented 2026-12-28) added `UItemRole_*`,
  `UItemFlag_*`, and `UMatch_*` constants and 28 procedures: model
  `Data_Role`/`Set_Data_Role` (Display/Edit via cell data, Check_State and
  Tool_Tip via a per-cell metadata side table, Decoration/other `NULL()`),
  `Flags`, owned `Index` + `UModelIndex_Delete`, flat-model `Parent` (always
  `NULL()`) and `Has_Children`, `Match` (substring by default with Exact,
  Case_Insensitive, and Wrap flags; cross-model `INTERNAL` rejected),
  `UStringListModel` bulk `Set_Strings`/`Strings`/`Contains`/`Remove_All`,
  `UStandardItemModel_Find_Items`, `Move_Row` on string-list and standard item
  models (whole-row move emitting one `modelReset`), item-selection column
  selection/inspection plus `Selected_Rows`/`Selected_Columns`, and
  sort/filter proxy `Filter_Text`/`Filter_Key_Column`/`Sort_Role` (default
  Display role; `Filter_Key_Column` now used by proxy rebuild) and
  `Map_To_Source`/`Map_From_Source`. Pre-existing
  `Set_Filter_Case_Sensitivity`/`Filter_Case_Sensitivity` were deduplicated
  and covered as regression. Struct changes are tail-only appends on
  selection and proxy private records. Measured on Windows headless:
  utmodelview 37/37 (36/36 non-proxy tests in full group run plus
  `t_utmodelview_proxy_options` 1/1 after fixing an implicit-variable read of
  `AM.TAG2`), `build.py --check` 30/30. Flag bitmasks use integer
  `mod(F, 2*M) >= M` tests because PL/I `&` is logical AND on integers.
- Task 9 (`utwidgets`, implemented 2026-12-28) added `UEcho_*` constants and
  53 procedures (224 total in `utwidgets` spec): `ULineEdit` cursor/selection
  with UTF-8 byte positions and boundary snapping, placeholder, max length,
  echo modes (raster-only masking), modified flag, bounded 32-step undo/redo,
  key-driven editing through the input handler with read-only enforcement;
  `UComboBox` `Insert_Item`/`Remove_Item`/`Clear`/`Item_Text`/`Find_Text` and
  max count on the `CITEM_*` list; `USpinBox` prefix/suffix/single-step/
  keyboard-tracking/text-from-value; `UProgressBar` text-visible/format
  expansion (`%v`, `%m`, `%%`)/inverted appearance/reset; and `UWidget` focus
  query, `Is_Visible_To`, tool/status/what's-this tips, and `Update_Rect`
  (full-root repaint). Pre-existing `ULineEdit_Set_Read_Only`/`Is_Read_Only`
  were deduplicated and tested as regression; `UComboBox_Set_Model` was
  omitted because `UComboBox` uses private `CITEM_*` storage rather than a
  model. Side-table entries are freed on widget destruction. Measured on
  Windows headless: utwidgets **29/29** (27/29 in initial group run plus the 2
  corrected test expectations re-run 1/1 each; product code unchanged after
  group run), `build.py --check` 30/30.
- Task 10 (`utnetwork` TCP, implemented 2026-12-28) added `UErr_Network = -7`
  (with `UError_Text` mapping), `UTcpState_Unconnected`/`UTcpState_Connected`
  constants, and 9 `UTcpSocket` procedures: `Write_Data`/`Read_Into` via plain
  pointer/length C shim entry points (`utnet_write_data` loops short sends
  with `MSG_NOSIGNAL`; `utnet_read_into` single `recv`, no terminator),
  `Bytes_Available` (`FIONREAD`), `State` (liveness via `getpeername` +
  zero-timeout `select`/`MSG_PEEK` so peer FIN is observed on Windows),
  `Error`/`Error_Text` (`LAST_ERR` field + `UError_Text`), and
  `Local_Port`/`Peer_Port`/`Peer_Address` (`getsockname`/`getpeername`/
  `getnameinfo` `NI_NUMERICHOST`). Socket I/O stays synchronous/blocking; no
  TLS/UDP/listeners/async signals added. Loopback fixture threads live in the
  C shim under `utnet_test_*` and reset accepted sockets to blocking (Winsock
  `accept` inherits nonblocking mode). Measured on Windows headless:
  utnetwork group **4/4** passed twice (plus regression `t_utnetwork_basic`
  inside group), `build.py --check` 30/30.
- Task 11 (`utnetwork` HTTP `Get_Into`, implemented 2026-12-28) added
  `UErr_Buffer_Too_Small = -8`, `UErr_Timeout = -9`,
  `UErr_Malformed_Response = -10`, and `UErr_Unsupported_Scheme = -11` (all with
  `UError_Text` mappings), `UNetworkAccessManager_Default_Timeout = 5000`, and 6
  experimental `UNetworkAccessManager` procedures: `Set_Timeout`, `Timeout`,
  `Last_Status`, `Last_Error`, `Last_Error_Text`, and `Get_Into`. Timeout is
  enforced with a monotonic clock and nonblocking connect/send/recv under
  `select` deadlines in `utnetwork_shim.c`; no fake flag on blocking I/O. Body
  framing covers Content-Length and connection-close only (Transfer-Encoding
  returns `-10`), plain `http://` only (no HTTPS/TLS, redirects, chunked decode,
  auth, cookies, or proxies). Legacy `UNetworkAccessManager_Get` is unchanged.
  Measured on Windows headless: utnetwork group **6/6** passed twice; static
  and backend gates recorded with the final expansion commit. All Qt 5
  expansion plan tasks (0-11) are implemented.

On 2026-12-30, all six main-window GUI examples were rebuilt and verified on
native Windows alongside equivalent Qt 6.8.3 C++ Widgets reference programs
(`examples/qt_reference/`, compiled with MSVC `cl.exe`) and side-by-side
screenshots (`docs/screenshots/qt-reference/` and `docs/screenshots/ut-fixed/`,
documented in `docs/gui-examples.md`):

- Library fixes: same-parent `UObject_Set_Parent` no longer clears
  `next_sibling` (it previously orphaned sibling widgets);
  `UMainWindow_Set_Central_Widget` reparents, shows, and sizes the central
  widget above the status strip (re-applied on show/paint); `UWidget_Delete`
  no longer emits signal `1` (`Clicked`/`Current_Changed`) on deletion, and
  disconnects signals and forgets root-layout registry entries; layout
  add-widget calls reparent items to the layout's owner widget; container
  families (`UFrame`, `UGroupBox`, `UTabWidget`, `USplitter`, `UScrollArea`)
  allocate on the common widget base struct plus extra-state side table;
  `UTabWidget` positions pages below its 28-pixel header strip, toggles page
  visibility, paints headers, and switches pages on header clicks; `UListView`
  has a size hint, row/highlight painting, and click row selection;
  `UWidget_Show` registers the paint handler for top-level widgets; and
  `specs/utmodelview.json` type tags moved from colliding 40–47 to 60–67 so
  `UObj_Tag_ListView` (63) no longer collides with `UObj_Tag_Slider` (43).
  `examples/ut_demo.pli` cleanup also had a duplicate `ULayout_Delete` causing
  `STATUS_HEAP_CORRUPTION` on close (now called once), and
  `examples/calculator.pli` had a 2-argument `SUBSTR` rejected by `pli` (now
  3-argument).
- Measured on Windows: `run_tests.py --backend headless --workers 4
  --compile-workers 4` passed **137/137, FAIL 0, SKIP 0** (including new
  `t_utwidgets_close_no_signals`, `t_utwidgets_tabwidget_pages`, and
  `t_utmodelview_listview_gui`; utwidgets 31/31, utmodelview 38/38).
  `tools\check_win_gui.py` passed all three checks (`simple_gui` 416x339
  window exiting with `pass simple_gui` in 6.50s; `ut_demo` 0.000–0.016s idle
  CPU, clicks, typing, dropdown select, slider drag, clean `WM_CLOSE` exit
  with `PASS ut_demo`). After rebuilding `lib\win\libutall_win.a` from 36
  release objects, a README-style static link of `examples\ut_demo.pli`
  passed the same `verify_ut_demo` check. All six native Ut GUI examples ran,
  rendered, responded to real posted mouse messages for `_after` screenshots
  (`Button clicked!`, calculator `12`, `Epsilon` selected, `Page 2` content,
  `Hello, ADA LOVELACE!!!` with status `Greeting updated`), and exited with
  return code 0.
- Static/other gates measured on this host: `build.py --check` **30/30** on
  all five backends (`headless`, `wayland`, `cocoa`, `win`, `x11`), spec lint
  (0 warnings), generated drift, docs drift, `check_docs.py` (OK: 38 files,
  7 programs, 1 headless run, 2 copied examples — after syncing the
  `PLAN.md` `hello` block and `examples/uobject_basic.pli` to its
  `docs/usage.md` block), `audit.py --gate`, `test_repository_line_endings.py`,
  `package.py --check` and `--verify-checksums` (158 files), `utpkg`
  resolve/install, `test_qt_diff.py`, and `qt_diff.py run --domain core
  --backend headless` all passed. Forbidden-token grep passed.
- Pre-existing red gates not fixed here: `check_lowercase.py` fails on legacy
  `include/gen_*.inc` and untouched non-GUI examples (441 findings on HEAD
  blobs, 396 now — **0 new** findings; none in touched PL/I files), and
  `build.py --backend headless --examples` reported 22/25 OK because three
  **untouched non-GUI** examples (`utopengl_context.pli`,
  `utopengl_widget.pli`, `utxml_document.pli`) fail compile with `PUT LIST`
  of a `POINTER` (TR 25.084 rule (110)); all six target GUI examples compiled,
  with `simple_gui` running cleanly and the five `UApplication_Exec` demos
  producing only the runner's non-failing 30s headless timeout WARNs.
  Native macOS, Wayland, and X11 GUI execution was **not run**.

The `stable` labels describe compatibility intent, not a release-readiness
claim while optional behavior is unimplemented. Historical release claims are
snapshots in `docs/release.md`; current status belongs here.
