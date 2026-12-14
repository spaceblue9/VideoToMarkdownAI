# Backup & Migration — video mapping และข้อจำกัด portability (T208)

เอกสารนี้ อธิบายว่าข้อมูลใดประกอบเป็น mapping "วิดีโอ ↔ video_id ↔ Markdown" backup ยังไง ย้ายเครื่องยังไง และอะไรที่ **ไม่** portable (เขียนตาม source จริง ไม่เกินความจริง)

## 1. องค์ประกอบของ mapping

| ส่วน | ที่อยู่ | เนื้อหา | portable? |
|---|---|---|---|
| SQLite DB | `%LOCALAPPDATA%\VideoToMarkdownAI\videomd.db` (+ `-wal`, `-shm` เพราะเปิด WAL mode) | ตาราง `videos` (video_id, **file_path แบบ absolute**, size, mtime_ns, sha256, title, duration, language), `jobs` (state, output_path, config_fingerprint, error), `artifacts` | ย้ายเครื่องได้ **แต่** file_path ผิดเครื่อง → ต้อง relink |
| Config | `%LOCALAPPDATA%\VideoToMarkdownAI\config.json` | provider/base_url/model_id/CA path — **ไม่มี secret ฟิลด์โดยโครงสร้าง** (มี structural test กัน) | ย้ายตรงได้ |
| API key | Windows Credential Manager (service `VideoToMarkdownAI`, user `provider:<id>`) | key ของ provider | **ไม่อยู่ในไฟล์ใด ๆ** → เครื่องใหม่ต้องกรอกใหม่ (`scripts/set_provider_key.py`) |
| Manifest ต่อ export | `video_links.json` ข้าง ๆ ไฟล์ .md | `video_id`, `relative_path` (แค่ชื่อไฟล์), `checksum` (sha256 ถ้าคำนวณไว้), `markdown` | portable ระดับหนึ่ง — ใช้ validate ไฟล์ที่ถูกล้าย |
| Markdown output | โฟลเดอร์ที่ผู้ใช้เลือก | เนื้อหาสรุป + ลิงก์ `videomd://open?id=<video_id>&t=<sec>` | ลิงก์จะใช้ได้เมื่อ DB mapping มีอยู่ |
| ไฟล์วิดีโอต้นฉบับ | ที่ใดก็ได้บนดิสก์ | MP4 ต้นฉบับ (แอปไม่แตะแก้เด็ดขาด) | ต้อง backup แยก — ไม่ใช่หน้าที่ของแอป |

## 2. Backup (ทำ when แอปปิด)

1. ปิดแอป (กัน WAL ค้างไม่ checkpoint)
2. คัดลอกทั้งโฟลเดอร์ `%LOCALAPPDATA%\VideoToMarkdownAI\` (ได้ `videomd.db`, `config.json`, `logs\`)
3. คัดลอกโฟลเดอร์ output ที่เก็บ .md + `video_links.json`
4. (แนะนำ) คัดลอก source MP4s ไว้ที่เดียว เช่น `D:\videos\` เพื่อลดการ relink
5. **ไม่ต้อง backup key** — มันอยู่ใน Credential Manager ของบัญชี Windows; ถ้า want ย้ายพร้อมบัญชี/เครื่อง ให้จำว่าต้อง re-enter (`scripts/set_provider_key.py`)

ทางลัดถาวร: `sqlite3 videomd.db ".backup backup.db"` ก็ใช้ได้ ถ้าแอปปิดแล้วไฟล์ `-wal` จะถูก merge แล้ว

## 3. ย้ายไปเครื่องใหม่

1. ติดตั้งแอป + FFmpeg + โมเดล STT (หรือคัดลอก `tools\ffmpeg\`, `tools\models\` มาเลย)
2. วาง `config.json` + `videomd.db` ที่ `%LOCALAPPDATA%\VideoToMarkdownAI\`
3. กรอก API key ใหม่ผ่าน `scripts/set_provider_key.py`
4. ถ้าตำแหน่งไฟล์วิดีโอเปลี่ยน: เปิดแอปแล้ว relink (ข้อ 4) — ลิงก์ `videomd://` เก่าใน .md จะกลับมาใช้ ได้เมื่อ mapping ชี้ไปไฟล์ที่มีจริง
5. **อย่า** re-import วิดีโอเดิมแทนการย้าย DB: `video_id` เป็น random ต่อ registration (`new_video_id()` — ไม่ใช่ content hash) → re-import ได้ id ใหม่ และลิงก์เดิมใน .md จะชี้ id ที่ไม่มีใน DB (`VideoNotFound`)

## 4. วิดีโอถูกย้าย/เปลี่ยนชื่อ (relink)

- `VideoResolver.resolve(video_id)`: ถ้า `file_path` ไม่มีจริง → ค้นหาไฟล์ชื่อเดียวกันใน `~/Videos`, `~/Downloads`, `~/Desktop`, `D:\` (ลึก ≤4 ชั้น, ข้ามโฟลเดอร์ `.`/`$`) เป็น candidates
- `VideoRepository.relink(video_id, new_path, verify_sha256=...)`:
  - ปฏิเสธถ้าไฟล์ไม่มีจริง (`FileNotFoundError`)
  - ถ้ามี checksum ให้ตรวจ → **ไม่ตรง = `ValueError` ("ห้าม relink ไฟล์ที่เนื้อหาต่างจากเดิม")** — กัน bind ผิดไฟล์เงียบ ๆ
  - ถ้า record ไม่มี sha256 (ไม่ได้คำนวณตอน import) → ตรวจ checksum ไม่ได้ — รู้ข้อจำกัดนี้ตอนใช้
- checksum ใน `video_links.json` ใช้เทียบกับไฟล์ที่พบบนดิสก์ก่อน relink ได้

## 5. ข้อจำกัด portability (ตรงไปตรงมา)

1. `file_path` ใน DB เป็น **absolute** → ข้ามเครื่อง/เปลี่ยนไดรฟ์แล้วต้อง relink เสมอ (ไม่มี auto-migration ของ path)
2. `video_id` **ไม่ derivative จากเนื้อหา** → ไม่สามารถ recreate mapping บนเครื่องใหม่โดยไม่ย้าย DB; duplicate import บนเครื่องเดิมได้ id เดียวกันเพราะมี dedup signature (size+mtime) + ผู้ใช้ยืนยัน
3. `sha256` เป็น optional (คำนวณเมื่อ `compute_sha256=True`) → วิดีโอบาง record อาจ relink ได้โดยไม่มีการพิสูจน์เนื้อหา — app บอกไม่มี checksum ไม่ได้ว่า "verify แล้ว"
4. `video_links.json` เก็บแค่ **ชื่อไฟล์** (`relative_path = name`) ไม่ได้เก็บ path เต็ม → สมมติว่าไฟล์อยู่ข้าง ๆ .md หรือหาเจอด้วย relink search
5. Job ที่ค้าง (`paused`/`running`) กู้คืนได้หลัง crash ผ่าน `recover_interrupted()` แต่ **progress ภายใน stage ไม่ restore** — เริ่ม stage นั้นใหม่
6. Transcript/chapters artifacts ถูกลบหลังจบงาน (temp dir) → regenerate ต้องรัน STT+summarize ใหม่ (ไม่มี cache ของ transcript)

## 6. สรุปสั้น

- **Backup:** ปิดแอป → คัดลอก `%LOCALAPPDATA%\VideoToMarkdownAI\` + output + source videos; key re-enter เอง
- **Migrate:** ย้าย DB+config → relink วิดีโอ → กรอก key ใหม่
- **ห้าม:** re-import แทนการย้าย DB (id ใหม่ ≠ ลิงก์เดิม), relink โดยไม่ตรวจ checksum เมื่อมี checksum
