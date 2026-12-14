$ProgressPreference='SilentlyContinue'
$ErrorActionPreference='Stop'
$tools = "D:\VideoToMarkdownAI\tools"
New-Item -ItemType Directory -Force -Path "$tools\ffmpeg\bin","$tools\models\faster-whisper-small" | Out-Null

# 1) FFmpeg full build (ffmpeg + ffprobe) from BtbN GitHub releases
$zip = "$tools\ffmpeg.zip"
if (-not (Test-Path "$tools\ffmpeg\bin\ffprobe.exe")) {
    Write-Host "Downloading FFmpeg build..."
    Invoke-WebRequest -Uri "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip" -OutFile $zip -TimeoutSec 1800
    Write-Host "Extracting..."
    Expand-Archive -Path $zip -DestinationPath "$tools\ffmpeg_tmp" -Force
    $inner = Get-ChildItem "$tools\ffmpeg_tmp" -Directory | Select-Object -First 1
    New-Item -ItemType Directory -Force -Path "$tools\ffmpeg\bin" | Out-Null
    Copy-Item "$($inner.FullName)\bin\*.exe" "$tools\ffmpeg\bin" -Force
    Remove-Item "$tools\ffmpeg_tmp" -Recurse -Force
    Remove-Item $zip -Force
}
& "$tools\ffmpeg\bin\ffmpeg.exe" -version | Select-Object -First 1
& "$tools\ffmpeg\bin\ffprobe.exe" -version | Select-Object -First 1

# 2) faster-whisper CTranslate2 'small' model from Hugging Face
$modelDir = "$tools\models\faster-whisper-small"
$files = @("config.json","model.bin","tokenizer.json","vocabulary.txt")
foreach ($f in $files) {
    $dest = Join-Path $modelDir $f
    if (-not (Test-Path $dest)) {
        Write-Host "Downloading $f ..."
        Invoke-WebRequest -Uri "https://huggingface.co/Systran/faster-whisper-small/resolve/main/$f" -OutFile $dest -TimeoutSec 3600
    }
}
Get-ChildItem $modelDir | Select-Object Name, @{n="MB";e={[math]::Round($_.Length/1MB,1)}}
Write-Host "DOWNLOADS DONE"