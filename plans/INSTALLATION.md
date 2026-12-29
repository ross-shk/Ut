# Ut Zero-Friction Installation and Build Plan

## Invariant

The final user-facing contract is exactly:

```sh
curl -fsSL https://ut.example/install.sh | sh
pli app.pli -o app
```

Every design decision in this plan must preserve these two commands as the
supported end-to-end workflow.

Additional invariant: the installation and normal build must not depend on any
local tool except the `pli` compiler. In particular, no `python3`, `cc`,
`pkg-config`, `cmake`, `make`, SDK path discovery, or repository checkout may
be required on the end-user machine.

## 1. Goal

Make Ut installable from GitHub like a normal development library and usable with
ordinary `pli` commands, without per-project environment variables, manual C shim
compilation, SDK path discovery, or source globs.

Target end-user experience:

```sh
curl -fsSL https://ut.example/install.sh | sh
pli app.pli -o app
```

or on Windows:

```powershell
iwr https://ut.example/install.ps1 | iex
pli app.pli -o app
```

The compiler remains generic. Ut-specific discovery is provided by a standard
installation layout, prebuilt shims/libraries, and a small optional build helper.

## 2. Non-goals

- Do not modify `pli` to understand Ut modules.
- Do not require users to clone the full Ut repository for normal application
  development.
- Do not change the public PL/I API or generated file formats.
- Do not remove source-based development workflows for Ut contributors.

## 3. Current pain points

- `PLI_BIN` and `PLI_INCLUDE_PATH` must be set manually.
- Application builds require listing every Ut module `.pli` source.
- C shims must be compiled separately.
- OS SDK libraries must be discovered manually.
- Module dependencies are known only through manifests and `utpkg`.
- Backend selection is encoded in build commands rather than installation layout.

## 4. Proposed installation model

### 4.1 Standard layout

Install Ut under a versioned prefix:

```text
<prefix>/
  bin/
    utpli-config
  include/
    ut/
      utcore_ids.inc
      utcore_api.inc
      utcore_types.inc
      ...
  lib/
    ut/
      headless/
        libutcore.a
        libutnetwork.a
        libutpal.a
        ...
      wayland/
      cocoa/
      windows/
      x11/
    pkgconfig/
      utcore.pc
      utnetwork.pc
      ut-all.pc
  share/
    ut/
      specs/
      docs/
      tests/
      manifests/
      shims/
```

The compiler's default include path should include `<prefix>/include/ut`, or Ut
should install a wrapper named `pli` that adds it. Prefer a wrapper or
`pli` configuration file over changing compiler defaults globally.

### 4.2 Module packaging

Each module becomes an installable package containing:

- generated headers (`<module>_*.inc`);
- module implementation (`.pli`);
- prebuilt static/shared libraries for each backend;
- C shim objects/libraries for native dependencies;
- spec and docs;
- tests;
- manifest and checksums.

`ut-all` remains an umbrella package.

### 4.3 Backend-specific libraries

Prebuild one library per module/backend combination:

```text
lib/ut/headless/libutnetwork.a
lib/ut/headless/libutnetwork_shim.a (or combined)
```

The backend-specific PAL and module shims are linked automatically based on the
selected backend. Headless is the default for ordinary application builds unless
the user requests a GUI backend.

## 5. Build experience

### 5.1 Zero-config compile

After installation, the normal command is:

```sh
pli app.pli -o app
```

`pli` cannot know which Ut modules an application uses unless all Ut libraries
are linked by default. Therefore the installer provides a `pli` wrapper that
adds the Ut include path, links the full Ut library set for the default backend,
and appends required system link flags. This increases final binary size
slightly, but avoids module discovery during compilation.

```sh
pli app.pli -o app
```

Equivalent expanded command:

```sh
pli app.pli \
  -I<prefix>/include/ut \
  -L<prefix>/lib/ut/headless \
  -lutall_headless \
  <system link flags> \
  -o app
```

### 5.3 Optional pkg-config metadata

pkg-config metadata may be generated for advanced users, but it is not part of
the zero-dependency workflow. The normal build must work without `pkg-config`.

## 6. Installer design

### 6.1 GitHub release artifacts

Publish versioned archives matching the release tag (shown for `v0.1`):

```text
ut-0.1-linux-x86_64.tar.gz
ut-0.1-macos-arm64.tar.gz
ut-0.1-macos-x86_64.tar.gz
ut-0.1-windows-x86_64.zip
```

Each archive contains `include/ut/` headers and `lib/<backend>/libutall_<backend>.a`
static libraries at its root. SHA-256 digests for all archives are published
alongside them in the release-level `checksums.sha256` asset.

### 6.2 Install scripts

Provide:

- `install.sh` for Linux/macOS;
- `install.ps1` for Windows.

Responsibilities:

1. Detect OS and architecture.
2. Download the matching release archive.
3. Verify SHA-256 checksums.
4. Extract to a default prefix:
   - Linux: `/usr/local` or `~/.local`;
   - macOS: `/usr/local` or `~/.local`;
   - Windows: `%LOCALAPPDATA%\Ut` or `C:\Ut`.
5. Update PATH and compiler configuration.
6. Run `utpli-config --verify`.
7. Print next steps.

### 6.3 Uninstall

Provide `uninstall.sh`/`uninstall.ps1` that removes only files recorded in an
install manifest. Do not remove user application files.

### 6.4 Unsupported targets

No end-user fallback requiring additional tools is provided, in order to
preserve the no-local-dependencies invariant. Unsupported hosts must use a
contributor source build (which may require `cc`, `python3`, and the full
repository) or wait for a published archive for that target.

## 7. Compiler integration options

### Option A: wrapper (required for the invariant)

Rename the original compiler binary to `pli.real` and install a `pli` wrapper:

```sh
#!/bin/sh
exec "<prefix>/bin/pli.real" \
  -I<prefix>/include/ut \
  -L<prefix>/lib/ut/headless \
  -lutall_headless \
  <system link flags> \
  "$@"
```

Pros: no compiler changes, preserves `pli app.pli -o app`, no environment
variables.
Cons: links the full Ut set by default, which may pull unused modules.

### Option B: environment profile (optional, not required by the invariant)

Installer writes `/etc/profile.d/ut.sh` or user shell profile:

```sh
export PLI_INCLUDE_PATH="<prefix>/include/ut${PLI_INCLUDE_PATH:+:$PLI_INCLUDE_PATH}"
```

Pros: no wrapper.
Cons: environment-dependent and fragile.

### Option C: pli config file (optional, not required by the invariant)

If `pli` supports a config file, installer writes:

```text
include_path = <prefix>/include/ut
```

Preferred if supported.

Recommendation: support Option C if available, otherwise Option A, with Option B
as fallback.

## 8. Prebuilt shim strategy

### 8.1 Native libraries

Build and publish:

- PAL backend libraries;
- module C shims (`utnetwork`, `utsq`, `utprint`, `utopengl`, `x11`);
- SQLite dependency linkage metadata.

Use static libraries for simplicity in v1; shared libraries can be added later.

### 8.2 Symbol ownership

Each prebuilt library must export only the documented shim entry points. Keep
shims minimal and platform-separated:

```text
libutnetwork.a:
  utnet_connect
  utnet_write
  utnet_read
  utnet_read_all
  utnet_close
  utnet_free
```

### 8.3 Platform separation

- POSIX socket code remains in a POSIX-specific shim.
- Windows uses a Winsock shim.
- X11/Cocoa/Wayland/Windows PAL shims remain backend-specific.
- Build metadata records which shim is included in each library.

### 8.4 Pre-built multi-target distribution

Use pre-built native libraries as the canonical distribution:

1. Build and publish per-target archives for each supported OS/architecture and
   backend.
2. The installer selects and downloads only the archive matching the host.
3. The `pli` wrapper links the selected prebuilt libraries directly, with no first-build
   compilation of Ut modules.
4. Keep module sources and shims in the archive for debugging, audits, and
   reproducible builds, but do not require users to compile them.
5. Optionally retain a local build cache for modified or unsupported targets.

Rationale: pre-built native libraries give the simplest end-user experience and
avoid source compilation, bitcode compatibility, and first-build latency.

## 9. Source availability

Although users link prebuilt libraries, install source and tests for:

- debugging;
- reproducible builds;
- offline development;
- license compliance.

Source remains under `share/ut/src` and `share/ut/tests`.

## 10. Dependency resolution

Reuse existing manifests:

- `packaging/manifests/*.json`
- `packaging/registry.json`
- `tools/utpkg.py`

Add installer-time dependency resolution so `utpkg install utnetwork` installs
transitive dependencies automatically. Already supported by topological sort.

Add new commands:

```sh
utpkg cflags <module>
utpkg libs <module> [--backend headless]
utpkg verify-install <prefix>
```

## 11. Checksums and trust

- Every release archive has SHA-256.
- `packaging/checksums.sha256` is shipped and verified by installer.
- Optional GPG/Sigstore signatures for release archives.
- `utpli-config --verify` checks headers, libraries, shims, and checksums.

## 12. CI/CD changes

Add release pipeline:

1. Build all backends on Linux, macOS, Windows.
2. Run `ci/check.sh`.
3. Build prebuilt libraries.
4. Generate `.pc` files.
5. Create archives.
6. Generate checksums and signatures.
7. Publish GitHub release.
8. Update `packaging/registry.json` metadata.

Add installation tests:

- fresh Linux container install;
- fresh macOS runner install;
- fresh Windows runner install;
- compile and run a sample app after install;
- uninstall and verify cleanup.

## 13. Migration plan

### Phase 0: documentation and config helper

- Add `utpli-config` script.
- Document standard layout.
- Add pkg-config templates.

### Phase 1: prebuilt libraries

- Modify build system to produce installable libraries.
- Add `make install` or `cmake --install` equivalent.
- Ensure shim symbols are archived.

### Phase 2: installer

- Add `install.sh` and `install.ps1`.
- Add release workflow.
- Test on all platforms.

### Phase 3: zero-config UX

- Add wrapper/config integration.
- Update docs and examples.

### Phase 4: hardening

- Sign releases.
- Add uninstall.
- Add upgrade handling.
- Add version selection.

## 14. Risks and mitigations

- Prebuilt binaries may not match user compiler ABI. Mitigation: build with the
  same `pli` toolchain and document supported versions.
- OS SDK updates may break shim linkage. Mitigation: link system libraries via
  standard linker defaults and test on CI.
- Users may need GUI backends. Mitigation: backend-specific libraries and
  `--backend` selection.
- Multiple Ut versions may conflict. Mitigation: versioned prefixes and
  `utpli-config --prefix`.

## 15. Success criteria

- A new user can install Ut with one command.
- A minimal app compiles with `pli app.pli -o app`.
- No environment variables are required.
- No manual shim compilation is required.
- `ci/check.sh` remains green.
- Installation and uninstallation are tested in CI.
