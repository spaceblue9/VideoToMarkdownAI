# สร้าง fixture วิดีโอภาษาไทยพูดจริง (TTS Windows SAPI) สำหรับทดสอบ STT + pipeline
# ใช้งาน: powershell -ExecutionPolicy Bypass -File scripts\make_thai_speech_fixture.ps1
# ผลลัพธ์: tests\fixtures\sample_thai_speech.mp4 (ภาพ testsrc + เสียงพูดไทย)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$wavPath = Join-Path $root "tests\fixtures\thai_speech_tmp.wav"
$mp4Path = Join-Path $root "tests\fixtures\sample_thai_speech.mp4"
$ffmpeg = Join-Path $root "tools\ffmpeg\bin\ffmpeg.exe"
if (-not (Test-Path $ffmpeg)) { $ffmpeg = "ffmpeg" }

$text = @"
สวัสดีครับ ยินดีต้อนรับสู่บทเรียนเรื่องการสรุปวิดีโอด้วยปัญญาประดิษฐ์ บทเรียนนี้แบ่งเป็นสามหัวข้อ
หัวข้อแรกคือการถอดเสียงพูด ระบบจะแปลงเสียงในวิดีโอเป็นข้อความโดยรันในเครื่องของผู้ใช้
ทำให้ข้อมูลเสียงไม่ออกนอกเครื่อง ข้อความที่ได้จะบันทึกเวลาของทุกช่วงพูดไว้อย่างแม่นยำ
หัวข้อที่สองคือการจัดบทสรุป ระบบปัญญาประดิษฐ์จะอ่านข้อความทั้งหมด แล้วแบ่งเนื้อหาเป็นบทๆ
พร้อมประเด็นสำคัญและตัวอย่าง แต่ละบทจะอ้างอิงกับช่วงเวลาที่แท้จริงของวิดีโอเท่านั้น
หัวข้อที่สามคือการเปิดวิดีโอกจากเอกสาร ไฟล์มาร์กดาวน์ที่ได้จะมีลิงก์ที่คลิกแล้วเปิดวิดีโอ
ตรงเวลานั้นได้ทันที เหมาะมากกับการเรียนทบทวนเนื้อหาที่ยาวนาน ขอบคุณที่รับฟังครับ
"@

Add-Type -AssemblyName System.Speech
$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
$thaiVoice = $synth.GetInstalledVoices() |
    Where-Object { $_.VoiceInfo.Culture.Name -eq "th-TH" } |
    Select-Object -First 1
if (-not $thaiVoice) { throw "no th-TH voice installed" }
$synth.SelectVoice($thaiVoice.VoiceInfo.Name)
Write-Host "voice: $($thaiVoice.VoiceInfo.Name)"

$fmt = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(
    16000,
    [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen,
    [System.Speech.AudioFormat.AudioChannel]::Mono
)
$synth.SetOutputToWaveFile($wavPath, $fmt)
$synth.Rate = -1   # ช้าลงเล็กน้อยให้ถอดเสียงแม่นขึ้น
$synth.Speak($text)
$synth.Dispose()

$probe = & (Join-Path $root "tools\ffmpeg\bin\ffprobe.exe") -v error -show_entries format=duration -of csv=p=0 $wavPath
Write-Host "wav duration: $probe s"

& $ffmpeg -y -f lavfi -i "testsrc2=size=640x360:rate=15" -i $wavPath `
    -c:v libx264 -pix_fmt yuv420p -c:a aac -b:a 64k -shortest $mp4Path 2>&1 |
    Select-Object -Last 2
Remove-Item $wavPath -Force
Write-Host "fixture: $mp4Path"
