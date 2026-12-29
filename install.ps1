# install.ps1 — Ut v0.1 Windows installer
#
# Usage: iwr -UseBasicParsing <release-url>/install.ps1 | iex
#
# Installs prebuilt Ut binaries (headers + static libraries + WinAPI shim)
# into the current directory by default, or into Prefix via -Prefix:
#
#     iwr -UseBasicParsing https://github.com/ross-shk/Ut/releases/download/v0.1/install.ps1 | iex
#     pli examples/uobject_basic.pli -o uobject_basic.exe -L ./lib/headless -lutall_headless
#     .\uobject_basic.exe
#
#     .\install.ps1 -Prefix "$env:LOCALAPPDATA\Ut"
#
# Depends on (for the install itself): Windows PowerShell 5.1 or later.
# Depends on (for the end user): `pli` on PATH only.

param(
    [string]$Prefix = "",
    [string]$ReleaseBase = "https://github.com/ross-shk/Ut/releases/download/v0.1"
)

Set-StrictMode -Version 2.0
$ErrorActionPreference = "Stop"

$Platform = [Environment]::OSVersion.Platform
if ($Platform -ne [PlatformID]::Win32NT) {
    throw "error: this installer is for Windows only (detected $Platform)"
}
if (-not [Environment]::Is64BitOperatingSystem) {
    throw "error: unsupported architecture; only Windows x64 is supported"
}
if (-not (Get-Command pli -ErrorAction SilentlyContinue)) {
    throw "error: 'pli' is required but not on PATH"
}

if ([string]::IsNullOrWhiteSpace($Prefix)) {
    if ([string]::IsNullOrWhiteSpace($env:UT_PREFIX)) {
        $Prefix = "."
    } else {
        $Prefix = $env:UT_PREFIX
    }
}

$Archive = "ut-0.1-windows-x86_64.zip"
$ReleaseBase = $ReleaseBase.TrimEnd("/")
$Prefix = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Prefix)
$Work = Join-Path ([IO.Path]::GetTempPath()) ("ut-install-" + [Guid]::NewGuid().ToString("N"))
$ArchivePath = Join-Path $Work $Archive
$ChecksumsPath = Join-Path $Work "checksums.sha256"

function Get-ReleaseFile {
    param(
        [string]$Uri,
        [string]$OutFile
    )
    Invoke-WebRequest -UseBasicParsing -Uri $Uri -OutFile $OutFile -ErrorAction Stop
}

function Get-Sha256Hex {
    param([string]$Path)
    $Stream = [IO.File]::OpenRead($Path)
    try {
        $Hasher = [Security.Cryptography.SHA256]::Create()
        try {
            $Hash = $Hasher.ComputeHash($Stream)
        } finally {
            $Hasher.Dispose()
        }
    } finally {
        $Stream.Dispose()
    }
    return ([BitConverter]::ToString($Hash) -replace '-', '').ToLowerInvariant()
}

try {
    New-Item -ItemType Directory -Force -Path $Work | Out-Null

    Write-Host "==> Downloading Ut $Archive ..."
    Get-ReleaseFile -Uri "$ReleaseBase/$Archive" -OutFile $ArchivePath

    Write-Host "==> Verifying checksum ..."
    $ChecksumsAvailable = $false
    try {
        Get-ReleaseFile -Uri "$ReleaseBase/checksums.sha256" -OutFile $ChecksumsPath
        $ChecksumsAvailable = $true
    } catch {
        Write-Warning "release checksums.sha256 not found; skipping verification"
    }

    if ($ChecksumsAvailable) {
        $ArchivePattern = [regex]::Escape($Archive)
        $ChecksumLine = Get-Content -LiteralPath $ChecksumsPath |
            Where-Object { $_ -match "^[0-9a-fA-F]{64}\s+\*?$ArchivePattern$" } |
            Select-Object -First 1
        if ($null -eq $ChecksumLine) {
            Write-Warning "no checksum entry for $Archive in release; skipping verification"
        } else {
            $Expected = ($ChecksumLine -split '\s+', 2)[0].ToLowerInvariant()
            $Actual = Get-Sha256Hex -Path $ArchivePath
            if ($Actual -ne $Expected) {
                throw "SHA-256 mismatch for ${Archive}: expected $Expected, got $Actual"
            }
            Write-Host "    SHA-256 verified."
        }
    }

    Write-Host "==> Extracting to $Prefix ..."
    $Extract = Join-Path $Work "extract"
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    [IO.Compression.ZipFile]::ExtractToDirectory($ArchivePath, $Extract)

    $IncludeSource = Join-Path $Extract "include/ut"
    $LibSource = Join-Path $Extract "lib"
    foreach ($Required in @($IncludeSource, (Join-Path $LibSource "headless"), (Join-Path $LibSource "win"))) {
        if (-not (Test-Path -LiteralPath $Required -PathType Container)) {
            throw "error: invalid package; missing directory $Required"
        }
    }

    $IncludeDestination = Join-Path $Prefix "include"
    $LibDestination = Join-Path $Prefix "lib"
    New-Item -ItemType Directory -Force -Path @($IncludeDestination, $LibDestination) | Out-Null
    Copy-Item -Path (Join-Path $IncludeSource "*") -Destination $IncludeDestination -Recurse -Force
    Copy-Item -Path (Join-Path $LibSource "*") -Destination $LibDestination -Recurse -Force

    Write-Host ""
    Write-Host "==> Ut v0.1 installed to $Prefix"
    Write-Host "    Headers: $IncludeDestination"
    Write-Host "    Libraries: $LibDestination"
    Write-Host "    Run from the install directory (pli searches ./include/):"
    Write-Host "      pli examples/uobject_basic.pli -o uobject_basic.exe -L ./lib/headless -lutall_headless"
    Write-Host "      .\uobject_basic.exe"
    Write-Host "    Build a native WinAPI GUI with static Ut libraries:"
    Write-Host "      pli examples/ut_demo.pli -o ut_demo.exe .\lib\win\libutall_win.a -L .\lib\win -luser32 -lgdi32 -lsqlite3 -lws2_32"
    Write-Host "      .\ut_demo.exe"
    Write-Host "    The resulting binary needs Windows system libraries, but no separate Ut DLL."
} finally {
    Remove-Item -LiteralPath $Work -Recurse -Force -ErrorAction SilentlyContinue
}
