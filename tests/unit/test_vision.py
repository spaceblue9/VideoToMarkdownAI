"""T402: vision/OCR adapter — privacy gate, mock provider, sanitization, retries."""
from __future__ import annotations

from pathlib import Path

import pytest

from app.core.config import VisionConfig
from app.core.errors import ResponseFormatError, VisionPrivacyError
from app.media.frames import FrameRef
from app.providers.mock import MockProvider
from app.summarization.vision import (
    VisionAnalyzer,
    VisionNote,
    check_vision_privacy,
)


def make_frame(tmp_path: Path, t: float = 12.5) -> FrameRef:
    jpg = tmp_path / "frame_0000.jpg"
    jpg.write_bytes(b"\xff\xd8\xff\xe0fake-jpeg-bytes")
    import hashlib

    return FrameRef(index=0, t_seconds=t, path=jpg, sha256=hashlib.sha256(jpg.read_bytes()).hexdigest())


# --- privacy gate -----------------------------------------------------------------

def test_privacy_default_off_means_no_egress_check():
    """Feature disabled -> no error (pipeline skips vision entirely)."""
    check_vision_privacy(VisionConfig())  # enabled=False, approved=False


def test_privacy_enabled_without_approval_raises():
    cfg = VisionConfig(enabled=True, privacy_approved=False)
    with pytest.raises(VisionPrivacyError) as ei:
        check_vision_privacy(cfg)
    assert ei.value.code == "E_VISION_PRIVACY"


def test_privacy_enabled_and_approved_ok():
    check_vision_privacy(VisionConfig(enabled=True, privacy_approved=True))


def test_analyzer_rejects_unapproved_config(tmp_path):
    cfg = VisionConfig(enabled=True, privacy_approved=False)
    with pytest.raises(VisionPrivacyError):
        VisionAnalyzer(MockProvider(), cfg)


# --- analyzer behavior (mock provider) ----------------------------------------------

async def test_analyze_frame_returns_note_with_real_timestamp(tmp_path):
    frame = make_frame(tmp_path, t=42.0)
    provider = MockProvider()
    analyzer = VisionAnalyzer(provider, VisionConfig(enabled=True, privacy_approved=True))
    note = await analyzer.analyze_frame(frame, context_hint="บทนำ")
    assert isinstance(note, VisionNote)
    assert note.t_seconds == 42.0            # true source timestamp preserved
    assert note.image_path == str(frame.path)
    assert note.provider_id == "mock"
    assert "สไลด์ทดสอบ" in note.description
    assert note.uncertain_spans               # mock returns one uncertain span


async def test_analyze_frame_sends_openai_vision_message_format(tmp_path):
    frame = make_frame(tmp_path)
    provider = MockProvider()
    analyzer = VisionAnalyzer(provider, VisionConfig(enabled=True, privacy_approved=True))
    await analyzer.analyze_frame(frame)
    call = provider.calls[-1]
    user_msg = call["messages"][1]
    assert isinstance(user_msg["content"], list)          # multimodal parts
    types = [p["type"] for p in user_msg["content"]]
    assert types == ["text", "image_url"]
    url = user_msg["content"][1]["image_url"]["url"]
    assert url.startswith("data:image/jpeg;base64,")


async def test_analyze_frame_sanitizes_garble_in_description(tmp_path):
    """Model garble leak (CJK) must be stripped from vision output too."""
    import json

    class LeakyMock(MockProvider):
        async def generate(self, model, messages, *, temperature=0.2):
            self.calls.append({"model": model, "messages": messages, "temperature": temperature})
            return json.dumps(
                {"description": "สไลด์有問題 พร้อม code", "contains_code": True,  # guard:allow-cjk
                 "uncertain_spans": ["ค่า模糊"]},  # guard:allow-cjk
                ensure_ascii=False,
            )

    analyzer = VisionAnalyzer(LeakyMock(), VisionConfig(enabled=True, privacy_approved=True))
    note = await analyzer.analyze_frame(make_frame(tmp_path))
    assert "有問題" not in note.description  # guard:allow-cjk
    assert "模糊" not in "".join(note.uncertain_spans)  # guard:allow-cjk
    assert "สไลด์" in note.description


async def test_analyze_frame_retries_bad_json_then_fails(tmp_path):
    class BadJsonMock(MockProvider):
        def __init__(self):
            super().__init__()
            self.n = 0

        async def generate(self, model, messages, *, temperature=0.2):
            self.calls.append({"model": model, "messages": messages, "temperature": temperature})
            self.n += 1
            return "not json at all"

    provider = BadJsonMock()
    analyzer = VisionAnalyzer(provider, VisionConfig(enabled=True, privacy_approved=True))
    with pytest.raises(ResponseFormatError):
        await analyzer.analyze_frame(make_frame(tmp_path))
    assert provider.n == 3  # bounded: 1 attempt + 2 retries


async def test_analyze_frame_recovers_after_one_bad_json(tmp_path):
    import json

    class FlakyMock(MockProvider):
        def __init__(self):
            super().__init__()
            self.n = 0

        async def generate(self, model, messages, *, temperature=0.2):
            self.calls.append({"model": model, "messages": messages, "temperature": temperature})
            self.n += 1
            if self.n == 1:
                return "{broken"
            return json.dumps({"description": "โอเค", "contains_code": False,
                               "uncertain_spans": []}, ensure_ascii=False)

    analyzer = VisionAnalyzer(FlakyMock(), VisionConfig(enabled=True, privacy_approved=True))
    note = await analyzer.analyze_frame(make_frame(tmp_path))
    assert note.description == "โอเค"


# --- config persistence ----------------------------------------------------------------

def test_vision_config_roundtrip(tmp_path, monkeypatch):
    from app.core.config import AppConfig

    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "appdata"))
    cfg = AppConfig(
        output_dir=str(tmp_path),
        vision=VisionConfig(enabled=True, privacy_approved=True, max_frames_per_video=5),
    )
    cfg.save()
    loaded = AppConfig.load()
    assert loaded.vision.enabled is True
    assert loaded.vision.privacy_approved is True
    assert loaded.vision.max_frames_per_video == 5
    assert loaded.vision.embed_base64 is False  # default preserved


def test_vision_config_validate_bounds():
    from app.core.errors import ProviderConfigError

    VisionConfig().validate_for_use()  # defaults OK
    with pytest.raises(ProviderConfigError):
        VisionConfig(max_frames_per_video=0).validate_for_use()
    with pytest.raises(ProviderConfigError):
        VisionConfig(max_candidate_frames=2, max_frames_per_video=5).validate_for_use()


def test_legacy_config_without_vision_section_loads(tmp_path):
    """Config files saved before T402 (no 'vision' key) must still load."""
    import json

    from app.core.config import AppConfig

    p = tmp_path / "old.json"
    p.write_text(json.dumps({"version": 1, "output_dir": str(tmp_path)}), encoding="utf-8")
    cfg = AppConfig.load(p)
    assert cfg.vision.enabled is False  # safe default


def test_vision_disabled_by_default():
    assert VisionConfig().enabled is False
    assert VisionConfig().privacy_approved is False
