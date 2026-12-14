# CLEAN_MACHINE_TEST.md — T507 Windows clean-machine acceptance (checklist)

สำหรับรันบนเครื่อง Windows ที่ยังไม่มี Python/Dev environment ใดๆ — พิสูจน์ว่า exe ที่ build แล้ว
ทำงานได้เองทั้งหมด (blueprint Phase 5 T507)

เตรียม: copyโฟลเดอร์ `dist\VideoToMarkdownAI\` ทั้งโฟลเดอร์ (onedir) ไปเครื่องเป้าหมาย
(แนะนำแบบ zip ทั้งโฟลเดอร์แล้ว unzip — ห้ามรันจากใน archive)

## ขั้นตอน + ผล

| # | ขั้นตอน | คำสั่ง/วิธี | คาดหวัง | ผล |
|---|---|---|---|---|
| 1 | ติดตั้ง | `powershell -ExecutionPolicy Bypass -File install.ps1` (หรือ copy exe ไปที่เครื่องตรงๆ) | rc=0, มี shortcut ใน Start Menu | ☐ |
| 2 | Protocol ลงทะเบียน | `Get-ItemProperty "HKCU:\Software\Classes\videomd\shell\open\command"` | command ชี้ไปที่ exe ที่ติดตั้ง + owner = VideoToMarkdownAI | ☐ |
| 3 | Selftest | `VideoToMarkdownAI.exe --selftest` (รันจาก cmd — windowed build ออกทาง devnull — ดู rc) | rc=0 (import chains + templates + ffmpeg/ffprobe ผ่าน) | ☐ |
| 4 | Wizard ขึ้นครั้งแรก |ดับเบิลคลิก exe (เครื่องที่ไม่มี config) | QWizard 4 หน้าภาษาไทย; Skip/Cancel ได้ | ☐ |
| 5 | CLI pipeline | `VideoToMarkdownAI.exe --cli test.mp4 --output-dir out\` (console build หรือรันจาก cmd) | สร้าง .md + artifacts, rc=0 | ☐ |
| 6 | Deep link จาก OS | Win+R → `videomd://open?id=<id>&t=10` (id จาก DB ของขั้น 5) | mpv/VLC เปิดวิดีโอที่ ~10s (tolerance 2s) | ☐ |
| 7 | Offline STT | ถอด network (pull LAN/cable) แล้วรันขั้น 5 ซ้ำ | STT ยังทำงานถ้า bundle model (`-IncludeModel`); ถ้าไม่ bundle ต้อง error ชัด E_STT ไม่ใช่ crash | ☐ |
| 8 | Uninstall | `powershell -ExecutionPolicy Bypass -File uninstall.ps1` | protocol ถูกถอน (ถ้าเราเป็นเจ้าของ), shortcut+files หาย, data (%LOCALAPPDATA%\VideoToMarkdownAI) ยังอยู่ | ☐ |
| 9 | Security fuzz (optional) | copy `scripts\security_fuzz.py` + รันด้วย Python ของเครื่อง (ถ้ามี) | PASS 0 failures — ข้ามได้ถ้าเครื่อง goal ไม่มี Python | ☐ |

## conditions ที่ต้องบันทึกผลจริง

- OS + build: ____________________ (เช่น Windows 11 23H2 build 22631.x)
- เวอร์ชัน exe + SHA256: ____________________
- STT model: ☐ bundle ใน exe  ☐ ยังไม่ bundle (Hub fallback ต้องมี network)
- Player ที่พบ: ☐ mpv  ☐ VLC  ☐ ไม่พบ (ขั้น 6 จะ fail — ติดตั้ง mpv ก่อน)
- ผลรวม: ____/8 ขั้นผ่าน (ขั้น 9 optional)
- ปัญหาที่พบ + วิธีแก้: ____________________

## หมายเหตุ

- ถ้าขั้น 2 ไม่ผ่าน: ตรวจว่ารัน `install.ps1` จากเครื่องเดียวกัน (HKCU = ต่อ user)
- ถ้าขั้น 3 fail: รัน `-Console` build ของ exe เดียวกันเพื่อดู stderr (`scripts\build_windows.ps1 -Console`)
- ห้ามทดสอบบนเครื่อง dev ที่มี `.venv` + repo — ต้องเป็นเครื่องสะอาดเท่านั้น มิฉะนั้นหลักฐานใช้ไม่ได้