# Platform matrix notes

| Host | Backend used by the gate | Native shim status | Notes |
|---|---|---|---|
| Linux (`ubuntu-latest`) | headless | Wayland headers installed for compile-only shim work | No display on CI; runtime tests use headless. |
| macOS (`macos-latest`) | headless | Cocoa shim compile-only | Real-window smoke is manual/self-hosted. |
| Windows (`windows-latest`) | headless | Windows shim compile-only | Real-window smoke is manual/self-hosted. |

The gate is headless-first (P9). A platform smoke test never blocks a PR; it is a release
gate (§11.1). When the compiler is unavailable on a host, that job runs
`build.py --check` and records the skip reason instead of reporting a green runtime suite.
