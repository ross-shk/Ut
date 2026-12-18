# Changelog

## 0.1

- First macOS release: prebuilt Cocoa (primary, native GUI) and headless (secondary, CI/testing) binaries.
- `install.sh` release asset: `curl -fsSL <release-url>/install.sh | sh` installs Ut depending on `pli` on PATH only.
- `install.ps1` Windows package installer: downloads and verifies the Windows x64 release ZIP and installs headless and WinAPI static libraries.
- Manual `release-windows` workflow: builds the Windows x64 ZIP, merges release checksums, and uploads the ZIP, checksum file, and installer to v0.1.
- Pinned `pli v1.0a` CI bootstrap with repository-owned SHA-256 hashes for Linux x86_64, macOS arm64, and Windows x86_64.
- Reconciled all package specs, manifests, and registry to semver `0.1.0` (major.minor scheme).
- Regenerated `packaging/checksums.sha256` (112 files).

## 1.0.0

- Bootstrap M0 infrastructure, CI, generator, PAL headless.
- Implement utcore, utgui, utwidgets, layouts, menus, model/view, network, SQL, XML.
- Add fuzz, stress, performance, golden, and scale tests.
- Add packaging manifests and Ut API documentation.
- Add v2 features: self-hosting PL/I generator, queued connections, native menu-bar toggling, X11 backend, ABI evolution, package manager and registry.
