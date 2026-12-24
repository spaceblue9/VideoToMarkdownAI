# Video to Markdown AI

แปลงวิดีโอ/เสียง (MP4, WAV, MP3, …) เป็นไฟล์ Markdown สรุปภาษาไทย พร้อมลิงก์ `videomd://` ที่คลิกแล้วเปิดวิดีโอที่ timestamp ที่กล่าวถึง — ถอดเสียงด้วย faster-whisper **ในเครื่อง** (local-first) และสรุปด้วย AI ผ่าน provider ที่ผู้ใช้กำหนด (Open WebUI / Ollama / LM Studio / OpenRouter)

> เอกสารนี้เขียนเพื่อ: (ก) มนุษย์อ่านเพื่อเข้าใจภาพรวม (ข) **AI/developer อ่านเพื่อเรียนรู้ระบบและแก้ไขต่อยอดได้ทันที** — ส่วน "สำหรับ AI" ด้านล่างคือแผนที่อ่านโค้ด + convention ที่ห้ามละเมิด + prompt template สำหรับสั่งงาน

สถานะ: v0.1.1 — Windows desktop app | ล่าสุด 24/12/2026: **611 passed + 4 skipped**; แก้หน้าสิทธิ์ Owner ให้ใช้ได้ทันทีโดยไม่ขอรหัสเครื่อง ประวัติ field verification และสถานะ build/owner acceptance ดู `TASK_STATUS.md` และ `docs/TEST_REPORT.md`

---

## 1. ความสามารถหลัก

เพิ่มพื้นที่ทำงาน: ซ่อน/แสดง sidebar ด้วยปุ่มด้านบนพื้นที่ทำงานหรือ Ctrl+B, ฟอนต์เล็กมาก/เล็กเพิ่มอีก 2 ระดับที่ Settings → การแสดงผล, เปิดหน้าต่างหลักแบบ maximized อัตโนมัติ; #54 แก้ status bar อยู่นอกพื้นที่จอหลัง toggle ด้วย scroll viewport และแยกวิธีนำเข้าไฟล์ในเครื่อง/ลิงก์ YouTube เป็นทางเลือก ดูภาพ docs/screenshots-import-flow/

หน้าตาปัจจุบัน: Little Paper / cute pastel — สมุดโทนครีม เมนูสติกเกอร์ 6 สี ตรากระดาษพับวาดเอง และปุ่มมิ้นต์ ดู [แนวคิดและแหล่งอ้างอิง](docs/LITTLE_PAPER_DESIGN.md) กับภาพ `docs/screenshots-little-paper/` (ผลรอบก่อนด้านล่างเป็นประวัติ)

รอบหน้าตา Premium UI (17/12/2026 ตอนค่ำ): sidebar navy/indigo พร้อมไอคอน, ปุ่มหลักมีไอคอน, toolbar เอกสารขนาดเล็กพร้อม tooltip, ชื่อไฟล์กระชับ; ภาพตัวอย่าง `docs/screenshots-premium/` ผลล่าสุด 520 passed, 4 skipped (จำนวน skip เพิ่มเพราะป้องกันแก้ protocol ที่ลงทะเบียนไว้) build/installed selftest และ native startup ผ่าน รายละเอียด plan.md และ TEST_REPORT

ปรับปรุง UI/ประสิทธิภาพ 17/12/2026: เมนูไทย, การ์ดตรวจไฟล์ก่อนนำเข้า, ค้นหา/กรองคิว, รักษางานที่เลือกหลัง refresh, ลดสร้าง widget ซ้ำ และแก้ dependency PyAV 19 ที่ไม่เข้ากับ faster-whisper 1.2.1 — ผลวิเคราะห์/ภาพ/ขอบเขตหลักฐานดู [docs/UI_REVIEW_2026-12-17.md](docs/UI_REVIEW_2026-12-17.md) และ [plan.md](plan.md)

- นำเข้าวิดีโอ/เสียง (MP4, WAV, MP3, M4A, AAC, FLAC, OGG, OPUS, WMA, WEBM — ไฟล์เดี่ยว/หลายไฟล์/โฟลเดอร์; **ไฟล์ .wav/.mp3 จากหน้า Record นำเข้าได้โดยตรง ไม่ต้องแปลง**) พร้อมตรวจ duplicate
- **ลิงก์ YouTube/TikTok → Markdown (ฟีเจอร์ #50, #60)**: วางลิงก์ในหน้า Import → ดาวน์โหลดด้วย `yt-dlp` (เสียงล้วน bestaudio ไม่ re-encode / หรือ bestvideo+bestaudio merge mp4 เมื่อติ๊ก "รวมวิดีโอ" สำหรับ Vision) → ไฟล์เข้า pending อัตโนมัติ → ถอด/สรุปตาม pipeline เดิม; URL allowlist ปิดเฉพาะ host YouTube (`youtube.com`/`youtu.be`/music/m) และ TikTok (`tiktok.com`/www/m + ลิงก์ย่อ `vm`/`vt.tiktok.com` — host ปลอมถูกปฏิเสธ), cancel + progress %/ความเร็ว/ETA, error ภาษาไทย (private/age/region/membership + เครือข่าย/proxy 407), CLI `--url`; เครือข่ายที่บล็อก TikTok ตรงจะใช้งานได้ผ่าน proxy ของระบบที่ Windows ตั้งไว้ (แอปไม่แก้ค่าใด ๆ); ข้อจำกัด v1: ไม่มี cookies (คลิป login/age ไม่รองรับ), playlist ดึงคลิปเดียว — รายละเอียดใน MANUAL §2a
- ถอดเสียง (STT) ด้วย faster-whisper `small` (CPU int8) — เสียง/ไฟล์วิดีโอไม่ออกนอกเครื่อง; ผู้ใช้เลือกโมเดลจากที่ติดตั้งในเครื่องได้ที่ Settings (การ์ด STT) — Round 2; **Round 3: หน้า Record อัดเสียงจากลำโพง (WASAPI loopback ผ่าน `pyaudiowpatch`) + realtime transcription ช่วงละ ~5 วินาที + บันทึก .wav/.md**; **Round 4: แปล realtime บนหน้า Record (opt-in + badge ปลายทาง + gate cloud 2 ชั้น — ส่งเฉพาะข้อความ ไม่ส่งไฟล์เสียง)**; **บั๊ก #45: Record ถอดสรุปฉบับเต็ม (full-pass ทั้งเซสชัน pass เดียว) อัตโนมัติหลังกด Stop แทนฉบับ realtime + สำเนา .wav ไว้ถาวร**; **บั๊ก #46: ล็อกภาษาด้วย consensus หลายหน้าต่าง (เพลง hallucinate ไม่ล็อกผิดทั้งเซสชัน) + full-pass สันนิษฐานภาษาจากเสียงโหวตหลาย slice ของทั้งไฟล์ (`detect_language_votes`/`pick_language_vote`) แทนการสืบทอด lock realtime + `Transcript.language_probability`**; **บั๊ก #47: ลูปอัดเป็น wall-clock driven (`Recorder.run` อ่าน partial ทุกกอบ + silence pad เฉพาะตามไม่ทันเวลาจริง — ไฟล์ไม่บวม/เสียงจริงไม่ถูกทับ + หน้าต่างตัดที่ขอบเขตเวลาแม่นยำ) + full-pass VAD safety net (gate ตัดหมด + ไฟล์ ≥20 วิ + VAD เปิด → ถอดซ้ำ `vad=False` อัตโนมัติ) + logging เต็มเส้น Record ลง app.log**; **บั๊ก #48: สรุปฉบับเต็มแสดง % ความคืบหน้า + เวลาที่คาดว่าจะเหลือในแถวสถานะ (ไม่เหมือนค้างอีก) + ปุ่มบันทึก (.wav/.md) ปลดล็อกทันทีที่ .wav ถูก auto-save — บันทึกฉบับ realtime ระหว่างรอฉบับเต็มได้**; **ฟีเจอร์ #49: Import/Queue รับไฟล์เสียงนอกเหนือ .mp4 (.wav/.mp3/.m4a/.aac/.flac/.ogg/.opus/.wma — allowlist กลางใน `app/media/formats.py`) + `probe_video` ยอมไฟล์ audio-only (ไม่มี video stream) → ไฟล์ .wav ที่บันทึกจากหน้า Record เข้าคิวถอดต่อได้ทันที ไม่ต้องแปลงเป็น .mp4 (การแปลงจะ re-encode AAC แบบ lossy โดยไม่จำเป็น)**
- สตรีมเสียงเป็นช่วง + VAD (Silero) → transcript แบบ timestamp ต่อ segment
- สรุปเป็นภาษาไทย: ภาพรวม + บท (chapters) + ศัพท์สำคัญ — validator ปฏิเสธ timestamp/segment id ที่โมเดล "แต่งขึ้นเอง"
- Export เป็น Markdown (UTF-8, YAML frontmatter, **atomic write** — ไม่เขียนทับเงียบๆ)
- ลิงก์ `videomd://open?id=<video_id>&t=<seconds>` ในไฟล์ .md เปิดวิดีโอใน mpv/VLC ที่เวลาจริงของ segment — บน**เครื่องอื่น**ต้องติดตั้งแอป+Register handler และ relink ไฟล์วิดีโอครั้งเดียว (ขั้นตอนใน MANUAL §7.1)
- ลงทะเบียน protocol handler `videomd://` ระดับ HKCU (ไม่ต้องใช้ admin)
- Queue แบบ background worker: progress %, cancel/retry, **รันซ้ำ (Re-run — AC-18 confirm ก่อนเขียนทับ)**, ปุ่มถูกล็อกขณะรัน, ลบงานได้ (confirm dialog + ไม่แตะไฟล์วิดีโอต้นฉบับ)
- นำเข้าแบบ **drag-and-drop** (ลากไฟล์วิดีโอ/เสียงทุกฟอร์แมตที่รองรับ หรือโฟลเดอร์มาวางในหน้า Import)
- หน้า Completed: แท็บ **"เอกสาร"** (เครื่องมือแก้ไข Markdown + เครื่องมืออ่าน + live preview + save แบบยืนยัน AC-18 + **คัดลอก/Export .txt/.html**) และแท็บ **"Transcript"** (คำถอดเสียงทุกท่อน — **คลิกท่อน → เปิดวิดีโอที่วินาทีนั้น** จาก sidecar `<stem>.transcript.json`)
- Settings แบบ section card: **ขนาดตัวอักษรทั้งแอป (เปลี่ยนทันที + persist ใน `ui_font_scale`)** + ฟอร์ม provider ครบฟิลด์
- API keys เก็บใน **Windows Credential Manager เท่านั้น** — ไม่อยู่ใน config/log/DB/ไฟล์ .md โดยเด็ดขาด

## 2. Requirements

| รายการ | รายละเอียด |
|---|---|
| OS | Windows 10/11 x64 (พัฒนา/ทดสอบบน Windows, PowerShell 5.1+) |
| Python (dev) | 3.11+ (ทดสอบจริงบน 3.13.3) |
| Runtime (exe) | ไม่มี — build เป็น onefolder exe พร้อมทุกอย่างใน `_internal/` |
| FFmpeg/ffprobe | bundle มากับ exe (`tools/ffmpeg/bin/`) — ลิขสิทธิ์ GPL ของ BtbN build → ต้องเสนอ source code เมื่อ distribute |
| STT model | faster-whisper `small` (~463.7 MB, 4 ไฟล์) — ไม่ bundle ใน build ปกติ (flag `-IncludeModel`) → ต้อง copy เข้า `_internal/tools/models/` หลัง install |
| AI provider | Open WebUI (ที่ field-verify: `https://172.29.84.14`, model `vllm/Qwen/Qwen4-35B-A3B-FP8`, self-signed CA `certs/openwebui_local_ca.pem`) หรือ Ollama/LM Studio (local) หรือ OpenRouter (cloud — opt-in ชัดเจน) |
| Video player | mpv (`C:\Program Files\MPV Player\mpv.exe`) หรือ VLC — ใช้เปิด videomd:// deep link |
| Python deps | `httpx jinja2 pyyaml jsonschema keyring faster-whisper PySide6-Essentials` (dev: `pytest pytest-qt pytest-asyncio respx ruff`) — ดู `pyproject.toml` |

## 3. ติดตั้งและรัน

### 3.1 End user (exe ที่ติดตั้งแล้ว)

```powershell
# ติดตั้ง (install.ps1 ต้องปิด app ก่อน)
powershell -ExecutionPolicy Bypass -File scripts\install.ps1
# → C:\Users\<user>\AppData\Local\Programs\VideoToMarkdownAI\VideoToMarkdownAI.exe

# หลัง reinstall ต้อง copy STT model (build ปกติไม่ bundle):
$dst = "$env:LOCALAPPDATA\Programs\VideoToMarkdownAI\_internal\tools\models\faster-whisper-small"
New-Item -ItemType Directory -Path $dst -Force | Out-Null
Copy-Item "tools\models\faster-whisper-small\*" $dst -Recurse -Force

# ตรวจสุขภาพ exe (rc=0 = PASS):
& "$env:LOCALAPPDATA\Programs\VideoToMarkdownAI\VideoToMarkdownAI.exe" --selftest
```

### 3.2 Developer (dev checkout)

```powershell
py -3 -m venv .venv --system-site-packages   # reuse faster-whisper จาก system Python
.\.venv\Scripts\Activate.ps1
.\scripts\fetch_deps.ps1      # เครือข่ายนี้ block Python TLS → ดึง wheels ผ่าน PowerShell
.\scripts\fetch_binaries.ps1  # ffmpeg/ffprobe BtbN
pip install --no-index --find-links .deps_cache -e ".[dev]"

python -m app.main            # GUI (first-run wizard ถ้ายังไม่มี config)
python -m app.main --cli "D:\videos\lecture.mp4" --output-dir "D:\out"  # headless
python -m app.main --register-protocol      # ลงทะเบียน videomd:// (HKCU)
python -m app.main --selftest               # ตรวจ import chain + bundled resources
python -m app.main --open-url "videomd://open?id=...&t=..."  # protocol handler
```

### 3.3 คำสั่งที่บังคับใช้หลังทุกการแก้ไข

บน checkout นี้ `.venv` เดิมอ้าง Python 3.13 ของบัญชีเก่า ให้ใช้ `.venv\runtime312\Scripts\python.exe` (Python 3.12.3) แทนในคำสั่งด้านล่าง ไม่ลบ environment เก่า กำหนด `av>=16.1,<19` ไว้ใน pyproject เพื่อป้องกันการติดตั้งคู่รุ่นที่ถอดรหัสเสียงไม่ได้

สร้างแพ็กเกจแยกโดยรักษา dist เดิม:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build_windows.ps1 -PythonExe D:\VideoToMarkdownAI\.venv\runtime312\Scripts\python.exe -BuildTag ui-20261217
# ผลลัพธ์ dist\ui-20261217\VideoToMarkdownAI\VideoToMarkdownAI.exe
```

```powershell
$env:PYTHONIOENCODING='utf-8'
.\.venv\Scripts\python -m pytest                          # ห้ามใส่ -q ซ้ำ (pyproject มี addopts="-q" อยู่แล้ว)
.\.venv\Scripts\python -m ruff check app scripts tests entry_videomd.py
.\.venv\Scripts\python scripts\check_encoding.py          # exit 0 บังคับ — กัน CJK/Cyrillic/Greek หลุด
```

Build + ship (ลำดับสำคัญ — ผู้ใช้รัน exe ที่ติดตั้ง ไม่ใช่อายะจาก repo):

ตั้งแต่เพิ่มระบบ License คำสั่ง build ปกติด้านล่างเป็นรุ่นเจ้าของ/พัฒนา สำหรับแจกขายต้องใช้ `-Customer -LicensePublicKey <public.pem> -BuildTag <ชื่อใหม่>` ตาม [คู่มือ License](docs/LICENSING.md) และเลือกโฟลเดอร์รุ่นลูกค้าให้ถูกก่อนสร้าง installer

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build_windows.ps1   # dist\ → selftest PASS
# ปิด app ก่อน: Get-Process VideoToMarkdownAI | Stop-Process -Force
powershell -ExecutionPolicy Bypass -File scripts\install.ps1
# copy STT model (ดู 3.1) → selftest ของ exe ที่ติดตั้ง → relaunch → ตรวจ Responding=True
```

## 4. Architecture

### 4.1 Data flow (pipeline หลัก)

```
MP4 ──ffprobe──> metadata (duration, streams)
  └─ffmpeg──> PCM 16kHz mono wav ──faster-whisper (VAD split)──> segments[{start,end,text}]
      └─chunker──> chunks ──provider (Open WebUI chat/completions)──> JSON (สรุปภาษาไทย)
          └─validator──> ปฏิเสธ timestamp/segment id ที่ไม่ match segment จริง
              └─jinja2 template (templates/default_th.md.j2)──> Markdown + videomd:// links
                  └─atomic write (mkstemp + os.replace)──> output\<name>-<id>.md
```

ทุกขั้น progress กลับเข้า QueueWorker → ส่ง signal ไป GUI thread (bridge ผ่าน QObject Signal — ห้ามแตะ widget จาก worker thread โดยตรง: ดู bug #31)

### 4.2 Module map

```
app/
  core/           config.py (AppConfig), models.py, errors.py (AppError),
                  pipeline.py (run_pipeline — orchestrator), queue_worker.py
  media/          ffprobe.py, ffmpeg extraction (subprocess — isolation เพราะ GPL)
  transcription/  faster-whisper engine (VAD asset silero_vad_v6.onnx ต้อง bundle)
  summarization/  chunker, prompts, summarizer, validators
  providers/      base, openwebui, ollama, lmstudio, openrouter, mock (test/CI only —
                  GUI reject mock; CLI ใช้เมื่อ cfg.provider.provider_id == "mock")
                  manager.py → create_provider(cfg.provider)
  storage/        db.py (SQLite), job_delete.py, secrets (keyring → Credential Manager)
  export/         markdown renderer, link builder (videomd://), atomic write
  player/         open_url.py (allowlist parser), installer_registration.py (HKCU),
                  mpv/VLC adapter
  ui/             theme.py (pastel QSS — สีทั้งหมดนิยามที่เดียว), main_window.py
                  (nav: Import/Queue/Completed/Settings/About), import_dialog.py,
                  queue_view.py, markdown_preview.py (md_to_html renderer + PreviewPage),
                  provider_settings.py, first_run.py (wizard)
  main.py         entry: GUI / --cli / --open-url / --selftest / --register-protocol
templates/        default_th.md.j2
scripts/          build_windows.ps1, install.ps1, fetch_deps.ps1, fetch_binaries.ps1,
                  set_provider_key.py (เก็บ API key), check_encoding.py, gen_sample.py
tests/            unit + integration (~335 tests) — fixtures: วิดีโอสังเคราะห์
docs/             ARCHITECTURE, ASSUMPTIONS, SECURITY, TEST_REPORT, CLEAN_MACHINE_TEST ฯลฯ
```

### 4.3 ข้อมูล runtime ที่ผู้ใช้

| อะไร | ที่ไหน |
|---|---|
| Config | `%LOCALAPPDATA%\VideoToMarkdownAI\config.json` (ไม่มี secret) |
| API key | Windows Credential Manager เท่านั้น (`scripts\set_provider_key.py`) |
| SQLite DB (queue/jobs) | `%LOCALAPPDATA%\VideoToMarkdownAI\videomd.db` |
| Log | `%LOCALAPPDATA%\VideoToMarkdownAI\logs\app.log` (ไม่ log เนื้อหา transcript) |
| Output .md | โฟลเดอร์ที่ผู้ใช้เลือก (default `output\`) |

## 5. Security & Privacy (กติกาห้ามละเมิด)

1. **No secrets in plaintext** — API key อยู่ใน Credential Manager เท่านั้น (`keyring`) ไม่ถูกเขียนลง config/log/DB/.md
2. **TLS บังคับ** — provider base_url ต้องเป็น https (ยกเว้น localhost/exempt ที่ config ชี้ชัด); self-signed CA เพิ่มผ่าน `certs\*.pem`
3. **No implicit cloud fallback** — ถ้า provider ที่ตั้งไว้ใช้ไม่ได้ งานล้มพร้อม error ชัดเจน ไม่ auto สลับไป cloud
4. **`videomd://` allowlist เข้ม** — parser ตรวจ scheme/pattern ตรงตัว; ค่าไม่ผ่าน allowlist ไม่ถูกเปิด (ทดสอบ invalid URI → rc=2)
5. **AC-18** — ไม่ overwrite ไฟล์ output เงียบๆ ทุกจุด (save จากหน้า Completed, ลบ job, เขียนทับ) ต้องมี confirm dialog
6. **ลบ job ไม่แตะไฟล์วิดีโอต้นฉบับ** — confirm dialog แสดงรายการไฟล์ที่จะลบ + ระบุชัดว่าไม่ลบ source video
7. **Privacy gate สองกุญแจสำหรับ Vision** — vision/frames OFF เป็นค่าเริ่มต้น; เปิดต้องยืนยัน 2 ชั้น
8. **Markdown renderer escape ก่อนเสมอ** — `md_to_html()` escape HTML ทั้งหมดก่อน แล้วเปิดเฉพาะ tag allowlist (`<details>/<summary>`); src/href ตรวจด้วย pattern สคีมี RFC (`^[A-Za-z][A-Za-z0-9+.\-]*:` — เพราะ `javascript:` มี colon เดียว) → อนุญาตเฉพาะ http(s)/relative/`data:image/*` (ภาพเท่านั้น)

## 6. Testing

```powershell
.\.venv\runtime312\Scripts\python -m pytest          # รอบนี้ 523 passed + 1 skipped
.\.venv\runtime312\Scripts\python -m pytest tests\unit\test_markdown_preview_tools.py
```

- Mock provider (`app/providers/mock.py`) = deterministic tests; GUI reject mock เสมอ
- Provider HTTP tests ใช้ `respx` (mock transport) — ไม่ยิงเครือข่ายจริงในเทสต์
- เทสต์ GUI ใช้ pytest-qt + patch `QMessageBox.question/warning` ด้วย `staticmethod(lambda ...)`
- ผลล่าสุด + ขอบเขต (ทดสอบจริง/ยังไม่) → `docs/TEST_REPORT.md`; ledger บั๊ก #1–#33 อยู่ §6 thereof

## 7. Convention สำหรับ AI/developer (อ่านก่อนแก้โค้ด)

1. **ภาษาในโค้ด/docs**: ไทย + อังกฤษ + ASCII เท่านั้น — ห้าม CJK/Cyrillic/Greek/Vietnamese หลุด (guard `scripts/check_encoding.py` exit 1 ถ้าพบ; เคยเจอตัวอักษรจีน/Cyrillic หลุดเข้าคอมเมนต์หลายครั้ง — ตรวจทุก edit)
2. **`.ps1` scripts**: ASCII only
3. **สี UI**: นิยามใน `app/ui/theme.py` ที่เดียว — page ใช้ objectName (`#primary #danger #card #paneCard #toolbtn #h1`...) ห้าม hardcode สีใน page
4. **คง attribute name ของ widget เดิม** — เทสต์อ้างอิง `preview_page.editor/view/lbl`, `btn_ins_*`, `btn_zoom_*`, `search_edit` ฯลฯ
5. **Cross-thread**: worker thread ห้ามแตะ widget — marshal ผ่าน QObject Signal (`_RefreshBridge` pattern)
6. **PySide6 6.12 quirks**: scoped enums เท่านั้น (`QtWidgets.QMessageBox.StandardButton.Yes`); `QTextBrowser.setHtml(html)` รับ arg เดียว ไม่มี `setBaseUrl` (relative image → resolve เป็น file URL ใน renderer ด้วย `base_dir`); QRunnable ไม่มี `.start` — ใช้ `QThreadPool.globalInstance().start()`
7. **เขียนไฟล์ยาวเป็นชิ้นเล็กๆ** (write ครั้งเดียวใหญ่มากเคยโดน output token limit กลาง file)
8. **บั๊กใหม่ = เลขถัดไป** (ล่าสุด #55 → ถัดไป **#56**) + regression test + บันทึกใน `docs/TEST_REPORT.md` §6 + `TASK_STATUS.md`
9. **พิสูจน์ก่อนอ้างว่าเสร็จ** — เทสต์ต้องรันจริง มี output จริง; ผู้ใช้รัน exe ที่ติดตั้ง → ทุก fix ต้อง rebuild + reinstall + copy model + relaunch (ดู 3.1/3.3)
10. **ไฟล์สำคัญที่แตะบ่อย**: `app/ui/main_window.py` (nav/bridge), `app/ui/markdown_preview.py` (renderer+UI), `app/core/pipeline.py` (orchestrator), `app/core/queue_worker.py`, `app/storage/db.py`

## 8. เอกสารทั้งหมด

| เอกสาร | สำหรับใคร | เนื้อหา |
|---|---|---|
| `MANUAL.md` | **ผู้ใช้** | คู่มือใช้งานทีละขั้น (ทุกหน้า + troubleshooting) |
| `TASK_STATUS.md` | dev/AI | สถานะทุก task + หลักฐาน + blocked items |
| `docs/ARCHITECTURE.md` | dev/AI | โครงสร้างระบบเชิงลึก |
| `docs/ASSUMPTIONS.md` | dev/AI | ข้อสมมติและคำถามที่ยังไม่ยืนยัน |
| `docs/SECURITY.md` | dev/AI | นโยบายความปลอดภัยละเอียด |
| `docs/TEST_REPORT.md` | dev/AI | ผลทดสอบจริง + ledger บั๊ก + acceptance matrix |
| `docs/API_PROVIDER_GUIDE.md` | ผู้ใช้/dev | ตั้งค่า provider (Open WebUI ฯลฯ) |
| `docs/CLEAN_MACHINE_TEST.md` | QA | ขั้นตอนทดสอบเครื่องสะอาด (รอเครื่องที่สอง) |
| `CHANGELOG.md` | ทั้งหมด | ประวัติการเปลี่ยนแปลง |

## 9. Prompt template สำหรับสั่งงาน AI (copy ไปใช้ได้เลย)

### 9.1 แก้บั๊ก (bug fix)

```
แก้บั๊ก #NN ของ VideoToMarkdownAI (D:\VideoToMarkdownAI — ตรวจ git status ก่อนแก้):
อาการ: <อธิบายสิ่งที่ผู้ใช้เจอ + screenshot/log ถ้ามี>
ขั้นตอนทำตาม convention ใน README.md §7:
1) หาต้นเหตุจากโค้ดจริง (อ่านไฟล์ที่เกี่ยวข้องก่อนแก้)
2) แก้ + เขียน regression test ใหม่ใน tests/ (เลข test อ้างถึงบั๊กนี้)
3) รัน: pytest (ต้องเขียวหมด) + ruff check + scripts\check_encoding.py (exit 0)
4) อัปเดต docs/TEST_REPORT.md §6 (ledger) + TASK_STATUS.md
5) rebuild (scripts\build_windows.ps1) → ปิด app → install.ps1 → copy STT model →
   selftest rc=0 → relaunch → ตรวจ Responding=True
6) สรุปให้ผู้ใช้เป็นภาษาไทย: ต้นเหตุ / สิ่งที่แก้ / หลักฐาน / วิธีตรวจสอบด้วยตนเอง
ห้ามอ้างว่าเสร็จโดยไม่มี output การทดสอบจริง
```

### 9.2 เพิ่มฟีเจอร์ (feature)

```
เพิ่มฟีเจอร์ "<ชื่อ>" ให้ VideoToMarkdownAI (D:\VideoToMarkdownAI):
ความต้องการ: <อธิบายพฤติกรรมที่อยากได้ + ตัวอย่าง UI/ผลลัพธ์>
ข้อจำกัด: ทำตาม README.md §5 (security) และ §7 (convention) — ไม่แตะ security policy
ขั้นตอน: ออกแบบก่อน (โมดูลไหน/attribute ใหม่/test plan) → Implement → regression tests
→ pytest+ruff+guard เขียว → อัปเดต CHANGELOG/TASK_STATUS → rebuild+reinstall เสร็จพร้อมใช้งาน
```

### 9.3 ปรับ UI/UX

```
ปรับ UI ของ <หน้า> ใน VideoToMarkdownAI: <คำอธิบาย เช่น จัด layout/สี/ตัวอักษร>
กติกา: สีใหม่ต้องนิยามใน app/ui/theme.py เท่านั้น; คง attribute name เดิมของ widget
(เทสต์อ้างอิง); หลังแก้ — ถayscreenshot offscreen ตรวจตาเองก่อน ship (ตัวอย่างสคริปต์:
C:\Users\user\AppData\Local\Temp\opencode\shot_layout.py) แล้ว pytest/ruff/guard → rebuild+reinstall
```

### 9.4 ตรวจสอบสุขภาพระบบ (health check)

```
ตรวจสุขภาพโปรเจกต์ VideoToMarkdownAI: รัน pytest + ruff + check_encoding + selftest ของ exe
ที่ติดตั้ง + ตรวจว่า process วิ่งอยู่ (Responding) — รายงานผลทุกหัวข้อเป็นภาษาไทย
พร้อมสรุปงานที่ค้างใน TASK_STATUS.md (ส่วน Active/Blocked)
```

## ระบบ License

รองรับ License ออฟไลน์ 365 วัน พร้อมเครื่องมือเจ้าของแยกต่างหาก หมดอายุยังอ่าน/ส่งออกงานเดิมได้ ดูขั้นตอนเปิดใช้ ออกสิทธิ์ ต่ออายุ และ build รุ่นลูกค้าที่ [คู่มือ License](docs/LICENSING.md) รุ่นรันจาก source/build ปกติเป็น development; รุ่นแจกขายต้อง build ด้วย `-Customer -LicensePublicKey`.

ตัวติดตั้ง Windows แบบ Setup.exe แยกโปรแกรมหลัก Owner กับ License Manager พร้อมคำสั่งสร้างซ้ำและขอบเขต QA ดู [คู่มือตัวติดตั้ง](docs/INSTALLER.md).
