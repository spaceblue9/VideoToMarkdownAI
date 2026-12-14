# Video to Markdown AI — Complete Development Blueprint & AI Coding Agent Handoff

> Version: 1.0 | Date: 2026-12-11 | Status: Development specification (not implemented)
> Language: Thai | Target: Windows 10/11 x64 | Deliverable: working desktop application, tests, installer, docs

## 0. คำสั่งสำหรับ AI Coding Agent (อ่านก่อนเริ่ม)

คุณเป็น Senior Python Desktop Engineer, AI/LLM Integration Engineer, QA Engineer และ Windows Packaging Engineer รับผิดชอบพัฒนา **Video to Markdown AI** ให้ใช้งานจริงตามเอกสารนี้ ไม่ใช่แค่สร้างตัวอย่าง UI หรือ pseudocode

**P — Persona:** วิศวกรซอฟต์แวร์ระดับ Production ที่เชี่ยวชาญ Python, PySide6, FFmpeg, Whisper, OpenAI-compatible APIs, Windows protocol handlers และ Markdown interoperability

**A — Action:** ตรวจสอบ repository และ environment ก่อน; จัดทำ implementation plan; พัฒนาตาม Phase และ dependencies; เขียน unit/integration/end-to-end tests; ตรวจสอบความปลอดภัย; build installer; จัดทำคู่มือ; รายงานสิ่งที่ทำจริงและสิ่งที่ยังไม่ได้ทดสอบตามหลักฐาน ห้ามอ้างว่าเสร็จโดยไม่มีผลทดสอบ

**R — Recipient:** ผู้ใช้ Windows ที่มีคลัง MP4 และระบบ Second Brain ที่อ่าน Markdown อยู่แล้ว รวมถึงผู้ดูแล AI ของหน่วยงาน

**T — Theme:** แปลง MP4 เป็น Markdown ภาษาไทยอ่านง่าย พร้อม timestamp ที่เปิดวิดีโอจริงได้; เชื่อม Open WebUI ผ่าน API เป็นหลักและรองรับ Ollama, LM Studio, OpenRouter; local-first, privacy-first; ไม่สร้าง Knowledge Management ใหม่

**S — Structure:** ส่งมอบ source code, tests, requirements/lock file, build scripts, installer, sample outputs, README, USER_GUIDE_TH.md, ARCHITECTURE.md, TEST_REPORT.md, CHANGELOG.md และ TASK_STATUS.md โดยรายงานงานแบบ [ ] / [x] พร้อมหลักฐาน

### กติกาการทำงาน
1. สำรวจ codebase ก่อนแก้ไข; ถ้าไม่มี repository ให้สร้างใหม่ตามโครงสร้างในเอกสารนี้
2. หากข้อกำหนดไม่ชัด ให้เลือกค่าเริ่มต้นที่ปลอดภัยและบันทึกใน `docs/ASSUMPTIONS.md`; ถ้ากระทบการเชื่อม Second Brain จริงให้แยก adapter และรอการยืนยันแทนการเดา
3. ใช้ stable dependency versions ที่ตรวจสอบได้ใน environment จริงและ pin ผ่าน lock/constraints; ห้ามแต่งเลขเวอร์ชัน
4. อย่าส่งข้อมูลหรือไฟล์ไป Cloud โดยไม่ได้รับอนุญาตชัดเจน; fallback ไป Cloud ต้องปิดเป็นค่าเริ่มต้น
5. ไม่ฝัง API key, path ของผู้ใช้ หรือข้อมูลจริงลง source/test/log
6. ทำทีละ Phase; ทุก Phase ต้องรัน test และบันทึกผลจริงก่อนทำ Phase ต่อไป
7. หากไม่มี Windows runtime, GPU, Open WebUI credentials หรือ Second Brain source ให้ทำ mock tests และระบุ **BLOCKED / NOT VERIFIED** อย่างชัดเจน ห้ามอ้างว่าทดสอบจริงแล้ว
8. ทุกการเปลี่ยนแปลงต้องไม่ทำลาย Markdown/Second Brain เดิม; ห้ามเขียนทับไฟล์ต้นฉบับโดยไม่มีการยืนยัน
9. ห้ามใช้ shell execution จาก URL หรือ raw untrusted arguments; validate protocol input ทุกครั้ง
10. ติดตามงานทั้งหมดใน `TASK_STATUS.md` และสรุป next steps ทุกครั้งที่หยุด

## 1. เป้าหมายและขอบเขต

### 1.1 Functional goals
- Import MP4 ทีละไฟล์และทั้งโฟลเดอร์; recursive optional; batch queue
- Extract audio ผ่าน FFmpeg; local speech-to-text ด้วย faster-whisper (ไทย/อังกฤษ/ผสม)
- เก็บ transcript segments พร้อม start/end เป็นวินาที, text และ metadata
- แบ่งบทตามเนื้อหาจริง; สรุปแบบ educational summary ภาษาไทยให้อ่านง่าย
- Markdown พร้อม YAML frontmatter, executive summary, chapter headings, key points, examples, glossary, source attribution, timestamps
- Timestamp clickable เปิด MP4 ที่ตำแหน่งเวลาจริง; ใช้ `videomd://open?id=<id>&t=<seconds>` เป็น canonical link
- Preview/Edit Markdown ก่อน export; export เป็นโฟลเดอร์ที่ผู้ใช้เลือก; ไม่บังคับเชื่อม Knowledge Manager
- Provider Settings: Open WebUI, Ollama, LM Studio, OpenRouter; test connection, list models, test summary
- Queue, progress, pause between jobs, cancel, resume, retry, error details, duplicate detection
- Support images/slides/code extraction เป็น Phase ภายหลัง โดยไม่ทำให้ MVP ล่าช้า

### 1.2 Non-goals
- ไม่พัฒนาระบบ Knowledge Management/RAG/Vector DB ใหม่
- ไม่ทำระบบ Cloud storage/sync หรือ multiuser server ใน MVP
- ไม่รับประกันว่า Markdown renderer ทุกชนิดรองรับ custom protocol โดยไม่แก้ไข
- ไม่ถือว่า AI สรุปเป็นหลักฐานแทน transcript; ต้องย้อนตรวจได้

### 1.3 Unknowns / integration gates
- Second Brain ใช้ Electron/Tauri/WebView/อื่น ๆ และใช้ Markdown renderer อะไร: **ยังไม่ยืนยัน**
- สิทธิ์เรียก Open WebUI API, URL, API key, model IDs, model context limit, network policy: **ยังไม่ยืนยัน**
- CPU/GPU/RAM ของเครื่อง Windows และปริมาณวิดีโอ: **ยังไม่ยืนยัน**
- วิดีโอมีเนื้อหาลับ/ข้อมูลส่วนบุคคลหรือไม่: **ต้องประเมินก่อนใช้ remote API**
- ตำแหน่งและรูปแบบ vault/template ของ Second Brain: **ต้องให้ผู้ใช้เลือกหรือ import template; ไม่ hardcode**

## 2. Tech Stack และเหตุผล

| Layer | Recommended | Reason / notes |
|---|---|---|
| Desktop GUI | Python 3.11+ / PySide6 | Native Windows GUI, threaded jobs, preview/settings |
| Processing | Python worker + QThreadPool/QRunnable หรือ process workers | UI ไม่ค้าง; isolate heavy work |
| Media | FFmpeg / ffprobe | audio extraction, duration, thumbnails |
| STT | faster-whisper (CTranslate2) | local transcription, timestamps, CPU/GPU selectable |
| LLM API | httpx + provider abstraction | async HTTP, timeouts, retries, TLS |
| Main provider | Open WebUI REST API | ใช้ AI หน่วยงาน; endpoints ต้องทดสอบตาม deployment |
| Other providers | Ollama / LM Studio / OpenRouter | configurable; no implicit cloud fallback |
| Data | SQLite with migrations | job state, video mapping, caching; not a knowledge DB |
| Markdown | Jinja2 templates + PyYAML + Markdown preview renderer | controlled output and escaping |
| Player | mpv executable or libmpv (validate packaging) | seek by seconds; VLC fallback optional |
| Secrets | Windows Credential Manager via keyring | no plaintext API keys |
| Packaging | PyInstaller + installer tool (e.g. Inno Setup) | Windows distribution; verify licenses and bundled binaries |
| Testing | pytest, pytest-qt, respx/httpx mocks | unit/UI/API integration |
| Quality | Ruff, mypy (incremental), pre-commit | maintainability |

Do not introduce FastAPI, ChromaDB, Qdrant, React or Tauri unless a concrete requirement arises; standalone Python/PySide6 is the simpler default.

## 3. High-level architecture

```mermaid
flowchart TD
    A[MP4 file/folder] --> B[Importer + ffprobe + fingerprint]
    B --> C[SQLite Job Queue]
    C --> D[FFmpeg Audio Extraction]
    D --> E[faster-whisper Local STT]
    E --> F[Timestamped Transcript JSON]
    F --> G[Chunking + Chapter Detection]
    G --> H[LLM Provider Manager]
    H --> I[Validated Structured Summary]
    I --> J[Markdown Renderer + Timestamp Links]
    J --> K[Preview / Edit / Export .md]
    K --> L[Existing Second Brain]
    L --> M[videomd Protocol Handler]
    M --> N[ID Resolver / SQLite]
    N --> O[mpv / VLC seek]
    H --> P[Open WebUI API]
    H --> Q[Ollama / LM Studio]
    H --> R[OpenRouter opt-in]
```

### 3.1 Separation of concerns
- `media`: probe, audio extraction, image sampling
- `transcription`: local STT, segments, quality checks
- `summarization`: chunking, prompts, structured responses, grounding
- `providers`: endpoint/auth/model discovery and retry logic
- `storage`: SQLite repositories, migrations, cache, video ID resolver
- `export`: markdown templates, link formatting, atomic writes
- `player`: protocol handler, secure URL validation, player launch
- `ui`: file selection, queue, provider settings, preview, logs

## 4. Proposed repository structure

```text
VideoToMarkdownAI/
  pyproject.toml
  requirements.lock                 # generated from validated environment
  README.md
  .gitignore
  .env.example                      # placeholders only; no secrets
  app/
    __init__.py
    main.py
    ui/
      main_window.py
      import_dialog.py
      queue_view.py
      provider_settings.py
      markdown_preview.py
      video_preview.py
    core/
      models.py
      pipeline.py
      jobs.py
      config.py
      errors.py
    media/
      ffmpeg.py
      probe.py
      visual_extract.py
    transcription/
      whisper_engine.py
      segments.py
    summarization/
      chunker.py
      chapter_detector.py
      summarizer.py
      prompts.py
      validators.py
    providers/
      base.py
      manager.py
      openwebui.py
      ollama.py
      lmstudio.py
      openrouter.py
    storage/
      db.py
      migrations/
      video_repository.py
      job_repository.py
      secrets.py
    export/
      markdown.py
      template_loader.py
      link_builder.py
    player/
      protocol_handler.py
      video_resolver.py
      mpv_adapter.py
      installer_registration.py
  templates/
    default_th.md.j2
  tests/
    fixtures/
    unit/
    integration/
    e2e/
  scripts/
    build_windows.ps1
    register_protocol.ps1
    unregister_protocol.ps1
  installer/
  docs/
    ARCHITECTURE.md
    USER_GUIDE_TH.md
    API_PROVIDER_GUIDE.md
    SECURITY.md
    TEST_REPORT.md
    ASSUMPTIONS.md
  TASK_STATUS.md
  CHANGELOG.md
```

## 5. Data model and persistence

### 5.1 SQLite schema (initial draft; migration required)

```sql
CREATE TABLE videos (
  video_id TEXT PRIMARY KEY,
  file_path TEXT NOT NULL,
  file_size INTEGER NOT NULL,
  file_mtime_ns INTEGER NOT NULL,
  sha256 TEXT,
  title TEXT,
  duration_seconds REAL,
  language TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE jobs (
  job_id TEXT PRIMARY KEY,
  video_id TEXT NOT NULL REFERENCES videos(video_id),
  state TEXT NOT NULL CHECK (state IN ('queued','probing','extracting','transcribing','summarizing','rendering','completed','failed','cancelled','paused')),
  progress REAL NOT NULL DEFAULT 0,
  provider_id TEXT,
  model_id TEXT,
  config_fingerprint TEXT,
  error_code TEXT,
  error_message TEXT,
  output_path TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE artifacts (
  artifact_id TEXT PRIMARY KEY,
  job_id TEXT NOT NULL REFERENCES jobs(job_id),
  kind TEXT NOT NULL,
  path TEXT NOT NULL,
  checksum TEXT,
  created_at TEXT NOT NULL
);
CREATE INDEX idx_jobs_state ON jobs(state);
CREATE INDEX idx_jobs_video ON jobs(video_id);
```

- Use UUID/ULID video IDs; SHA-256 optional for content dedup after fast file signature; file size/mtime alone are not authoritative.
- Keep transcript and structured summary JSON as intermediate artifacts with versioned schemas.
- Atomic writes: temp file then rename; never overwrite source MP4.
- On startup recover interrupted jobs to resumable state; cache by input fingerprint + model/config/template versions.
- Support relink by user-selected directory and verified checksum; never silently bind to a different file.

### 5.2 Transcript JSON schema

```json
{
  "schema_version": 1,
  "video_id": "vid_example",
  "duration_seconds": 5400.0,
  "language": "th",
  "segments": [
    {"id": 0, "start": 320.1, "end": 329.5, "text": "ตัวอย่างข้อความถอดเสียง"}
  ]
}
```

### 5.3 Chapter JSON schema

```json
{
  "schema_version": 1,
  "chapters": [
    {"title": "การติดตั้ง NestJS", "start_segment_id": 0, "end_segment_id": 12,
     "summary": "ข้อความสรุปที่ตรวจสอบย้อนกลับได้", "key_points": ["ประเด็นสำคัญ"]}
  ]
}
```

AI must return segment IDs, not invented times; derive `start_seconds` from the referenced transcript segment. Validate ascending segments, in-range timestamps, non-empty titles and coverage; log unresolved or unsupported assertions for review.

## 6. Timestamp deep-link design (critical)

### 6.1 Canonical Markdown link

```markdown
### [▶ 00:18:30 — Controller และ Service](videomd://open?id=vid_001&t=1110)
```

- Scheme: `videomd`; host: `open`; only accepted query keys: `id`, `t`.
- `id`: allowlist `[A-Za-z0-9_-]{1,80}`; `t`: finite non-negative number, within actual video duration.
- Never accept executable path, shell commands, raw local path, URL redirect or arbitrary args from link.
- Resolve ID via local SQLite; if missing, show relink dialog; if multiple candidates, request user choice.
- Use subprocess with argument list and `shell=False` to invoke a verified player executable.
- Seek using supported mpv command-line option (verify exact invocation on installed version); VLC optional adapter.
- Prevent multiple rapid clicks spawning uncontrolled players; configure reuse/one-instance behavior.

### 6.2 Windows protocol registration

Installer registers HKCU `Software\\Classes\\videomd` with URL Protocol and an absolute executable command `"<installed_app>" --open-url "%1"` using correct quoting. Uninstaller removes only owned registration and checks ownership before deleting. Verify registry values and URI invocation on Windows test machine; do not rely solely on browser behavior.

### 6.3 Second Brain compatibility

**Gate SB-01:** inspect actual Second Brain source/renderer before claiming native link works. Test `videomd://` links from its Markdown view. If renderer blocks custom schemes, implement the smallest safe adapter: intercept validated `videomd` links and call an allowlisted OS open handler or internal player. For Electron use a secure main-process IPC bridge with contextIsolation enabled; for other frameworks use their native safe APIs. Never disable web security to make links work.

Fallback option: an explicit `Open in Video to Markdown AI` action or localhost loopback bridge with token/origin checks only if custom protocol integration is impossible. Do not expose unauthenticated localhost endpoints.

### 6.4 Portability

Video IDs survive folder moves; export optional manifest `video_links.json` (ID, relative path, checksum) for migration. A `.md` file alone is not portable without the handler + mapping; document this clearly.

## 7. AI Provider architecture

### 7.1 Interface contract

```python
from typing import Protocol

class AIProvider(Protocol):
    async def health_check(self) -> bool: ...
    async def list_models(self) -> list[str]: ...
    async def generate(self, model: str, messages: list[dict], *, temperature: float = 0.2) -> str: ...
```

Use capability metadata (supports_vision, max_context_tokens when known, supports_json_output, remote_processing) rather than assuming every model can handle images/JSON.

### 7.2 Open WebUI (priority P0)

- User-configured `base_url`, optional API prefix, API key from Windows Credential Manager, model ID, timeout, TLS trust configuration.
- Common endpoints in many Open WebUI deployments: `GET /api/models`, `POST /api/chat/completions` with `Authorization: Bearer <key>`; **verify against the deployed Open WebUI version and administrator configuration**.
- Use `httpx.AsyncClient` with strict HTTPS certificate validation (unless trusted local HTTP explicitly permitted by policy); no default `verify=False`.
- `GET /api/models` populates model dropdown; handle 401/403/404/429/5xx with actionable errors.
- Test chat with a small non-sensitive sample; avoid transmitting real transcripts during connectivity test.
- Send only transcript chunks required for summarization; redact or warn on sensitive content per policy.
- Record provider/model name in Markdown metadata (not credentials).
- Open WebUI may proxy to external cloud LLMs; confirm routing and data retention with admin. Local URL does not prove local inference.
- Handle rate limits, response format differences, context limits and response truncation.

Example request (placeholder only):

```http
POST https://YOUR-OPENWEBUI-HOST/api/chat/completions
Authorization: Bearer <API_KEY>
Content-Type: application/json

{"model":"YOUR_MODEL_ID","messages":[{"role":"system","content":"สรุปจากหลักฐานเท่านั้น"},{"role":"user","content":"..."}],"stream":false}
```

### 7.3 Provider routing and policy

- Separate `transcription_engine` from `summarization_provider` and optional `vision_provider`.
- Default transcription local; Open WebUI for summary when configured.
- Ollama / LM Studio local adapters; OpenRouter cloud opt-in only.
- Provider fallback must require explicit user approval if crossing trust boundary.
- Retry transient 429/502/503/timeouts with bounded exponential backoff and jitter; do not retry auth failures indefinitely.
- Prompt chunk budgets based on configured/model-discovered context, with conservative safety margin.
- Avoid logging transcript bodies by default; support optional local debug redaction.

## 8. Transcription and summarization pipeline

### 8.1 Media ingestion
1. Select files/folder; accept `.mp4` MVP (extend formats later).
2. Validate file exists, readable, sane size, ffprobe metadata, duration > 0, audio stream exists.
3. Generate ID and persist job.
4. Extract mono 16kHz PCM WAV or stream audio; manage temp disk and cleanup.
5. If no audio: mark unsupported for speech-only pipeline; offer visual-only future option; never fabricate summary.

### 8.2 STT
- faster-whisper with model configurable (`small`, `medium`, `large-v3` if supported in installed runtime); avoid hardcoding model as universal best.
- CPU int8 default when no suitable GPU; GPU only after runtime capability check.
- Language auto-detect with optional Thai/English override; VAD optional and configurable.
- Preserve original speech segments and start/end times; avoid treating transcription as 100% accurate.
- Progress stages shown; cancellation checked at safe boundaries; preserve partial artifacts when valid.

### 8.3 Hierarchical summarization
1. Normalize transcript without losing segment IDs.
2. Split into token-aware overlapping chunks with time/segment boundaries; never split a segment mid-text unless necessary.
3. Summarize chunks to structured JSON: themes, key points, examples, referenced segment IDs, uncertainty.
4. Merge adjacent themes into chapters; validate segment coverage and chronological order.
5. Generate a global overview, glossary, actionable steps, key takeaways, and optional review questions.
6. Ground all material statements in referenced segments; flag uncertain items rather than inventing.
7. Map chapter start to first verified segment; validate `0 <= t <= duration`.
8. Render Markdown; preview; export.

### 8.4 Prompt constraints
- Thai natural educational writing, concise but not superficial.
- Preserve technical terms and code identifiers accurately.
- Distinguish source statements from AI-added explanation; avoid adding ungrounded commands/code.
- For ambiguous or inaudible passages, write `[ต้องตรวจสอบจากวิดีโอ]`.
- Never invent timestamps, citations, slide contents, quotations or demonstrations.
- Ask model for JSON matching validated schema; repair invalid JSON with bounded retry, then fail gracefully.

### 8.5 Visual extraction (Phase 4)
- Detect slide/screen changes with OpenCV scene/keyframe sampling; cap number of frames and resource use.
- OCR or vision-model description only when configured and permitted; preserve source timestamp.
- Code in screenshots must be marked as OCR/AI extraction and reviewed; never claim exactness without verification.
- Images saved as relative assets by default; optional Base64 embed mode with explicit size warning.
- Local-first images; remote vision processing requires explicit approval and provider capability check.

## 9. Markdown output specification

File naming: sanitized video stem plus optional stable ID to avoid collisions, UTF-8, Windows-safe. Preserve user edits; when regenerating use new revision or confirmation before overwrite.

```markdown
---
title: "การพัฒนา REST API ด้วย NestJS"
source_video_id: "vid_001"
source_video_filename: "NestJS_Tutorial.mp4"
duration_seconds: 5400
language: "th"
summary_provider: "openwebui"
summary_model: "MODEL_ID"
generated_at: "2026-12-11T13:00:00+07:00"
tags: ["NestJS", "Backend"]
---

# การพัฒนา REST API ด้วย NestJS

## สรุปภาพรวม
ข้อความสรุปที่อิงจากวิดีโอ

## สิ่งที่จะได้เรียนรู้
- ประเด็นที่ 1

## เนื้อหาตามช่วงเวลา

### [▶ 00:05:20 — การติดตั้ง NestJS](videomd://open?id=vid_001&t=320)
คำอธิบายอ่านง่าย อิง transcript จริง

### [▶ 00:18:30 — Controller และ Service](videomd://open?id=vid_001&t=1110)
คำอธิบายอ่านง่าย อิง transcript จริง

## สรุปสิ่งสำคัญ
- ...

## ศัพท์สำคัญ
- ...

## ข้อจำกัดและประเด็นที่ควรตรวจสอบ
- ...
```

- Standard Markdown + YAML only; no proprietary syntax required to read text.
- Escape special characters in titles/links; sanitize YAML; validate link IDs.
- Timestamp display HH:MM:SS, support >24h if necessary.
- Allow template override from user-selected folder; validate rendering safely.
- Include optional per-chapter source segment range in metadata/HTML comments if Second Brain parser tolerates it.

## 10. Desktop UI / UX

### Main Window
- Sidebar: Import, Queue, Completed, Settings, About
- Import files/folder, drag-and-drop, target output folder
- Queue table: filename, duration, stage, progress, provider/model, error, actions
- Actions: Start, Pause after current stage, Cancel, Retry, Open output, Open video
- Preview split view: Markdown rendered + raw editor + chapter list; click timestamp opens player
- Show clear privacy indicator: local STT; summary remote/local; actual destination host
- Support Thai UI, accessible font scaling, nonblocking operations, responsive resizing

### Provider Settings
- Select provider, Base URL, API key (masked, credential vault), model dropdown
- Test Connection, Fetch Models, Test Summary
- Timeouts/retry controls, optional custom CA certificate path
- Do not expose secrets in export/config/logs/screenshots

### Error states
- FFmpeg missing, video corrupt, no audio, disk full, STT model download unavailable, GPU OOM, API 401/403, 429, timeout, malformed JSON, missing video link, blocked custom protocol, missing player
- Show user-facing recovery instructions in Thai; preserve job state

## 11. Security and privacy requirements

- Validate all local file paths and output locations; use safe filename generation; avoid directory traversal.
- Protocol URI parsing strict allowlist; no arbitrary command execution; use subprocess list arguments, shell=False.
- Store secrets in Windows Credential Manager; no plaintext secrets in SQLite, `.env`, logs or Markdown.
- TLS verification on; support enterprise CA installation/config; do not bypass certificate verification to 'fix' errors.
- Detect potentially sensitive content and show remote-provider warning; do not silently upload.
- Local processing by default where possible; do not send video binary to Open WebUI for text summary.
- No unapproved external telemetry; opt-in diagnostics only; redact content and secrets.
- Treat transcript and AI output as untrusted; escape HTML/Markdown and sanitize preview rendering.
- Limit temp file permissions, lifetime and storage; clean up on success; provide delete-cache action.
- Check license and redistribution terms for FFmpeg, mpv, CTranslate2, Whisper model weights and packaged dependencies.

## 12. Detailed implementation tasks / checklist

**Status convention:** `[ ]` not started, `[x]` verified complete, `[!]` blocked; update `TASK_STATUS.md` with evidence (test command, result, artifact path).

### Phase 0 — Discovery, decisions and scaffolding (P0)
- [ ] T000 Inspect existing repository and Windows environment; inventory Python, FFmpeg, GPU, network, player.
- [ ] T001 Document assumptions and unresolved integration questions; record actual Second Brain renderer and URL handling when source available.
- [ ] T002 Create repo, Python packaging, dependency pinning, `.gitignore`, lint/type/test CI.
- [ ] T003 Establish app config and environment profiles (local/enterprise/cloud); no secrets in config.
- [ ] T004 Define JSON schemas, DB migrations, provider interface and error taxonomy.
- [ ] T005 Create minimal PySide6 shell with Thai UI, logging and exception handling.
**Gate:** app launches; lint and smoke tests pass; unresolved dependencies documented.

### Phase 1 — MP4 to Markdown MVP (P0)
- [ ] T101 Implement import single/multiple files and folder scanning.
- [ ] T102 Implement ffprobe metadata and validation; missing audio/corrupt file errors.
- [ ] T103 Implement SQLite video/job/artifact repositories and migrations.
- [ ] T104 Implement FFmpeg extraction with temp cleanup and disk checks.
- [ ] T105 Implement faster-whisper local STT; CPU default; model configuration.
- [ ] T106 Persist transcript JSON with verified timestamps and schema version.
- [ ] T107 Implement token-aware chunking preserving segment references.
- [ ] T108 Implement provider base interface and mock provider for deterministic tests.
- [ ] T109 Implement Open WebUI provider: auth, health, list models, chat, timeout/retry.
- [ ] T110 Implement structured chapter and summary prompts; JSON schema validation.
- [ ] T111 Implement hierarchical summarization and evidence references.
- [ ] T112 Implement chapter-to-segment alignment; reject invented/out-of-range timestamps.
- [ ] T113 Implement Markdown template, frontmatter, clickable URI and atomic export.
- [ ] T114 Implement Markdown preview and editable output with save safeguards.
- [ ] T115 Unit/integration tests for short Thai/English video fixtures and mocked LLM.
**Gate:** one MP4 generates accurate structured `.md` with real segment-derived chapter links; no invented timings.

### Phase 2 — Video timestamp integration (P0)
- [ ] T201 Implement URI parser/validator with adversarial tests.
- [ ] T202 Implement video ID resolver and relink UI.
- [ ] T203 Implement mpv player adapter and accurate seek; error handling.
- [ ] T204 Implement HKCU protocol registration/unregistration and installer integration.
- [ ] T205 Test `videomd://` opening from Windows Run/browser/Markdown preview.
- [ ] T206 Inspect Second Brain renderer; implement minimal safe adapter only if needed.
- [ ] T207 Verify real click-to-seek in Second Brain on Windows, including missing/moved file.
- [ ] T208 Document backup/migration of video mapping and portability constraints.
**Gate:** click Markdown link in actual Second Brain and reach correct video time; record screen/test evidence. If Second Brain unavailable mark integration blocked, not complete.

### Phase 3 — Production batch workflow (P1)
- [ ] T301 Persistent queue with states and per-stage progress.
- [ ] T302 Background workers; keep UI responsive; bound CPU/GPU/API concurrency.
- [ ] T303 Cancel, pause at safe boundaries, retry and resume after crash.
- [ ] T304 Fingerprint/dedup and artifact cache invalidation on config/model/template changes.
- [ ] T305 Rate limit handling, bounded backoff, provider failure UI.
- [ ] T306 Add Ollama provider, test model discovery and generation.
- [ ] T307 Add LM Studio provider, test model discovery and generation.
- [ ] T308 Add OpenRouter provider with explicit cloud opt-in and cost warning.
- [ ] T309 Add settings import/export excluding credentials; enterprise CA handling.
- [ ] T310 Run multi-video batch endurance tests, disk-full and API outage recovery tests.
**Gate:** queued jobs survive restart, retry safely, no duplicates or data loss.

### Phase 4 — Visual enrichment and quality (P2)
- [ ] T401 Extract representative slide frames with timestamps and dedup.
- [ ] T402 OCR / optional vision provider adapter with privacy approval.
- [ ] T403 Merge image evidence with transcript chapters without hallucinating.
- [ ] T404 Add code screenshot review warnings and source timestamp.
- [ ] T405 Export relative image assets; optional Base64 embed mode.
- [ ] T406 Add glossary, review questions, summary length presets and template customization.
- [ ] T407 Evaluate on technical videos with slides, code and mixed Thai/English.
**Gate:** visual notes reference actual frames; user can review uncertain OCR/code.

### Phase 5 — Packaging, documentation, release (P0 before distribution)
- [ ] T501 Build reproducible Windows executable and installer.
- [ ] T502 Verify FFmpeg/player/model provisioning, offline behavior and licensing.
- [ ] T503 Implement first-run wizard: output folder, STT model, provider and player test.
- [ ] T504 Verify install/uninstall, protocol registration ownership, upgrade and rollback.
- [ ] T505 Create Thai user guide with screenshots and troubleshooting.
- [ ] T506 Create admin guide for Open WebUI connection, enterprise CA and privacy.
- [ ] T507 Run Windows clean-machine acceptance tests and record actual results.
- [ ] T508 Run security review: URI injection, secret leakage, remote egress, path traversal.
- [ ] T509 Publish release notes, hashes, known limitations and migration guide.
**Gate:** install on clean Windows test machine, process MP4, export Markdown, click timestamp in Second Brain; all results evidenced.

## 13. Test plan and acceptance criteria

| Test ID | Scenario | Expected result |
|---|---|---|
| AC-01 | Valid Thai MP4 with audio | Transcript generated with segments and times |
| AC-02 | Thai-English technical content | Terms preserved where audible; uncertain text flagged |
| AC-03 | 60–120 minute video | Chunking succeeds without context overflow; summaries cover whole recording |
| AC-04 | Short MP4 -> `.md` | Valid UTF-8 Markdown/YAML and chapter links |
| AC-05 | Click timestamp | Opens mapped MP4 and seeks within 2 seconds on supported local test video |
| AC-06 | Moved video | Relink dialog; no silent wrong-file playback |
| AC-07 | Invalid `videomd` URI | Rejected; no arbitrary command or path execution |
| AC-08 | Open WebUI valid key | Models listed and test summary returned |
| AC-09 | Open WebUI 401/403/429/timeout | Clear actionable error, bounded retry only where appropriate |
| AC-10 | Open WebUI unavailable | No automatic Cloud fallback |
| AC-11 | App crash mid-job | Recover or restart safely without corrupting output |
| AC-12 | Duplicate import | Duplicate identified and user can choose action |
| AC-13 | API key stored | Not present in plaintext config, logs, SQLite or exported `.md` |
| AC-14 | No audio / corrupted MP4 | Clear failure; no fabricated summary |
| AC-15 | 10+ video batch | Queue processes with stable memory and responsive UI |
| AC-16 | Markdown in actual Second Brain | Link rendered and clickable; if not, adapter verified |
| AC-17 | Clean Windows install | End-to-end works after documented prerequisites/install |
| AC-18 | Regenerate summary | Existing manually edited `.md` not overwritten silently |

Use short synthetic or licensed video fixtures for CI; no real user recordings in repository. Unit tests must be deterministic and mock remote APIs. Record hardware, model, OS and measured results for performance/accuracy tests. A 2-second seek tolerance is a test target, not a guarantee across all codecs/players.

## 14. Development workflow and commands (adapt to environment)

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python -m pytest -q
python -m ruff check .
python -m app.main
```

Use commands only after creating valid `pyproject.toml`; on CI run mock provider tests without API keys. Do not claim commands were executed if not run. Maintain `scripts/build_windows.ps1` for repeatable packaging and `docs/TEST_REPORT.md` for verified results.

### Definition of Done per task
- Implemented code checked into repository
- Tests added/updated and actually executed where possible
- Error handling and logging present
- Security/privacy requirements satisfied
- Documentation updated
- `TASK_STATUS.md` updated with evidence and known limitations

## 15. Required final deliverables

1. Complete source code repository, reproducible setup, pinned dependencies.
2. Windows installer/executable, protocol handler, video player integration (where Windows environment permits verification).
3. Thai user manual and API provider configuration guide.
4. Default Markdown template and example generated Markdown based on test fixture.
5. Unit/integration/e2e tests, results and acceptance matrix.
6. Second Brain adapter if required by actual renderer; otherwise proof that protocol works without modifying Second Brain.
7. `TASK_STATUS.md`, `TEST_REPORT.md`, `ASSUMPTIONS.md`, `CHANGELOG.md`.
8. Known limitations, unverified integrations and exact next actions; never label incomplete work as complete.

## 16. Initial execution order for the agent

1. Read this entire document and inspect existing files/repository.
2. Report discovered environment, assumptions and unresolved blockers.
3. Create `TASK_STATUS.md` from section 12 with all tasks unchecked.
4. Implement Phase 0 and Phase 1 MVP first; use mocked Open WebUI before live connection.
5. Implement Phase 2 and test protocol on Windows; inspect Second Brain code before changing it.
6. Continue Phase 3 and Phase 4 only after prior acceptance gates; Phase 5 packaging and docs are required for final delivery.
7. At each checkpoint report: completed task IDs, changed files, test commands/results, blocked items and next tasks.
8. Finish only when acceptance criteria are verified, or explicitly report remaining blockers and incomplete work.

---

**หมายเหตุ:** เอกสารนี้เป็นข้อกำหนดเพื่อส่งต่อ AI Coding Agent ไม่ใช่การยืนยันว่าโปรแกรมถูกสร้างหรือทดสอบแล้ว รายละเอียด API/renderer/hardware ที่ยังไม่ทราบต้องตรวจสอบจากระบบจริงก่อนปิดงาน
