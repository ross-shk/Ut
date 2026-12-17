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
| utwidgets | implemented | covered by headless suite | PL/I syntax checked | not exercised | stable |
| utmodelview | implemented; one compiler-blocked result | 29/30 passed; stale-string failure in `t_utmodelview_view_header_data` | PL/I syntax checked | not exercised | stable; readiness blocked |
| utnetwork | experimental HTTP/TLS behavior | lifetime smoke only; no HTTP response or TLS proof | PL/I syntax checked; C shim linked in tests | not exercised | GET experimental; socket/error contracts still need review |
| utsq | experimental | covered by headless suite | PL/I syntax checked; C shim linked in tests | not exercised | experimental |
| utxml | implemented | covered by headless suite | PL/I syntax checked | not exercised | stable |
| utopengl | experimental | partial scaffold tests; no rendering proof | PL/I syntax checked | not exercised | experimental |
| utprint | experimental | partial scaffold tests; no document-output proof | PL/I syntax checked | not exercised | experimental |
| ut-all | meta-package | not green while model/view is blocked | no independent native build | not exercised | mixed; see modules |
| backend: headless | implemented | runtime gate; currently blocked by model/view | PL/I syntax checked; test executables linked | n/a | stable |
| backend: wayland | native shim implemented (palwl_*); PL/I binding + PAL_INJECT_EVENT; build wiring added | n/a | PL/I syntax checked (29/29); C shim not yet compiled (needs Linux host) | not exercised (needs Wayland compositor) | experimental |
| backend: cocoa | native shim present | n/a | PL/I syntax checked only in this review | not exercised | experimental |
| backend: windows | native shim present; basic window/event/raster integration | n/a | 29/29 PL/I syntax checks and 34/34 object builds passed | `simple_gui` native window verified | experimental |
| backend: x11 | native shim present | n/a | PL/I syntax checked only in this review | not exercised | experimental |

On 2026-12-08, the Windows shim compiled with MinGW GCC 12.2.0 under
`-Wall -Wextra -Werror`. `tools/check_win_gui.py` passed native assertions for
initial-window titles, queued-event cleanup at destruction, padded-stride raster
presentation, and cross-thread quit wakeups. It also linked and ran
`examples/simple_gui.pli`, found a visible top-level window titled
`Simple Ut GUI` measuring 416 by 339 pixels, and observed a clean exit after
5.44 seconds. These checks do not establish native child controls or complete
input behavior.

The latest serial `ci/check.sh` run reached the headless suite with 89 passed,
1 failed, and 0 skipped; the only failure is the model/view case below. All five
backend syntax checks passed 29/29 files. After the gate stopped at the failing
test, the separate headless example build completed 33/33 objects and 9/9
examples.

The model/view failure is reproduced by `tests/blocked/string_result_effects.pli`
under default optimization. It passes with `--no-memory-effects`; that flag is
diagnostic evidence, not an adopted workaround. `MAXLENGTH` independently blocks
checked-buffer work. Both issues are recorded in `docs/compiler-issues.md`.

The `stable` labels describe compatibility intent. They must not be read as a
release-readiness claim while the headless gate is red or optional behavior is
unimplemented. Historical release claims are snapshots in `docs/release.md`;
current status belongs here.
