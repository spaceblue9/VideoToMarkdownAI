# Build one installer from an already built package. ASCII-only for PowerShell 5.1.
[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$SourceDir,
    [Parameter(Mandatory=$true)][ValidateSet('owner','manager','customer')][string]$Flavor,
    [Parameter(Mandatory=$true)][ValidatePattern('^[A-Za-z0-9_-]+$')][string]$BuildTag,
    [string]$PythonExe = '',
    [string]$Compiler = 'C:\Program Files (x86)\Inno Setup 6\ISCC.exe'
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$py = if ($PythonExe) { $PythonExe } else { Join-Path $root '.venv\Scripts\python.exe' }
& $py -m scripts.installer_package --source $SourceDir --flavor $Flavor --tag $BuildTag --compiler $Compiler
if (-not $?) { throw 'Installer build failed; see build/installer-<tag>-<flavor>/compile.log' }
