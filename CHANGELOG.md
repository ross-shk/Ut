# Changelog

## 0.1

- First macOS release: prebuilt Cocoa (primary, native GUI) and headless (secondary, CI/testing) binaries.
- `install.sh` release asset: `curl -fsSL <release-url>/install.sh | sh` installs Ut depending on `pli` on PATH only.
- Reconciled all package specs, manifests, and registry to semver `0.1.0` (major.minor scheme).
- Regenerated `packaging/checksums.sha256` (112 files).

## 1.0.0

- Bootstrap M0 infrastructure, CI, generator, PAL headless.
- Implement utcore, utgui, utwidgets, layouts, menus, model/view, network, SQL, XML.
- Add fuzz, stress, performance, golden, and scale tests.
- Add packaging manifests and Ut API documentation.
- Add v2 features: self-hosting PL/I generator, queued connections, native menu-bar toggling, X11 backend, ABI evolution, package manager and registry.
