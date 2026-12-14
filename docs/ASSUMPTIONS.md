# ASSUMPTIONS & Open Integration Questions (T001)

> บันทึกเมื่อ 2026-12-11 — ข้อสมมติทั้งหมดที่_code_ยังไม่ได้ verify กับระบบจริงของผู้ใช้
> สิ่งใดในตาราง "ต้องยืนยัน" ยังถือว่า **OPEN** จนกว่าจะมีหลักฐาน

## 1. Environment assumptions (เครื่องที่พัฒนา/ทดสอบ)

| # | ข้อสมมติ | หลักฐาน | สถานะ |
|---|---|---|---|
| A1 | ไม่มีการ์ดจอ NVIDIA (`nvidia-smi` ไม่มี) → STT ใช้ CPU int8 เป็นค่าเริ่มต้น | ตรวจแล้วใน T000 | CONFIRMED (เครื่องนี้) |
| A2 | VLC ติดตั้งที่ `C:\Program Files\VideoLAN\VLC\vlc.exe`; **ไม่มี mpv** | `find_player()` + ตรวจ path | CONFIRMED (เครื่องนี้) |
| A3 | Python TLS ไป pypi/github ถูกบล็อก (WinError 10054); PowerShell Schannel ใช้ได้ | ทดสอบจริงตอน provision | CONFIRMED (network นี้) |
| A4 | Windows 10/11 x64, PowerShell 5.1, Python 3.13.3 | `py -0`, `$PSVersionTable` | CONFIRMED |

## 2. Open WebUI integration — **ต้องยืนยันกับระบบจริง (AC-08/09/10, T109 live)**

| # | ข้อสมมติ | ความเสี่ยงถ้าผิด | ต้องยืนยันโดย |
|---|---|---|---|
| B1 | Endpoint: `GET {base}/api/models` และ `POST {base}/api/chat/completions` (OpenAI-compatible) | health/list/generate ล้มทั้งหมด | ผู้ดูแลระบบ Open WebUI — ดู `docs/API_PROVIDER_GUIDE.md` |
| B2 | Auth: HTTP header `Authorization: Bearer <key>` | 401 ทุกคำขอ | เหมือน B1 |
| B3 | Response chat: `choices[0].message.content` เป็น string | parse ล้ม → ResponseFormatError | เหมือน B1 |
| B4 | `base_url` รวม prefix ได้ (เช่น `https://host/open-webui`) ผ่านฟิลด์ `api_prefix` | URL ผิด | เหมือน B1 |
| B5 | Open WebUI ที่ deploy อาจ proxy ไป cloud LLM (`remote_processing=True`) — ขัดนโยบาย local-only ได้ | privacy | ผู้ใช้/ผู้ดูแลยืนยันนโยบาย |

**สถานะ: BLOCKED — ยังไม่มี `base_url`/API key/model id จากผู้ใช้; ห้ามอ้างว่า "ทดสอบการเชื่อมต่อแล้ว"**

## 3. Second Brain integration — **INSPECTED (gate SB-02, T207, AC-16)**

ตรวจ source จริงแล้วจาก `app.asar` ของแอปที่ติดตั้ง (v1.1.0-beta.22) — รายละเอียดหลักฐานครบใน `docs/TEST_REPORT.md` §5c

| # | ข้อสมมติ | สถานะ |
|---|---|---|
| C1 | ~~Second Brain แสดง Markdown ที่มีลิงก์ `videomd://` ได้~~ | **พิสูจน์แล้วว่าไม่ได้ (by design)**: renderer = marked v18 + DOMPurify ด้วย `ALLOWED_URI_REGEXP` custom ที่ไม่รวม `videomd` → href ถูก strip, ลิงก์กลายเป็น text ธรรมดา |
| C2 | การคลิกใน Second Brain ส่งผ่าน OS protocol handler | **ผิดสำหรับ SB เวอร์ชันนี้**: click handler ส่งลิงก์ที่ไม่ใช่ http(s) ผ่าน IPC `openExternal` → `shell.openPath()` (filesystem path); `will-navigate`/`setWindowOpenHandler` ผ่าน `normalizeWebUrl` ที่อนุญาตแค่ http/https |
| C3 | ไม่ต้องเขียน adapter เพิ่ม | **adapter ต้องอยู่ฝั่ง SB** (patch 3 จุดใน §5c): allowlist `videomd:` + DOMPurify regex + `shell.openExternal` path — ฝั่งเราพร้อม (HKCU + `open_url.py` ผ่าน tests แล้ว) |

**ต้องการจากผู้ใช้:** ส่ง patch §5c ให้ทีม Second Brain (SpaceBlue9) พิจารณา หรือใช้ตัวอ่าน Markdown อื่นที่ส่ง custom scheme ผ่าน OS ได้ (เช่น เปิด .md ใน Explorer/browser) เพื่อทดสอบ T207 ฝั่งเรา; เมื่อ SB ship patch แล้วจึงทดสอบคลิกจริงใน SB ได้

## 4. STT accuracy — AC-01/02 validate กับเสียงพูดจริงแล้ว (2026-12-11)

- ~~Fixture ปัจจุบันเป็น synthetic tone~~ → เพิ่มแล้ว: `sample_thai_speech.mp4` (TTS ไทย) + **วิดีโอคนจริง** `การเดินทาง_5_ระยะของโปรเจกต์.mp4` (382s) — pipeline จบ EXIT 0 ('th' p=1.00; ผลละเอียด `docs/TEST_REPORT.md` §5e)
- โมเดล: faster-whisper `small` (CTranslate2) โหลดจาก `tools/models/faster-whisper-small/` — ผ่านการทดสอบจริง (`test_whisper_real.py`)
- **ข้อค้นพบ:** บนเสียงคนจริง `small` ถอดได้ mostly fluent แต่มีคำขาดสระ/ประโยคไม่ชัดเป็นจุด ๆ ("โปรเจก" ขาด "ต์") — กลไก `[ต้องตรวจสอบจากวิดีโอ]` + section ข้อจำกัดครอบคลุมจุดเหล่านั้น (ไม่แต่งเนื้อหา) — ข้อจำกัดของโมเดล ไม่ใช่ pipeline bug
- ความสมมติเดิม: `small` เพียงพอสำหรับบทเรียนทั่วไป — **ยืนยันกับวิดีโอจริงแล้ว**; ถ้าต้องการความละเอียดขึ้นผู้ใช้ยังตั้ง `medium`/`large-v3` ใน config `stt_model` ได้

## 5. Player deep-link semantics

| # | ข้อสมมติ | สถานะ |
|---|---|---|
| D1 | ~~mpv: `--start=<seconds>` seek ได้ตรงตามวินาที~~ | **VERIFIED (2026-12-11)**: mpv 0.42.0 — delta 0.00s ทั้ง 3 targets ผ่าน IPC (`scripts/live_seek_test.py`; `docs/TEST_REPORT.md` §5d) |
| D2 | VLC: `--start-time=<seconds>` + `--one-instance` | มาตรฐาน VLC — ยังไม่ได้ทดสอบ GUI จริง (mpv เป็น primary adapter แล้ว จึงไม่เร่งทำ) |
| D3 | การคลิกจาก Markdown preview/Second Brain → OS → `--open-url "%1"` ทำงานตาม registered command | **VERIFIED ระดับ OS (2026-12-11)**: `Start-Process "videomd://..."` → ShellExecute → HKCU → mpv เปิดที่ t จริง; ที่เหลือขึ้นกับ policy ของตัวอ่าน (Second Brain strip `videomd://` — §3/§5c) |

## 6. Design assumptions ที่ code ตัดสินใจไปแล้ว (เปลี่ยนได้ ถ้าผู้ใช้ต้องการ)

| # | ข้อสมมติ | เหตุผล |
|---|---|---|
| E1 | STT = faster-whisper local เท่านั้น (ไม่ส่งเสียงออกนอกเครื่อง) | blueprint: local-first |
| E2 | API key เก็บใน Windows Credential Manager ผ่าน keyring เท่านั้น | AC-13; ห้ามอยู่ใน config/log/DB |
| E3 | Transcript/chapters JSON artifacts เขียนลง temp dir แล้วถูบลบหลังจบงาน (ร่องรอย audit = warnings/dropped ในไฟล์ .md + สถานะ job ใน SQLite) | ลดดิสก์; ถ้าต้องการเก็บ artifacts ถาวร ต้องแก้ pipeline (open question) |
| E4 | Worker เดียว (sequential) ไม่รันหลาย job ขนานกัน | CPU int8 STT หนัก; ขยายเป็น pool ได้ใน Phase 3 |
| E5 | `mock` provider ไม่อยู่ใน production registry (`manager._REGISTRY`) | กันรัน production ด้วย mock โดยไม่ตั้งใจ |
| E6 | Dev-mode protocol register ชี้ไป `python scripts/open_url_dev.py`; frozen build ชี้ไป exe | ยังไม่ได้ build exe (T501) |
| E7 | No implicit cloud fallback: provider ที่ตั้งไว้ล้ม = job failed | AC-10 |
| E8 | ไม่เขียนทับ output เดิมโดยไม่ระบุ `overwrite=True` (UI ยืนยันก่อนเสมอ) | AC-18 |

## 7. Unresolved questions ที่ต้องตอบก่อน gate ถัดไป

1. ~~**Open WebUI:** `base_url`, API key, model id(s) ที่ deploy จริง?~~ — **ตอบแล้ว (2026-12-11)**: live VERIFIED (`https://172.29.84.14` + `vllm/Qwen/Qwen4-35B-A3B-FP8`; ดู `docs/TEST_REPORT.md` §5b)
2. ~~**Second Brain:** source/renderer คืออะไร?~~ — **ตอบแล้ว (2026-12-11)**: Electron + marked + DOMPurify (ตรวจจาก app.asar); **ตัดสินใจของผู้ใช้ (2026-12-11)**: deliverable = ไฟล์ .md → import เข้า SB เพื่ออ่าน/เก็บ, คลิกจากใน SB ไม่จำเป็น → AC-16 ปิดตาม fallback ของ blueprint; patch §5c เก็บไว้เป็น optional ถ้าอนาคตต้องการคลิกใน SB
3. ~~**วิดีโอจริง:** ยังต้องการวิดีโอที่มีศัพท์เทคนิคไทย-อังกฤษปนกัน~~ — **ตอบแล้ว (2026-12-11)**: `การเดินทาง_5_ระยะของโปรเจกต์.mp4` มีศัพท์บริหารโครงการปนอังกฤษ (SOW/EVM/CCB/SWOT...) → AC-02 VERIFIED (§5e)
4. ~~**mpv:** จะติดตั้ง mpv เพื่อทดสอบ `--start` จริง หรือใช้ VLC ต่อ?~~ — **ตอบแล้ว (2026-12-11)**: ผู้ใช้เลือก mpv → seek delta 0.00s (D1 VERIFIED, §5d)
5. **Artifact retention:** ต้องการเก็บ transcript/chapters JSON ไว้ถาวรไหม? (E3)
