# API Provider Guide — การตั้งค่า AI Provider

> เอกสารอธิบาย provider ที่รองรับทั้งหมด + วิธีตั้งค่าแบบละเอียด
> สถานะ: implement + unit test (respx) แล้ว — **ยังไม่ได้ทดสอบ live กับ Open WebUI จริง**
> (ต้องการ `base_url` / API key / model id จากผู้ดูแลระบบ — ดู `TASK_STATUS.md` → AC-08/09/10)

## สรุป provider ที่รองรับ

| Provider | ที่รัน | Network | ต้องใช้ API key | หมายเหตุ |
|---|---|---|---|---|
| `openwebui` (แนะนำ, P0) | server | HTTPS | ใช่ (Bearer) | อาจ proxy ไป cloud LLM เอง — ยืนยันกับ admin |
| `ollama` | local | localhost | ไม่ | native API `:11434` |
| `lmstudio` | local | localhost | ไม่ | OpenAI-compatible `/v1` |
| `openrouter` | **cloud** | HTTPS | ใช่ (Bearer) | **ต้อง opt-in** (`cloud_opt_in=true`) + มี cost |
| `mock` | - | ไม่มี | ไม่ | ใช้กับ test เท่านั้น — **ไม่อยู่ใน production registry**; GUI path ปฏิเสธเสมอ, ใช้ได้เฉพาะ CLI `--cli` ที่ระบุชัด |

ทุก provider ใช้ HTTP layer เดียวกัน (`app/providers/base.py`):
- TLS verification เข้มงวดเสมอ (`verify=True`); plain-HTTP ต้องเปิด `allow_insecure_http` เอง
- `follow_redirects=False`
- Retry แบบ bounded (exponential backoff + jitter) เฉพาะ transient errors (timeout, 5xx, 429)
- Error mapping: 401/403 → `E_PROVIDER_AUTH`, 429 → `E_PROVIDER_RATE_LIMITED`, 5xx → `E_PROVIDER_SERVER`, timeout → `E_PROVIDER_TIMEOUT`, ต่อกันไม่ได้ → `E_PROVIDER_UNREACHABLE`

## การตั้งค่า (ไฟล์ config)

Config เก็บที่ `%LOCALAPPDATA%\VideoToMarkdownAI\config.json` — **ไม่มี secret ใด ๆ ในไฟล์นี้** (มี structural test กันการเพิ่ม secret field)

```json
{
  "profile": "enterprise",
  "output_dir": "D:\\VideosOutput",
  "provider": {
    "provider_id": "openwebui",
    "base_url": "https://ai.example.com",
    "api_prefix": "/open-webui",
    "model_id": "llama3.1:70b",
    "timeout_seconds": 120,
    "max_retries": 3,
    "ca_bundle_path": "",
    "allow_insecure_http": false,
    "cloud_opt_in": false
  }
}
```

| ฟิลด์ | คำอธิบาย |
|---|---|
| `provider_id` | `openwebui` \| `ollama` \| `lmstudio` \| `openrouter` |
| `base_url` | root ของ server (รวม port ถ้ามี) — **จำเป็น**ยกเว้น openrouter (default `https://openrouter.ai`, ระบุเองได้เช่น proxy/gateway) |
| `api_prefix` | prefix path ถ้า deploy ไว้ใต้ sub-path เช่น `/open-webui` (เฉพาะ openwebui) |
| `model_id` | id ของโมเดลที่จะใช้ summarize — ขอรายชื่อจาก provider (ดู `list_models` ด้านล่าง) |
| `timeout_seconds` | timeout ต่อคำขอ (default 120s) |
| `max_retries` | จำนวน retry สูงสุดต่อ operation (default 3; มี jitter + backoff) |
| `ca_bundle_path` | path ไปยัง enterprise CA bundle (.pem/.crt) ถ้า server ใช้ CA ภายใน |
| `allow_insecure_http` | **opt-in สำหรับ plain-HTTP เท่านั้น** — ใช้กับ localhost/dev; server จริงต้อง HTTPS |
| `cloud_opt_in` | **จำเป็นสำหรับ openrouter** — ผู้ใช้ยอมรับ cost/privacy warning แล้ว |

## การเก็บ API key (Windows Credential Manager)

key เก็บผ่าน `keyring` → Windows Credential Manager เสมอ:

- Service: `VideoToMarkdownAI`
- User: `provider:<provider_id>` (เช่น `provider:openwebui`)

วิธีตั้ง (Python — UI flow จะเพิ่มทีหลัง):

```powershell
.\.venv\Scripts\Activate.ps1
python -c "from app.storage import secrets; secrets.set_api_key('openwebui', 'YOUR-KEY')"
# ตรวจสอบ (ไม่พิมพ์ key ออกมา):
python -c "from app.storage import secrets; print(bool(secrets.get_api_key('openwebui')))"
# ลบ:
python -c "from app.storage import secrets; secrets.delete_api_key('openwebui')"
```

ดูใน Credential Manager ได้ที่: Control Panel → Credential Manager → Windows Credentials → `VideoToMarkdownAI`

## 1. Open WebUI (P0 — เป้าหมายหลัก)

Endpoint ที่โค้ดเรียก (จาก `app/providers/openwebui.py`):

- `GET  {base_url}{api_prefix}/api/models` — health check + รายการโมเดล
- `POST {base_url}{api_prefix}/api/chat/completions` — สร้างสรุป (OpenAI-compatible chat format, `stream=false`)
- Header: `Authorization: Bearer <key>` ทุกคำขอ

```json
{
  "provider_id": "openwebui",
  "base_url": "https://ai.example.com",
  "api_prefix": "/open-webui",
  "model_id": "<model-from-admin>"
}
```

**ก่อนใช้จริง (gate AC-08/09/10):**
1. ยืนยัน endpoint/path กับ Open WebUI version ที่ deploy จริง (โค้ดอ้างอิงการ deploy ทั่วไป — ยังไม่ได้ verify กับ server จริง)
2. ขอ model id ที่อนุญาตให้ใช้
3. ทดสอบ: `python -c "import asyncio; from app.core.config import AppConfig, ProviderConfig; from app.providers.openwebui import OpenWebUIProvider; ..."` หรือใช้ UI (เมื่อ wizardเสร็จ) → health check → list models → generate 1 คำสั่งสั้น
4. ถาม admin ว่า Open WebUI proxy ไป cloud provider ไหน (`remote_processing=True` — เสียงไม่ออกแต่ **transcript ข้อความออก** ตามการตั้งค่าของ Open WebUI)

**ปัญหาที่พบบ่อย:**

| อาการ | Error code | แก้ |
|---|---|---|
| 401/403 | `E_PROVIDER_AUTH` | key ผิด/หมดอายุ — ลงใหม่ใน Credential Manager |
| 429 | `E_PROVIDER_RATE_LIMITED` | ระบบ retry อัตโนมัติ (bounded); ลดขนาด chunk หรือรอ |
| timeout | `E_PROVIDER_TIMEOUT` | เพิ่ม `timeout_seconds`; model ใหญ่อาจใช้เวลานาน |
| SSL error | `E_PROVIDER_UNREACHABLE` | ตั้ง `ca_bundle_path` เป็น enterprise CA |
| 404 ทุก path | `E_PROVIDER_CONFIG` | `api_prefix` ผิด — ลองว่าง/`/open-webui` |

## 2. Ollama (local)

```json
{ "provider_id": "ollama", "base_url": "http://127.0.0.1:11434", "model_id": "qwen2.5:14b" }
```

- Endpoint: `GET /api/tags` (health/list), `POST /api/generate` (stream=false, JSON format)
- ไม่ต้องมี API key, `allow_insecure_http: true` ได้เพราะเป็น localhost
- ต้อง `ollama pull <model>` ไว้ก่อน

## 3. LM Studio (local)

```json
{ "provider_id": "lmstudio", "base_url": "http://127.0.0.1:1234", "model_id": "<loaded-model>" }
```

- Endpoint: `GET /v1/models`, `POST /v1/chat/completions` (OpenAI-compatible)
- เปิด server ใน LM Studio Developer tab ก่อน; model ต้องถูก load

## 4. OpenRouter (cloud — ระวัง!)

```json
{
  "provider_id": "openrouter",
  "base_url": "",
  "model_id": "openai/gpt-4o",
  "cloud_opt_in": true
}
```

- `cloud_opt_in: true` **บังคับ** — ไม่มีมันโค้ด raise `E_PROVIDER_CONFIG` (กันการส่งข้อมูลออกโดยไม่ได้ตั้งใจ)
- `base_url` ว่างได้ → default `https://openrouter.ai`; ระบุเองได้สำหรับ corporate gateway/proxy
- Endpoint: `GET /api/v1/models`, `POST /api/v1/chat/completions` + `Authorization: Bearer <key>`
- API key ที่ https://openrouter.ai/keys → เก็บใน Credential Manager
- **ข้อมูล transcript ทั้งหมดออกนอกเครื่อง** — พิจารณา privacy ก่อนใช้กับเนื้อหาอ่อนไหว

## 5. Mock provider (test/CI เท่านั้น)

- สร้าง `MockProvider()` ตรง ๆ — ไม่ผ่าน production manager registry
- CLI เท่านั้น: `python -m app.main --cli FILE --provider mock` (GUI path ปฏิเสธเสมอ)
- ใช้ใน e2e test + `scripts/make_sample_output.py` เพื่อความ deterministic

## ตรวจสอบการเชื่อมต่อ (quick test)

```powershell
# health check + รายชื่อโมเดล (ต้องตั้ง config + key ก่อน)
python -c "import asyncio; from app.core.config import AppConfig; from app.providers import get_provider; p = get_provider(AppConfig().provider); print(asyncio.run(p.health_check()), asyncio.run(p.list_models()))"
```

หมายเหตุ: ผล live ยังไม่ได้ verify บน server จริง — โค้ดทดสอบผ่าน respx mocks แล้วเท่านั้น (ดู `docs/TEST_REPORT.md` §4)
