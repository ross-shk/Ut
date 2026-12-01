# Ut memory baseline

Recorded on 2026-12-01 from the headless stress suite.

- `t_stress_objects`: 10,000 create/connect/emit/delete cycles; `UMEM_LIVE_OBJECTS` and
  `UMEM_LIVE_BYTES` return to baseline.
- `t_stress_windows`: 1,000 top-level create/show/hide/destroy cycles.
- `t_stress_signals`: 100,000 emits with 10 receivers; no slot leak.
- `t_stress_layout`: 1,000 resize/activate cycles; stable geometry.

Stress suite wall time: 2.58 s. Full headless suite wall time: 12.04 s.
