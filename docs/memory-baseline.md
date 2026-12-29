# Ut memory baseline

Snapshot recorded on 2026-12-01 from the headless stress suite. These numbers
are historical, not current release evidence. Memory counters come from the
private `UMEM_*` values read through `UMem_Stats`.

At the time of the snapshot:

- `t_stress_objects` ran 10,000 create/connect/emit/delete cycles and returned
  `UMEM_LIVE_OBJECTS` and `UMEM_LIVE_BYTES` to baseline. The test on disk now
  runs 1,000 cycles.
- `t_stress_windows` ran 1,000 top-level create/show/hide/destroy cycles.
- `t_stress_signals` ran 100,000 emits to 10 receivers without leaking slots.
- `t_stress_layout` ran 1,000 resize/activate cycles with stable geometry.

Recorded wall times on the snapshot machine: 2.58 s for the stress suite and
12.04 s for the full headless suite.
