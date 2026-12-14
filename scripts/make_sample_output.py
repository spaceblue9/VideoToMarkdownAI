"""Generate a sample Markdown output from the test fixture — demo artifact.

Runs the REAL pipeline end-to-end (ffprobe, real ffmpeg audio extraction,
real SQLite repositories, real Jinja2 template render, atomic export,
video_links.json manifest) with two explicit test doubles:

  1. STT stub: tests/fixtures/sample_tone_6s.mp4 is a synthetic tone with NO
     speech, so a real faster-whisper run would yield an empty transcript and
     the summarizer would (correctly) refuse. We substitute a deterministic
     Thai transcript to demonstrate the full output format.
  2. MockProvider: deterministic offline LLM response (no API key needed).

Output is clearly marked as demo content in the frontmatter.

Usage:  python scripts/make_sample_output.py [OUTPUT_DIR]
Default OUTPUT_DIR: docs/samples
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.core.config import AppConfig, ProviderConfig  # noqa: E402
from app.core.models import Segment, Transcript  # noqa: E402
from app.providers.mock import MockProvider  # noqa: E402
from app.storage.db import Database  # noqa: E402

SAMPLE_VIDEO = ROOT / "tests" / "fixtures" / "sample_tone_6s.mp4"

# Deterministic video_id so the doc artifact filename is stable across regenerations
# (real pipeline uses uuid4-based ids; the sample script pins one for reproducibility).
# tail 12 chars = "000000000001" -> sample_tone_6s_000000000001.md
FIXED_VIDEO_ID = "vid_fixid000000000000001"

# Deterministic Thai transcript used only because the fixture has no speech.
SAMPLE_SEGMENTS = [
    Segment(0, 0.0, 1.25, "สวัสดีครับ วันนี้เราจะมาเริ่มกันด้วยหัวข้อ Introduction"),
    Segment(1, 1.25, 2.5, "เนื้อหาวันนี้ประกอบด้วยการติดตั้ง environment และ configuration พื้นฐาน"),
    Segment(2, 2.5, 3.75, "ขั้นตอนการตรวจสอบความถูกต้อง verification ใช้การทดสอบด้วย pytest"),
    Segment(3, 3.75, 5.0, "ขอขอบคุณสำหรับการรับฟัง พบกันใหม่ในหัวข้อถัดไปครับ"),
]


class StubWhisperEngine:
    """Test double for WhisperEngine — returns the fixed transcript above."""

    def __init__(self, options=None):
        self.options = options

    def transcribe(self, audio_path, *, video_id, duration_seconds,
                   progress_callback=None, cancel_check=None):
        assert Path(audio_path).exists(), "real ffmpeg extraction must have run"
        return Transcript(
            video_id=video_id, duration_seconds=duration_seconds,
            language="th", segments=list(SAMPLE_SEGMENTS),
        )


def main() -> int:
    out_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs" / "samples"
    out_dir.mkdir(parents=True, exist_ok=True)

    # remove previous sample artifacts so docs/samples holds exactly one sample
    for old in out_dir.glob("sample_tone_6s_*.md"):
        old.unlink()
    (out_dir / "video_links.json").unlink(missing_ok=True)

    # Patch the pipeline's STT class + video id generator (explicit, script-local)
    import app.core.pipeline as pipeline_mod
    import app.storage.video_repository as video_repo_mod

    real_engine = pipeline_mod.WhisperEngine
    real_new_video_id = video_repo_mod.new_video_id
    pipeline_mod.WhisperEngine = StubWhisperEngine
    video_repo_mod.new_video_id = lambda: FIXED_VIDEO_ID
    try:
        with tempfile.TemporaryDirectory() as td:
            cfg = AppConfig(
                output_dir=str(out_dir),
                stt_model=str(ROOT / "tools" / "models" / "faster-whisper-small"),
                provider=ProviderConfig(provider_id="mock", model_id="mock-model"),
            )
            db = Database(Path(td) / "sample.db")
            try:
                result = pipeline_mod.run_pipeline(
                    video_path=SAMPLE_VIDEO, cfg=cfg, db=db, provider=MockProvider(),
                    overwrite=True, title="ตัวอย่างวิดีโอ (demo)",
                )
            finally:
                db.close()
    finally:
        pipeline_mod.WhisperEngine = real_engine
        video_repo_mod.new_video_id = real_new_video_id

    # Mark the artifact honestly: demo transcript + mock LLM
    md_path = result.output_md
    text = md_path.read_text(encoding="utf-8")
    text = text.replace(
        "summary_provider: mock",
        "summary_provider: mock\nsample_note: \"ผลลัพธ์ตัวอย่าง — transcript เป็นข้อมูลสังเคราะห์ (fixture ไม่มีเสียงพูด) และ LLM เป็น MockProvider\"",
        1,
    )
    md_path.write_text(text, encoding="utf-8")

    # pipeline ยังเขียน video_links.json (manifest) ไว้ใน output dir เดียวกัน — artifact จริง
    manifest = out_dir / "video_links.json"
    print(f"sample markdown: {md_path}")
    print(f"sample manifest: {manifest if manifest.exists() else '(none)'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
