# build_windows.ps1 - T501: reproducible Windows executable build (PyInstaller onedir).
# ASCII-only on purpose: PowerShell 5.1 reads .ps1 as ANSI unless UTF-8 BOM present.
#
# Usage:
#   powershell -ExecutionPolicy Bypass -File scripts\build_windows.ps1
#   powershell -ExecutionPolicy Bypass -File scripts\build_windows.ps1 -IncludeModel
#   powershell -ExecutionPolicy Bypass -File scripts\build_windows.ps1 -Console
#
# Output: dist\VideoToMarkdownAI\VideoToMarkdownAI.exe (+ _internal\)
# Bundled:
#   - app + templates\default_th.md.j2
#   - tools\ffmpeg\bin\{ffmpeg,ffprobe}.exe  (ffplay NOT bundled - unused, saves 167MB)
#   - STT model ONLY with -IncludeModel (464MB; otherwise Hub/cache fallback)
# Smoke test after build: dist\...\VideoToMarkdownAI.exe --selftest  (exit 0 = OK)
#   NOTE: --selftest in windowed build prints to devnull - trust the exit code.

[CmdletBinding()]
param(
    [switch]$IncludeModel,   # bundle tools\models\faster-whisper-small (~464MB)
    [switch]$Console,        # build with console (CLI diagnostics) instead of --windowed
    [switch]$SkipSmokeTest,
    [switch]$Customer,
    [string]$LicensePublicKey = "",
    [string]$PythonExe = "",
    [ValidatePattern('^[A-Za-z0-9_-]*$')]
    [string]$BuildTag = ""
)

$ErrorActionPreference = "Stop"
if ($Customer -and (-not $LicensePublicKey -or -not $BuildTag)) {
    throw "Customer build requires -LicensePublicKey public.pem and a separate -BuildTag"
}
if ($LicensePublicKey -and -not $Customer) { throw "Use -Customer with -LicensePublicKey" }
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

$py = if ($PythonExe) { $PythonExe } else { Join-Path $root ".venv\Scripts\python.exe" }
if (-not (Test-Path $py)) { throw "not found: $py (create .venv first)" }
$entry = Join-Path $root "entry_videomd.py"
if (-not (Test-Path $entry)) { throw "not found: $entry" }

# --- preflight: required inputs ---
$required = @(
    (Join-Path $root "templates\default_th.md.j2"),
    (Join-Path $root "tools\ffmpeg\bin\ffmpeg.exe"),
    (Join-Path $root "tools\ffmpeg\bin\ffprobe.exe")
)
foreach ($f in $required) {
    if (-not (Test-Path $f)) { throw "missing required input: $f" }
}
$pyi = & $py -m PyInstaller --version 2>$null
if (-not $?) { throw "PyInstaller not available in .venv" }
Write-Output "PyInstaller $pyi"

# A tagged build preserves existing packages and uses an isolated work directory.
$workRoot = Join-Path $root "build"
$distRoot = Join-Path $root "dist"
if ($BuildTag) {
    $workRoot = Join-Path $workRoot $BuildTag
    $distRoot = Join-Path $distRoot $BuildTag
}
foreach ($target in @($workRoot, $distRoot)) {
    $resolvedTarget = [IO.Path]::GetFullPath($target)
    $safePrefix = [IO.Path]::GetFullPath($root).TrimEnd('\') + '\'
    if (-not $resolvedTarget.StartsWith($safePrefix, [StringComparison]::OrdinalIgnoreCase)) {
        throw "Build target is outside workspace: $resolvedTarget"
    }
    if (Test-Path -LiteralPath $resolvedTarget) { Remove-Item -LiteralPath $resolvedTarget -Recurse -Force }
    New-Item -ItemType Directory -Path $resolvedTarget -Force | Out-Null
}

# Embed mode/public key in the executable entry, never in mutable config/env.
$generatedEntry = Join-Path $workRoot "entry_videomd.py"
$bootstrapArgs = @("-m", "scripts.license_build_entry", $entry, $generatedEntry)
if ($Customer) { $bootstrapArgs += @("--public-key", $LicensePublicKey) }
& $py @bootstrapArgs
if (-not $?) { throw "License bootstrap validation failed" }
$entry = $generatedEntry

# --- pyinstaller args ---
$pyArgs = @(
    "-m", "PyInstaller",
    "--name", "VideoToMarkdownAI",
    "--noconfirm",
    "--onedir",
    "--paths", $root,
    "--workpath", $workRoot,
    "--distpath", $distRoot,
    "--specpath", $workRoot,
    # data: templates + ffmpeg/ffprobe only (no ffplay)
    "--add-data", ((Join-Path $root "templates") + ";templates"),
    "--add-data", ((Join-Path $root "tools\ffmpeg\bin\ffmpeg.exe") + ";tools\ffmpeg\bin"),
    "--add-data", ((Join-Path $root "tools\ffmpeg\bin\ffprobe.exe") + ";tools\ffmpeg\bin"),
    # native-heavy packages: collect binaries/data to survive frozen analysis
    "--collect-binaries", "ctranslate2",
    "--collect-binaries", "av",
    "--collect-data", "tokenizers",
    # bug #32: faster-whisper VAD needs assets/silero_vad_v6.onnx in the bundle.
    # vad.py resolves via get_assets_path() = pkg dir + "assets" -> in frozen exe
    # that is _internal/faster_whisper/assets; PyInstaller does not collect .onnx by itself.
    "--collect-data", "faster_whisper",
    # Round 3: Record page uses WASAPI loopback via pyaudiowpatch (C extension,
    # imported lazily inside app.audio.capture; hidden-import keeps analysis honest)
    "--hidden-import", "pyaudiowpatch",
    "--collect-binaries", "pyaudiowpatch",
    "--hidden-import", "keyring.backends.Windows",
    $entry
)
if ($IncludeModel) {
    $modelDir = Join-Path $root "tools\models\faster-whisper-small"
    if (-not (Test-Path $modelDir)) { throw "-IncludeModel but not found: $modelDir" }
    $pyArgs += @("--add-data", ($modelDir + ";tools\models\faster-whisper-small"))
    Write-Output "bundling STT model (~464MB)"
}
if ($Console) {
    $pyArgs += "--console"
} else {
    $pyArgs += "--windowed"
}

$mode = if ($Console) { "console" } else { "windowed" }
$mflag = if ($IncludeModel) { " +model" } else { "" }
Write-Output "building (onedir $mode$mflag) ..."
& $py @pyArgs
if (-not $?) { throw "PyInstaller build FAILED" }

$packageDir = Join-Path $distRoot "VideoToMarkdownAI"
$exe = Join-Path $packageDir "VideoToMarkdownAI.exe"
if (-not (Test-Path $exe)) { throw "build output not found: $exe" }
$sizeMB = [math]::Round((Get-ChildItem $packageDir -Recurse |
    Measure-Object Length -Sum).Sum / 1MB, 1)
Write-Output "BUILD OK: $exe ($sizeMB MB total)"

# --- smoke test: --selftest (exit code is the contract; windowed => devnull output) ---
# NOTE: PowerShell `&` does NOT wait for GUI-subsystem (windowed) exes -> use
# Start-Process -Wait -PassThru so $LASTEXITCODE/ExitCode are real.
function Invoke-ExeWait([string]$Exe, [string[]]$ExeArgs) {
    $p = Start-Process -FilePath $Exe -ArgumentList $ExeArgs -Wait -PassThru `
                       -WindowStyle Hidden -RedirectStandardError "$env:TEMP\videomd_smoke_err.txt"
    return $p.ExitCode
}

if (-not $SkipSmokeTest) {
    Write-Output "smoke test: --selftest ..."
    $rc = Invoke-ExeWait $exe @("--selftest")
    if ($rc -ne 0) { throw "SMOKE TEST FAILED (rc=$rc) - rerun with -Console to see output" }
    Write-Output "SMOKE TEST OK (rc=0)"
    # protocol-handler smoke: invalid URI must exit 2 (validates frozen open_url path)
    $rc2 = Invoke-ExeWait $exe @("--open-url", "videomd://open?id=INVALID")
    if ($rc2 -ne 2) { throw "open-url smoke FAILED (rc=$rc2, expected 2)" }
    Write-Output "OPEN-URL SMOKE OK (rc=2 for invalid URI)"
}

Write-Output ""
Write-Output "next: T504 installer/protocol integration, T507 clean-machine test"
