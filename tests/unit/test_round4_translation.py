"""Round 4: realtime translation (Record page) — privacy gate + service + UI.

กติกาที่ล็อกในเทสต์:
- translation_availability: mock/ไม่ได้ตั้ง provider = ปิด; openrouter ต้อง cloud_opt_in
  (บังคับ 2 ชั้นตามบั๊ก #17); provider ถูกต้อง = ok + destination_label
- resolve_target_lang: auto = สลับจากอักษรต้นฉบับ (pure heuristic)
- TranslationService: เรียก provider.generate + ตัด quote ครอบ + bound ความยาว
- UI: gate ไม่ผ่าน + ผู้ใช้ติ๊กเปิด → ปลดติ๊กอัตโนมัติ; export .md มีทั้งต้นฉบับ+คำแปล
"""
from __future__ import annotations

import pytest

from app.core.config import AppConfig, ProviderConfig
from app.translation.service import (
    TranslationService,
    resolve_target_lang,
    translation_availability,
    translation_messages,
)


@pytest.fixture
def qapp():
    from PySide6 import QtWidgets

    app = QtWidgets.QApplication.instance()
    created = app is None
    app = app or QtWidgets.QApplication([])
    yield app
    if created:
        app.processEvents()


def _cfg(provider_id: str = "openwebui", **kw) -> AppConfig:
    cfg = AppConfig()
    cfg.provider = ProviderConfig(
        provider_id=provider_id,
        base_url=kw.pop("base_url", "https://ai.example.local"),
        model_id=kw.pop("model_id", "m1"),
        **kw,
    )
    return cfg


# ---------------------------------------------------------------- gate
def test_gate_blocks_unset_and_mock_provider():
    cfg = AppConfig()
    cfg.provider = ProviderConfig(provider_id="")
    ok, reason, dest = translation_availability(cfg)
    assert not ok and "Settings" in reason and dest == ""

    cfg2 = _cfg("mock")
    ok2, reason2, _ = translation_availability(cfg2)
    assert not ok2 and "Settings" in reason2


def test_gate_openrouter_requires_explicit_opt_in():
    """บั๊ก #17 pattern: enforce 2 ชั้น — config level ต้องจับก่อนถึง provider."""
    cfg = _cfg("openrouter")  # cloud_opt_in=False (default)
    ok, reason, _ = translation_availability(cfg)
    assert not ok and "opt-in" in reason

    cfg.provider.cloud_opt_in = True
    ok2, _, dest2 = translation_availability(cfg)
    assert ok2 and dest2 == "openrouter @ https://ai.example.local"


def test_gate_ok_for_configured_local_provider():
    cfg = _cfg("openwebui")
    ok, reason, dest = translation_availability(cfg)
    assert ok and reason == "" and "openwebui @" in dest

    # base_url HTTP โดยไม่มี allow_insecure_http -> validate_for_use ล้ม = gate ปิด
    cfg2 = _cfg("openwebui", base_url="http://ai.local")
    ok2, reason2, _ = translation_availability(cfg2)
    assert not ok2 and "HTTP" in reason2


# ---------------------------------------------------------------- lang
def test_resolve_target_lang_auto_and_explicit():
    assert resolve_target_lang("สวัสดีครับ", "auto") == "en"      # ไทย -> อังกฤษ
    assert resolve_target_lang("Hello world", "auto") == "th"    # อังกฤษ -> ไทย
    assert resolve_target_lang("", "auto") == "th"               # ว่าง = ไม่มีไทย -> th
    assert resolve_target_lang("สวัสดี", "en") == "en"            # explicit ชนะ heuristic
    assert resolve_target_lang("Hello", "th") == "th"


# ---------------------------------------------------------------- service
def test_translation_messages_contains_text_and_target():
    msgs = translation_messages("สวัสดี", "en")
    assert msgs[0]["role"] == "system" and "ONLY the translation" in msgs[0]["content"]
    assert msgs[1]["content"] == "สวัสดี"


def test_service_trims_quotes_and_bounds_input():
    class FakeProvider:
        def __init__(self):
            self.seen = None

        async def generate(self, model, messages, *, temperature=0.2):
            self.seen = messages[1]["content"]
            return '"คำแปลตัวอย่าง"'

    import asyncio

    p = FakeProvider()
    svc = TranslationService(p, max_input_chars=10)
    out = asyncio.run(svc.translate("  ตัวอย่างยาวมากเกิน bound  ", "th"))
    assert out == "คำแปลตัวอย่าง"                 # quote ครอบถูกตัด
    assert len(p.seen) == 10                      # input ถูก bound ตาม max_input_chars


def test_service_empty_text_no_call():
    class NoCall:
        async def generate(self, *a, **k):
            raise AssertionError("ต้องไม่เรียก provider เมื่อข้อความว่าง")

    import asyncio

    assert asyncio.run(TranslationService(NoCall()).translate("   ", "en")) == ""


# ---------------------------------------------------------------- markdown
def test_markdown_includes_translation_lines():
    from app.ui.record_page import build_transcript_markdown

    segs = [(0.0, 5.0, "สวัสดี"), (5.0, 9.0, "ครับ")]
    tr = {(0.0, 5.0): "Hello"}
    md = build_transcript_markdown(segs, 9.0, tr)
    assert "**[00:00:00 → 00:00:05]** สวัสดี" in md
    assert "  - **แปล:** Hello" in md
    assert "แปล:**" in md and md.count("แปล:**") == 1  # ท่อนที่ไม่มีคำแปลไม่เพิ่มบรรทัด

    # retro-compat: ไม่ส่ง translations = เดิมทุกประการ
    md2 = build_transcript_markdown(segs, 9.0)
    assert "แปล:" not in md2


# ---------------------------------------------------------------- UI gate
def test_record_page_gate_unchecks_when_unavailable(qapp, monkeypatch):
    """gate ไม่ผ่าน + ผู้ใช้ติ๊กเปิด → ต้องถูกปลดติ๊กอัตโนมัติ (ไม่แปลเงียบๆ)."""
    from app.ui.record_page import RecordPage

    monkeypatch.setattr(RecordPage, "refresh_devices", lambda self: None)
    cfg = _cfg("")  # ไม่ได้ตั้ง provider
    cfg.provider = ProviderConfig(provider_id="")
    page = RecordPage(cfg)
    assert not page.translate_check.isChecked()
    assert "ใช้ไม่ได้" in page.translate_dest.text()

    page.translate_check.setChecked(True)  # toggled -> refresh_translation_gate
    assert not page.translate_check.isChecked()
    assert not page.translate_lang.isEnabled()


def test_record_page_gate_shows_destination(qapp, monkeypatch):
    from app.ui.record_page import RecordPage

    monkeypatch.setattr(RecordPage, "refresh_devices", lambda self: None)
    page = RecordPage(_cfg("openwebui"))
    assert "ai.example.local" in page.translate_dest.text()
    assert page.translate_lang.isEnabled()
    page.translate_check.setChecked(True)
    assert page.translate_check.isChecked()  # gate ผ่าน → ติ๊กค้างได้


def test_record_page_translation_state_snapshot(qapp, monkeypatch):
    """start_recording ต้อง snapshot สถานะแปล + ล้าง queue/คำแปลเดิม (ไม่ต้องมี thread จริง)."""
    from app.ui.record_page import RecordPage

    monkeypatch.setattr(RecordPage, "refresh_devices", lambda self: None)
    page = RecordPage(_cfg("openwebui"))
    page._run_recorder = lambda dev: None  # stub worker
    page.translate_check.setChecked(True)
    page.translate_lang.setCurrentIndex(1)  # อังกฤษ

    started = []
    monkeypatch.setattr(page._translate_queue, "put", lambda x: started.append(x))
    page.device_combo.addItem("fake", object())
    page.device_combo.setCurrentIndex(0)
    page.start_recording()

    assert page._translate_enabled is True
    assert page._translate_lang_choice == "en"
    assert page._translations == {}
    assert page.translate_check.isEnabled() is False  # ล็อกระหว่างอัด


# ---------------------------------------------------------------- Round 4.1: STT context
def test_rolling_context_joins_and_trims():
    from app.ui.record_page import rolling_context

    assert rolling_context([]) == ""
    assert rolling_context(["", "  "]) == ""
    assert rolling_context(["สวัสดี", "ครับ"]) == "สวัสดี ครับ"
    long_in = ["a" * 150, "b" * 150]
    out = rolling_context(long_in, max_chars=200)
    assert out == ("a" * 150 + " " + "b" * 150)[-200:]  # เก็บส่วนท้ายล่าสุด 200 chars


def test_transcribe_passes_initial_prompt_to_model():
    """Round 4.1: initial_prompt ต้องถูกส่งต่อให้ faster-whisper + bound 400 chars."""
    from app.transcription.whisper_engine import STTOptions, WhisperEngine

    class FakeInfo:
        language = "en"

    class FakeModel:
        def __init__(self):
            self.kwargs = None

        def transcribe(self, path, **kw):
            self.kwargs = kw
            return iter([]), FakeInfo()

    fake = FakeModel()
    eng = WhisperEngine(STTOptions())
    eng._model = fake  # ข้าม load()
    eng.transcribe("x.wav", video_id="v", duration_seconds=5.0,
                   initial_prompt="y" * 500)
    assert fake.kwargs["initial_prompt"] == "y" * 400  # bound 400
    # ไม่ส่ง prompt = ไม่มี key (พฤติกรรมเดิมของ pipeline วิดีโอ)
    eng.transcribe("x.wav", video_id="v", duration_seconds=5.0)
    assert "initial_prompt" not in fake.kwargs


# ---------------------------------------------------------------- บั๊ก #42: repeat guard
def test_repeat_guard_collapses_identical_repeats():
    from app.ui.record_page import RepeatGuard

    g = RepeatGuard()
    results = [g.accept("ใจความรัก Happy Transformation") for _ in range(5)]
    assert results == [True, False, False, False, False]


def test_repeat_guard_catches_near_duplicate_variants():
    """หลักฐาน manual check ผู้ใช้: 'ยังไม่มี' vs 'ยังมี' ต่างกัน 1-2 อักษร — ยังเป็น loop."""
    from app.ui.record_page import RepeatGuard

    g = RepeatGuard()
    assert g.accept("คำว่าคิดสรัสท์ยังไม่มีทางศัตรู") is True
    assert g.accept("คำว่าคิดสรัสท์ยังมีทางศัตรู") is False       # near-duplicate
    assert g.accept("คำว่าคิดสรัสท์ยังไม่มีทางศัตรู") is False  # exact repeat


def test_repeat_guard_allows_distinct_sentences():
    from app.ui.record_page import RepeatGuard

    g = RepeatGuard()
    assert g.accept("สวัสดีครับ วันนี้จะมาพูดเรื่องนิสัย") is True
    assert g.accept("นิสัยเป็นผลลัพธ์ของพฤติกรรมที่ซ้ำๆ") is True
    assert g.accept("พูดถึงวงจรของนิสัยกันต่อครับ") is True
    # กลับมาพูดหัวข้อเดิมแต่คนละประโยค — history=2 จับคู่เฉพาะ 2 ล่าสุด จึงไม่โดน catch
    assert g.accept("วันนี้อากาศดีมากครับ") is True


def test_repeat_guard_ignores_empty_and_punctuation():
    from app.ui.record_page import RepeatGuard

    g = RepeatGuard()
    assert g.accept("") is False
    assert g.accept("   ") is False
    assert g.accept("...") is False
    assert g.accept("มีเนื้อหา") is True  # ข้อความว่างต้องไม่ปนเปื้อน history


def test_repeat_guard_normalizes_case_space_punct():
    from app.ui.record_page import RepeatGuard

    g = RepeatGuard()
    assert g.accept("Happy Transformation!") is True
    assert g.accept("happy  transformation") is False  # ต่าง_case/เว้นวรรค/เครื่องหมาย = ของเดิม


def test_run_stt_suppresses_loop_end_to_end(qapp, monkeypatch):
    """บั๊ก #42 ระดับ flow: engine ปลอม output ประโยคเดิมทุกหน้าต่าง 5 วิ ->

    bridge emit ครั้งเดียว, คิวแปลได้ 1 ข้อความ, window แรกเริ่มจาก context ว่าง
    """
    import queue
    from types import SimpleNamespace

    from app.ui.record_page import RecordPage

    LOOP = "คำว่าคิดสรัสท์ยังไม่มีทางศัตรู"
    prompts: list[str] = []

    class FakeEngine:
        def __init__(self, opts):
            pass

        def transcribe(self, path, *, video_id, duration_seconds, initial_prompt=""):
            prompts.append(initial_prompt)
            seg = SimpleNamespace(start=0.0, end=4.0, text=LOOP)
            return SimpleNamespace(segments=[seg])

    monkeypatch.setattr("app.transcription.whisper_engine.WhisperEngine", FakeEngine)
    monkeypatch.setattr(RecordPage, "refresh_devices", lambda self: None)
    page = RecordPage(_cfg("openwebui"))
    page._translate_enabled = True

    emitted: list[str] = []
    page._bridge.segment.connect(lambda s, e, t: emitted.append(t))

    q: queue.Queue = queue.Queue()
    for i in range(5):
        q.put(SimpleNamespace(wav_path="x.wav", offset_seconds=i * 5.0))
    q.put(None)
    page._run_stt(q)

    assert emitted == [LOOP]                 # 5 หน้าต่างข้อความเดิม -> emit ครั้งเดียว
    assert prompts[0] == ""                  # window แรกไม่มี context
    items = list(page._translate_queue.queue)
    assert items == [(0.0, 4.0, LOOP), None]  # คิวแปล 1 ข้อความ + sentinel ปิดงาน
