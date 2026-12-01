# Ut performance budgets

Headless smoke budgets for v1:

- Event dispatch: 1,000,000 emits with 10 receivers under 5 seconds.
- String operations: 100,000 UTF-8 create/length/delete cycles under 5 seconds.
- Layout activation: 1,000 resize/activate cycles under 5 seconds.
- Window stress: 1,000 create/show/hide/destroy cycles under 5 seconds.

Baselines are recorded by `t_stress_*` and `t_perf_*` tests.
