# fetch_deps.ps1 — Download Python wheels from PyPI using PowerShell (Schannel).
# Needed because Python's TLS stack is blocked by the network on this machine
# (ConnectionResetError to pypi.org), while PowerShell reaches PyPI fine.
# Usage: .\scripts\fetch_deps.ps1 -OutDir .deps_cache
# Installs afterwards with: .venv\Scripts\python -m pip install --no-index --find-links .deps_cache <pkgs>

param(
    [string]$OutDir = ".deps_cache",
    [string[]]$Packages = @(
        "pytest", "pytest-qt", "pytest-asyncio", "respx", "qtpy",
        "keyring", "ruff", "PySide6-Essentials", "shiboken6",
        "iniconfig", "pluggy", "jaraco.classes", "jaraco.functools"
    ),
    [int]$PyVersion = 313
)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null

function Get-BestWheel {
    param($Name, $Version)
    $url = "https://pypi.org/pypi/$Name/$Version/json"
    $json = Invoke-RestMethod -Uri $url -TimeoutSec 30
    $files = $json.urls | Where-Object { $_.packagetype -eq "bdist_wheel" }
    if (-not $files) { return $null }
    $py = "cp$PyVersion"
    # Preference: cpXY win_amd64 > py3-none-any (pure) > cpXY win32; fallback py2/py3 abi3
    $best = $files | Where-Object { $_.filename -match "cp$PyVersion" -and $_.filename -match "win_amd64" } | Select-Object -First 1
    if (-not $best) { $best = $files | Where-Object { $_.filename -match "py3-none-any" } | Select-Object -First 1 }
    if (-not $best) { $best = $files | Where-Object { $_.filename -match "abi3" -and $_.filename -match "win_amd64" } | Select-Object -First 1 }
    if (-not $best) { $best = $files | Where-Object { $_.filename -match "cp$($PyVersion -split '' -join '')" } | Select-Object -First 1 }
    if (-not $best) { $best = $files | Select-Object -First 1 }
    return [pscustomobject]@{ Filename = $best.filename; Url = $best.url }
}

function Get-LatestVersion {
    param($Name)
    $json = Invoke-RestMethod -Uri "https://pypi.org/pypi/$Name/json" -TimeoutSec 30
    return $json.info.version
}

$downloaded = @{}
$queue = New-Object System.Collections.Queue
foreach ($p in $Packages) { $queue.Enqueue($p.ToLowerInvariant()) }

while ($queue.Count -gt 0) {
    $name = $queue.Dequeue()
    if ($downloaded.ContainsKey($name)) { continue }
    try {
        $version = Get-LatestVersion $name
        $wheel = Get-BestWheel $name $version
        if (-not $wheel) { Write-Warning "no wheel for $name $version"; $downloaded[$name] = "SKIP"; continue }
        $dest = Join-Path $OutDir $wheel.Filename
        if (-not (Test-Path $dest)) {
            Write-Host "GET $name $version -> $($wheel.Filename)"
            Invoke-WebRequest -Uri $wheel.Url -OutFile $dest -TimeoutSec 600
        } else {
            Write-Host "CACHED $($wheel.Filename)"
        }
        $downloaded[$name] = $version
        # Discover dependencies for this exact version
        $meta = Invoke-RestMethod -Uri "https://pypi.org/pypi/$name/$version/json" -TimeoutSec 30
        foreach ($req in $meta.info.requires_dist) {
            if ($req -match "extra == ") { continue }                      # skip extras
            if ($req -match 'python_version < ') { continue }              # skip old-python markers (approximation)
            if ($req -match "platform_system == \`"Windows\`"") { }         # windows ok
            elseif ($req -match "sys_platform == \`"win32\`"") { }
            elseif ($req -match "sys_platform != \`"win32\`"") { continue } # non-windows only
            elseif ($req -match "linux|darwin|posix") { continue }
            if ($req -match "^([A-Za-z0-9._\-]+)") {
                $dep = $Matches[1].ToLowerInvariant()
                if (-not $downloaded.ContainsKey($dep)) { $queue.Enqueue($dep) }
            }
        }
    } catch {
        Write-Warning "FAILED $name : $($_.Exception.Message)"
        $downloaded[$name] = "FAIL"
    }
}

Write-Host "`nDone. $($downloaded.Count) packages processed. Files in $OutDir :"
Get-ChildItem $OutDir | Select-Object Name, @{n="MB";e={[math]::Round($_.Length/1MB,1)}} | Format-Table -AutoSize