# Changelog

รูปแบบอ้างอิง [Keep a Changelog](https://keepachangelog.com/th/1.1.0/) — เวอร์ชันตาม [Semantic Versioning](https://semver.org/lang/th/)

## [Unreleased]

### Added — #60 ดาวน์โหลดลิงก์ TikTok ได้ (2026-12-21)
- แถบลิงก์ใน Import รองรับ TikTok: `tiktok.com`/`www`/`m` + ลิงก์ย่อ `vm`/`vt.tiktok.com` (รวม schemeless); host ปลอม (suffix/userinfo trick) ถูกปฏิเสธเหมือนเดิม — allowlist เป็น closed set ล็อกด้วยเทสต์
- refactor ชื่อกลาง: `app/media/youtube.py` → `remote_media.py`, `download_youtube()` → `download_media()`, `validate_youtube_url()` → `validate_media_url()`, `YoutubeDownloadError` → `MediaDownloadError` (code `E_MEDIA_DOWNLOAD`) — พฤติกรรมเดิมทั้งหมดคงอยู่
- error map เพิ่มเคสเครือข่ายที่พบจริงจาก probe: proxy ตอบ HTTP 407 + connection reset; หลักฐานจริง: ดาวน์โหลด TikTok จริง `.mp3` 0.17 MB/2 วิ ผ่าน registry proxy (เงื่อนไขเปิดจาก Explorer)
- เทสต์ใหม่ `test_feature60_tiktok.py` 35 เคส; suite 586 passed/4 skipped, ruff/encoding ผ่าน

### Fixed — #59 ดาวน์โหลด YouTube ล้ม HTTP 403 เพราะ yt-dlp ที่ bundle เก่าเกินไป (2026-12-18)
- ต้นเหตุ: exe bundle yt-dlp จาก .venv (2026.3.17); YouTube เปลี่ยน player → เวอร์ชันเก่าได้ 403 ทุกคลิป (reproduce รวมคลิปที่ดาวน์โหลดได้เมื่อวาน — ไม่ใช่เครือข่าย/IP/คลิป; direct และผ่าน proxy ล้มเหมือนกัน)
- แก้: อัปเดต .venv → yt-dlp 2026.12.12; pyproject ยกขอบล่าง `>=2026.12.12`; เทสต์ regression ตรวจเวอร์ชันติดตั้งจริง ≥ ขอบล่าง (กันกรณี venv เวอร์ชันเก่า → exe ที่ ship พังเงียบ ๆ)
- หลักฐานจริง: `download_youtube()` คลิปผู้ใช้ = 44.94 MB webm/2.5 วิ; สำเร็จทั้ง direct + ผ่าน proxy; suite 551 passed/4 skipped

### Fixed — #58 Test Connection ล้ม ERR19 เพราะแอปสืบทอด system proxy แบบเงียบ ๆ (2026-12-18)
- ต้นเหตุ: httpx default `trust_env=True` อ่าน WinINET registry เมื่อไม่มี proxy env vars (`urllib.getproxies()` = env or registry) → แอปส่งทุก request ผ่าน MITM proxy ขององค์กร (`muproxy-basic.mahidol:8080`) แม้ช่อง Proxy ในฟอร์มว่างเปล่า → `self-signed certificate in certificate chain` (ERR19); browser ใช้ได้เพราะ ProxyOverride ยกเว้นโฮสต์นั้น แต่ httpx ไม่ลิสต์นั้น
- แก้: `http_client()` ตั้ง `trust_env=False` — ช่อง Proxy ว่าง = direct เสมอ, กรอก = ใช้ตัวนั้นเท่านั้น (explicit); `diagnose()` เพิ่ม hint "พบ system proxy" ในข้อความ error เมื่อตรวจพบ (`detect_system_proxy()`); hint ช่อง Proxy ใน UI ระบุ policy ใหม่ (ว่าง = direct)
- เทสต์ +11 → 550 passed/4 skipped, ruff/encoding ผ่าน

### Fixed — #57 Test Connection ไม่ทิ้งร่องรอยใน log เมื่อล้มเหลว (2026-12-18)
- `diagnose()` เดิมไม่บันทึกอะไรเลยเมื่อ connect ล้มที่ชั้น TLS/TCP (httpx log เฉพาะคำขอที่ได้ HTTP response) → ผู้ใช้เห็น error แต่วินิจฉัยจาก log ไม่ได้; เพิ่ม log INFO ตอนเริ่ม (url + ca_bundle + proxy ที่ใช้จริงจากฟอร์ม) + WARNING ทุก branch ล้มเหลวพร้อม exception เต็ม + INFO ตอนสำเร็จ
- เทสต์ยืนยัน API key ไม่หลุดเข้า log (security AC); suite 539 passed/4 skipped, ruff/encoding ผ่าน

### Fixed — #56 Test Connection แสดงสาเหตุจริงเมื่อเชื่อมต่อล้มเหลว (2026-12-18)
- `diagnose()` เดิมรายงาน "เชื่อมต่อ server ไม่ได้ — ตรวจ base_url หรือว่า server ยังไม่ทำงาน" ทุกครั้งที่พบ `httpx.ConnectError` — แต่ httpx รายงาน TLS certificate verify failure (เช่น ช่อง CA bundle ว่าง/ผิด → ตรวจ CA เอกชน "Open WebUI Local CA" ไม่ผ่าน) เป็น ConnectError ด้วย → ข้อความ misleading เหมือน server ตายทั้งที่เป็นแค่ปัญหาใบรับรอง
- แยกสาเหตุ: cert/TLS → ชี้ช่อง 'CA bundle' + แสดง detail จริง (`[SSL: CERTIFICATE_VERIFY_FAILED]` ฯลฯ); network ล้มจริง → คง hint base_url/server + แสดง detail จริง (เช่น WinError 10061); branch `httpx.HTTPError` ทั่วไปเพิ่ม detail
- Regression 2 เคส (`tests/unit/test_provider_openwebui.py`); full suite 535 passed/4 skipped, ruff/encoding ผ่าน

### Fixed — #55 Preview ว่างหลังคลิกลิงก์วิดีโอ (2026-12-17)
- ปิด QTextBrowser.openLinks เพื่อไม่ให้ Qt นำทางไป videomd:// หลังจาก anchorClicked เปิด player ผ่าน handler แล้ว (เดิมเกิด No document และล้าง Preview)
- คงเนื้อหา Preview, ตำแหน่งอ่าน และ Markdown draft ไว้เมื่อเปิดลิงก์ ทั้งกรณี player สำเร็จและล้มเหลว โดยยังใช้ handler ตรวจ URI เดิม
- Regression คลิกจริง 2 เคส ผ่านบน native Qt Windows; full suite 533 passed/4 skipped, ruff/encoding ผ่าน

### Fixed — #54 status bar หลังซ่อนเมนู / Import alternatives (2026-12-17)
- ย้ายปุ่มซ่อน/แสดงเมนูไป header ด้านบน และให้หน้าเนื้อหาเลื่อนใน QScrollArea เพื่อไม่ให้ความสูงขั้นต่ำของหน้าไปขยายหน้าต่าง native จน status bar อยู่นอกจอขณะ maximized
- Import แยกแท็บไฟล์ในเครื่อง/ลิงก์ YouTube พร้อมข้อความเลือกอย่างใดอย่างหนึ่ง ไม่แสดง file picker ในเส้นทาง YouTube และแยกรายการของแต่ละวิธีเมื่อสลับแท็บ
- ดาวน์โหลด YouTube เสร็จตรวจรายการและส่งเข้าคิวได้โดยไม่เลือกไฟล์ซ้ำ; ล็อก source ขณะดาวน์โหลด; drag/drop ไฟล์สลับกลับโหมดไฟล์อย่างชัดเจน

### Added — Workspace controls (2026-12-17)
- ปุ่มซ่อน/แสดง sidebar ที่มุมล่างขวา และ Ctrl+B ปุ่มเปิดกลับอยู่นอก sidebar เสมอ ไม่เปลี่ยนหน้า/เนื้อหาที่แก้ไข
- ขนาดฟอนต์เล็กมาก (0.8) และเล็ก (0.9) ก่อนปกติ คงค่าตัวเลขเดิมของขนาดอื่นเพื่อไม่เปลี่ยนความหมาย config
- เปิด GUI หลักแบบ maximized อัตโนมัติ โดยยังมี title bar/taskbar

### Improved — Little Paper / Cute Pastel (2026-12-17)
- ออกแบบธีมใหม่เป็นสมุดบันทึกโทนครีม พร้อมเมนูสติกเกอร์สองบรรทัดและ badge 6 สี ตรากระดาษพับ/คลื่นเสียงวาดด้วย QPainter
- ปุ่มหลักมิ้นต์ แท็บเหลืองนวล การ์ดนำเข้าสีพีช/เหลือง/มิ้นต์ และหน้ากระดาษอ่านขอบมิ้นต์แยกจากต้นฉบับแก้ไขขอบพีช
- สีตัวอักษรและระยะห่างหัวเรื่องใน Markdown preview เข้าชุดกับธีมอุ่น; คงเนื้อหาและเครื่องมือเดิม
- ค้นคว้า Craft/Things/Amie และบันทึกเหตุผลการออกแบบที่ docs/LITTLE_PAPER_DESIGN.md; ภาพฟอนต์ปกติ/ใหญ่ที่ docs/screenshots-little-paper/
- pytest 520 passed, 4 skipped; ruff ผ่าน; encoding guard 0

### Improved — Premium workspace UI (2026-12-17 ตอนค่ำ)
- Sidebar navy/indigo พร้อมไอคอนทุกเมนู, การ์ดขาวและสีข้อความอ่านชัด ปรับโครงหน้าต่างให้ sidebar กว้างคงที่โดยไม่มีช่องว่างจาก splitter
- ปุ่มคำสั่งหลักมีไอคอนวาดด้วย QPainter รองรับ DPI และสถานะ disabled โดยไม่ต้องติดตั้ง icon font หรือโหลดไฟล์ภายนอก
- หน้าเอกสารมีหัวเรื่องและ action ด้านบน ชื่อไฟล์กระชับพร้อม tooltip พาธเต็ม; toolbar อ่าน/แทรกเปลี่ยนเป็นไอคอนแถวเดียว โดยยังคงเครื่องมือเดิมและการยืนยันเขียนทับครบ
- หลักฐานภาพฟอนต์ปกติ/ใหญ่: docs/screenshots-premium/; pytest 520 passed, 4 skipped (registration 3 ข้อป้องกันแก้ registry ของเครื่อง + player absence 1 ข้อ), ruff ผ่าน, encoding guard 0

### Improved — หน้าตา การใช้งาน และการรีเฟรชคิว (2026-12-17)
- เมนูไทยพร้อม tooltip อังกฤษ, Import เป็นการ์ดพร้อมรายการไฟล์และล้างรายการ, ปุ่มเพิ่มงานบอกจำนวนและปิดเมื่อไม่มีไฟล์
- Queue: หัวตารางอ่านอย่างเดียว, สรุปจำนวนงาน, ค้นหา/กรองสถานะ, tooltip error เต็ม, ปุ่มหลายแถว และคง selection ตาม job_id/ตำแหน่งเลื่อนหลัง refresh
- #51 แก้นำเข้าแล้วไป Record แทน Queue; #52 ลดการสร้าง cell/progress bar ซ้ำและป้องกันเลือกผิดงานเมื่อรายการเปลี่ยน; #53 จำกัด av>=16.1,<19 และ selftest ทดลอง decode เสียงเพื่อจับ dependency ที่เข้ากันไม่ได้
- Preview จัดเครื่องมือหลายแถว, Record จำกัดความกว้างชื่ออุปกรณ์และตัดบรรทัดสถานะ, Settings/About ตัดบรรทัดข้อความยาว, สีปุ่มหลักและข้อความรองอ่านชัดขึ้น
- Build รองรับ PythonExe/BuildTag เพื่อใช้ environment ใหม่และเก็บแพ็กเกจเดิม รายละเอียดผลจริง: docs/UI_REVIEW_2026-12-17.md และ docs/TEST_REPORT.md

### Added — ฟีเจอร์ #50: Import — วางลิงก์ YouTube → ดาวน์โหลด → Markdown (2026-12-17)
- บริบท: ผู้ใช้ขอ "ใส่ link youtube แล้วแปลงเป็นไฟล์ markdown"; ผลวิเคราะห์: โค้ด YouTube ไม่มีในโปรเจกต์, `yt-dlp` มีใน `.venv` แล้วแต่ไม่อยู่ใน pyproject, ffmpeg ที่ bundle ใช้ร่วมกันได้ผ่าน `ffmpeg_location`, จุดต่อเข้าระบบ = ไฟล์ดาวน์โหลดเข้า `pending` ของ ImportPage → `videos.register` + `jobs.create` → Queue รัน pipeline เดิม (ไม่แตะ pipeline/queue เลย)
- A (`app/media/youtube.py` ใหม่): `validate_youtube_url` — allowlist host ปิด {youtube.com, www, m, music.youtube.com, youtu.be, www.youtu.be} (host ปลอมแบบ suffix trick `youtube.com.evil.com` และ userinfo trick ถูกปฏิเสธ; ยอม schemeless ได้), `download_youtube` — yt-dlp Python API + ffmpeg จาก bundle, ค่าเริ่มต้นเสียงล้วน `bestaudio/best` ไม่ re-encode (ได้ .webm/opus หรือ .m4a), `with_video=True` → `bestvideo*+bestaudio` merge เป็น .mp4 สำหรับ Vision, `noplaylist=True` (playlist ดึงคลิปเดียว — v1), cancel ผ่าน progress hook, error map ภาษาไทย (`YoutubeDownloadError` code `E_YT_DOWNLOAD`: private / unavailable / region-locked / age-restricted / members-only / unsupported URL), ไฟล์ชื่อ `ชื่อคลิป [id].ext` → `<output_dir>/downloads` (fallback `%LOCALAPPDATA%\VideoToMarkdownAI\downloads`); `.webm` เพิ่มเข้า allowlist ใน `formats.py` (#49); `yt-dlp>=2026.1` เข้า pyproject + selftest
- B (UI/CLI): แถว "วางลิงก์ YouTube…" บนหน้า Import + ปุ่ม ดาวน์โหลด/ยกเลิก + checkbox "รวมวิดีโอ (mp4)" + progress bar + สถานะ "% · MB · ความเร็ว · ETA" + ข้อความเตือนเรื่องเงื่อนไขการใช้งาน YouTube; ล็อกปุ่มระหว่างรัน (UX rule ผู้ใช้ 2026-12-14), ดาวน์โหลดเสร็จไฟล์เข้า pending อัตโนมัติ → กด "เพิ่มเข้า Queue" เหมือนเดิม; worker = QRunnable + `_DownloadBridge` QObject (แพทเทิร์นบั๊ก #27/#31 — thread ไม่แตะ widget); CLI headless `--url URL... [--with-video]`
- C: เทสต์ 50 เคส (`tests/unit/test_feature50_youtube.py`) — URL allowlist 18 เคส (รวม host ปลอม 3 แบบ), error map ไทย, progress fraction/cancel, opts ที่ส่ง yt-dlp (format/noplaylist/ffmpeg_location/merge mp4) ผ่าน fake module **ไม่ต่อเน็ตใน suite**, การ resolve ไฟล์ปลายทาง (requested_downloads + prepare_filename fallback), UI states (offscreen), worker bridge, CLI `--url` ลิงก์ผิด → rc=1; หลักฐานจริงกับเน็ต: `download_youtube("https://www.youtube.com/watch?v=jNQXAC9IVRw")` ("Me at the zoo", คลิปสาธารณะ 19 วิ) → `Me at the zoo [jNQXAC9IVRw].webm` 0.25 MB → `probe_video` ผ่าน (has_audio, opus, 19.0 วิ, audio-only); suite **510 passed + 4 skipped** (514 collected), ruff clean, guard 0
- D: เอกสาร MANUAL §2a (วิธีใช้ + ข้อจำกัด + ข้อควรระวัง ToS + วิธีอัปเดตเมื่อ YouTube เปลี่ยน) / README / TASK_STATUS + **ship 2026-12-17: build OK (1378.9 MB) → install OK → models 1.878 GB → selftest rc=0 → relaunch PID 30952** (รายละเอียดใน TASK_STATUS)
- ข้อจำกัด v1 (ระบุใน MANUAL): คลิป login/age-restricted/membership ไม่รองรับ (ไม่มี cookies), playlist ดึงคลิปเดียว, yt-dlp ถูก pin ตอน build
- **ปิด 2026-12-17**: ผู้ใช้ manual ใช้งานจริงและยืนยัน ("ครับ ได้แล้วครับ")

### Added — ฟีเจอร์ #49: Import/Queue รับไฟล์เสียงนอกเหนือ .mp4 (.wav/.mp3/…) — ดึงไฟล์จากหน้า Record เข้าคิวตรง ๆ ได้ (2026-12-17)
- บริบท: ผู้ใช้บันทึก .wav/.md จากหน้า Record สำเร็จ (#48) แต่อยากนำไฟล์ .wav เข้าหน้า Queue ถอดต่อ — เดิม Import กรองเฉพาะ .mp4 ทุกทาง และ `probe.py` ปฏิเสธไฟล์ที่ไม่มี video stream ("ไม่มี video stream"); ตัดสินใจ (พร้อมหลักฐานโค้ด) ว่า**ขยายรายการไฟล์** ไม่ใช่แปลง .wav → .mp4 เพราะแปลง = re-encode AAC แบบ lossy + work ซ้ำซ้อน (pipeline decode กลับเป็น 16kHz PCM เสมอ) ขณะที่ .wav คือต้นฉบับ lossless; ส่วนอื่นพร้อมอยู่แล้ว: `extract_audio` (ffmpeg `-vn`) อ่านทุกฟอร์แมต, whisper/summarizer/render ไม่ขึ้นกับฟอร์แมต, mpv เล่น .wav/.mp3 ได้ (ลิงก์ `videomd://` ยังใช้ต่อได้), vision frames ปลอดภัยกับไฟล์เสียง (decode ล้ม = skip best-effort), repository ไม่กรอง suffix
- A (`app/media/formats.py` ใหม่ + `app/media/probe.py` + `app/ui/import_dialog.py`): allowlist suffix กลาง `{.mp4, .wav, .mp3, .m4a, .aac, .flac, .ogg, .opus, .wma}` (ทุกฟอร์แมตที่ ffmpeg BtbN GPL bundle ถอดรหัสเสียงได้) + helper `is_supported_media`/`scan_media_files` (recursive/ไม่ recursive) + `SUPPORT_FILTER`; `probe_video` ยอมไฟล์ audio-only (คง error no-audio + duration ไม่ถูกต้อง) — คืน `video_codec=""`, `width=height=0` เมื่อไม่มี video stream; ImportPage ใช้ allowlist เดียวกันทั้ง 3 ทาง (เลือกไฟล์/โฟลเดอร์/drag-and-drop)
- B (ข้อความ UI): "นำเข้าวิดีโอ/เสียง (MP4, WAV, MP3, ...)" + hint ระบุว่าไฟล์ .wav/.mp3 จากหน้า Record นำเข้าได้โดยตรงไม่ต้องแปลง, ปุ่ม "เลือกไฟล์…", ข้อความ first-run + re-link dialog (`open_url.py` ใช้ `SUPPORT_FILTER` กลาง) + CLI `--cli MEDIA`
- C: regression — formats: allowlist vs filter + case-insensitive + scan recursive/flat (18 เคส), probe ไฟล์เสียงจริงที่สร้างด้วย ffmpeg (wav pcm_s16le + mp3 libmp3lame): ผ่าน + `video_codec=""`; ไฟล์เสียงปลอมยัง fail; ImportPage drop .wav/.mp3 ได้ .txt ยังถูกกรอง; **e2e pipeline บน .wav สำเร็จครบเส้น** (probe → extract → stub STT → MockProvider → .md + manifest `relative_path=lecture.wav`, job completed); หลักฐาน: suite **460 passed + 4 skipped** (464 collected), ruff clean, guard 0
- D: เอกสาร MANUAL/README/TASK_STATUS + build/install/models/ship (รายละเอียดใน TASK_STATUS)

### Fixed — บั๊ก #47: Record ได้ transcript ว่างเปล่า — ลูปอัดเสียงเติม silence ทับเสียงจริง (ไฟล์บวม ~2.1x) (2026-12-17)
- ผู้ใช้ re-test หลัง #46 ship (Record, เซสชัน 09:48): `output-program/transcript.md` = placeholder ว่าง + realtime ล็อก 'en'; forensics ไฟล์ `record_20261217_094853.wav` = 407.7 วิจาก ~195 วิ wall (2.14x)
- ต้นเหตุ (probe #47k/l/m + tone test พิสูจน์ — ไม่ใช่ปัญหาเครื่อง/driver): WASAPI loopback ส่งเสียงจริงที่อัตรา real-time เป๊ะ (0.994x) แต่ระดับ `get_read_available()` แกว่ง median 958 frames < FRAMES_PER_READ 1024 (53% ของรอบ < 1024) → ลูปเดิม `Recorder.run` เห็น avail < 1024 แล้ว sleep 20ms + เขียน silence ครบ 1024 frame ทั้งที่เสียงจริงค้างใน buffer → ไฟล์บวม 2.136x + silence แทรกสลับเสียงจริงตลอดไฟล์ → VAD ตัด ~92%, ท่อนที่รอดมี no_speech_prob 0.63 > gate 0.60 → 0 ท่อน →ฉบับว่าง (full-pass vote ภาษา 'th' ถูกต้องตลอด — ปัญหาอยู่ที่ไฟล์เสียงที่เสียตั้งแต่อัด)
- A (`app/audio/capture.py`): `Recorder.run` เป็น wall-clock driven — อ่าน `min(avail, MAX_READ_FRAMES=4096)` ทุกครั้งที่ stream มี frame (PortAudio รับ n < frames_per_buffer ได้; frame สะสมระหว่าง check→read เสมอ → ไม่ over-block), เติม silence เฉพาะเมื่อ stream ว่าง + ตาม wall clock ไม่ทัน + ผ่าน PAD_INTERVAL_SECONDS (20 ms) จาก pad ล่าสุด (กัน busy-pad), แบ่งหน้าต่างเสียงที่ขอบเขตเวลาไฟล์แม่นยำ (หน้าต่าง k ครอบ `[k*window_seconds, (k+1)*window_seconds)` เป๊ะ — timestamp ไม่เพี้ยน), level meter ทำงานจากการอ่านจริง (pad = 0.0), log สรุปตอนจบ (เสียงจริง vs silence pad vs จำนวนหน้าต่าง)
- B (`app/transcription/whisper_engine.py` + `app/ui/record_page.py`): `transcribe(..., vad: bool | None = None)` override VAD รายครั้ง (ไม่แตะ shared options) + full-pass safety net — ผ่าน SegmentGate/RepeatGuard แล้วไม่เหลือท่อน + ไฟล์ ≥ 20 วิ + config เปิด VAD → ถอดซ้ำ `vad=False` ผ่าน gate/guard ชุดเดิม + สถานะ "กำลังถอดซ้ำแบบไม่ผ่าน VAD…"; retry ล้มเหลว (exception) ไม่ทับผล pass แรก (log exception, ผู้ใช้ยังเห็นฉบับเดิม), retry สำเร็จแต่ยังว่าง = emit ฉบับว่างตามจริง; ไฟล์สั้น/VAD ปิดอยู่ = ไม่ retry (กันเสียเวลาถอดสองเท่า)
- C: logging เต็มเส้นของ Record ลง app.log — full-pass start (file/duration/cfg_lang), language votes→winner, ผล transcribe (vad/raw segments/language/probability), สถิติ gate (kept/dropped_unclear/foreign/repetitive), เส้นทาง fallback + เหตุผล, ผลสุดท้าย; และ `record capture finished: wall=…s file=…s ratio=…` หลังอัดจบ (ratio >> 1 = สัญญาณอัดเสียทันทีใน log)
- D: regression 8 เคส — capture: partial real-time stream ต้องได้ ratio ≈ 1.0 + เสียงจริงในไฟล์ (ลูปเดิม: silence เกือบทั้งไฟล์), เพดานการอ่าน = MAX_READ_FRAMES, หน้าต่างยาว window_seconds เป๊ะ + offset = index×window_seconds, silence pad เดินตาม wall clock (ลูปเดิมบวม ~6.4x ที่ 8 kHz); full-pass: retry ปิด VAD เมื่อ gate ตัดหมด + ไฟล์ยาว, ไม่ retry เมื่อไฟล์สั้น/VAD ปิด/retry ล้มเหลว (คงผลแรก + ไม่มี fullpass_error), log ผลครบเส้น; เทสต์เดิม `test_recorder_silence_padding_does_not_block` (ล็อกการบวมของลูปเดิม: 5×1024 frames) เขียนใหม่เป็นเคส wall-clock; หลักฐาน: suite **433 passed + 4 skipped**, ruff clean, encoding guard 0 + live probe โค้ดที่ ship บน loopback จริง (tone 10 วิ): ratio 0.997, หน้าต่าง 5.000s เป๊ะ, loud bins 94.9%, gap 0, correlation 0.991 (ของเดิม: ratio 2.136, silence ~52%)
- Queue path ไม่ได้รับผล (ถอดไฟล์ตรง ไม่ผ่าน loopback); การปรับ threshold gate 0.60 / consensus tweaks เลื่อนไปรอบหน้า (รอหลักฐานจากไฟล์ที่อัดสะอาดแล้ว)
- ปิด 2026-12-17: ผู้ใช้ manual re-test ยืนยัน — Thai realtime ถูกต้อง, full-pass vote 'th' 0.99×4 → 46 ท่อน + translate ครบ, capture ratio 0.999 ในเซสชันจริง (TEST_REPORT §5m); อาการ "ค้าง/ช้า" ระหว่าง full-pass (22 นาทีบนไฟล์ 6.4 นาที, ไม่มี progress, ปุ่มล็อก) แยกเป็นบั๊ก #48

### Fixed — บั๊ก #48: Record — "โปรแกรมเหมือนค้าง/ช้า" หลังกด Stop: สรุปฉบับเต็มไม่มี progress + ปุ่มบันทึกล็อกหลายสิบนาที (2026-12-17)
- ผู้ใช้ manual re-test #47 ผ่านแต่รายงานเซสชัน 11:31 "ค้าง"; วินิจฉัย = ไม่ใช่ hang — `Responding=True`, CPU ~4 cores, log ต่อเนื่อง; timeline จริงจาก app.log: capture end 11:31:53 (ratio 0.999 = #47 ยืนยันในเซสชันจริง) → สรุปฉบับเต็ม 11:33:48–11:58:03 โดย transcribe(vad=True) คนเดียว 22 นาที 14 วิ บนไฟล์ 385.7 วิ (3.45x realtime) ไม่มี progress เลย + ปุ่มบันทึกล็อกตลอด = ต้นเหตุความรู้สึก "ค้าง"
- แก้ A (`app/transcription/whisper_engine.py` + `app/ui/record_page.py`): `transcribe(..., progress_callback=)` รายงานสัดส่วนการ decode ให้ full-pass (throttle 0.5 วิ/ครั้ง) → แถวสถานะอัปเดตทุก 5% ("กำลังถอดฉบับเต็ม… N% — คาดว่าเหลืออีก ~X นาที") + เวลาที่คาดว่าจะเหลือจาก `format_fullpass_eta` (ไม่แสดงเมื่อ frac ≤ 10% หรือเหลือ < 5 วิ — ช่วงต้นประเมินไม่แม่น; หลักฐาน probe: full-pass บน CPU ≈ 3-4 เท่าของความยาวไฟล์) + ข้อความเปิดใหม่ที่ตั้งความคาดหวัง (ใช้เมนูอื่นระหว่างรอได้); ส่ง callback ให้ทั้ง pass หลักและ pass retry vad=False
- แก้ B: ปุ่มบันทึก (.wav/.md) ปลดล็อกทันทีที่ .wav auto-save ลงดิสก์ (`_on_auto_saved` → `_set_save_enabled(True)`) — ผู้ใช้บันทึกฉบับ realtime ระหว่างสรุปฉบับเต็มได้ ไม่ต้องรอนานหลายสิบนาที; ถูกล็อกใหม่ถ้าการอัดล้มเหลว (พฤติกรรม `_finish_ui` เดิมคงอยู่)
- สืบสวน C (probe บนไฟล์จริง `record_20261217_113348.wav` ของผู้ใช้, เครื่อง idle): vad=False = 1672.6 วิ (4.34x realtime) **ช้ากว่า** vad=True (22:14) — source faster-whisper พิสูจน์ว่าโหมด VAD ก็ concatenate chunks เป็น array เดียวแล้ว decode แบบ 30s window เหมือนกัน (~13 หน้าต่างเท่ากันทั้งสองเส้นทาง) → VAD ไม่ใช่ตัวคูณเวลา; benchmark ต่อ window 30 วิ: beam5 = 94.4 วิ vs beam1 = 69.4 วิ (เร็วแค่ 1.36x — cost หลักอยู่ที่ encoder ไม่ขึ้นกับ beam) และข้อความ beam1 เพี้ยนเล็กน้อย; 6 threads ≈ 24 threads = thread scaling แบน; GPU มีแต่ Intel UHD 770 (ไม่มี CUDA) → ไม่มี lever ความเร็วฝั่งเครื่องนี้; กลยุทธ์ = คง medium+beam5 (คุณภาพที่ผู้ใช้ยืนยัน) + แก้ที่การรับรู้ด้วย A+B — fast mode (beam1/โมเดลเล็ก) เลื่อนไปรอบหน้าถ้าผู้ใช้ต้องการ
- D: regression 4 เคส — progress flow + clamp (0..1) + throttle, ETA format, ปลดล็อกปุ่มเมื่อ auto_saved, ล็อกใหม่เมื่ออัด error + อัปเดต fake 9 ตัวเดิมให้รับ `progress_callback` → suite **437 passed + 4 skipped** (441 collected), ruff clean, guard 0

### Fixed — บั๊ก #46: Record ฉบับเต็มเป็นสเปนทั้งฉบับจากวิดีโอไทย — language lock จากเพลง + full-pass สืบทอด lock ผิด (2026-12-17)
- ผู้ใช้ manual check #45 (`output-program/transcript.md` 17/12 08:36): วิดีโอบรรยายไทยแต่ทั้งฉบับเป็นสเปน; หลักฐาน `app.log` เซสชัน 08:19 — มี detection เดียวตลอดเซสชัน = `Detected language 'es' with probability 0.27` (หน้าต่าง 5 วิแรกเป็นเพลง/BGM → Whisper hallucinate 'es') แล้วไม่มี detection อีกเลย = lock 'es' บังคับทุก 105 หน้าต่าง + full-pass; faster-whisper detect Language ไม่ผ่าน threshold 0.5 จะ fallback คืนภาษา "น่าจะใช่ที่สุด" เสมอ (prob ต่ำ) แต่ engine เดิมทิ้ง `info.language_probability` → gate เดิม (#43 ล็อกทันทีที่หน้าต่างแรก speech-like) ไม่เห็นความไม่มั่นใจนี้
- วินิจฉัย (probe `probe_windows.py` 96 หน้าต่าง 0-480 วิ บน `record_20261217_082809.wav`): หน้าต่าง [0-5] es 0.27 (lp -1.13, nsp 0.56 — ผ่าน confidence gate เดิม) = ตัวการล็อกผิด; 'es' ไม่เคยได้ 2 หน้าต่างตรงกัน (0.27/0.29/0.52 — สองหลังไม่มี segment); 'th' ได้หลายหน้าต่างชัด (0.90/0.93/0.95) → ผู้ใช้ approve A+B+C
- แก้ A — **probability ต่อถึง gate**: `Transcript.language_probability` ← `info.language_probability` (บังคับภาษา = 1.0; ไม่ serialize — sidecar schema v1 คงที่, regression ล็อก)
- แก้ B — **realtime lock = consensus**: `SegmentGate.observe_language(language, segments, probability)` นับคะแนนเฉพาะหน้าต่างที่มี segment และ prob ≥ 0.35 และ (มี segment speech-like หรือ prob ≥ 0.50); ภาษาใดครบ **2 หน้าต่าง** จึงล็อก; probability None (fake engine/เทสต์เดิม) = นับแบบเดิมไม่เปลี่ยน; หน้าต่างเพลง hallucinate (prob ต่ำ + detect กระจาย te/jw/en/ko) สะสมคะแนนไม่ทันเสียงจริง → ไฟล์ปัญหาล็อก 'th' ที่ ~30 วิ แทน 'es' ที่วินาทีแรก; แถวสถานะแสดง "กำลังยืนยันภาษา th (1/2)" ระหว่างนับ
- แก้ C — **full-pass สันนิษฐานภาษาจากทั้งไฟล์**: โหมด auto ไม่สืบทอด lock realtime (ที่อาจมาจากเพลงช่วงต้น); `WhisperEngine.detect_language_votes()` decode wav ครั้งเดียว + `model.detect_language(vad_filter=True)` บน 4 slices (5%/35%/60%/85% ของไฟล์, slice 30 วิ, slice <10 วิ/l้มเหลว = abstain) + `pick_language_vote()` — เสียงข้างมาก ≥2 คะแนนและ prob สูงสุดของภาษานั้น ≥0.50 หรือเสียงเดี่ยว ≥0.75 (tie-break = prob สูงสุด); ผู้ชนะบังคับ `engine.options.language` + `SegmentGate`; ไม่ผ่านเกณฑ์ = ปล่อย auto + เตือนสถานะ "ตั้งภาษาใน Settings"; ภาษาที่ผู้ใช้ระบุใน Settings = override ทุกอย่าง (ไม่ vote)
- บั๊กในโค้ดแก้ตัวเองที่ probe จริงจับได้: `decode_audio()` ของ faster-whisper คืน ndarray เดียว (ไม่ใช่ tuple `(audio, sr)`) — unpack ผิด + except กลืน = ทุก slice abstain เงียบๆ → แก้ + regression ล็อก signature (`test_detect_language_votes_real_decode_audio_signature`)
- หลักฐานหลังแก้ (probe ไฟล์จริงปัญหา): votes [th 0.33, id 0.51, id 0.35, th 0.65] → **winner 'th'** (tie-break prob สูงสุด) — ก่อนแก้ = 'es' ทั้งฉบับ
- AC-10 ไม่แตะ (ไม่ force ภาษาใหม่ถ้าไม่มั่นใจ — ปล่อย auto + เตือน), หน้า Queue ไม่แตะ, เกณฑ์ confidence/script/repeat gate เดิมไม่เปลี่ยน
- regression 8 (`test_round4_translation.py` รวม 52): probability passthrough + schema v1, เกณฑ์ `pick_language_vote` (ข้างมาก/เดี่ยวแรง/กระจาย/ว่าง), `detect_language_votes` (4 slices/abstain/ไฟล์สั้น/decode ล้มเหลว/signature จริง), consensus gate unit + flow (`_run_stt` ล็อกที่หน้าต่าง 2 + เคส es-0.27 ไฟล์จริงไม่ล็อกสเปน), full-pass (vote ทั้งไฟล์ทับ lock เก่า / config override ไม่ vote / ไม่ผ่านเกณฑ์ = auto + เตือน) → suite **425 passed + 4 skipped** (429 collected), ruff clean, guard 0

### Fixed — บั๊ก #45: Record คุณภาพฉบับเต็ม — full-pass ท้ายเซสชัน + คำสั้นซ้ำ + auto-save .wav (2026-12-17)
- ผู้ใช้ manual check #44 (`output-program/transcript.md` 17/12): อาการเดิมของ #42/#43/#44 หายหมด (ไม่มี loop วนซ้ำ, ไม่มีจีนปน) แต่เหลือ: (ก) "ติดติดติด มันค่าย" — คำสั้นซ้ำ หลบ `repeated_unit` เพราะ normalize ตัดสระ (Mn) แล้ว "ติด" เหลือ "ตด" 2 ตัว < min_unit 3 และซ้ำกลางประโยค (ตรวจทั้งข้อความไม่ผ่าน); (ข) ข้อความเพี้ยนจากเสียงพูดจริง — พิสูจน์ว่าไม่ได้เกิดจากเพลง: probe ไฟล์ต้นฉบับ region เดียวกัน (02:10–03:35) ได้ข้อความสะอาด (logprob -0.12..-0.16) แต่เส้นทาง realtime (หน้าต่าง 5 วิ + เสียง loopback) เพี้ยน
- ผู้ใช้ approve ขอบเขต A+B+C (ปิด #43/#44 พร้อมกัน — อาการเดิมหายแล้ว)
- แก้ A — **full-pass ท้ายเซสชัน**: กด Stop แล้ว `_run_full_pass()` ถอดเสียงทั้งไฟล์ใน pass เดียว (แพทเทิร์นเดียวกับ Queue ที่ผู้ใช้ยืนยันแล้วว่า "ได้ใจความครบถ้วนกว่า") → แทนที่ฉบับ realtime ทั้งใน GUI และ export; reuse engine จาก thread STT (โมเดลโหลดแล้ว + language lock ค้าง) ผ่าน `SegmentGate`/`RepeatGuard` ชุดเดิม; ถ้าเปิด "แปล realtime" ไว้ จะแปลฉบับเต็มซ้ำด้วย (transient retry กติกาเดิม, ไม่มี fallback ข้าม provider — AC-10); bridge signals ใหม่ `fullpass_status/fullpass_result/fullpass_error` (bug #31 pattern); full pass ล้มเหลว → คงฉบับ realtime ไว้ + แจ้งในสถานะ (ไม่มีข้อมูลหาย)
- แก้ B — **repeated_unit รายคำ**: เพิ่มตรวจ (1) หน่วยเดิมซ้ำ ≥3 ครั้งภายในคำเดียว (min_unit 2 ต่อ token — จับ "ตดตดตด" จาก "ติดติดติด") และ (2) คำเดิม (>1 อักษรดิบ) ปรากฏ ≥3 ครั้งในประโยค; ตรวจทั้งข้อความแบบเดิมไม่เปลี่ยน (เทสต์ #44 ผ่านหมด)
- แก้ C — **auto-save .wav**: `auto_save_record_wav()` สำเนาไฟล์เสียงอัตโนมัติไป `cfg.output_dir` (fallback `%LOCALAPPDATA%\VideoToMarkdownAI\recordings\record_<timestamp>.wav`) — เผื่อวินิจฉัยคุณภาพเสียงอัดในอนาคต (ไฟล์เดิมอยู่ใน temp ถูกลบเมื่อปิด app); ล้มเหลว = ข้ามเงียบ ไม่ interrupt การอัด
- regression 7 (`test_round4_translation.py` รวม 44): repeated_unit คำสั้น (evidence จริง + false-positive guard), gate drops short repeats, auto-save (output_dir/fallback/ไฟล์หาย), full-pass flow (gate+payload), full-pass error fallback, GUI replace state, full-pass translate stops-fast → suite **417 passed + 4 skipped** (421 collected)

### Fixed — บั๊ก #44: Record hallucination ภาษาไทยวนซ้ำ ("ขอบคุณค่ะ" ×2-3 ต่อท่อน) (2026-12-15)
- ผู้ใช้ manual check #43 พบ (screenshot): #43 ทำงานครบ (ล็อก th, ตัด 15 ท่อน, ไม่มีจีนปน) แต่ท่อนจากเสียงเพลง/BGM ยังเพี้ยนเป็นคำไทยวนซ้ำ + ประโยคเพี้ยน
- Probe หลักฐาน: เสียงเงียบ digital = 0 segments ทั้ง VAD on/off (ไม่ใช่ปัญหา VAD/เงียบ); ถอด region จริงของวิดีโอ → บรรยายจริง logprob -0.12..-0.16, compression_ratio สูงสุด 2.39 → ของเพี้ยนเกิดจาก Whisper hallucinate บนเสียงดนตรี + chain ข้ามหน้าต่าง escape RepeatGuard เดิม (ratio แบบ containment = 2n/(m+n) ≈ 0.67 < 0.85)
- แก้ A — **repetition gate**: `repeated_unit()` (pure — ข้อความ normalize = หน่วยเดิมซ้ำ ≥2 รอบแบบ exact-periodic → ตัด; หน่วยสั้นกว่า 3 ตัวอักษรไม่จับกันเสียงหัวเราะ/คำสั้นถูก) + `Segment.compression_ratio` จาก faster-whisper (optional, ไม่ serialize — schema v1 คงที่) + `SegmentGate.keep()` ตัด ratio > 2.6 (จูนจาก probe: ของจริง 2.39, loop หนักมัก > 2.7; upstream FW ใช้ 2.4) นับ `dropped_repetitive` + แสดงในแถวสถานะ
- แก้ B — **RepeatGuard containment rule**: ข้อความใหม่มี phrase เดิม (normalize ≥6 ตัวอักษร — "ขอบคุณค่ะ" เหลือ 7 หลังตัด Mn) ปรากฏครบทั้งก้อน → ตัด (จับ chain โตขึ้นทีละคำ) + threshold 0.85→0.80 (near-duplicate กว้างขึ้นเล็กน้อย; เทสต์ #42 เดิมผ่านหมด)
- แก้ C — **strict script สำหรับ th/en**: ล็อก th หรือ en แล้วเจออักษรสคริปต์แปลก **1 ตัว** ก็ตัด (เดิมต้องเกิน 50% — "пыแบบนั้น" escape); ภาษาอื่นยังใช้ ratio gate เดิม; ไทยปนอังกฤษ/ตัวเลขยังเก็บปกติ  <!-- guard:allow-cjk -->
- AC-10 ไม่แตะ, หน้า Queue ไม่แตะ, หน้าต่าง 5 วิคงเดิม
- regression 6 (`test_round4_translation.py` รวม 37): repeated_unit, gate drops repetitive (รวม probe value 2.39 ไม่ถูกตัด), containment chain + false-positive guard, strict script th/en, engine carries compression_ratio + schema v1, info text นับซ้ำ → suite **410 passed + 4 skipped** (414 collected)

### Fixed — บั๊ก #43: Record ถอดข้อความปนภาษา (จีน/อังกฤษ) + การแปลตายทั้งเซสชันจาก TLS ชั่วคราว (2026-12-15)
- ผู้ใช้ manual check พบ (screenshot): บรรยาย/พูดไทยแต่ output ปนจีน (如 "感叹那是好", "西瓜"), อังกฤษ ("I lost it. Have you yet?") สลับกับไทยเพี้ยน + กล่อง translation ล้ม `[SSL: CERTIFICATE_VERIFY_FAILED]` แล้วหยุดทั้งเซสชัน despite server จริงปกติ (ตรวจซ้ำแล้ว: OpenSSL+CA bundle, httpx+bundle → 200, `create_provider()` จาก config → generate OK)  <!-- guard:allow-cjk -->
- ต้นเหตุถอดเสียง: `stt_language: ""` (auto) → Whisper **detect ภาษาแยกต่อหน้าต่าง 5 วิ** (หน้าต่างไม่ชัด/มีเพลง → detect ผิดเป็น zh/en) + confidence (`avg_logprob`/`no_speech_prob`) จาก faster-whisper ถูกทิ้ง → ท่อนเพลง/ไม่ชัดถูกแสดง
- แก้ A — **language lock**: `SegmentGate.observe_language()` ล็อกภาษาจากหน้าต่างแรกที่ผ่าน confidence (มี segment speech-like; หน้าต่างเพลงไม่ล็อกกันภาษาผิด) → ดัน `engine.options.language` สำหรับหน้าต่างถัดไป + แสดง "ภาษา: th (ล็อกทั้งเซสชัน)" บน GUI; ผู้ใช้ระบุภาษาใน Settingsไว้ = ล็อกตามการตั้งค่าตั้งแต่ต้น
- แก้ B — **confidence + script gate**: `Segment` รับ `avg_logprob`/`no_speech_prob` (ไม่ serialize — sidecar schema v1 คงที่, regression ล็อกไว้); `SegmentGate.keep()` ตัดท่อน `no_speech_prob > 0.60` หรือ `avg_logprob < -1.30` (เพลง/ไม่ชัด) + ท่อนที่อักษรส่วนใหญ่เป็นสคริปต์แปลกเทียบภาษาที่ล็อก (จีน/ญี่ปุ่น/เกาหลีปนบทไทย — ไทยปนอังกฤษ/ตัวเลขstillได้เพราะ latin ใน set ที่คาดหวังของ th); นับสถิติ + แสดงบรรทัดสถานะใต้การ์ดควบคุม
- แก้ D — **translation retry**: worker เดิมล้มครั้งเดียว `failed=True` ทั้งเซสชัน → ตอนนี้ error transient (TLS/network/timeout/429/5xx ตาม `retryable` + httpx TransportError ดิบ) retry ท่อนเดิม 2 ครั้ง (backoff 2s/5s); transient ติดกันครบ 3 ท่อนค่อยรายงานครั้งเดียวแล้วหยุด; auth/config/format = หยุดทันที; ข้อความ error TLS เพิ่มคำชี้แนะ "ตรวจ CA bundle ใน Settings → Provider + Test Connection"
- AC-10 คงเดิม: ไม่มี implicit fallback ข้าม provider; การอัด/ถอดเสียงไม่หยุดเมื่อการแปลล้ม
- regression 12 (`test_round4_translation.py`: gate confidence/script/language-lock/info text, engine carries stats + schema v1 คงที่, end-to-end `_run_stt` lock+drop, transient classification, TLS guidance, worker retry/give-up/stops-fast) → suite **404 passed + 4 skipped** (408 collected)

### Fixed — บั๊ก #42: Whisper hallucination loop บนหน้า Record (2026-12-15)
- ผู้ใช้ manual check พบ (`output-program/transcript.md`): ประโยคเดิมซ้ำ 7-12 ครั้งติดกัน ("ใจความรัก Happy Transformation" ×7, "คำว่าคิดสรัสท์ยังไม่มีทางศัตรู" ×12) — ต้นเหตุ: ไฟล์อัด 264 วิ แต่วิดีโอต้นฉบับมีเพียง 125 วิ → ช่วงท้ายเป็นเงียบ/เสียงค้างที่โมเดล hallucinate ซ้ำ + หน้า Record ตัดเสียงเป็นหน้าต่าง 5 วิถอดอิสระต่อกัน + rolling context (Round 4.1) ป้อนข้อความ loop กลับเป็น initial_prompt (เชื้อซ้ำ)
- แก้: `RepeatGuard` ใน `record_page.py` — normalize (alnum/lowercase) + `SequenceMatcher.ratio() >= 0.85` เทียบกับข้อความที่รับล่าสุด 2 รายการ → ตัดซ้ำ/คล้ายซ้ำ; ข้อความที่ถูกตัดไม่ emit ไม่เข้าคิวแปล และไม่เข้า context (ตัด fuel ของ loop); trade-off: ท่อนซ้ำโดยเจตนา (ฮุกเพลง) ยุบเหลือครั้งเดียว
- หมายเหตุ: วิดีโอที่มีไฟล์ในเครื่อง → ใช้หน้า Queue (ถอดทั้งไฟล์ pass เดียว) คุณภาพดีกว่า Record เสมอ; Record เหมาะกับถอด realtime เมื่อไม่มีไฟล์ต้นฉบับ
- regression 6 → suite **392 passed + 4 skipped** (396 collected)

### Added — Round 4.1: STT context ต่อเนื่องข้ามหน้าต่าง (คุณภาพการถอดบนหน้า Record) (2026-12-15)
- ผู้ใช้ manual check Round 4 พบ: ถอดเพลง/พูดแล้วท่อนถูกตัดกลางประโยคข้ามหน้าต่าง 5 วิ + ภาษาอาจสลับตอน auto-detect ต่อหน้าต่าง
- แก้: `WhisperEngine.transcribe(..., initial_prompt=)` (backward-compat, bound 400 chars) + `rolling_context()` ใน record_page — หน้าต่างถัดไปรับ 2 ท่อนล่าสุดเป็น context → ประโยคต่อเนื่อง + ภาษานิ่ง; pipeline วิดีโอเดิมไม่ส่ง prompt = พฤติกรรมเดิมทุกประการ
- regression 2 → suite **386 passed + 4 skipped** (390 collected); หมายเหตุ: การถอด "เพลง" ยังแม่นน้อยกว่าพูด/บรรยาย เพราะ Whisper เทรนบนเสียงพูดเป็นหลัก (known limitation)

### Added — Round 4 (Meetily-inspired): Realtime translation บนหน้า Record (2026-12-15)
- Checkbox **"แปล realtime"** + combo ภาษาเป้าหมาย (อัตโนมัติ/อังกฤษ/ไทย) — ข้อความที่ STT ถอดได้จะถูกส่งไปแปลที่ provider ที่ผู้ใช้ตั้งไว้ (ส่งเฉพาะข้อความ ไม่ใช่ไฟล์เสียง) แสดงเป็นบรรทัดย่อย "⟶ …" ใต้ท่อนต้นฉบับ
- **Privacy gate บังคับ 2 ชั้น** (แพทเทิร์นบั๊ก #17): `translation_availability()` ตรวจก่อนใช้ — mock/ไม่ได้ตั้ง provider = ปิด + คำแนะนำ, openrouter ต้อง `cloud_opt_in` ชัดเจน, `validate_for_use()` ต้องผ่าน; badge แสดงปลายทาง (`provider @ base_url`) ก่อนกด Record เสมอ; gate ไม่ผ่าน + ผู้ใช้ติ๊กเปิด → ปลดติ๊กอัตโนมัติ (ไม่แปลเงียบๆ); provider ล้มระหว่างทาง = หยุดแปล + แสดงข้อความ (การอัด/ถอดเสียงยังไปต่อ — ไม่มี implicit fallback, AC-10)
- `app/translation/service.py`: gate + `resolve_target_lang` (auto = heuristic อักษรไทย vs latin) + `TranslationService` (bound 2000 chars/call, ตัด quote ครอบ, temperature 0.1)
- Translation worker thread (asyncio.run ต่อคำเรียก) ผ่าน `_RecordBridge.translation/translation_error` (แพทเทิร์น bug #31); export .md มีทั้งต้นฉบับ + "แปล:" (retro-compat: ไม่เปิดใช้ = หน้าตาเดิม)
- Regression 11 (`test_round4_translation.py`) → suite **384 passed + 4 skipped** (388 collected)

### Verified — Round 3 (หน้า Record) ปิดทางการ (2026-12-15): ผู้ใช้ manual check ผ่าน (TEST_REPORT §5k)
- หลักฐาน: screenshot หลัง fix #41 — เวลายืนที่จุดกด Stop (00:40), สถานะ "อัดเสร็จ (00:01:24) — บันทึกไฟล์เสียงหรือ Transcript ได้", transcript 4 ท่อนพร้อม timestamp, ปุ่มบันทึก Activates

### Fixed — บั๊ก #41 (Record): เวลายังเดิน + ข้อความยังขึ้นต่อหลังกด Stop (2026-12-15)
- สาเหตุ: การอัดจบทันทีที่กด Stop แต่ UI รอ STT thread ถอด backlog ใน queue จนหมดก่อน (ถอด ~5 วิ ใช้เวลาจริงหลายวิ/หน้าต่าง) → ผู้ใช้เห็นเวลาเดินต่อ+ข้อความขึ้นต่อ ดูเหมือนยังไม่หยุด
- แก้: `stop_recording()` จับเวลา+หยุด timer ทันที และแสดงสถานะ "กำลังถอดเสียงส่วนที่เหลือ…" บน status label ใหม่ในการ์ด; ข้อความ backlog ยังเติมจนครบตามเดิม
- regression 1 (`test_bug41_stop_freezes_timer_and_shows_status`) → suite **373 passed + 4 skipped** (377 collected)

### Added — Round 3 (Meetily-inspired): หน้า Record — อัดเสียงจากลำโพง + realtime transcription (2026-12-15)
- เมนูใหม่ **"Record"** (Import / Record / Queue / Completed / Settings / About): เลือกอุปกรณ์ WASAPI loopback (default output ของผู้ใช้ pre-select) → กด Record → อัดเสียงที่เล่นอยู่ + ถอดเสียงแบบ realtime ช่วงละ ~5 วินาที (โมเดล STT = ตัวที่เลือกใน Settings) + level meter +จับเวลา
- `app/audio/capture.py`: `list_loopback_devices`/`default_loopback`/`Recorder` (backend DI = ทดสอบไม่ต้องมีอุปกรณ์จริง) — ลูปตาม spike: `get_read_available()` + เติม silence เมื่อเงียบ (แก้บั๊กบล็อกอนันต์), ส่ง `AudioWindow` เข้า queue + sentinel ปิดท้ายหลังท่อนท้าย (fix ระหว่างทาง: เดิม sentinel ก่อน tail → ท่อนท้ายไม่ถูกถอด)
- `app/ui/record_page.py`: worker threads (capture + STT) สื่อสารผ่าน QObject bridge (แพทเทิร์น bug #31), ปุ่ม lock ระหว่างอัด, จบแล้วบันทึก .wav / Transcript .md ได้
- Privacy: STT local เท่านั้น — เสียงไม่ออกนอกเครื่อง; dependency ใหม่ `pyaudiowpatch` (bundle ใน build + selftest check); regression 9 (`test_round3_record.py`) → suite **372 passed + 4 skipped** (376 collected)

### Verified — Round 2 (เลือกโมเดล STT) ปิดทางการ (2026-12-15): ผู้ใช้ยืนยัน "ใช้โมเดล medium ได้แล้ว"
- ผู้ใช้ทดลองบน exe ติดตั้งจริง (PID 29312) — Settings combo เลือก `medium` + ถอดเสียงได้; โมเดล download จาก HF ผ่าน proxy + load-verify ก่อนติดตั้ง → `docs/TEST_REPORT.md` §5j; ไปต่อ Round 3 (Record + WASAPI loopback)

### Added — Round 2 (Meetily-inspired): เลือกโมเดล STT ได้ใน Settings + wizard (2026-12-15)
- ผู้ใช้เลือกโมเดล faster-whisper จากโมเดลที่**ติดตั้งจริงในเครื่อง** (สแกน `tools/models/faster-whisper-*` ผ่าน `available_stt_models()`) แทนการพิมพ์ชื่อเอง
- Settings: การ์ดใหม่ "Speech-to-Text (STT) — ทำงานในเครื่องเท่านั้น" — combo เติมจากโมเดลที่พบ + ค่าที่ config เลือกอยู่ (ระบุ "ไม่พบในเครื่อง" ถ้าไม่มีจริง) + default small/medium; เลือกแล้ว persist ทันที (`cfg.stt_model` → มีผลกับงาน pipeline ถัดไป)
- First-run wizard: combo STT เติมโมเดลที่พบในเครื่องเพิ่มจาก STT_CHOICES เดิม (ผู้ใช้เห็นของจริงที่มีตั้งแต่ครั้งแรก)
- regression 6 (`tests/unit/test_round2_stt_selection.py`: สแกน dir, combo pre-select, persist บนดิสก์, missing-locally annotated, wizard เติมโมเดลที่พบ) → suite **363 passed + 4 skipped**; หลักฐานการแยก config: hash ไฟล์จริงเหมือนเดิมทุก byte ก่อน–หลัง suite

### Verified — Round 1 (Meetily) ปิดทางการ (2026-12-15): ผู้ใช้ manual check ครบบน exe ติดตั้งจริง
- ผู้ใช้ยืนยัน: Test Connection ผ่าน (หลังแก้ #39/#40), ลาก .mp4 เข้า Import ได้, แท็บ Transcript แสดง 32 ท่อน + timestamp (screenshot), Export .html/.txt ได้ (+ A4 font scale ยืนยันรอบก่อน) → `docs/TEST_REPORT.md` §5i เป็น VERIFIED ทุกแถว; ไปต่อ Round 2 (เลือกโมเดล STT)

### Fixed — บั๊ก #40 (2026-12-15, ร้ายแรง): pytest เขียนทับ config.json จริงของผู้ใช้ — ต้นเหตุ "config หายทุกทีปรับโปรแกรม"
- อาการ (ผู้ใช้แจ้ง): "config หายทุกทีปรับโปรแกรม" + Test Connection ไม่ผ่าน ทั้งที่ keyring/server ถูกต้อง
- หลักฐานสด: รัน full suite แล้วไฟล์ `%LOCALAPPDATA%\VideoToMarkdownAI\config.json` ถูกเขียนทับด้วยค่าเทสต์ (`https://x.local`/`m1`/openrouter) — ตรงกับ `test_profile_survives_save_and_reload` (เทสต์ regression ของบั๊ก #34) ที่กด `btn_save` โดยไม่ isolate LOCALAPPDATA; fixture เดิม isolate เฉพาะ `cfg` (ไม่ autouse) → ทุกเทสต์ที่ save เขียนลง path จริง; ship pipeline รัน pytest ทุก release → ผู้ใช้ Losing config ทุกครั้งอัปเดต
- แก้: (ก) autouse fixture `_isolate_appdata` ใน `tests/conftest.py` — ทุกเทสต์เห็น LOCALAPPDATA เป็น tmp; (ข) regression ล็อก `test_settings_save_never_touches_real_user_config` (capture path จริงตอน import → กด save → mtime/size ไม่เปลี่ยน)
- หลักฐาน: hash config จริง **เหมือนเดิมทุก byte** ก่อน–หลัง suite + กู้คืน config ผู้ใช้ด้วยค่าจริง (openwebui/172.29.84.14/model เดิม + `api_prefix ""`) + verify `diagnose()=True`, `list_models()` = 3 models จริง
- suite → **357 passed + 4 skipped**

### Fixed — บั๊ก #39 (2026-12-15): Test Connection misleading — health_check ตอบ True ให้ HTML catch-all ของ SPA
- อาการ: config มี `api_prefix: "openwebui"` (ผิด — server serve API ที่ root) → Fetch Models = JSONDecodeError, generate = HTTP 405 แต่ Test Connection บอก "สำเร็จ" (ตรวจแค่ status 200 — `/openwebui/api/models` ตอบ 200 เป็น HTML ของ SPA catch-all = false positive)
- แก้: (ก) `OpenWebUIProvider.diagnose() -> (ok, detail)` แยกสาเหตุจริง — timeout/connect error/TLS/401-403 (key)/429/5xx/**200 แต่เป็น HTML = prefix ผิด**; `health_check()` สร้างบน diagnose (กัด false positive); (ข) หน้า Settings + first-run wizard แสดง detail จริงแทนข้อความกว้าง
- regression 5 (`test_provider_openwebui.py`: HTML catch-all ถูกปฏิเสธ + diagnose 5 กรณี) → suite 357 + 4

### Fixed — บั๊ก #38 (2026-12-15): เปลี่ยนขนาดฟอนต์ใน Settings แล้ว "ไม่เห็นเปลี่ยนเลย" (พบทันทีหลัง ship Round 1)
- อาการ: ผู้ใช้เลือก "ใหญ่"/"ใหญ่ขึ้น" ที่ Settings → การแสดงผล → UI ไม่มีอะไรเปลี่ยนเลย (การทดสอบแรกไม่ผ่าน acceptance)
- ต้นเหตุ (reproduce ด้วย offscreen วัด font ของ widget จริง): QSS กติกา `* { font-family }` บังคับให้ทุก widget resolve ฟอนต์จาก stylesheet ล้วน — properties ที่ไม่ระบุใน QSS (รวม**ขนาด**) ตกกลับ default 9pt ไม่สืบทอดจาก `QApplication.setFont()` → การตั้ง font อย่างเดียวไม่มีผลกับ UI ที่ render; เทสต์ A4 เดิมวัดแค่ `qapp.font()` จึงผ่านทั้งที่ UI ไม่เปลี่ยน (บทเรียน: เทสต์ต้องวัดสิ่งที่ผู้ใช้เห็น ไม่ใช่ค่ากลาง)
- แก้: `app_stylesheet(scale)` ฝัง `font-size: Npt` ในกฎ `*` เอง + `apply_font_scale()` ตั้งทั้ง `app.setFont` และ **re-apply stylesheet** (bound: scale 0.75–2.0 → 9–22pt) + `MainWindow` เรียกบน `QApplication.instance()` (เดิมส่ง `self` — ตั้งผลบน window เท่านั้น) + `apply_theme(app, scale)` รองรับ scale ตั้งแต่ต้น
- หลักฐาน: screenshot เทียบ 1.0 vs 1.5 (offscreen) — ตัวอักษร/ปุ่ม/sidebar ใหญ่ขึ้นชัดเจน; regression ใหม่ 1 (`test_font_scale_bug38_stylesheet_carries_font_size`: QSS มี font-size ตามสเกล + bound สองทาง) → suite **351 passed + 4 skipped**

### Added — Round 1 (อ้างอิง Meetily, 2026-12-15): Transcript tab + Copy/Export/Re-run + Drag-and-drop + ขนาดฟอนต์
- A1 **แท็บ Transcript** ในหน้า Completed (`QTabWidget` "เอกสาร"/"Transcript"): pipeline เขียน transcript เป็น **sidecar `<stem>.transcript.json` ข้าง .md เสมอ** (artifact เดิมอยู่ใน temp ถูกลบตอนจบงาน) → แท็บแสดงทุกท่อนพร้อม timestamp, **คลิกท่อน → เปิดวิดีโอที่วินาทีนั้น** ผ่าน `videomd://` (mpv adapter เดิม); ท่อน text ว่างถูกข้าม; ไม่มี sidecar → hint บอกวิธีแก้
- A2 **คัดลอก + Export**: ปุ่ม "คัดลอก" (clipboard) + "Export…" (.txt/.html — ไฟล์ .md ต้นฉบับไม่ถูกแตะ); ปุ่ม **"รันซ้ำ (Re-run)"** ในหน้า Queue: confirm dialog AC-18 ก่อนเสมอ (เขียนทับ .md เดิม), งาน completed/failed/cancelled เท่านั้น, `QueueWorker` รับ `overwrite_job_ids` (set แชร์กับ worker ที่รันอยู่), วิดีโอต้นฉบับไม่ถูกแตะ
- A3 **Drag-and-drop** เข้าหน้า Import: ลากไฟล์ .mp4 หรือโฟลเดอร์ (สแกนย่อยตาม checkbox recursive) — รับเฉพาะ .mp4, ลากแล้วไม่มีไฟล์รองรับ → แจ้งทันทีพร้อมรายการค้างเดิมไม่หาย
- A4 **ขนาดฟอนต์ทั้งแอป**: การ์ด "การแสดงผล" ใน Settings (ปกติ/ใหญ่/ใหญ่ขึ้น/ใหญ่มาก = 1.0/1.15/1.3/1.5) — เปลี่ยนทันที + บันทึก `ui_font_scale`; `theme.apply_font_scale()` (bound 9–24pt); หน้า Settings re-layout เป็น **section card + scroll** ("การแสดงผล" + "AI Provider") แบบ Meetily Preferences — ชื่อ widget เดิมครบทุกตัว (เทสต์เดิมไม่แตะ)
- regression ใหม่ 15 (`test_round1_meetily_ui.py` 14 + `test_pipeline_sidecar.py` 1) → suite **350 passed + 4 skipped**, ruff clean, guard 0 → ต่อด้วยบั๊ก #38 (font scale ไม่เห็นผล) + regression 1 → **351 passed + 4 skipped**

### Fixed — บั๊ก #35 (2026-12-14): OpenRouter Test Connection ไม่ผ่าน — เครือข่ายบังคับ proxy แต่ httpx ไม่อ่าน IE settings
- หลักฐาน: PowerShell `Invoke-WebRequest https://openrouter.ai/api/v1/models` = 200 แต่ Python `httpx.get()` = `ConnectError [WinError 10054]`; ระบบมี `ProxyEnable=1, ProxyServer=http://muproxy-basic.mahidol:8080` (PowerShell/เบราว์เซอร์อ่านอัตโนมัติ, httpx ไม่) — ยืนยันว่าผ่าน proxy ได้ (HTTP 200, 466 models)
- แก้: `ProviderConfig.proxy_url` (ว่าง=direct) + `http_client()` รองรับ `proxy=` ทั้ง 4 providers + หน้า Settings เพิ่มช่อง "Proxy URL" + hint (carry ผ่าน save/snapshot/profiles)
- regression 3 (`test_provider_openrouter.py` 2 + `test_provider_settings.py` 1) → suite **336 passed + 4 skipped**

### Fixed — บั๊ก #34 (2026-12-14): หน้า Settings สลับ Provider แล้วค่าเดิมค้าง (ผู้ใช้พบระหว่างลอง OpenRouter)
- อาการ (screenshot ผู้ใช้): เลือก "OpenRouter (cloud — ต้อง opt-in)" แล้ว Base URL ยังเป็น `https://172.29.84.14`, Model ID ยังเป็น `vllm/...`, CA ยังชี้ pem ของ OpenWebUI — ต้นเหตุ: `_load_provider()` โหลดค่าจาก cfg เฉพาะเมื่อ pid ตรงกับ provider ที่ active
- แก้: `AppConfig.provider_profiles` (non-secret ต่อ provider, persist ใน config.json) + `_load_provider()` snapshot provider ก่อนสลับ (`_snapshot`) แล้วโหลดของใหม่จาก profile → `PROVIDER_DEFAULTS` (openrouter=`https://openrouter.ai` ฯลฯ) + `_save()` snapshot provider ที่ active; checkbox cloud opt-in ยังต้องให้ผู้ใช้ติ๊กเองเสมอ
- regression 2 (`test_provider_settings.py`: สลับไป-กลับ + profile survive save/reopen) → suite **333 passed + 4 skipped**

### Added — 2026-12-14: เอกสารครบชุด (docs refresh)
- `MANUAL.md` (ใหม่): คู่มือผู้ใช้ภาษาไทย — wizard, ทุกหน้า (Import/Queue/Completed/Settings/About), เครื่องมือแทรก/อ่านหน้า Completed, API key ผ่าน Credential Manager, deep link `videomd://`, troubleshooting + FAQ
- `README.md` (rewrite): เอกสารหลักสำหรับ AI/developer — capabilities, requirements, การติดตั้ง/รัน (end-user + dev), คำสั่งบังคับหลังทุก edit, build/ship pipeline, architecture + data flow + module map, ที่เก็บข้อมูล runtime, security/privacy 8 ข้อ, testing, convention 10 ข้อ (ห้ามละเมิด), map เอกสารทั้งหมด, **prompt templates 4 แบบ** (แก้บั๊ก/เพิ่มฟีเจอร์/ปรับ UI/health check) สำหรับสั่งงาน AI ต่อยอด
- encoding guard ตรวจแล้วทั้ง 2 ไฟล์ (พบ+แก้ อักษรแปลกปลอมหลุดขณะเขียน 3 จุด) → suspect 0

### Added — ฟีเจอร์ตามคำขอผู้ใช้ 2026-12-14: เครื่องมือแก้ไข/อ่าน Markdown ในหน้า Completed
- คำขอ: "อยากปรับปรุงหน้า completed ให้มีเครื่องมือในการแก้ไข markdown ต่างๆ เช่น insert code, image, Image Base64, link, Collapsible, Highlight, mermaid code และเครื่องมือในการอ่านให้อักษรใหญ่ เครื่องมือการค้นหา" → rewrite `app/ui/markdown_preview.py` (คง attribute เดิม `lbl/view/editor` ทุกตัว):
  - **แถบแทรก 7 ปุ่ม**: Code (fenced ```), Image (เลือกไฟล์ → relative path เทียบโฟลเดอร์ .md), Image Base64 (embed data-URI, bound 10 MB + warning), Link (dialog URL+ข้อความ), Collapsible (`<details>/<summary>`), Highlight (`==...==`), Mermaid (template ตัวอย่าง) — มี selection → ห่อ snippet, ไม่มี → placeholder + select ให้พิมพ์ทับ
  - **แถบอ่าน**: ซูมฟอนต์ A-/A/A+ (ขั้น 9–28pt, default 12), ค้นหาไฮไลต์ทุก match (`ExtraSelection` พื้นเหลือง, bound 2000) + ก่อนหน้า/ถัดไป (วน loop) + ป้าย "N/ทั้งหมด"/"ไม่พบ"
  - **renderer ใหม่ `md_to_html()`** ระดับโมดูล (เทสต์ไม่ต้องมี GUI): heading/bullets/bold/inline code/==highlight==/fenced code/mermaid→label+pre/`---`→hr + ภาพ/ลิงก์ผ่าน allowlist; escape HTML ก่อนเสมอ แล้วเปิดเฉพาะ tag allowlist ตรงตัว (`<details>/<summary>` — `<script>`/etc. คงเป็นข้อความ escaped); src/href ตรวจด้วย **pattern สคีมี RFC** (ไม่พอแค่ `://` เพราะ `javascript:` ใช้ colon เดียว) → อนุญาต http(s)/relative/data:image(ภาพเท่านั้น), ปฏิเสธสคีมีอื่นทั้งหมด + ค่ามี quote/ช่องว่าง; videomd link match ทั้ง `&t=` ดิบและ `&amp;t=`/`&amp;amp;t=` (escape ซ้อน)
  - **live preview** debounce 300ms; ภาพ relative ที่มีจริงบนดิสก์ → resolve เป็น file URL เต็ม (QTextBrowser แสดงได้ — `setHtml(html, baseUrl)` ใช้ไม่ได้ใน PySide6 6.12); save คง AC-18 (confirm dialog + atomic mkstemp/os.replace)
  - ตรวจสอบก่อน rewrite: docstring เก่าเขียนว่า "chapter list" แต่**ไม่มีจริงใน UI เดิม** (ยืนยันด้วย disassemble code object จาก PYZ ใน exe ที่ติดตั้ง — `__init__` มีแต่ QLabel/QSplitter/QTextBrowser/QPlainTextEdit) → ไม่มีการทำงานเดิมหายไป
  - **layout ตามคำขอผู้ใช้ (รอบ 2)**: เดิมแถบเครื่องมือรวมแถวเดียว (เมนูอ่านขวา/เฟรมอ่านซ้าย = สลับข้าง "แปลก") → split เป็น 2 pane cards (`QFrame#paneCard`): ซ้าย "อ่าน (Preview)" = เครื่องมือซูม+ค้นหาเหนือเฟรมอ่าน, ขวา "แก้ไข (Markdown)" = ปุ่มแทรกเหนือเฟรมแก้ไข + ชื่อ pane บอก "ยังไม่ได้บันทึก" เมื่อแก้ + ปุ่มมี tooltip + QSS `#paneCard/#paneTitle/#toolbtn` ใน theme; ระหว่าง refactor พบปุ่มซูม connect หาย (เทสต์จับได้ทันที) + regression `test_toolbar_panes_aligned_with_frames` (parent() เดียวกัน)
  - regression `tests/unit/test_markdown_preview_tools.py` **26 tests** (renderer 5 + allowlist parametrize 8 + data-image/base_dir 2 + toolbar/pane-align 2 + snippet/mermaid 2 + zoom 1 + search 2 + load/save/b64/relative-image 3 + toolbar labels 1) → suite **331 passed + 4 skipped**, ruff clean, guard 0

### Added — ฟีเจอร์ตามคำขอผู้ใช้ 2026-12-14 (หลัง job สองตัวเสร็จจริง: ปิดบั๊ก #31/#32 ทางการแล้ว)
- **ลบงาน (job) + ไฟล์ที่เกี่ยวข้องจากหน้า Queue**: คำขอ "ในหน้า Queue ไม่มีปุ่มในการลบ Queue งานครับ และเวลาลบ Queue งานให้ลบไฟล์ที่เกี่ยวข้องด้วยครับ" → (ก) `app/storage/job_delete.py` — `plan_job_delete()` (รวบรวมแผน: output `.md`, `<stem>_frames/`, temp dir `videomd_audio_*` จาก artifacts, ไฟล์ artifact อื่น; ไฟล์หาย = ข้ามเงียบ เผื่อ process ถูก kill กลางทาง) + `delete_job_with_files()` (ลบไฟล์ก่อนแล้วค่อยลบ DB row ตาม FK artifacts→jobs→videos — video row ลบเมื่อเป็น job สุดท้าย; ไฟล์ลบไม่ได้ = abort ทั้งก้อน DB ไม่แตะ; **วิดีโอต้นฉบับไม่ถูกลบเด็ดขาด** แม้ artifact ชี้ไปที่ต้นฉบับ — guard ในตัว + งานกำลังรัน/ไม่พบ = `E_JOB_DELETE`); (ข) ปุ่ม "ลบงานที่เลือก" (objectName `danger`, ต้องเลือกแถวก่อน) + confirm dialog แสดงรายการไฟล์ทั้งหมด (สูงสุด 12 + "...และอีก N รายการ") + บอก path วิดีโอต้นฉบับที่จะคงอยู่ + ยืนยัน Yes/No (AC-18 pattern) — งานกำลังรันจะเด้ง warning แทน confirm; regression `tests/unit/test_job_delete.py` 10 ตัว (service 8 + UI gating/confirm/warning 2) → suite **302 passed + 4 skipped**, ruff clean, guard 0

### Added — Phase 4 (visual enrichment + quality, T401–T407)
- T401: `app/media/frames.py` — สampling เฟรมตัวแทน: scene-change detection (ffmpeg `select=gt(scene,X)`) + uniform samples → dedup ด้วย aHash(64-bit) + mean-luma tolerance → export JPEG (ไม่แตะ source); `tests/integration/test_frames.py` 14 tests
- T402: `app/summarization/vision.py` — vision provider adapter (OpenAI vision format, base64 data-URI, grounded prompt ห้ามแต่ง + `[ไม่ชัด]` marker, JSON retry ≤2, sanitize output) + privacy gate สองกุญแจ (`enabled` + `privacy_approved` → `E_VISION_PRIVACY`); `VisionConfig` (default OFF); MockProvider รองรับ list-content/VISION_JSON; 13 tests
- T403/T404: `app/summarization/vision_merge.py` — ผูกภาพ-evidence กับบทด้วย**เวลาจริงของ segment** เท่านั้น; เฟรมนอกช่วง → unmatched (ไม่ยัดเข้าบท); `needs_review` เมื่อพบ code/OCR ไม่ชัด + warnings พร้อม timestamps HH:MM:SS + marker `[ต้องตรวจสอบจากวิดีโอ]`; 12 tests
- T405: `app/export/assets.py` — copy เฟรมไป `<stem>_frames/` ข้างไฟล์ .md, image refs เป็น relative path (atomic ต่อไฟล์, ไม่ leak absolute path); embed mode base64 data-URI (bound 32MB); template section "ภาพจากวิดีโอ (evidence)" ต่อบท + "ภาพเฟรมที่ไม่ผูกกับบทใด"; 12 unit tests + 6 pipeline integration tests
- T406: คำถามทบทวน (`review_questions` ใน ChaptersDoc + OVERVIEW_PROMPT + validator + template section "คำถามทบทวน (ก่อนกดดูซ้ำ)"), summary length presets (short/medium/detailed → prompt directive), user template dir (`template_dir` config + loader override), `config_fingerprint` รวม vision params/preset/template ของผู้ใช้; 14 tests
- T407 (live): วิดีโอจริง 382s + Open WebUI live → 4 เฟรม evidence ตรงสไลด์, 1 unmatched → section ตรวจสอบ, review markers ทำงาน, review questions 6 ข้อ, garble 0 — หลักฐาน `docs/TEST_REPORT.md` §5g + ผลรันเต็มใน `output/live_vision_demo/`
- Vision ใน pipeline: stage หลัง summarize (reuse state `summarizing`, progress 0.85); privacy fail = job ล้มดัง, provider ล่ม = best-effort warning; artifact `vision_notes.json`; suite รวม **278 passed + 4 skipped**

### Fixed
- บั๊ก #33 (manual use 2026-12-14 — ผู้ใช้: "ช่องที่ 5 มีแค่ /"): คอลัมน์ Provider/Model ในตาราง Queue แสดงแค่ "/" บนงาน 2 ตัวล่าสุด (`4248a58e`/`4163b60a`) — DB เป็น `provider_id`/`model_id` = NULL ทั้งคู่ (งานเก่า 11 ธ.ค. สร้างผ่าน pipeline ตรงมีค่าครบ) → ต้นเหตุ: `ImportPage._enqueue()` เรียก `jobs.create(vid)` ไม่ส่ง provider/model + `run_pipeline()` ไม่ backfill job ที่มีอยู่แล้ว + UI render `''/''` → แก้ 3 ชั้น: (ก) `import_dialog.py` สร้าง job พร้อม provider/model จาก cfg; (ข) `pipeline.py` บันทึก provider ที่รันจริงกลับให้ job เก่าที่ขาดข้อมูล; (ค) `queue_view.py` แสดง "ไม่ระบุ" เมื่อว่าง + data repair 2 แถวเก่าใน DB ผู้ใช้ (backfill openwebui — หลักฐาน log 200 OK) + regression 3 → suite **305 passed + 4 skipped**, ruff clean, guard 0
- บั๊ก #15: subprocess ffprobe/ffmpeg decode stderr ด้วย cp874 (locale ไทย) → crash เมื่อ path มีชื่อไทย (`UnicodeDecodeError` → stdout `None` → `E_UNKNOWN`) — ระบุ `encoding="utf-8", errors="replace"` ใน `app/media/probe.py` + `app/media/ffmpeg.py` + regression tests 2 ตัว (พบจากวิดีโอจริง `การเดินทาง_5_ระยะของโปรเจกต์.mp4`)
- บั๊ก #16: mpv argv ใช้ phantom option `--no-video-title-show` (ไม่มีใน mpv → rc=1 ทุกครั้ง; unit test ใช้ fake exe จับไม่ได้) → ตัด flag + `find_player()` เพิ่ม candidate `C:\Program Files\MPV Player\` (winget install location) — verify กับ mpv 0.42.0 จริงแล้ว
- บั๊ก #17 (พบจาก T508 fuzz): `cloud_opt_in` ของ OpenRouter ไม่ถูกบังคับที่ config level → เพิ่ม fail-fast ใน `ProviderConfig.validate_for_use()` + regression test (บังคับ 2 ชั้นกับ provider layer)
- บั๊ก #18 (tooling): PowerShell `&` ไม่รอ GUI-subsystem exe → `$LASTEXITCODE` เก่า/ผล smoke test ผิด — `build_windows.ps1`/`install.ps1`/`uninstall.ps1` ใช้ `Start-Process -Wait -PassThru`
- บั๊ก #19 (tooling): PS 5.1 parse `.ps1` เป็น ANSI เมื่อไม่มี BOM (em dash ทำให้ parse error) → กติกา `.ps1` ASCII-only
- บั๊ก #20: การแทรก `VisionConfig` ทำ `ProviderConfig.validate_for_use` หายเงียบ ๆ → 37 tests ตก → กู้คืน + regression tests ใน `test_config.py`
- บั๊ก #21: state `visualizing` ใหม่ชน CHECK constraint ใน SQLite schema → Vision stage reuse state `summarizing` (progress 0.85) แทน table-recreation migration
- บั๊ก #22 (manual GUI check 2026-12-14, T503): first-run wizard crash ตอนกด Finish — `wizard.exec() != wizard.Accepted` ใช้ไม่ได้ใน PySide6 6.12 (inherited enum access ผ่าน instance ถูกตัด) → `AttributeError` เงียบ ๆ, config ไม่บันทึก → แก้เป็น scoped `QtWidgets.QWizard.DialogCode.Accepted` + regression test (fake wizard ไม่มี attribute `Accepted`)
- บั๊ก #23 (manual check): ข้อความ Test Connection "provider ตอบไม่ใช่ 200" misleading เมื่อล้มเหลวจาก TLS/cert (self-signed CA ของ Open WebUI Local CA ไม่ verify เมื่อไม่มี `ca_bundle_path`) → แก้ข้อความให้ครอบคลุมสาเหตุเชื่อมต่อ/TLS + **เพิ่มช่อง "CA bundle (TLS/cert)" + ปุ่มเลือกไฟล์ในหน้า provider ของ wizard** (verify live: ใส่ `certs/openwebui_local_ca.pem` → health_check True; `WizardResult.apply` carry `ca_bundle_path`)
- บั๊ก #24: `AppConfig.save()` ไม่สร้างโฟลเดอร์ปลายทาง → `FileNotFoundError` เมื่อ `app_data_dir()` ยังไม่เกิด → `mkdir(parents=True, exist_ok=True)` + regression test
- บั๊ก #25 (manual check 2026-12-14 — ผู้ใช้กด Test Connection ที่หน้า Settings ไม่ผ่าน): หน้า Settings ไม่มีช่อง CA bundle และ `_current_config()` ทำ `ca_bundle_path` หายทุกครั้งที่กดบันทึก → เพิ่มช่อง + ปุ่มเลือกไฟล์ (เหมือน wizard) + รวม field ใน save/load + แก้ข้อความ fail ให้ครอบคลุม TLS + `tests/unit/test_provider_settings.py` 2 tests
- บั๊ก #26 (พบระหว่างเขียน test ของ #25): หน้า Settings ไม่ pre-select provider ตาม `cfg.provider` (โชว์ตัวแรก = lmstudio) → ถ้าผู้ใช้กดบันทึกทันทีจะ overwrite config ด้วย provider ผิด + ฟิลด์ว่าง → `findData`+`setCurrentIndex` ตอนสร้างหน้า + regression test
- บั๊ก #27 (manual check 2026-12-14 — ผู้ใช้กด "เริ่มงานที่รอ" ที่หน้า Queue แล้ว crash): `'QueueWorker' object has no attribute 'start'` — PySide6 6.12 ตัด inherited `QThread.start()`/`isRunning()` ออกจาก `QRunnable` + Signal บน QRunnable ไม่ถูก bind (`.connect`/`.emit` ทำให้ process crash) → schedule ผ่าน `QThreadPool.start()` + เปลี่ยน `finished_all` เป็น callback object + `wait_finished()` + track worker ด้วย list + mock provider สร้างใน worker + regression tests 2 ตัว (`tests/unit/test_queue_worker.py`)
- บั๊ก #28 (manual check 2026-12-14 — T114): กด "เปิด output" แล้วไม่มีอะไรเกิดขึ้น — ไฟล์โหลดเข้า PreviewPage แต่ nav ไม่สลับหน้า (preview อยู่ใต้ "Completed") → `_on_open_output()` โหลด + สลับ nav + regression test `test_main_window_open_output.py`
- บั๊ก #29 (manual use 2026-12-14 — ผู้ใช้: "ทำงานอยู่ไม่รู้ ไม่มี progress bar/Percent และปุ่มยัง Active กดซ้ำได้"): (ก) STT progress ไม่ถูก persist — `pipeline.stt_progress` เรียกแค่ callback ในหน่วยความจำ ไม่เขียน DB → ตารางเห็น 0% ค้างทั้งช่วง STT ยาว ๆ (~18 นาทีจริง) → แก้: เขียน `jobs.set_state(job_id, "transcribing", frac)` ลง DB; (ข) ไม่มี button gating → แก้: คอลัมน์ Progress = `QProgressBar` จริง + %, แถว running tint พื้น, status line บอก "กำลังทำงาน: <ไฟล์> — <stage> <%>", `_update_buttons()` ปิด Start/Retry ระหว่างมี worker (ปิดทันทีหลังกด Start) + ปุ่มเปิด output/วิดีโอ/ยกเลิกต้องเลือกแถวก่อน + regression tests 2 ตัว (`tests/unit/test_queue_progress_ui.py`) → suite **288 passed + 4 skipped**
- บั๊ก #30 (manual use 2026-12-14 — job วิดีโอ 10:57 ล้ม HTTP 405 ตอน summarize): config มี `api_prefix: "/open-webui"` (พิมพ์ตาม placeholder เดิมที่ชวนให้กรอก) → URL `/open-webui/api/chat/completions` ที่ server ตอบ 405 (serve API ที่ root) → แก้ 3 ชั้น: revert config `api_prefix → ""` (verify `health_check=True` + เห็น model จริง), placeholder ช่อง API prefix เป็นกลาง ("เว้นว่างไว้ — กรอกเฉพาะเมื่อ server อยู่ใต้ subpath"), ข้อความ `ProviderConfigError` จาก "ไม่ครบถ้วน" → "ผิด/ไม่ครบ — ตรวจ base_url, API prefix, Model หรือที่อยู่ server"
- เหตุการณ์ exe ติดตั้งเก่า (manual use 2026-12-14 — ผู้ใช้กด Start จาก Start Menu shortcut): exe ที่ `%LOCALAPPDATA%\Programs\VideoToMarkdownAI` build เมื่อ 11 ธ.ค. **ก่อน**การแก้บั๊ก #27/#29/#30 → `AttributeError: 'QueueWorker' object has no attribute 'start'/'isRunning'` (บรรทัด 98/94 ของโค้ดเก่าใน traceback) + ไม่เห็น progress bar ที่แก้ไป → แก้: rebuild ด้วย `build_windows.ps1` (BUILD OK 1366 MB, smoke rc=0) + `install.ps1` ทับ + copy โมเดล STT เข้า `_internal\tools\models\faster-whisper-small` (463.7 MB — exe ที่ติดตั้งไม่มีโมเดล bundle และเครื่องไม่มี HF cache → ถอดเสียง offline ไม่ได้) → selftest exe ใหม่ exit 0 + เปิดให้ผู้ใช้ retry ได้เลย; **บทเรียน: ทุกครั้งที่แก้โค้ดต้อง rebuild + reinstall exe ที่ผู้ใช้ใช้จริง** (dev venv กับ exe ติดตั้งเป็น process คนละตัว — เขียน log ลงไฟล์เดียวกันจนแยกไม่ออกได้ง่าย); ส่วน exit code 1 ของ venv app ที่เปิดให้: Event Log พบ `python.exe stopped interacting` 12:46:15 = hang แล้วถูก terminate (ไม่ใช่ crash)
- บั๊ก #31 (manual use 2026-12-14 บน exe ที่ rebuild ใหม่แล้ว — ผู้ใช้กด "Retry งานที่ล้มเหลว" → ทั้งหน้าต่าง "(Not Responding)" ค้าง): หลักฐาน — process CPU รวม ~1.2s (idle = บล็อกบน lock ไม่ใช่ busy-loop), DB ไม่ขยับ (job ยัง `failed`, updated_at เดิม), app.log ไม่มี entry ใหม่เลย = worker ไม่เคยเริ่ม → ต้นเหตุ: `QueueWorker.run()` ปิดท้ายด้วย `finished_all.call()` ซึ่งต่อตรงเข้า `self.refresh` ของ QueuePage → **refresh() วิ่งบน worker thread** และแตะ widget (`setRowCount/setItem/setCellWidget`) ข้าม thread affinity → Qt internal lock deadlock; event ถัดไปของ GUI thread (timer refresh/คลิก) รอ lock เดียวกัน → ทั้งสอง thread ค้าง; callback object ของบั๊ก #27 แก้ปัญหา Signal-unbind บน QRunnable แต่ทำ callback ข้าม thread โดยไม่ได้ marshal กลับ GUI thread → แก้: เพิ่ม `_RefreshBridge(QtCore.QObject)` + `Signal refresh_now` ใน `app/ui/queue_view.py` — worker เรียก `bridge.refresh_now.emit` (emit thread-safe จากทุก thread) Qt จะ queue การเรียก receiver ไปที่ thread ของ receiver (GUI) อัตโนมัติ + regression test `tests/unit/test_queue_thread_bridge.py` (spy thread ident ของ refresh — ยืนยันวิ่งบน GUI thread เท่านั้น; เทสต์ใช้ `pool.waitForDone` ไม่เรียก `run()` ซ้อนกันเอง (กัน double-run race)) → rebuild + reinstall + relaunch แล้ว → suite **289 passed + 4 skipped**, ruff clean, guard 0
- บั๊ก #32 (manual use 2026-12-14 — หลังแก้ #31 ผู้ใช้กด Retry: GUI ไม่ค้างแล้วแต่ job STT ล้มทันทีทุกตัว): `[ONNXRuntimeError] NO_SUCHFILE: Load model from ..._internal\faster_whisper\assets\silero_vad_v6.onnx failed: File doesn't exist` — faster-whisper 1.2.1 resolve VAD asset ผ่าน `get_assets_path()` = pkg dir + `assets` → ใน frozen exe ชี้ `_internal/faster_whisper/assets` แต่ PyInstaller ไม่ bundle `.onnx` data files ให้เอง (ไม่มี hook ของ faster_whisper; build มีแต่ `--collect-data tokenizers`) → `_internal\faster_whisper` ไม่มีอยู่เลย (โมดูลอยู่ใน PYZ) → แก้ 2 ชั้น: (ก) `build_windows.ps1` เพิ่ม `--collect-data faster_whisper` + hotfix copy `silero_vad_v6.onnx` (1.2 MB) เข้า exe ติดตั้งให้ผู้ใช้ retry ได้ทันทีโดยไม่รอ rebuild; (ข) `_run_selftest()` ตรวจ VAD asset ผ่าน `get_assets_path()` — ขาด = FAIL → build smoke gate จับก่อนติดตั้ง + regression 3 ตัว (`tests/unit/test_build_vad_assets.py`) → suite **292 passed + 4 skipped**, ruff clean, guard 0; บทเรียน: dependency ที่มี data files ต้องตรวจ explicit ว่าถูก collect — import ผ่านแต่ data หาย = crash ตอน runtime เท่านั้น
- Manual check 2026-12-14 (sandbox LOCALAPPDATA): suite รวม **284 passed + 4 skipped**, ruff clean, encoding guard 0
- Manual GUI check 2026-12-14 ปิด **T503 (wizard), T305 (queue worker — ทั้ง fail path `E_PROVIDER_UNREACHABLE` + live end-to-end provider จริง), T114 (preview edit-save ผ่าน AC-18 dialog), T202 (relink — mpv → rename → dialog → DB อัปเดต)**; หลักฐาน `docs/TEST_REPORT.md` §5h; ระหว่างทางพบบั๊ก #22–#28 (แก้หมดแล้วพร้อม regression tests)
- T304: `config_fingerprint` เดิมไม่รวม template แม้ docstring อ้างว่า "template version" → เพิ่ม sha256 ของ template content + `template_path` injection สำหรับทดสอบ (`tests/unit/test_pipeline_fingerprint.py` 5 tests)

### Changed
- UI refresh (คำขอผู้ใช้ 2026-12-14): pastel theme ทั้งแอป — `app/ui/theme.py` (palette + QSS จุดเดียว, `apply_theme` บน QApplication), sidebar panel lilac พร้อม brand header, layout/margins ทุกหน้า, button hierarchy (primary=#8E7CC3 / danger=pastel red), ตาราง Queue ตัดสีสถานะ (เขียว/แดง/น้ำเงิน) + selection ทั้งแถว, About page มีการ์ดผู้พัฒนา **นายศราวุฒิ สิทธารถ**; regression tests `tests/unit/test_theme.py` 2 ตัว → suite **286 passed + 4 skipped**
- การตัดสินใจเรื่อง Second Brain (ผู้ใช้, 2026-12-11): deliverable = .md → import เข้า SB เพื่ออ่าน/เก็บ; คลิกจากใน SB ไม่จำเป็น (SB strip `videomd://` โดย design — ข้อจำกัดบันทึกแล้ว) → AC-16/T207 ปิดตาม fallback ของ blueprint ("adapter verified"); patch 3 จุดใน TEST_REPORT §5c เก็บไว้เป็น optional

### Added
- `scripts/live_seek_test.py` — วัด seek accuracy ผ่าน mpv IPC (named pipe, `get_property time-pos`): AC-05 PASS, delta 0.00s ทั้ง 3 targets
- หลักฐาน live วิดีโอคนจริง `การเดินทาง_5_ระยะของโปรเจกต์.mp4` (382s) → `output/real_thai/` — AC-01/02 VERIFIED (TEST_REPORT §5e): 'th' p=1.00, 8 chapters + videomd links ถูกต้อง, ศัพท์เทคนิคคงอยู่, grounded flag 12 จุด, garble 0
- T501: `scripts/build_windows.ps1` (PyInstaller onedir + smoke test) — **build จริงผ่านแล้ว**: `dist/VideoToMarkdownAI/` ~1.37GB (bundle เฉพาะ ffmpeg+ffprobe, ไม่รวม ffplay/torch/model), `--selftest` rc=0, templates/ffmpeg/ffprobe resolve จาก `_internal` — `entry_videomd.py` (frozen entry + devnull guard), `app/core/paths.py` (`resource_root()` frozen-aware), `--selftest`/`--print-registration` ใน app/main.py, `tests/unit/test_paths.py` 6 tests
- T502: `docs/LICENSES.md` (license audit + checklist สำหรับ release) + formal offline proof — `test_stt_offline_model_load_and_transcribe_without_network` (block socket ทั้งหมดแล้ว STT ยังผ่าน)
- T503: first-run wizard `app/ui/first_run.py` (welcome → output+STT → provider/key/Test Connection → player; cancel = ใช้ค่าเริ่มต้น) + wired ใน `_run_gui` + `tests/unit/test_first_run.py` 6 tests
- T504: `scripts/install.ps1` (copy → shortcut → register protocol → verify registry) + `scripts/uninstall.ps1` (ownership-checked unregister; data kept default) + ปุ่ม Register/Unregister + สถานะ protocol ในหน้า About
- T508: `scripts/security_fuzz.py` — formal review tool (deterministic, read-only): URI injection 120 checks + path traversal + secret-leak scan (config/log/output) + egress policy — **PASS 0 failures** (ผลใน `docs/SECURITY.md` §9)
- T509 (draft): `docs/RELEASE_NOTES_0.1.0.md` + `scripts/make_release_hashes.ps1` (SHA256 manifest — รันหลัง build สุดท้าย)
- T507 (prep): `docs/CLEAN_MACHINE_TEST.md` — checklist 8+1 ขั้นสำหรับเครื่องสะอาด (พร้อมตารางบันทึกผลจริง)
- T310 (AC-15) ปิด: `tests/integration/test_batch_endurance.py` (batch 12 วิดีโอ + same-file dedup + API outage→failed/recovery→completed + disk-full fail-fast) + `tests/unit/test_disk_space.py` — suite รวม 196 passed + 4 skipped; Phase 3 gate = PASS
- T309 ปิด: `app/core/config_transfer.py` + ปุ่ม Export/Import ในหน้า Provider settings — export สแกน secret-like keys (policy), import ปฏิเสธไฟล์ที่มี key/potential secret + validate provider + warn เรื่อง CA ที่หาย/key ต้องตั้งใหม่; `tests/unit/test_config_transfer.py` 11 tests — suite รวม 207 passed + 4 skipped
- T501/T504 ปิดด้วย run จริง: build `dist/VideoToMarkdownAI/` 1366 MB ผ่าน smoke test; `install.ps1` → registry evidence + selftest rc=0 + OS deep link ผ่าน exe ที่ติดตั้ง (mpv เปิดจริง); `uninstall.ps1` → ถอนครบ (registry/files/shortcut) โดยเก็บ user data; reinstall (upgrade) → re-point สำเร็จ — หลักฐาน TEST_REPORT §5f
- T509 (เนื้อหาปิดแล้ว): SHA256 จาก build สุดท้าย → `output/release_hashes.txt` (exe `DDAC4D81…DC36`, 7,938 files) + แนบใน release notes; เหลือเฉพาะ FFmpeg source offer ตอนเผยแพร่ (organizational)

### Docs
- ผลตรวจ Second Brain จาก `app.asar` (v1.1.0-beta.22): Electron + marked v18 + DOMPurify — `videomd://` ถูก strip โดย design; patch ขั้นต่ำ 3 จุดสำหรับทีม SB + สรุปหลักฐานใน `docs/TEST_REPORT.md` §5c; gate SB-01 → SB-02 (`TASK_STATUS.md`, `docs/ASSUMPTIONS.md` §3)
- `docs/BACKUP_MIGRATION.md` (T208): องค์ประกอบ mapping, backup/migrate/relink, ข้อจำกัด portability 6 ข้อตาม source จริง

## [0.1.0] - 2026-12-11

### Added — Phase 0 (scaffolding)
- โครงสร้างแพ็กเกจ `app/` + `pyproject.toml` (setuptools, entry point `videomd`)
- `AppConfig`/`ProviderConfig` — profiles, env override, **ไม่มี secret fields** (มี structural test กันฟิลด์ key/token/secret/password)
- Error taxonomy: `AppError` + subclasses พร้อม machine code (`E_*`), Thai user message, `retryable`, `error_to_row()`
- PySide6 shell ภาษาไทย (nav: Import/Queue/Completed/Settings/About) + logging + exception hook
- Provisioning scripts สำหรับเครือข่ายที่บล็อก Python TLS: `scripts/fetch_deps.ps1` (wheels + โมเดล), `scripts/fetch_binaries.ps1` (FFmpeg BtbN)
- `scripts/check_encoding.py` — guard กันอักษรแปลกปลอม (CJK/Cyrillic/Greek/Vietnamese) หลุดเข้า source/docs

### Added — Phase 1 (MVP pipeline)
- ffprobe metadata + validation (duration, codecs, audio stream; `E_NO_AUDIO` ฯลฯ)
- ffmpeg audio extraction (WAV 16k mono) + disk-space check + temp cleanup
- faster-whisper local STT (CPU int8 default, lazy load, progress/cancel callbacks, transcript validation)
- SQLite (WAL) + migrations + repositories: videos (dedup signature), jobs (state machine, artifacts), `recover_interrupted()`
- Token-aware chunking รักษา segment references (`[id= t=]` markers)
- Provider abstraction: Open WebUI (P0), Ollama, LM Studio, OpenRouter (cloud opt-in), mock (test only — ไม่อยู่ใน production registry)
- HTTP layer: strict TLS verification, enterprise CA bundle, bounded exponential backoff + jitter (retry เฉพาะ transient errors), error translation (401/403→auth, 429→rate limit, 5xx→server)
- Hierarchical summarization (chunk→chapters→overview) + JSON repair bounded (≤2 retries)
- Validators: ปฏิเสธ segment ids ที่ไม่มีจริง/ลำดับผิด; timestamps บท derive จาก segment จริงเท่านั้น (ไม่แต่งเอง)
- Markdown export: Jinja2 template ภาษาไทย (`templates/default_th.md.j2`), YAML frontmatter, atomic write (ไม่ทับโดยไม่ `overwrite=True`), `video_links.json` manifest, sanitization ของ AI output (strip HTML/control chars + garble scripts CJK/ไซริลลิก/กรีก)

### Added — Phase 2 (deep links, บางส่วน)
- `videomd://` URI parser + strict allowlist validator (scheme/host/query keys/id `[A-Za-z0-9_-]{1,80}`/t finite ≥0) — 30 adversarial tests
- Video ID resolver + relink candidates when file missing
- mpv/VLC adapter (`shell=False`, argv list, `--start=<s>`), find_player fallback
- HKCU protocol registration/unregistration พร้อม ownership marker (ไม่ลบ key ของแอปอื่น) + dry-run
- `handle_open_url` exit codes 0/2/3/4 + throttle กันเปิดซ้ำ

### Added — Phase 3 (batch workflow, บางส่วน)
- Persistent queue + `QueueWorker` (QRunnable) — UI ไม่ค้าง; cancel/pause ระหว่าง stage; recover interrupted jobs (running→paused)
- Config fingerprint (cache key: provider/model/stt/chunk/schema) สำหรับ invalidation
- Rate-limit handling + provider failure surfaced เป็น error codes

### Added — docs & tests
- `docs/ARCHITECTURE.md`, `docs/ASSUMPTIONS.md`, `docs/SECURITY.md`, `docs/TEST_REPORT.md`, `docs/API_PROVIDER_GUIDE.md`, `docs/USER_GUIDE_TH.md`
- `docs/samples/` — ตัวอย่าง .md ที่สร้างจาก real pipeline + fixture (STT stub + MockProvider, ระบุชัดใน frontmatter; filename คงที่ `sample_tone_6s_000000000001.md`)
- 170 tests (169 passed + 1 skipped): unit + integration — real ffmpeg/ffprobe/SQLite/HKCU registry/faster-whisper; respx mocks สำหรับ HTTP providers (Open WebUI, OpenRouter, Ollama, LM Studio)
- Fixtures: `sample_tone_6s.mp4`, `sample_noaudio_3s.mp4`, `sample_thai_speech.mp4` (50.8s เสียงพูดไทย TTS — `scripts/make_thai_speech_fixture.ps1`)
- สคริปต์ช่วยทดสอบ/ตั้งค่า: `scripts/live_provider_test.py` (health+list+generate ต่อ provider จริง), `scripts/set_provider_key.py` (กรอก key แบบซ่อน → Credential Manager)

### Fixed (พบโดย tests + live runs ระหว่างพัฒนา)
- `db.migrate()` query `schema_version` ก่อนตารางจะเกิด → bootstrap ก่อน
- `link_builder.build_link` ปฏิเสธทุก finite seconds (inverted inf check) → `math.isfinite`
- `AppConfig.load()` ข้าม env override `VIDEOMD_PROFILE` เมื่อไม่มี config file
- `OpenWebUIProvider` สร้าง `_headers` (Bearer) แต่ไม่ส่งใน request → ส่งทุกคำขอ
- `validate_overview` ปน warning เรื่อง glossary ลง `limitations` ที่ผู้ใช้เห็น → drop เงียบ
- `_run_cli`: สาขา `provider_id == "mock"` ส่ง provider=None ให้ pipeline (fail ด้วย E_PROVIDER_CONFIG) → สร้าง `MockProvider()` ชัดเจน
- Markdown frontmatter title ถูก markdown-escape (`sample\_tone\_6s`) → ใช้ raw stem ใน YAML, escape เฉพาะ heading
- Template footer: `*` ปิด italic ก่อน `, generated:` → จัดใหม่
- OpenRouter: บังคับ `base_url` ใน validation แต่ hardcode endpoint ข้าม → default `https://openrouter.ai` + เคารพ base_url ที่ระบุ; map 401/403/429/5xx ให้ถูกต้อง (เดิม 401 กลายเป็น E_PROVIDER_CONFIG)
- CLI รัน STT ไม่เจอโมเดลในเครื่อง (ชื่อ `small` ไม่ resolve ไป `tools/models/`) → `resolve_local_model` (local-first) + 3 tests
- Prompt มี garble ปน + token dispatch (`CHAPTERS_JSON`/`OVERVIEW_JSON`) หายระหว่างแก้ → MockProvider พัง; เขียนใหม่ + `tests/unit/test_prompts.py` (4 tests)
- โมเดล live leaking ตัวอักษรจีน/ไซริลลิกเข้า output ไทย → กฎ script-purity ใน system prompt + `sanitize_ai_text` strip garble ranges (defense in depth) + 3 tests
- Template footer double backtick เมื่อ `summary_model` ถูกตั้ง (backtick เกินในบล็อก `{% if %}`) → แก้ + regression tests (มี/ไม่มี model)
- Sample generator ใช้ uuid4 → filename เปลี่ยนทุก regen; pin `FIXED_VIDEO_ID` + ลบ artifact เก่าก่อนสร้าง

### Known limitations / Blocked
- ~~Open WebUI live connection~~ **VERIFIED (2026-12-11)**: `https://172.29.84.14` + `vllm/Qwen/Qwen4-35B-A3B-FP8` — health/list/generate ผ่าน, 401→`E_PROVIDER_AUTH` ถูกต้อง, end-to-end MP4 ไทย → .md จริง (`docs/TEST_REPORT.md` §5b) — AC-08/09 ปิด
- ~~Second Brain integration blocked (ต้องการ source/renderer)~~ — **ตรวจจาก app.asar แล้ว (T206)**: SB strip `videomd://` โดย design (พิสูจน์ด้วย regex + node) → patch 3 จุดพร้อมส่งทีม SB (§5c); เหลือ gate SB-02: รอ SB ship
- ~~STT accuracy ยังไม่วัดกับวิดีโอจากคนจริง~~ — **VERIFIED (2026-12-11)**: `การเดินทาง_5_ระยะของโปรเจกต์.mp4` (382s) → 'th' p=1.00, ศัพท์เทคนิคคงอยู่, grounded flag ทำงาน (§5e) — AC-01/02 ปิด; ข้อจำกัด: โมเดล small มีคำไม่ชัดจุด ๆ (เลือก `stt_model` ใหญ่กว่าได้)
- ~~mpv ยังไม่มี~~ — **AC-05 VERIFIED (2026-12-11)**: mpv 0.42.0 IPC → seek delta 0.00s + E2E ShellExecute (`scripts/live_seek_test.py`, §5d)
- ยังไม่มี exe/installer — Phase 5
