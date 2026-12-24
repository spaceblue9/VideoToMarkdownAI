# Standalone owner tool. No keys are collected or bundled.
[CmdletBinding()]
param(
    [string]$PythonExe = "",
    [ValidatePattern('^[A-Za-z0-9_-]+$')]
    [string]$BuildTag = "owner"
)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$py = if ($PythonExe) { $PythonExe } else { Join-Path $root '.venv\Scripts\python.exe' }
$work = Join-Path $root ("build\license-owner-" + $BuildTag)
$out = Join-Path $root ("dist\license-owner-" + $BuildTag)
New-Item -ItemType Directory -Path $work -Force | Out-Null
& $py -m PyInstaller --noconfirm --onedir --windowed --name VideoToMarkdownAI-LicenseManager --paths $root --specpath $work --workpath $work --distpath $out (Join-Path $root 'entry_license_owner.py')
if (-not $?) { throw 'Owner build failed' }
Write-Output (Join-Path $out 'VideoToMarkdownAI-LicenseManager\VideoToMarkdownAI-LicenseManager.exe')
