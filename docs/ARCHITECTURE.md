# ARCHITECTURE — Video to Markdown AI

> สรุปโครงสร้างระบบตาม blueprint (อ้างอิง `VideoToMarkdownAI_Complete_Development_Blueprint.md`)
> สถานะการทดสอบของแต่ละส่วน: ดู `docs/TEST_REPORT.md`

## 1. ภาพรวม

```
MP4 ──> ffprobe ──> ffmpeg (extract WAV, temp) ──> faster-whisper (local STT, CPU int8)
                                                        │
                                                  Transcript (JSON, schema v1)
                                                        │  chunk (preserve segment ids)
                                                        ▼
                                          LLM provider (Open WebUI / Ollama / LM Studio / OpenRouter)
                                                        │  chapters JSON + overview JSON
                                                        ▼
                                          validators (reject invented segment ids/timestamps)
                                                        │
                                                        ▼
                                     Markdown renderer (Jinja2) + atomic export + manifest
                                                        │
                                                        ▼
                       .md พร้อมลิงก์ videomd://open?id=<video_id>&t=<seconds> (จาก segment จริง)
```

หลักออกแบบ: **local-first** — เสียงไม่ออกนอกเครื่อง; ข้อความ transcript chunk ถูกส่งไป
provider ที่ผู้ใช้ตั้งไว้เท่านั้น และไม่มี implicit cloud fallback (AC-10)

## 2. โมดูล (`app/`)

| โมดูล | หน้าที่ | ทดสอบโดย |
|---|---|---|
| `core/config.py` | `AppConfig`/`ProviderConfig` (ไม่มี secret fields), profiles, env override `VIDEOMD_PROFILE`, resolve ffmpeg/ffprobe | `tests/unit/test_config.py` |
| `core/models.py` | `Transcript`/`Segment`/`Chapter`/`ChaptersDoc`/`JobRecord` + `validate()` (ascending ids, ไม่เกิน duration), `JOB_STATES`, id generators | `tests/unit/test_models.py` |
| `core/errors.py` | error taxonomy: `AppError` + subclasses, machine `code` (E_*), Thai `user_message_th`, `retryable`, `error_to_row()` | กระจายทั้ง suite |
| `core/pipeline.py` | `run_pipeline()` orchestration + progress/cancel callbacks + `config_fingerprint` (cache key) | `tests/integration/test_pipeline_e2e.py` |
| `core/jobs.py` | `QueueWorker` (QRunnable) — วนรัน job queued/paused, recover interrupted, cancel ระหว่าง stage | manual/UI (Phase 3) |
| `media/probe.py` | ffprobe wrapper: duration, codec, audio stream; `NoAudioStream`/`ProbeFailed`/`VideoInvalid` | `tests/unit/test_media.py` (ของจริง) |
| `media/ffmpeg.py` | `extract_audio` (WAV 16k mono), `temp_wav_dir`, disk-space check, `wav_duration_seconds` | `tests/unit/test_media.py`, e2e |
| `transcription/whisper_engine.py` | faster-whisper lazy load; `STTOptions`; transcript validation; cancel/progress | `tests/integration/test_whisper_real.py` (ของจริง) |
| `summarization/chunker.py` | `chunk_segments()` — ตัดตาม max_chars โดยไม่ตัด segment กลาง, overlap, `to_prompt_text()` แนบ `[id= t=]` | `tests/unit/test_chunker.py` |
| `summarization/prompts.py` | system/user prompts (Thai instruction + JSON schema + markers `CHAPTERS_JSON`/`OVERVIEW_JSON`) | ผ่าน e2e |
| `summarization/validators.py` | `validate_chapters()` (id must exist, order, swap, coverage warning, drop+log), `validate_overview()` (sanitize) | `tests/unit/test_validators.py` |
| `summarization/summarizer.py` | hierarchical: chunk→chapters→overview; bounded JSON repair (`MAX_JSON_RETRIES=2`) | e2e + unit |
| `providers/base.py` | `AIProvider` protocol, `http_client` (TLS/timeout/CA), `with_retry` (bounded backoff), `translate_http_error`, `extract_json` | `tests/unit/test_provider_openwebui.py` |
| `providers/openwebui.py` | P0 provider: `/api/models`, `/api/chat/completions`, Bearer จาก vault, `api_prefix` | unit (respx); **live ยัง blocked** |
| `providers/ollama.py`, `lmstudio.py`, `openrouter.py` | local providers + cloud opt-in (OpenRouter ต้อง `cloud_opt_in=True`) | manager registry test |
| `providers/manager.py` | registry + `create_provider()`; **mock ไม่อยู่ใน registry** | `tests/integration/test_ui_shell.py` |
| `providers/mock.py` | deterministic test double (markers → JSON) — ห้าม production | ใช้ทั้ง suite |
| `storage/db.py` | SQLite WAL, migrations (`schema_version`), thread-safe wrapper | `tests/unit/test_storage.py` |
| `storage/video_repository.py` | register/dedup signature (size+mtime→sha256), `relink` (ต้อง verify checksum) | `tests/unit/test_storage.py` |
| `storage/job_repository.py` | job state machine, artifacts, `recover_interrupted()` (running→paused, AC-11) | `tests/unit/test_storage.py` |
| `storage/secrets.py` | keyring (Windows Credential Manager): service `VideoToMarkdownAI`, user `provider:<id>` | `tests/unit/test_storage.py` |
| `export/link_builder.py` | `build_link()` — allowlist id `[A-Za-z0-9_-]{1,80}`, `t` finite ≥0; `escape_markdown_text` | `tests/unit/test_markdown_export.py` |
| `export/markdown.py` | `render()`, `derive_chapter_times()` (จาก segment จริงเท่านั้น), `safe_filename`, `sanitize_ai_text`, `atomic_write_text` (ไม่ทับโดยไม่ overwrite=True), `export_manifest` (video_links.json) | unit + e2e |
| `export/template_loader.py` | Jinja2 `StrictUndefined`, user template override dir | `tests/unit/test_markdown_export.py` |
| `player/protocol_handler.py` | `parse_uri()` — strict allowlist (scheme/host/keys/id/t); ปฏิเสธ path/exec/redirect | `tests/unit/test_protocol_handler.py` (30 tests) |
| `player/open_url.py` | `handle_open_url()` — parse→resolve→launch; exit codes 0/2/3/4; throttle; relink dialog fallback | `tests/integration/test_open_url_flow.py` |
| `player/video_resolver.py` | video_id → file path; missing file → relink candidates (search common folders) | unit (flow) |
| `player/mpv_adapter.py` | `find_player()` (mpv→VLC fallback), `open_at()` — argv list, `shell=False`, `--start=<s>` | `tests/unit/test_player_adapter.py` |
| `player/installer_registration.py` | HKCU `Software\Classes\videomd` register/unregister + ownership marker; dry-run | `tests/integration/test_protocol_registration.py` (registry จริง) |
| `ui/main_window.py` | Thai UI shell: nav (Import/Queue/Completed/Settings/About), exception hook | `tests/integration/test_ui_shell.py` (offscreen) |
| `ui/import_dialog.py` | เลือกไฟล์/โฟลเดอร์ (recursive), duplicate prompt (AC-12), enqueue jobs | manual |
| `ui/queue_view.py` | ตาราง job + progress, start/cancel/retry/open output/open video | manual |
| `ui/markdown_preview.py` | preview + raw editor, link click → `handle_open_url`, save ยืนยันเขียนทับ (AC-18) | manual |
| `ui/provider_settings.py` | provider form, key → vault, test connection/fetch models/test summary | manual |

## 3. ข้อมูลและสถานะ

- **SQLite** (`%LOCALAPPDATA%\VideoToMarkdownAI\videomd.db`): ตาราง `videos`, `jobs`, `artifacts`, `schema_version` — ไม่ใช่ knowledge DB; เก็บเฉพาะ state/mapping/cache
- **Config** (`config.json`): ไม่มี secret ใดๆ (มี structural test กันฟิลด์ key/token/secret/password)
- **Secrets**: Windows Credential Manager เท่านั้น
- **Output**: `<output_dir>/<safe_stem>_<vid12>.md` + `video_links.json` (manifest สำหรับ portability/relink)
- **Logs**: `%LOCALAPPDATA%\VideoToMarkdownAI\logs\app.log` — ไม่ log เนื้อหา transcript (opt-in `debug_log_transcript`)

## 4. Deep-link `videomd://`

```
videomd://open?id=<video_id>&t=<seconds>
```
- id: `[A-Za-z0-9_-]{1,80}` (generated `vid_...`), t: finite ≥ 0 (round to int ใน link)
- Registration: HKCU (ไม่ต้อง admin) — `python -m app.main --register-protocol`
- Dev mode command: `"<python>" "<repo>\scripts\open_url_dev.py" --open-url "%1"`; frozen: `"app.exe" --open-url "%1"`
- Unregister ลบได้เฉพาะ key ที่เป็นของเรา (ownership marker `VideoToMarkdownAI-Owner`)

## 5. Entry points

| คำสั่ง | ทำหน้าที่ |
|---|---|
| `python -m app.main` | GUI |
| `python -m app.main --cli FILE... [--output-dir DIR]` | headless pipeline |
| `python -m app.main --open-url URI` | protocol handler |
| `python -m app.main --register-protocol / --unregister-protocol` | HKCU registration |

## 6. ขีดจำกัดที่รู้อยู่ (known limitations)

1. ~~STT accuracy ยังไม่ได้วัดกับวิดีโอภาษาไทยจริง~~ — **วัดแล้ว (2026-12-11)**: วิดีโอคนจริง 382s → 'th' p=1.00, AC-01/02 VERIFIED (TEST_REPORT §5e); ข้อจำกัด: โมเดล `small` มีคำไม่ชัดจุด ๆ (flag ครอบแล้ว) — เพิ่มความละเอียดได้ด้วย `stt_model=medium/large-v3`
2. ~~Open WebUI endpoints ยังไม่ live-verify~~ — **live VERIFIED (2026-12-11)** (AC-08/09; §5b)
3. ~~Second Brain adapter ยังทำไม่ได้ — ไม่มี source~~ — **ตรวจ source จาก app.asar แล้ว (T206)**: SB strip `videomd://` โดย design → ต้องรอ SB ship patch 3 จุด (§5c, gate SB-02)
4. Worker เดียว (ไม่มี parallel batch) — Phase 3
5. Artifact JSON ถูกลบกับ temp dir หลังจบงาน (see ASSUMPTIONS E3)
6. ยังไม่ได้ build เป็น exe/installer (T501, Phase 5)
