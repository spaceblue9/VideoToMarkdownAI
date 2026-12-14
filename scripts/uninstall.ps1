# uninstall.ps1 - T504: remove user-scope install + protocol registration.
# ASCII-only on purpose: PowerShell 5.1 reads .ps1 as ANSI unless UTF-8 BOM present.
#
# Usage:
#   powershell -ExecutionPolicy Bypass -File scripts\uninstall.ps1
#   powershell -ExecutionPolicy Bypass -File scripts\uninstall.ps1 -KeepData
#
# Safety:
#   - protocol is only unregistered when the app OWNS it (ownership value check
#     inside app\player\installer_registration.py); never touches other owners
#   - user data (%LOCALAPPDATA%\VideoToMarkdownAI: config, db, logs) is KEPT
#     by default; -PurgeData removes it explicitly

[CmdletBinding()]
param(
    [switch]$KeepData = $true,
    [switch]$PurgeData
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$InstallDir = Join-Path $env:LOCALAPPDATA "Programs\VideoToMarkdownAI"
$exe = Join-Path $InstallDir "VideoToMarkdownAI.exe"
$py = Join-Path $root ".venv\Scripts\python.exe"

# --- 1. unregister protocol (ownership-checked) ---
if (Test-Path $exe) {
    Write-Output "unregistering videomd:// (ownership-checked) ..."
    # `&` does not wait for GUI-subsystem exes -> Start-Process -Wait -PassThru.
    $p = Start-Process -FilePath $exe -ArgumentList "--unregister-protocol" -Wait -PassThru -WindowStyle Hidden
    Write-Output "rc=$($p.ExitCode) (0 = done; nothing removed when not registered / not owned)"
} elseif (Test-Path $py) {
    # fallback: dev checkout can unregister too
    & $py -m app.main --unregister-protocol
} else {
    Write-Output "no installed exe and no venv python - skipping unregister"
}

# --- 2. remove Start Menu shortcut ---
$smDir = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\VideoToMarkdownAI"
if (Test-Path $smDir) { Remove-Item $smDir -Recurse -Force; Write-Output "shortcut removed" }

# --- 3. remove app files ---
if (Test-Path $InstallDir) { Remove-Item $InstallDir -Recurse -Force; Write-Output "app files removed: $InstallDir" }

# --- 4. optional data purge ---
if ($PurgeData) {
    $dataDir = Join-Path $env:LOCALAPPDATA "VideoToMarkdownAI"
    if (Test-Path $dataDir) { Remove-Item $dataDir -Recurse -Force; Write-Output "data removed: $dataDir" }
} else {
    Write-Output "user data kept (%LOCALAPPDATA%\VideoToMarkdownAI) - use -PurgeData to remove"
}

Write-Output "UNINSTALL OK"