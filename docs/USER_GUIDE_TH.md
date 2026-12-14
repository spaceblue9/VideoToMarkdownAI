# คู่มือผู้ใช้ (Thai User Guide)

> เวอร์ชัน 0.1.0 (development) — ยังไม่มี installer; รันจาก dev checkout ตาม `README.md`
> เอกสารนี้บรรยายสิ่งที่ **มีให้ใช้จริงตอนนี้** — งานที่ค้างระบุไว้ชัดเจน (T5xx ใน `TASK_STATUS.md`)

## 1. โปรแกรมนี้ทำอะไร

นำเข้าวิดีโอ MP4 → ระบบจะ:

1. ตรวจไฟล์วิดีโอ (ffprobe: duration, codecs, มี audio stream)
2. ถอดเสียงเป็นข้อความ (faster-whisper — **รันในเครื่องของคุณเสมอ เสียงไม่ออกนอกเครื่อง**)
3. สรุปเนื้อหาเป็นบท (chapters) ด้วย AI provider ที่คุณตั้งค่า (Open WebUI / Ollama / LM Studio / OpenRouter)
4. สร้างไฟล์ Markdown ภาษาไทย ที่มีลิงก์ timestamp แบบ `videomd://open?id=...&t=...` — คลิกในไฟล์ .md แล้ววิดีโอจะเปิดที่เวลานั้นใน mpv/VLC

 privacy: transcript (ข้อความ) จะถูกส่งไป provider ที่คุณเลือกตอน summarize เท่านั้น; ถ้าเลือก local provider (Ollama/LM Studio) ข้อมูลไม่ออกนอกเครื่องเลย

## 2. การตั้งค่าครั้งแรก

### 2.1 เลือก provider

เปิด `Settings` (แถบด้านซ้าย) → เลือก provider:

| เลือกเมื่อ | ใช้ |
|---|---|
| องค์กรมี Open WebUI | `openwebui` — ขอ base_url, model id จากผู้ดูแล; API key เข้า Credential Manager (ดู `docs/API_PROVIDER_GUIDE.md`) |
| มี PC ตัวเอง + Ollama | `ollama` — `base_url = http://127.0.0.1:11434` |
| มี PC ตัวเอง + LM Studio | `lmstudio` — เปิด server ใน LM Studio ก่อน |
| ยอมจ่าย cloud + privacy OK | `openrouter` — ต้องติ๊ก opt-in (มี cost warning) |

หมายเหตุ: ทดสอบการเชื่อมต่อได้จากปุ่ม `Test Connection` / `Fetch Models` / `Test Summary` ในหน้าเดียวกัน;
สามารถ `Export การตั้งค่า…` / `Import การตั้งค่า…` ย้ายค่า non-secret ระหว่างเครื่องได้
(ไฟล์ JSON **ไม่มี API key** — ต้องตั้ง key ใน vault ของเครื่องปลายทางหลัง import;
ถ้าใช้ enterprise CA ต้อง export ไฟล์ CA แยกแล้วแก้ `ca_bundle_path` — ดู `docs/API_PROVIDER_GUIDE.md`)

### 2.2 ลงทะเบียน videomd:// (ครั้งเดียว)

ให้ Windows รู้จัก link `videomd://` (ระดับ HKCU — ไม่ต้องใช้ admin):

```powershell
python -m app.main --register-protocol
```

- ถอนได้: `python -m app.main --unregister-protocol`
- ถ้ามีแอปอื่นลงทะเบียน `videomd://` ไว้ก่อน หน้าจะขึ้นว่า skip (โปรแกรมไม่แย่ง/ไม่ลบ registration ของคนอื่น)

### 2.3 โปรแกรมเล่นวิดีโอ

ต้องมี **mpv** หรือ **VLC** ติดตั้ง (ระบบหาให้อัตโนมัติ; override ได้ที่ `player_path` ใน config)
เครื่องที่พัฒนารองรับมี VLC — การ seek แบบ millisecond-accurate ของ mpv ยังไม่ได้ทดสอบ (ไม่มี mpv ในเครื่อง)

## 3. ขั้นตอนใช้งานปกติ

1. **Import** — คลิก `Import` → เพิ่มไฟล์ MP4 (เดี่ยว/หลายไฟล์/โฟลเดอร์)
   - ระบบตรวจ duplicate (checksum) — ไฟล์ซ้ำจะถูกถามว่าจะเพิ่มไหม ไม่ใส่ซ้ำเงียบ ๆ
   - ไฟล์ที่ไม่มี audio stream จะ fail พร้อมข้อความชัดเจน (`E_NO_AUDIO`) — ไม่มีการ "เดา" เนื้อหา
2. **Queue** — งานรันเป็น background (UI ไม่ค้าง); ดูสถานะได้; cancel ได้ระหว่าง stage; ถ้าโปรแกรม crash งานที่ running จะกลับเป็น paused ให้กด resume ได้
3. **Completed** — เปิดไฟล์ .md ที่สร้างได้; คลิก `เปิดวิดีโอ` เพื่อเปิด MP4 ที่เวลาเริ่มต้น
4. เปิดไฟล์ .md ในตัวอ่าน Markdown ที่เข้าใจ protocol handler (เช่นในแอปที่ลงทะเบียน `videomd://`) → คลิกลิงก์ `▶ HH:MM:SS — ชื่อบท` → วิดีโอเปิดที่เวลานั้น

## 4. อ่านไฟล์ Markdown ที่ได้

```
---
title: ชื่อไฟล์วิดีโอ
source_video_id: vid_xxx
...
---

# ชื่อวิดีโอ

## สรุปภาพรวม
...

## เนื้อหาตามช่วงเวลา
### [▶ 00:05:12 — ชื่อบท](videomd://open?id=vid_xxx&t=312)
<!-- source segments: 12-18 -->
สรุปบทย่อ + ประเด็นสำคัญ
```

- เวลาในลิงก์ ** derive จาก segment จริงของ transcript** — โมเดลไม่สามารถแต่งเวลาเองได้ (validator ปฏิเสธ)
- ข้อความที่ต้องตรวจสอบถูกทำเครื่องหมาย `[ต้องตรวจสอบจากวิดีโอ]`
- ถ้า coverage ไม่ครบ (มี segment ไม่อยู่ในบทใด) จะมีคำเตือนในหัวข้อ "ข้อจำกัดและประเด็นที่ควรตรวจสอบ"
- ไฟล์ .md จะไม่ถูกเขียนทับโดยไม่ยืนยัน (`E_OUTPUT_EXISTS` — ต้อง regenerate โดยชัด) และ**ไม่มีทางเขียนทับ/ลบไฟล์ MP4 ต้นฉบับ** (เปิดอ่านอย่างเดียว)

## 5. แก้ปัญหาพบบ่อย

| อาการ | ความหมาย | แก้ |
|---|---|---|
| `E_FFMPEG_MISSING` | ไม่พบ FFmpeg | รัน `scripts\fetch_binaries.ps1` หรือตั้ง `ffmpeg_path` ใน config |
| `E_NO_AUDIO` | วิดีโอไม่มีเสียง | ตรวจไฟล์ต้นฉบับ — เครื่องมือนี้สรุปเฉพาะวิดีโอที่มีเสียงพูด |
| `E_PROVIDER_AUTH` | key ผิด/หมดอายุ | ลง key ใหม่ใน Credential Manager |
| `E_PROVIDER_RATE_LIMITED` | โดน limit | ระบบ retry ให้อัตโนมัติแล้ว; รอแล้วลองใหม่ |
| `E_PROVIDER_UNREACHABLE` | ต่อ server ไม่ได้ | ตรวจ base_url / VPN / enterprise CA (`ca_bundle_path`) |
| `E_OUTPUT_EXISTS` | ไฟล์ output มีอยู่แล้ว | ยืนยัน overwrite ใน UI หรือเปลี่ยน output dir |
| คลิกลิงก์ไม่เปิดวิดีโอ | ยังไม่ได้ลงทะเบียน protocol | `python -m app.main --register-protocol` |
| เปิดวิดีโอแล้วไฟล์ไม่ตรง | ไฟล์ถูกย้าย | ระบบเสนอ relink จาก checksum — เลือกไฟล์ให้ถูกครั้ง |

## 6. โหมด CLI (ไม่เปิด GUI)

```powershell
python -m app.main --cli "D:\videos\lecture.mp4" --output-dir "D:\output"
```

ต้องมี provider ที่ตั้งค่าไว้ใน config (ค่า default ใช้ไม่ได้ถ้ายังไม่ตั้ง) — สำหรับ demo/test มี `--provider mock` (deterministic, ไม่เรียก AI จริง)

## 7. ข้อจำกัดที่ควรรู้ (v0.1.0)

- ยังไม่มี installer/exe — รันจาก dev checkout (Phase 5)
- ความแม่นยำการถอดเสียงภาษาไทยวัดกับวิดีโอจริง 1 เรื่องแล้ว (382s — `docs/TEST_REPORT.md` §5e) แต่อาจยังต่างกับวิดีโอกลุ่มอื่น
- วิดีโอยาวมาก (60-120 นาที) ยังไม่ได้รันเต็ม form — chunking ทำงานระดับข้อความแล้ว
- การเชื่อม Open WebUI จริงทดสอบ live แล้ว (§5b) — ความพร้อมของ server หน่วยงานขึ้นกับผู้ดูแล
