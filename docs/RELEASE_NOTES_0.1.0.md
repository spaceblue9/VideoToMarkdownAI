# RELEASE NOTES — Video to Markdown AI 0.1.0 (T509)

วันที่ออก: 2026-12-11 | แพลตฟอร์ม: Windows 10/11 x64 | ภาษา: ไทย (UI + output)

## นี้คืออะไร

แปลงวิดีโอ MP4 เป็นไฟล์ Markdown สรุปภาษาไทย พร้อม timestamp ที่คลิกเปิดวิดีโอได้
(`videomd://` deep link → mpv/VLC เปิดที่วินาทีนั้น)

- STT: faster-whisper **ทำงานในเครื่องเท่านั้น** (CPU int8 เริ่มต้น — ไม่ต้องการ GPU)
- สรุป: ผ่าน AI provider ที่ผู้ใช้กำหนด (Open WebUI P0, Ollama, LM Studio, OpenRouter) — **ไม่มี cloud fallback อัตโนมัติ**
- API key: เก็บใน Windows Credential Manager เท่านั้น — ไม่อยู่ใน config/log/export/Markdown
- Output มี grounded flag `[ต้องตรวจสอบจากวิดีโอ]` ทุกจุดที่โมเดลไม่แน่ใจ

## การติดตั้ง

1. ได้โฟลเดอร์ `VideoToMarkdownAI/` (from `dist/` — onedir build)
2. รัน `install.ps1` (user-scope, ไม่ต้อง admin) → shortcut + ลงทะเบียน `videomd://` (HKCU)
3. เปิดจาก Start Menu — wizard ตั้งค่าครั้งแรกจะขึ้น (output folder, STT model, provider, player)
   — ปิด/cancel ได้ ใช้ค่าเริ่มต้นแล้วแก้ใน Settings ภายหลัง
4. ถอนติดตั้ง: `uninstall.ps1` (ถอนเฉพาะที่โปรแกรมเป็นเจ้าของ; ข้อมูลผู้ใช้ยังอยู่ — `-PurgeData` เพื่อลบด้วย)

## SHA256 (artifact หลัก)

| ไฟล์ | SHA256 |
|---|---|
| `VideoToMarkdownAI.exe` | `DDAC4D8159FC6248A437253F28649440B9D14C711F0BA28F3B89C4601556DC36` |
| ทั้งโฟลเดอร์ `dist/VideoToMarkdownAI/` (7,938 ไฟล์, 1366.2 MB) | manifest เต็ม: `output/release_hashes.txt` |

## Known limitations

1. **Second Brain (และ Electron viewer ทั่วไป) strip ลิงก์ `videomd://`** — DOMPurify behavior โดย design;
   deliverable คือไฟล์ .md ที่ import เข้า SB เพื่ออ่าน/เก็บ; คลิกจากไฟล์ .md ใน viewer ที่ส่ง custom
   scheme ผ่าน OS ได้ (Windows Explorer/Win+R, browser ที่ไม่ strip) — ข้อจำกัด + patch optional: `docs/TEST_REPORT.md` §5c
2. **STT CPU-only** — วิดีโอ 380s ใช้เวลาถอดเสียงหลายนาที (int8); ไม่มี GPU support ใน build นี้;
   build เริ่มต้น **ไม่ bundle โมเดล** (ประหยัด ~460 MB) — รันครั้งแรกต้องดาวน์โหลดโมเดลจาก Hub (ต้องมี network)
   หรือ build ด้วย `-IncludeModel` เพื่อ offline ทั้งหมด
3. **โมเดล AI อาจ hallucinate** — output มี flag `[ต้องตรวจสอบจากวิดีโอ]` ; ผู้ใช้ต้องตรวจก่อนเผยแพร่
4. **Open WebUI enterprise CA** — ต้อง export CA cert มาตั้ง `ca_bundle_path` (ขั้นตอน: `docs/API_PROVIDER_GUIDE.md`)
5. **ไม่มี auto-update** — upgrade = รัน `install.ps1` ทับ (protocol re-point อัตโนมัติ)
6. **ffplay ไม่ bundle** (ไม่ได้ใช้) — ถ้าต้องการ ffplay ติดตั้ง FFmpeg เต็มเอง
7. **OneDrive/network path** — dedup signature ใช้ file identity; การย้ายเครื่องต้องใช้ flow relink (`docs/BACKUP_MIGRATION.md`)

## Licenses

ดู `docs/LICENSES.md` (audit เต็ม) — สรุป: FFmpeg = GPL build (separate subprocess, source offer ต้องแนบตอน release),
PySide6 = LGPL (dynamic), ctranslate2/faster-whisper/model = MIT, PyInstaller = GPL + exception.

## Migration / upgrade

`docs/BACKUP_MIGRATION.md` — องค์ประกอบข้อมูล, backup/restore, relink semantics, portability limits

## หลักฐานการทดสอบ

`docs/TEST_REPORT.md` — suite ล่าสุด 207 passed + 4 skipped (เครื่อง build); live evidence §5b–§5e;
security fuzz PASS (`docs/SECURITY.md` §9); clean-machine checklist: `docs/CLEAN_MACHINE_TEST.md`