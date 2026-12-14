# make_release_hashes.ps1 - T509: SHA256 evidence for release artifacts.
# ASCII-only on purpose: PowerShell 5.1 reads .ps1 as ANSI unless UTF-8 BOM present.
#
# Output:
#   output\release_hashes.txt  - SHA256 of the exe + full manifest of dist folder
#
# Usage: powershell -ExecutionPolicy Bypass -File scripts\make_release_hashes.ps1

[CmdletBinding()]
param(
    [string]$DistDir = ""
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
if (-not $DistDir) { $DistDir = Join-Path $root "dist\VideoToMarkdownAI" }
$outFile = Join-Path $root "output\release_hashes.txt"

if (-not (Test-Path (Join-Path $DistDir "VideoToMarkdownAI.exe"))) {
    throw "dist not found: $DistDir - run scripts\build_windows.ps1 first"
}

$lines = @()
$lines += "# VideoToMarkdownAI 0.1.0 release hashes"
$lines += "# generated: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss zzz')"
$lines += "# source: $DistDir"
$lines += ""

$exe = Join-Path $DistDir "VideoToMarkdownAI.exe"
$exeHash = (Get-FileHash $exe -Algorithm SHA256).Hash
$lines += "EXE SHA256: $exeHash"
$lines += ""
$lines += "# full manifest (relative path  SHA256):"
$lines += ""

$files = Get-ChildItem $DistDir -Recurse -File | Sort-Object FullName
foreach ($f in $files) {
    $rel = $f.FullName.Substring($DistDir.Length + 1)
    $h = (Get-FileHash $f.FullName -Algorithm SHA256).Hash
    $lines += "$rel  $h"
}

$lines += ""
$lines += "# file count: $($files.Count)"
$totalMB = [math]::Round(($files | Measure-Object Length -Sum).Sum / 1MB, 1)
$lines += "# total size: $totalMB MB"

$lines | Out-File -FilePath $outFile -Encoding utf8
Write-Output "wrote: $outFile"
Write-Output "EXE SHA256: $exeHash"
Write-Output "files: $($files.Count)  size: $totalMB MB"