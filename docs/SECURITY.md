# SECURITY — นโยบายความปลอดภัยและ privacy

> เอกสารนี้ อธิบายการป้องกันที่ implement จริงในโค้ด + หลักฐานการทดสอบ + สิ่งที่ยังต้องทำ (Phase 5, T508)
> อ้างอิง acceptance criteria: AC-07 (URI injection), AC-10 (no cloud fallback), AC-13 (secret leakage), AC-18 (no silent overwrite)

## 1. Secrets (API keys) — AC-13

| กฎ | implementation | หลักฐาน |
|---|---|---|
| API key ต้องไม่อยู่ใน config | `ProviderConfig` ไม่มีฟิลด์ key/token/secret ใด ๆ; `AppConfig.load()` กรองฟิลด์ที่ไม่รู้จักทิ้ง | `tests/unit/test_config.py` — structural test สแกนชื่อฟิลด์ทุก level หา `key/token/secret/password` |
| API key ต้องไม่อยู่ใน logs | logger ไม่รับค่า header/key; transcript body ไม่ log โดยค่าเริ่มต้น (`debug_log_transcript=False`) | blueprint 7.3; code review |
| API key ต้องไม่อยู่ใน SQLite/Markdown | repositories เก็บเฉพาะ state/metadata; renderer ไม่เห็น key | `tests/unit/test_storage.py`, `tests/unit/test_markdown_export.py` |
| ที่เก็บ key เดียว: Windows Credential Manager | `app/storage/secrets.py` — keyring, service `VideoToMarkdownAI`, user `provider:<id>` | manual (UI flow) |

 Providers ที่ไม่มีความจำเป็นใช้ key: Ollama/LM Studio (localhost, ไม่มี auth) — ไม่มี code path ที่ขอ key

## 2. เครือข่าย → TLS และ egress

| กฎ | implementation |
|---|---|
| TLS verification เข้มงวดเสมอ | `providers/base.py http_client()`: `verify=True` (หรือ CA bundle ที่ผู้ใช้ระบุ) — ไม่มี `verify=False` ใน code path ใด |
| ไม่ redirect ตามใจชอบ | `follow_redirects=False` ทุก provider client |
| plain-HTTP ต้อง opt-in ชัดเจน | `base_url` เริ่มด้วย `http://` → `validate_for_use()` raiseยกเว้น `allow_insecure_http=True` (ใช้กับ local host เท่านั้น) | 
| Enterprise CA | `ca_bundle_path` ใน ProviderConfig → ส่งเข้า `verify=` |
| **ไม่มี implicit cloud fallback** — AC-10 | `providers/manager.py`: provider ที่ตั้งค่าไว้ล้ม = job failed (`ProviderUnreachable` ฯลฯ) — ไม่มี code ที่สลับไป OpenRouter เอง; fallback ข้าม trust boundary ต้องมีการตัดสินใจจากผู้ใช้อย่างชัดเจน |
| OpenRouter = cloud, ต้อง opt-in | `OpenRouterProvider.__init__` raise ถ้า `cloud_opt_in=False`; UI ต้องติ๊ก opt-in + cost warning |

หลักฐานทดสอบ: `tests/unit/test_provider_openwebui.py` (401/429/5xx/timeout/unreachable), `tests/unit/test_provider_openrouter.py` (opt-in guard)

## 3. `videomd://` URI — AC-07 (adversarial-safe)

Parser (`app/player/protocol_handler.py`) รับได้เฉพาะ:

- scheme `videomd`, host `open`
- query keys: `id`, `t` เท่านั้น (key อื่น → reject)
- `id`: `[A-Za-z0-9_-]{1,80}` (กัน path traversal, shell metacharacters, Unicode tricks)
- `t`: finite number ≥ 0 (กัน `nan`/`inf`/negative)
- ความยาวรวม ≤ 4096

สิ่งที่ **ไม่เคย** รับ: executable path, shell command, raw local path, redirect, argument เพิ่ม
 Player launch ใช้ `subprocess` แบบ **argv list, `shell=False`** (`mpv_adapter.py`) — ไม่มีทาง inject ผ่าน URI หรือชื่อไฟล์

หลักฐานทดสอบ: `tests/unit/test_protocol_handler.py` (30 adversarial tests), `tests/integration/test_open_url_flow.py` (URI ไม่ถูกต้อง → exit 2, ไม่ launch), `tests/unit/test_player_adapter.py` (assert `shell=False`)

## 4. การเขียนไฟล์ — AC-18 (no silent overwrite)

- Source MP4: pipeline เปิดอ่านอย่างเดียว — ไม่มี code path ที่เขียน/ลบไฟล์ต้นฉบับ; e2e test ยืนยัน checksum ก่อน/หลัง run
- Output `.md`: `atomic_write_text()` — temp file + `os.replace`; ถ้าไฟล์มีอยู่แล้วและ `overwrite=False` → raise `OutputExists` (`E_OUTPUT_EXISTS`)
- UI: ปุ่ม regenerate/เขียนทับ ต้องกดยืนยัน; preview save มี confirmation dialog
- `video_links.json` manifest เขียนแบบ atomic เช่นกัน (merge ต่อรายการเดิม)

หลักฐานทดสอบ: `tests/integration/test_pipeline_e2e.py` (second run → `OutputExists`; overwrite=True สำเร็จ; checksum ต้นไม่เปลี่ยน), `tests/unit/test_markdown_export.py`

## 5. AI output = untrusted input

- `sanitize_ai_text()`: strip HTML/XML tags + control chars ก่อน render ลง Markdown (กัน XSS/meta injection ใน preview)
- `escape_markdown_text()`: escape `[]()<>#*_\`|\\` ใน titles ที่มากinto Markdown link/heading
- Validators: บทที่อ้าง segment id ไม่มีจริง/ลำดับผิด/ซ้ำ → drop + log; timestamps ทั้งหมด derive จาก segment จริงของ transcript — **โมเดลไม่สามารถสร้างเวลาเองได้** (`derive_chapter_times`)
- Template: Jinja2 `StrictUndefined` (ตัวแปรหาม = error ไม่ใช่ blank), autoescape สำหรับ context ที่ไม่ใช่ md
- JSON จากโมเดล: parse แบบ bounded (strip code fences → first `{...}` block), repair ≤ 2 retries, ไม่ repair แบบไม่มีขอบเขต (unbounded)

## 6. Registry / protocol handler

- เขียนเฉพาะ HKCU (`HKEY_CURRENT_USER\Software\Classes\videomd`) — ไม่ต้องมี admin, ไม่แตะ HKLM/เครื่องอื่น
- Ownership marker `VideoToMarkdownAI-Owner`: `unregister()` ปฏิเสธการลบ key ที่ไม่มี marker ของเรา (กันลบ registration ของแอปอื่น)
- หลักฐานทดสอบ: `tests/integration/test_protocol_registration.py` — round-trip จริงบน registry + foreign-registration guard + dry-run ไม่เขียน

## 7. ข้อมูลที่ออกนอกเครื่อง (data egress)

| ข้อมูล | ไปที่ใด | เมื่อใด |
|---|---|---|
| เสียง (audio) | **ไม่ออกนอกเครื่อง** — faster-whisper รัน local | เสมอ |
| Transcript chunks (ข้อความ) | provider ที่ผู้ใช้ตั้งค่า (Open WebUI/Ollama/LM Studio/OpenRouter) | เฉพาะตอน summarize; Open WebUI อาจ proxy ไป cloud LLM เอง (`remote_processing=True`) — ผู้ดูแลต้องยืนยันนโยบาย (ASSUMPTIONS B5) |
| วิดีโอ/ภาพ | ไม่ออก | — |
| Telemetry/analytics | ไม่มี | — |

## 8. ยังไม่ได้ทำ / ต้องทำต่อ (Phase 5)

- ~~T508: security review แบบเป็นทางการ~~ → **ทำแล้ว 2026-12-11** ดู §9
- ~~T502: license audit~~ → **ทำแล้ว 2026-12-11** ดู `docs/LICENSES.md`
- penetration test บนเครื่อง clean — ยังไม่ทำ (รอ T507 clean-machine)
- การตรวจสอบว่าไม่มี secret หลุดใน crash dumps หลังรันจริง — ยังไม่ทำ (crash dump analysis ต้องมีเหตุการณ์ crash จริง)

## 9. Formal security review + fuzzing (T508, 2026-12-11)

เครื่องมือ: `scripts/security_fuzz.py` (deterministic, read-only, exit 0 = PASS)
ผลรันจริงบนเครื่อง build: **PASS — 0 failures** (uri 120 checks, traversal 4, secrets 31, egress 9)

### 9.1 URI injection (120 checks)
- Corpus: 40+ payloads เข้า `id` (path traversal `../../`, `..%2f`, drive paths, command injection `; calc`/`| calc`/backtick/`$()`, NUL/CRLF/control chars, SQL-like, XSS, Thai/fullwidth unicode, 81-char overlong) + 19 payloads เข้า `t` (negative, nan, inf, 1e308, unicode digits, empty) + 27 structural variants (wrong scheme/userinfo/port/fragment/path/duplicate+disallowed keys/4000-char URI/uppercase keys)
- Contract ที่ assert: ทุก URI ที่ไม่ถูกปฏิเสธต้องผ่าน `ID_RE` ([A-Za-z0-9_-]{1,80}) + `t` finite >= 0; **ไม่มี unexpected exception type เลย** (crash = vulnerability)

### 9.2 Path traversal (4 checks + structural guarantee)
- id ที่ผ่าน allowlist มีได้เฉพาะ `[A-Za-z0-9_-]` — `/`, `\`, `:`, NUL, `%`, `..` เข้าไม่ได้โดยโครงสร้าง (assert เพิ่มใน fuzz)
- Resolver รับเฉพาะ id ที่ผ่าน regex เดียวกัน → ไม่มีทาง escape จาก video_id ไปเป็นไฟล์/คำสั่ง

### 9.3 Secret leakage (31 checks)
- Structural: scan dataclass fields ของ `AppConfig`/`ProviderConfig` — ไม่มี field ชื่อบอกว่า secret (key/secret/token/password/credential)
- Scan ไฟล์จริง: config.json, logs/app.log, output/**/*.md + *.json — 6 patterns (sk-, Bearer, api_key=..., provider:..., AKIA, ghp_) → 0 matches

### 9.4 Remote egress (9 checks)
- HTTP ต้อง opt-in ชัดเจน; scheme อื่น (ftp/javascript) ถูกปฏิเสธ; missing model/base_url ถูกปฏิเสธ
- **พบและแก้แล้วใน review นี้ (บั๊ก #17)**: `cloud_opt_in` ของ OpenRouter เดิมบังคับแค่ที่ provider layer — เพิ่ม fail-fast ใน `ProviderConfig.validate_for_use()` (regression test: `tests/unit/test_config.py::test_openrouter_requires_explicit_cloud_opt_in`) → config level + provider level บังคับคู่กัน
- `mock` ไม่อยู่ใน production registry (GUI เลือกไม่ได้) — assert ใน fuzz

### 9.5 ขอบเขตที่ยังไม่ครอบคลุม
- ไม่มีการรัน process จริงจาก fuzz (เฉพาะ parser/validation layer — ระดับ OS registry/protocol ไม่ถูกแตะ)
- Secret scan ครอบคลุม config/log/output ตามที่ระบุ — ไม่สแกน sqlite DB bytes (schema ไม่มี secret field แล้วตาม 9.3)
