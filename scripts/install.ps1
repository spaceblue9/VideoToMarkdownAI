# install.ps1 - T504: user-scope install of the built app (no admin needed).
# ASCII-only on purpose: PowerShell 5.1 reads .ps1 as ANSI unless UTF-8 BOM present.
#
# Usage:
#   powershell -ExecutionPolicy Bypass -File scripts\install.ps1
#   powershell -ExecutionPolicy Bypass -File scripts\install.ps1 -SourceDir D:\some\dist\VideoToMarkdownAI
#
# What it does:
#   1. Copies dist\VideoToMarkdownAI -> %LOCALAPPDATA%\Programs\VideoToMarkdownAI
#   2. Creates Start Menu shortcut
#   3. Registers videomd:// protocol (HKCU) via the installed exe --register-protocol
#   4. Verifies registration (read_registration) and prints evidence
#
# Upgrade: re-run this script (overwrites app files; protocol re-points to new exe).
# Uninstall: scripts\uninstall.ps1 (ownership-checked).

[CmdletBinding()]
param(
    [string]$SourceDir = "",
    [string]$InstallDir = (Join-Path $env:LOCALAPPDATA "Programs\VideoToMarkdownAI")
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot

if (-not $SourceDir) { $SourceDir = Join-Path $root "dist\VideoToMarkdownAI" }
if (-not (Test-Path (Join-Path $SourceDir "VideoToMarkdownAI.exe"))) {
    throw "source not found: $SourceDir - run scripts\build_windows.ps1 first"
}

# --- 1. copy app files ---
Write-Output "installing: $SourceDir -> $InstallDir"
if (Test-Path $InstallDir) { Remove-Item $InstallDir -Recurse -Force }
New-Item -ItemType Directory -Path $InstallDir -Force | Out-Null
Copy-Item -Path (Join-Path $SourceDir "*") -Destination $InstallDir -Recurse -Force

$exe = Join-Path $InstallDir "VideoToMarkdownAI.exe"
if (-not (Test-Path $exe)) { throw "installed exe missing: $exe" }

# --- 2. Start Menu shortcut ---
$smDir = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\VideoToMarkdownAI"
New-Item -ItemType Directory -Path $smDir -Force | Out-Null
$lnk = Join-Path $smDir "Video to Markdown AI.lnk"
$ws = New-Object -ComObject WScript.Shell
$sc = $ws.CreateShortcut($lnk)
$sc.TargetPath = $exe
$sc.WorkingDirectory = $InstallDir
$sc.Description = "Video to Markdown AI"
$sc.Save()
Write-Output "shortcut: $lnk"

# --- 3. register protocol (HKCU) via the installed exe ---
# NOTE: `&` does not wait for GUI-subsystem exes -> Start-Process -Wait -PassThru.
function Invoke-ExeWait([string]$ExePath, [string[]]$ExeArgs) {
    $p = Start-Process -FilePath $ExePath -ArgumentList $ExeArgs -Wait -PassThru -WindowStyle Hidden
    return $p.ExitCode
}

Write-Output "registering videomd:// protocol ..."
$rcReg = Invoke-ExeWait $exe @("--register-protocol")
if ($rcReg -ne 0) { throw "protocol registration failed (rc=$rcReg)" }

# --- 4. verify ---
$rcSelf = Invoke-ExeWait $exe @("--selftest")
if ($rcSelf -ne 0) { throw "post-install selftest failed (rc=$rcSelf)" }
Write-Output "selftest OK"

# NOTE: windowed exe has stdout=devnull; read registry evidence via PowerShell instead.
$cmdKey = "HKCU:\Software\Classes\videomd\shell\open\command"
if (-not (Test-Path $cmdKey)) { throw "protocol registration not found in registry after register" }
$cmd = (Get-ItemProperty $cmdKey).'(default)'
$owner = (Get-ItemProperty "HKCU:\Software\Classes\videomd").'VideoToMarkdownAI-Owner'
Write-Output "registration evidence:"
Write-Output "  owner   = $owner"
Write-Output "  command = $cmd"
if ($owner -ne "VideoToMarkdownAI") { throw "ownership marker missing - uninstall would refuse to remove" }

Write-Output ""
Write-Output "INSTALL OK: $exe"
Write-Output "next: run the exe; first launch shows the setup wizard"