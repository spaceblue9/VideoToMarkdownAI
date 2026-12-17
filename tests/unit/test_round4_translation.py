"""Round 4: realtime translation (Record page) — privacy gate + service + UI.

กติกาที่ล็อกในเทสต์:
- translation_availability: mock/ไม่ได้ตั้ง provider = ปิด; openrouter ต้อง cloud_opt_in
  (บังคับ 2 ชั้นตามบั๊ก #17); provider ถูกต้อง = ok + destination_label
- resolve_target_lang: auto = สลับจากอักษรต้นฉบับ (pure heuristic)
- TranslationService: เรียก provider.generate + ตัด quote ครอบ + bound ความยาว
- UI: gate ไม่ผ่าน + ผู้ใช้ติ๊กเปิด → ปลดติ๊กอัตโนมัติ; export .md มีทั้งต้นฉบับ+คำแปล

บั๊ก #42: RepeatGuard ตัด hallucination loop + flow ระดับ _run_stt
บั๊ก #43: SegmentGate (confidence/script) + language lock + translation retry
         (transient retry ต่อท่อน, TLS guidance, sidecar schema คงที่)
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


# ---------------------------------------------------------------- บั๊ก #43: STT gate
def test_foreign_ratio_and_script_of():
    """bug #43: จดจำสคริปต์หลัก + อัตราส่วนสคริปต์แปลก (pure)."""
    from app.ui.record_page import foreign_ratio, script_of

    assert script_of("ก") == "thai"
    assert script_of("A") == "latin" and script_of("é") == "latin"
    assert script_of("西") == "han" and script_of("あ") == "kana"  # guard:allow-cjk
    assert script_of("한") == "hangul" and script_of("б") == "cyrillic"  # guard:allow-cjk
    assert script_of("1") is None and script_of(" ") is None

    assert foreign_ratio("西瓜", {"thai", "latin"}) == 1.0     # จีนล้วน = แปลกทั้งท่อน  # guard:allow-cjk
    assert foreign_ratio("สวัสดีครับ", {"thai", "latin"}) == 0.0
    assert foreign_ratio("", {"thai"}) == 0.0                  # ไม่มีอักษร = ไม่ตัด
    # ไทยปนคำอังกฤษ (use case จริง: "ทำงานrelatedทีม") — ทั้งสองสคริปต์อยู่ใน
    # เซตที่คาดหวังของภาษา -> ไม่แปลก (0.0); ถ้าคาดหวัง latin ล้วน ไทยจะแปลก 1.0
    assert foreign_ratio("ทำงานrelatedทีม", {"thai", "latin"}) == 0.0
    assert foreign_ratio("สวัสดี", {"latin"}) == 1.0


def test_segment_gate_confidence_drops_unclear():
    """bug #43: ท่อนเพลง/ไม่ชัด (no_speech สูง หรือ logprob ต่ำ) ถูกตัด + นับสถิติ."""
    from app.ui.record_page import SegmentGate

    g = SegmentGate()
    assert g.keep("สวัสดีครับ วันนี้จะมาพูดเรื่องนิสัย", -0.4, 0.05) is True
    assert g.keep("西瓜", -0.4, 0.90) is False          # no_speech สูง =เพลง/เงียบ  # guard:allow-cjk
    assert g.keep("太靠北了", -2.5, 0.10) is False        # logprob ต่ำ = ไม่มั่นใจ  # guard:allow-cjk
    assert g.dropped_unclear == 2
    # stats None (engine ปลอม/เทสต์) -> ข้าม confidence gate ไม่ตัด
    assert g.keep("ข้อความทดสอบ", None, None) is True
    assert g.dropped_unclear == 2


def test_segment_gate_script_gate_drops_foreign():
    """bug #43: ล็อก th แล้วท่อนจีน/ญี่ปุ่น/เกาหลีส่วนใหญ่ -> ตัด; ไทยปนอังกฤษ -> เก็บ."""
    from app.ui.record_page import SegmentGate

    g_th = SegmentGate("th")
    assert g_th.keep("感叹那是好") is False                 # จีนล้วน (หลักฐาน screenshot)  # guard:allow-cjk
    assert g_th.keep("西瓜") is False  # guard:allow-cjk
    assert g_th.keep(" 현재 팀 미팅이 있었습니다") is False     # เกาหลี  # guard:allow-cjk
    assert g_th.keep("ปัจจุบันทำงานrelatedทีมที่บริษัท SCB") is True  # ไทยปนอังกฤษ
    assert g_th.dropped_foreign == 3

    # ยังไม่ล็อกภาษา (auto รอหน้าต่างแรก) -> script gate ไม่ได้ทำงาน
    g_auto = SegmentGate()
    assert g_auto.keep("感叹那是好") is True  # guard:allow-cjk

    g_en = SegmentGate("en")
    assert g_en.keep("这是中文内容") is False  # guard:allow-cjk
    assert g_en.keep("Hello world this is english") is True


def test_segment_gate_language_lock():
    """bug #43/#46: consensus lock — หน้าต่างเดียวไม่ล็อก (โดยเฉพาะ prob ต่ำจากเพลง),
    2 หน้าต่างตรงกันจึงล็อก; หน้าต่างเพลง detect กระจายไม่ล็อก; ล็อกแล้วไม่เปลี่ยน."""
    from types import SimpleNamespace

    from app.ui.record_page import SegmentGate

    speech = [SimpleNamespace(avg_logprob=-0.4, no_speech_prob=0.05)]
    music = [SimpleNamespace(avg_logprob=-2.5, no_speech_prob=0.90)]

    g = SegmentGate()  # auto
    # หลักฐานไฟล์จริง 2026-12-17: หน้าต่างแรกของเพลง detect 'es' 0.27
    # (segment ผ่าน confidence gate) — prob < floor ต้องไม่โหวต ไม่ล็อก
    bad_hallucination = [SimpleNamespace(avg_logprob=-1.13, no_speech_prob=0.56)]
    assert g.observe_language("es", bad_hallucination, 0.27) is False
    assert g.locked_language == ""
    assert g.observe_language("zh", music, 0.20) is False       # prob ต่ำ = ไม่โหวต
    assert g.locked_language == ""
    # เสียงจริง th สอดคล้องกัน: คะแนน 1 ยังไม่ล็อก, คะแนน 2 = ล็อก
    assert g.observe_language("th", speech, 0.90) is False
    assert g.locked_language == ""
    assert g.observe_language("th", speech, 0.94) is True
    assert g.locked_language == "th" and g.lock_source == "auto"
    assert g.observe_language("en", speech, 0.80) is False      # ล็อกแล้ว — ไม่เปลี่ยน
    assert g.locked_language == "th"

    # detect กระจาย (เพลง Hallucinate หลายภาษา) = ไม่มีภาษาใดครบ consensus
    g2 = SegmentGate()
    assert g2.observe_language("en", speech, 0.60) is False
    assert g2.observe_language("ko", speech, 0.55) is False
    assert g2.observe_language("jw", speech, 0.52) is False
    assert g2.observe_language("id", speech, 0.51) is False
    assert g2.locked_language == ""

    g_cfg = SegmentGate("th")  # ผู้ใช้ระบุภาษาไว้ = ล็อกตั้งแต่ต้น ไม่ถูกทับ
    assert g_cfg.observe_language("en", speech, 0.80) is False
    assert g_cfg.locked_language == "th" and g_cfg.lock_source == "config"


def test_gate_info_text():
    """bug #43/#46: บรรทัดสถานะ GUI — progress ระหว่างนับคะแนน consensus,
    ภาษาที่ล็อก (auto/config) + จำนวนที่ตัด."""
    from types import SimpleNamespace

    from app.ui.record_page import SegmentGate, gate_info_text

    speech = [SimpleNamespace(avg_logprob=-0.4, no_speech_prob=0.05)]
    g = SegmentGate()
    assert "กำลังระบุภาษา" in gate_info_text(g)

    # bug #46 B: หน้าต่างแรก = คะแนน 1 ยังไม่ล็อก — แสดง progress
    g.observe_language("th", speech)
    assert "กำลังยืนยันภาษา th (1/2)" in gate_info_text(g)
    # หน้าต่างที่ 2 = consensus -> ล็อก
    g.observe_language("th", speech)
    assert "ภาษา: th (ล็อกทั้งเซสชัน)" in gate_info_text(g)

    g.keep("感叹那是好", -0.4, 0.05)   # foreign  # guard:allow-cjk
    g.keep("西瓜", -0.4, 0.90)         # unclear  # guard:allow-cjk
    txt = gate_info_text(g)
    assert "ตัดท่อนที่ไม่ควรแสดง 2" in txt
    assert "ไม่ชัด/เพลง 1" in txt and "สคริปต์แปลก 1" in txt

    assert "ล็อกตามการตั้งค่า" in gate_info_text(SegmentGate("th"))


def test_engine_carries_confidence_stats_but_schema_stays_v1():
    """bug #43: engine ส่ง stats ต่อให้ Segment + sidecar schema v1 ห้ามเปลี่ยน."""
    from app.transcription.whisper_engine import STTOptions, WhisperEngine

    class FakeInfo:
        language = "th"

    class FakeSeg:
        start = 0.0
        end = 4.0
        text = "สวัสดี"
        avg_logprob = -0.42
        no_speech_prob = 0.03

    class FakeModel:
        def transcribe(self, path, **kw):
            return iter([FakeSeg()]), FakeInfo()

    eng = WhisperEngine(STTOptions())
    eng._model = FakeModel()  # ข้าม load()
    t = eng.transcribe("x.wav", video_id="v", duration_seconds=5.0)
    s = t.segments[0]
    assert s.avg_logprob == -0.42 and s.no_speech_prob == 0.03
    # schema คงที่: fields ใหม่ไม่ถูก serialize (consumer เดิมไม่กระทบ)
    d = t.to_dict()
    assert "avg_logprob" not in d["segments"][0]
    assert "no_speech_prob" not in d["segments"][0]


def test_repeated_unit_pure():
    """bug #44: ข้อความ = หน่วยเดิมซ้ำ >= 2 ครั้งติดกัน (hallucination แบบเพลง)."""
    from app.ui.record_page import repeated_unit

    assert repeated_unit("ขอบคุณค่ะ ขอบคุณค่ะ") is True
    assert repeated_unit("ขอบคุณค่ะ ขอบคุณค่ะ ขอบคุณค่ะ") is True
    assert repeated_unit("ขอบคุณค่ะ ขอบคุณ") is False          # หน่วยไม่ครบรอบ
    assert repeated_unit("ขอบคุณค่ะ วันนี้จะมาพูดเรื่องนิสัย") is False
    assert repeated_unit("สวัสดีครับ") is False                # ซ้ำตัวเอง 1 รอบ (< 2)
    assert repeated_unit("") is False
    assert repeated_unit("abcabc") is True                    # latin ก็จับได้
    assert repeated_unit("ahaha") is False                    # หน่วยสั้นกว่า min_unit 3


def test_segment_gate_drops_repetitive():
    """bug #44 A: exact-unit ซ้ำ + compression_ratio สูง -> ตัด + นับ dropped_repetitive."""
    from app.ui.record_page import SegmentGate

    g = SegmentGate("th")
    assert g.keep("ขอบคุณค่ะ ขอบคุณค่ะ", -0.3, 0.1, 1.1) is False
    assert g.dropped_repetitive == 1
    # gzip ratio เกิน 2.6 (จูนจาก probe: ของจริงสูงสุด 2.39) -> ตัด
    assert g.keep("ขอบคุณค่ะ ผมจะพูดเรื่องนี้ให้ฟังครับ", -0.3, 0.1, 3.1) is False
    assert g.dropped_repetitive == 2
    # ratio ในช่วงของบรรยายจริง (2.33-2.39 ตาม probe) -> ไม่ถูกตัดเพราะ ratio
    assert g.keep("จุดที่น่าสนใจมาก ๆ และเป็นหัวใจของกระบวนการนี้เลย", -0.12, 0.34, 2.39) is True
    # ratio ปกติ + ไม่ใช่ unit ซ้ำ -> เก็บ (stats compression = None ก็ข้าม gate)
    assert g.keep("นิสัยเป็นผลลัพธ์ของพฤติกรรมที่ซ้ำๆ", -0.3, 0.1, 1.8) is True
    assert g.keep("ข้อความปกติทดสอบ", -0.3, 0.1, None) is True
    assert g.dropped_repetitive == 2


def test_repeat_guard_080_catches_chained_hallucination():
    """bug #44 B: chain 'ขอบคุณค่ะ' ข้ามหน้าต่าง — containment rule (ratio ~0.67
    escape threshold) + threshold 0.80 จับ near-duplicate; ประโยคใหม่ยังผ่าน."""
    from app.ui.record_page import RepeatGuard

    g = RepeatGuard()
    assert g.accept("ขอบคุณค่ะ") is True                       # ครั้งแรกแสดง
    assert g.accept("ขอบคุณค่ะ ขอบคุณค่ะ") is False            # containment: เดิมครบในใหม่
    assert g.accept("ขอบคุณค่ะ ขอบคุณค่ะ ขอบคุณค่ะ") is False   # chain โตต่อ
    # ประโยคใหม่/หัวข้อใหม่ยังผ่าน
    assert g.accept("บทต่อไปเราจะพูดถึงการออกแบบระบบ") is True
    # phrase เดิมสั้นกว่า _MIN_CONTAIN_LEN (8) — ไม่ trigger containment
    # (กันตัดประโยคยาวที่บังเอิญมีคำสั้นๆ เดิมเป็น subsequence)
    g2 = RepeatGuard()
    assert g2.accept("นิสัย") is True
    assert g2.accept("นิสัยเป็นผลลัพธ์ของพฤติกรรมที่ซ้ำๆ") is True
    # exact repeat ยังตัดเหมือนเดิม (covered by ratio)
    g3 = RepeatGuard()
    assert g3.accept("ระบบวางแผนงานที่ดีต้องเริ่มจากเป้าหมายที่ชัดเจน") is True
    assert g3.accept("ระบบวางแผนงานที่ดีต้องเริ่มจากเป้าหมายที่ชัดเจน") is False


def test_segment_gate_strict_script_th_en():
    """bug #44 C: ล็อก th/en แล้วอักษรสคริปต์แปลก 1 ตัวก็ตัด (เดิมต้อง > 50%)."""
    from app.ui.record_page import SegmentGate

    g_th = SegmentGate("th")
    assert g_th.keep("пыแบบนั้นแบบนั้น") is False               # ไซริลลิกปน (evidence จริง)  # guard:allow-cjk
    assert g_th.keep("สวัสดี пы") is False  # guard:allow-cjk
    assert g_th.keep("ปัจจุบันทำงานrelatedทีม SCB 2024") is True  # ไทย+latin ปกติ
    assert g_th.dropped_foreign == 2

    g_en = SegmentGate("en")
    assert g_en.keep("Hello world 这是") is False              # จีนปนภาษาอังกฤษ  # guard:allow-cjk
    assert g_en.keep("Hello world 2024") is True

    # ยังไม่ล็อกภาษา -> strict gate ไม่ทำงาน (ratio gate เดิมใช้แทน)
    g_auto = SegmentGate()
    assert g_auto.keep("สวัสดี пы") is True  # guard:allow-cjk


def test_engine_carries_compression_ratio_but_schema_stays_v1():
    """bug #44: engine ส่ง compression_ratio ต่อให้ Segment + schema v1 คงที่."""
    from app.transcription.whisper_engine import STTOptions, WhisperEngine

    class FakeInfo:
        language = "th"

    class FakeSeg:
        start = 0.0
        end = 4.0
        text = "สวัสดี"
        avg_logprob = -0.42
        no_speech_prob = 0.03
        compression_ratio = 1.23

    class FakeModel:
        def transcribe(self, path, **kw):
            return iter([FakeSeg()]), FakeInfo()

    eng = WhisperEngine(STTOptions())
    eng._model = FakeModel()  # ข้าม load()
    t = eng.transcribe("x.wav", video_id="v", duration_seconds=5.0)
    s = t.segments[0]
    assert s.compression_ratio == 1.23
    d = t.to_dict()
    assert "compression_ratio" not in d["segments"][0]


def test_transcript_carries_language_probability():
    """bug #46 A: engine ส่ง info.language_probability ต่อให้ Transcript ให้
    gate ฝั่ง Record ใช้ตัดสินใจล็อกภาษา (เดิม engine ทิ้งค่านี้ = gate ไม่เห็น
    ว่า detect มั่นใจแค่ไหน); schema sidecar v1 คงที่ (ไม่ serialize)."""
    from app.transcription.whisper_engine import STTOptions, WhisperEngine

    class FakeInfo:
        language = "es"
        language_probability = 0.27

    class FakeSeg:
        start = 0.0
        end = 4.0
        text = "Hola"
        avg_logprob = -1.13
        no_speech_prob = 0.56

    class FakeModel:
        def transcribe(self, path, **kw):
            return iter([FakeSeg()]), FakeInfo()

    eng = WhisperEngine(STTOptions())
    eng._model = FakeModel()
    t = eng.transcribe("x.wav", video_id="v", duration_seconds=5.0)
    assert t.language == "es" and t.language_probability == 0.27
    assert "language_probability" not in t.to_dict()   # schema v1 คงที่

    # info ที่ไม่มีฟิลด์ (fake เก่า/engine อื่น) -> None (gate นับคะแนนแบบเดิม)
    class FakeInfoNoProb:
        language = "th"

    class FakeModelNoProb:
        def transcribe(self, path, **kw):
            return iter([]), FakeInfoNoProb()

    eng2 = WhisperEngine(STTOptions())
    eng2._model = FakeModelNoProb()
    t2 = eng2.transcribe("x.wav", video_id="v", duration_seconds=5.0)
    assert t2.language_probability is None


def test_pick_language_vote_rules():
    """bug #46 C: เกณฑ์ชนะของเสียงโหวตหลาย slice (ค่าจูนจาก probe ไฟล์ปัญหา
    2026-12-17) — ข้ามเสียงข้างมาก/เสียงเดี่ยวแรง/ไม่ผ่านเกณฑ์."""
    from app.transcription.whisper_engine import pick_language_vote

    # ไม่มีโหวต -> ปล่อย auto
    assert pick_language_vote([]) == ""
    assert pick_language_vote([("", 0.9)]) == ""        # lang ว่าง = abstain

    # เสียงข้างมาก: th 2 คะแนน + prob สูงสุด >= 0.50 -> ชนะ
    assert pick_language_vote([("th", 0.90), ("te", 0.23), ("th", 0.66)]) == "th"

    # th 2 คะแนนแต่ prob สูงสุดต่ำกว่า 0.50 -> ไม่มั่นใจ
    assert pick_language_vote([("th", 0.42), ("th", 0.45)]) == ""

    # เสียงเดี่ยวแรง: เดียวแต่ prob >= 0.75 -> ชนะ แม้คะแนนน้อย
    # (slice พูดจริงชนะ slice เพลงที่โหวตกระจาย — เคสไฟล์จริง: th 0.85-0.90 ท้ายไฟล์)
    assert pick_language_vote([("es", 0.27), ("ko", 0.30), ("th", 0.85)]) == "th"

    # กระจายไม่มีผู้ชนะ (hallucination เพลง): ทุกภาษา < 0.50 + คะแนน 1
    assert pick_language_vote([("es", 0.27), ("ko", 0.30),
                               ("jw", 0.33), ("te", 0.23)]) == ""

    # เสมอกันแต่มีเสียงเดี่ยวแรง -> เดี่ยวแรงชนะ
    assert pick_language_vote([("en", 0.40), ("ko", 0.40), ("th", 0.80)]) == "th"


def test_detect_language_votes_slices_and_abstains(monkeypatch):
    """bug #46 C: decode ครั้งเดียว + detect หลาย slice; slice exception =
    abstain; ไฟล์สั้นเกิน 10 วิ / อ่านไฟล์ไม่ได้ = [] (caller fallback auto)."""
    import faster_whisper
    import numpy as np

    from app.transcription.whisper_engine import STTOptions, WhisperEngine

    class FakeDetectModel:
        def __init__(self, results):
            self.results = list(results)   # (lang, prob) หรือ Exception
            self.calls = 0

        def detect_language(self, audio, vad_filter):
            self.calls += 1
            r = self.results.pop(0)
            if isinstance(r, Exception):
                raise r
            lang, prob = r
            return lang, prob, {lang: prob}

    def run_engine(results, seconds):
        eng = WhisperEngine(STTOptions())
        model = FakeDetectModel(results)
        eng._model = model
        audio = np.zeros(int(seconds * 16000), dtype=np.float32)
        monkeypatch.setattr(faster_whisper, "decode_audio",
                            lambda path, sampling_rate=16000: audio)
        votes = eng.detect_language_votes("x.wav")
        return votes, model

    # ไฟล์ 120 วิ = 4 slice ต่างตำแหน่ง -> 4 โหวต
    votes, model = run_engine([("th", 0.90), ("th", 0.85), ("te", 0.30),
                               ("th", 0.88)], 120)
    assert model.calls == 4
    assert votes == [("th", 0.90), ("th", 0.85), ("te", 0.30), ("th", 0.88)]

    # slice ที่ detect ล้มเหลว (VAD ไม่เจอเสียง/ไฟล์เสีย) = ข้าม เงียบๆ
    votes, model = run_engine([("th", 0.90), RuntimeError("vad fail"),
                               ("th", 0.88), ("te", 0.25)], 120)
    assert model.calls == 4
    assert votes == [("th", 0.90), ("th", 0.88), ("te", 0.25)]   # slice ล้มเหลวหายไป

    # ไฟล์ 5 วิ (< 10 วิขั้นต่ำ) -> ไม่โหวต
    votes, model = run_engine([("th", 0.90)], 5)
    assert votes == [] and model.calls == 0

    # decode_audio ล้มเหลว -> []
    def broken_decode(path, sampling_rate=16000):
        raise OSError("corrupt wav")

    eng = WhisperEngine(STTOptions())
    eng._model = FakeDetectModel([])
    monkeypatch.setattr(faster_whisper, "decode_audio", broken_decode)
    assert eng.detect_language_votes("x.wav") == []


def test_detect_language_votes_real_decode_audio_signature(monkeypatch):
    """bug #46 regression: decode_audio ของ faster-whisper คืน ndarray เดียว
    (ไม่ใช่ tuple (audio, sr)) — โค้ดจริง unpack ผิดจะ exception ถูกกลืนเป็น []
    ทุกครั้ง (จับได้โดย probe บนไฟล์จริง 2026-12-17)"""
    import faster_whisper
    import numpy as np

    from app.transcription.whisper_engine import STTOptions, WhisperEngine

    class LangModel:
        def detect_language(self, audio, vad_filter):
            return "th", 0.9, {"th": 0.9}

    calls = []

    def ndarray_decode(path, sampling_rate=16000):
        calls.append(sampling_rate)
        return np.zeros(sampling_rate * 60, dtype=np.float32)  # ndarray เดียว

    monkeypatch.setattr(faster_whisper, "decode_audio", ndarray_decode)
    eng = WhisperEngine(STTOptions())
    eng._model = LangModel()
    votes = eng.detect_language_votes("x.wav")
    assert calls == [16000]
    assert votes and all(lang == "th" for lang, _ in votes)   # ไม่ abstain เงียบๆ


def test_gate_info_text_counts_repetitive():
    """bug #44: แถวสถานะ GUI นับจำนวนที่ตัดเพราะความซ้ำ."""
    from app.ui.record_page import SegmentGate, gate_info_text

    g = SegmentGate("th")
    g.keep("ขอบคุณค่ะ ขอบคุณค่ะ", -0.3, 0.1, 1.1)   # exact unit  # ซ้ำ
    g.keep("ข้อความยาวมาก ซ้ำซ้อนแบบ gzip สูง", -0.3, 0.1, 3.5)  # ratio  # ซ้ำ
    txt = gate_info_text(g)
    assert "ซ้ำ 2" in txt


def test_run_stt_gate_locks_language_and_drops_garbage(qapp, monkeypatch):
    """bug #43/#46 ระดับ flow: หน้าต่าง thพูด 2 หน้าต่าง (consensus) -> ล็อก th
    + ดันเข้า engine; หน้าต่างจีน(logprob ปกติแต่สคริปต์แปลก) + ไม่ชัด -> ตัด;
    หน้าต่างไทย -> เก็บ. RepeatGuard ไม่ interfere."""
    import queue
    from types import SimpleNamespace

    from app.ui.record_page import RecordPage

    windows = [
        ("th", 0.90, [SimpleNamespace(start=0.0, end=4.0,
                                      text="สวัสดีครับ วันนี้จะมาพูดเรื่องนิสัย",
                                      avg_logprob=-0.4, no_speech_prob=0.05)]),
        ("th", 0.88, [SimpleNamespace(start=0.0, end=4.0,
                                      text="นิสัยเป็นผลลัพธ์ของพฤติกรรมที่ซ้ำๆ",
                                      avg_logprob=-0.3, no_speech_prob=0.04)]),
        ("zh", None, [SimpleNamespace(start=0.0, end=2.0, text="感叹那是好",  # guard:allow-cjk
                                      avg_logprob=-0.4, no_speech_prob=0.05),
                      SimpleNamespace(start=2.5, end=4.0, text="西瓜",  # guard:allow-cjk
                                      avg_logprob=-2.5, no_speech_prob=0.9)]),
        ("th", None, [SimpleNamespace(start=0.0, end=4.0,
                                      text="ขอบคุณที่รับฟังกันจนจบนะครับ",
                                      avg_logprob=-0.3, no_speech_prob=0.04)]),
    ]
    engines: list = []

    class FakeEngine:
        def __init__(self, opts):
            self.options = opts  # ชื่อเดียวกับ WhisperEngine options จริง — _run_stt ดัน lock เข้าที่นี่
            self.calls = 0
            engines.append(self)

        def transcribe(self, path, *, video_id, duration_seconds, initial_prompt=""):
            lang, prob, segs = windows[self.calls]
            self.calls += 1
            return SimpleNamespace(language=lang, language_probability=prob,
                                   segments=segs)

    monkeypatch.setattr("app.transcription.whisper_engine.WhisperEngine", FakeEngine)
    monkeypatch.setattr(RecordPage, "refresh_devices", lambda self: None)
    cfg = _cfg("openwebui")
    cfg.stt_language = ""  # auto
    page = RecordPage(cfg)
    page._translate_enabled = True

    emitted: list[str] = []
    infos: list[str] = []
    page._bridge.segment.connect(lambda s, e, t: emitted.append(t))
    page._bridge.stt_info.connect(infos.append)

    q: queue.Queue = queue.Queue()
    for i in range(4):
        q.put(SimpleNamespace(wav_path="x.wav", offset_seconds=i * 5.0))
    q.put(None)
    page._run_stt(q)

    assert emitted == ["สวัสดีครับ วันนี้จะมาพูดเรื่องนิสัย",
                       "นิสัยเป็นผลลัพธ์ของพฤติกรรมที่ซ้ำๆ",
                       "ขอบคุณที่รับฟังกันจนจบนะครับ"]
    assert len(engines) == 1 and engines[0].calls == 4
    # consensus: หน้าต่าง th แรกยังไม่ได้ล็อก — หน้าต่างที่ 2 จึงล็อก + ดันเข้า engine
    assert engines[0].options.language == "th"
    assert any("กำลังยืนยันภาษา th" in i for i in infos)     # ระหว่างนับคะแนน
    assert any("ภาษา: th" in i for i in infos)               # หลังล็อก


def test_run_stt_music_hallucination_does_not_lock_wrong_language(qapp, monkeypatch):
    """bug #46 ระดับ flow (หลักฐานไฟล์จริง record_20261217_082809.wav):
    หน้าต่างเพลงแรก hallucinate 'es' ที่ prob 0.27 + 'te' 0.23 กระจาย -> ไม่ล็อก;
    เสียงไทยจริง 2 หน้าต่าง (0.90/0.94) -> consensus ล็อก th."""
    import queue
    from types import SimpleNamespace

    from app.ui.record_page import RecordPage

    speech = [SimpleNamespace(start=0.0, end=4.0,
                              text="ใครกันอยู่ รู้ไหมครับว่าเสียงนี้คืออะไร",
                              avg_logprob=-0.5, no_speech_prob=0.30)]
    music = [SimpleNamespace(start=0.0, end=4.0,
                             text="Hola bienvenidos al programa",   # hallucination
                             avg_logprob=-1.13, no_speech_prob=0.56)]
    windows = [
        ("es", 0.27, music),      # หน้าต่าง 0-5 วิของไฟล์จริง — ตัวการ bug #46
        ("es", 0.29, music),
        ("te", 0.23, music),      # detect กระจายของเพลง — ไม่มีภาษาใดสะสมคะแนน
        ("th", 0.90, speech),     # เสียงพูดจริงเริ่ม ~15 วิ
        ("th", 0.94, speech),
    ]
    engines: list = []

    class FakeEngine:
        def __init__(self, opts):
            self.options = opts
            self.calls = 0
            engines.append(self)

        def transcribe(self, path, *, video_id, duration_seconds, initial_prompt=""):
            lang, prob, segs = windows[self.calls]
            self.calls += 1
            return SimpleNamespace(language=lang, language_probability=prob,
                                   segments=segs)

    monkeypatch.setattr("app.transcription.whisper_engine.WhisperEngine", FakeEngine)
    monkeypatch.setattr(RecordPage, "refresh_devices", lambda self: None)
    cfg = _cfg("openwebui")
    cfg.stt_language = ""
    page = RecordPage(cfg)
    page._translate_enabled = False

    infos: list[str] = []
    page._bridge.stt_info.connect(infos.append)
    q: queue.Queue = queue.Queue()
    for i in range(5):
        q.put(SimpleNamespace(wav_path="x.wav", offset_seconds=i * 5.0))
    q.put(None)
    page._run_stt(q)

    # ภาษาสุดท้ายที่ต้องล็อก = th (ไม่ใช่ es/te จากเพลง)
    assert engines[0].options.language == "th"
    assert any("ภาษา: th" in i for i in infos)
    assert not any("(es)" in i or "(te)" in i for i in infos)
    assert page._locked_language == "th"


# ---------------------------------------------------------------- บั๊ก #43: translation retry
def _make_translation_page(qapp, monkeypatch, service_cls, captured: list):
    """RecordPage สำหรับทดสอบ _run_translation: provider ปลอม + sleep=0 + จับ instance."""
    from app.ui.record_page import RecordPage

    monkeypatch.setattr(RecordPage, "refresh_devices", lambda self: None)
    monkeypatch.setattr("app.providers.manager.create_provider", lambda prov: object())

    class Capturing(service_cls):
        def __init__(self, provider):
            super().__init__(provider)
            captured.append(self)

    monkeypatch.setattr("app.translation.service.TranslationService", Capturing)
    monkeypatch.setattr("app.translation.service.TRANSIENT_RETRY_DELAYS", (0.0, 0.0))
    return RecordPage(_cfg("openwebui"))


def test_is_transient_translation_error_classification():
    """bug #43: transient = network/TLS/timeout/429/5xx; auth/config/format = หยุดทันที."""
    import httpx

    from app.core.errors import (
        ProviderAuthError,
        ProviderConfigError,
        ProviderRateLimited,
        ProviderServerError,
        ProviderTimeout,
        ProviderUnreachable,
        ResponseFormatError,
    )
    from app.translation.service import is_transient_translation_error

    assert is_transient_translation_error(ProviderTimeout("t"))
    assert is_transient_translation_error(ProviderUnreachable("u"))
    assert is_transient_translation_error(ProviderRateLimited("429"))
    assert is_transient_translation_error(ProviderServerError("500"))
    assert is_transient_translation_error(httpx.ConnectError("c"))  # TLS/raw network = transient
    assert not is_transient_translation_error(ProviderAuthError("HTTP 401"))
    assert not is_transient_translation_error(ProviderConfigError("cfg"))
    assert not is_transient_translation_error(ResponseFormatError("fmt"))
    assert not is_transient_translation_error(ValueError("v"))


def test_describe_translation_error_tls_guidance():
    """bug #43: TLS error ต้องมีคำชี้แนะ CA bundle (incident 2026-12-15)."""
    from app.core.errors import ProviderAuthError, ProviderUnreachable
    from app.translation.service import describe_translation_error

    ssl_exc = ProviderUnreachable(
        "[SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: "
        "unable to get local issuer certificate (_ssl.c:1028)")
    msg = describe_translation_error(ssl_exc)
    assert "CERTIFICATE_VERIFY_FAILED" in msg
    assert "CA bundle" in msg and "Test Connection" in msg

    auth_msg = describe_translation_error(ProviderAuthError("HTTP 401"))
    assert "API key" in auth_msg          # ใช้ user_message_th จาก taxonomy
    assert "CA bundle" not in auth_msg    # ไม่ใช่ TLS -> ไม่ต้องแนะนำ CA

    assert describe_translation_error(ValueError("boom")) == "boom"  # raw = ตามเดิม


def test_translation_worker_retries_transient_then_succeeds(qapp, monkeypatch):
    """bug #43: ท่อนที่ล้มจาก transient ถูก retry (provider timeout 2 ครั้ง) แล้วสำเร็จ."""
    from app.core.errors import ProviderTimeout

    class Flaky:
        def __init__(self, provider):
            self.calls = 0

        async def translate(self, text, target):
            self.calls += 1
            if self.calls <= 2:
                raise ProviderTimeout("timeout ชั่วคราว")
            return f"ok:{text}"

    captured: list = []
    page = _make_translation_page(qapp, monkeypatch, Flaky, captured)
    ok: list[str] = []
    errs: list[str] = []
    page._bridge.translation.connect(lambda s, e, t: ok.append(t))
    page._bridge.translation_error.connect(errs.append)
    page._translate_queue.put((0.0, 4.0, "ท่อนที่หนึ่ง"))
    page._translate_queue.put((5.0, 9.0, "ท่อนที่สอง"))
    page._translate_queue.put(None)
    page._run_translation()

    assert ok == ["ok:ท่อนที่หนึ่ง", "ok:ท่อนที่สอง"]  # ท่อน 1 รอดหลัง fail 2 ครั้ง
    assert errs == []
    assert captured[0].calls == 4   # 2 fail + 1 สำเร็จ + ท่อน 2 สำเร็จทันที


def test_translation_worker_gives_up_after_consecutive_transient(qapp, monkeypatch):
    """bug #43: transient fail ติดต่อกันครบ 3 ท่อน -> หยุด + รายงานครั้งเดียว (ไม่ spam)."""
    from app.core.errors import ProviderTimeout

    class AlwaysFail:
        def __init__(self, provider):
            self.calls = 0

        async def translate(self, text, target):
            self.calls += 1
            raise ProviderTimeout("server ล่ม")

    captured: list = []
    page = _make_translation_page(qapp, monkeypatch, AlwaysFail, captured)
    errs: list[str] = []
    page._bridge.translation_error.connect(errs.append)
    for i in range(5):
        page._translate_queue.put((float(i * 5), float(i * 5 + 4), f"ท่อน{i}"))
    page._translate_queue.put(None)
    page._run_translation()

    assert len(errs) == 1                       # รายงานครั้งเดียวแล้วหยุด
    assert "timeout" in errs[0]                  # user_message_th จาก taxonomy
    assert captured[0].calls == 9                # 3 ท่อน x 3 attempts; ท่อน 4-5 ไม่ถูกเรียก


def test_translation_worker_stops_fast_on_non_transient(qapp, monkeypatch):
    """bug #43: auth/config error = หยุดทันที (ไม่เสียเวลา retry ท่อนที่แน่นอนว่าจะล้ม)."""
    from app.core.errors import ProviderAuthError

    class AuthFail:
        def __init__(self, provider):
            self.calls = 0

        async def translate(self, text, target):
            self.calls += 1
            raise ProviderAuthError("HTTP 401")

    captured: list = []
    page = _make_translation_page(qapp, monkeypatch, AuthFail, captured)
    errs: list[str] = []
    page._bridge.translation_error.connect(errs.append)
    for i in range(3):
        page._translate_queue.put((float(i * 5), float(i * 5 + 4), f"ท่อน{i}"))
    page._translate_queue.put(None)
    page._run_translation()

    assert len(errs) == 1 and "API key" in errs[0]
    assert captured[0].calls == 1   # non-transient -> ไม่ retry


# ---------------------------------------------------------------- บั๊ก #45: full pass + คำซ้ำสั้น + auto-save wav
def test_repeated_unit_catches_short_thai_repeats():
    """bug #45 B: 'ติดติดติด มันค่าย' (evidence manual check 2026-12-17) —
    normalize ตัดสระแล้วคำไทยสั้นเหลือ < min_unit หลบตรวจทั้งข้อความเดิม."""
    from app.ui.record_page import repeated_unit

    assert repeated_unit("ติดติดติด มันค่าย") is True        # หน่วยสั้นซ้ำในคำเดียว
    assert repeated_unit("ที่ ที่ ที่ ไป") is True            # คำเดิม >= 3 ครั้งในประโยค
    assert repeated_unit("co co co") is True                 # latin ก็จับได้
    # ประโยคบรรยายจริง (จาก transcript manual check) ต้องไม่โดน
    assert repeated_unit("นี่มันคุ้มค่าที่จะทำจริงหรือเปล่า") is False
    assert repeated_unit("และถ้าคำตอบคือใช่ ก็ต้องไปขอเฟรนต์") is False
    assert repeated_unit("habitats and environments") is False
    assert repeated_unit("nah nah yeah") is False             # ไม่ใช่หน่วยเดิมล้วน
    # regression #44: พฤติกรรมเดิมไม่เปลี่ยน
    assert repeated_unit("ขอบคุณค่ะ ขอบคุณค่ะ") is True
    assert repeated_unit("abcabc") is True
    assert repeated_unit("ahaha") is False


def test_segment_gate_drops_short_repeats():
    """bug #45 B ระดับ gate: ท่อนคำสั้นซ้ำถูกตัด + นับ dropped_repetitive."""
    from app.ui.record_page import SegmentGate

    g = SegmentGate("th")
    assert g.keep("ติดติดติด มันค่าย", -0.3, 0.1, 1.4) is False
    assert g.dropped_repetitive == 1
    # บรรยายจริงจากไฟล์ transcript ของผู้ใช้ -> เก็บ
    assert g.keep("นี่มันคุ้มค่าที่จะทำจริงหรือเปล่า", -0.3, 0.1, 1.4) is True
    assert g.dropped_repetitive == 1


def test_auto_save_record_wav(tmp_path):
    """bug #45 C: สำเนา .wav ไป output_dir (หรือ fallback recordings ใน appdata)."""
    from app.ui.record_page import auto_save_record_wav

    wav = tmp_path / "rec.wav"
    wav.write_bytes(b"RIFFxxxxWAVEdata....")
    out = tmp_path / "out"
    saved = auto_save_record_wav(wav, str(out), "20261217_074700")
    assert saved is not None
    assert saved == out / "record_20261217_074700.wav"       # โฟลเดอร์ถูกสร้างเอง
    assert saved.read_bytes() == b"RIFFxxxxWAVEdata...."
    # output_dir ว่าง -> fallback appdata (isolated โดย conftest)
    saved2 = auto_save_record_wav(wav, "", "stamp2")
    assert saved2 is not None and saved2.exists()
    assert "recordings" in str(saved2)
    # ไฟล์ต้นทางไม่มี -> None (ไม่ interrupt การอัด)
    assert auto_save_record_wav(tmp_path / "no.wav", str(out), "x") is None


def test_full_pass_replaces_realtime_with_gated_segments(qapp, monkeypatch):
    """bug #45 A ระดับ flow: full pass ถอดทั้งไฟล์ -> gate ตัดท่อนซ้ำ/ไม่ผ่าน ->
    payload (segments, duration, translations) ส่งเข้า bridge ครบ."""
    from pathlib import Path
    from types import SimpleNamespace

    from app.ui.record_page import RecordPage

    segs = [
        SimpleNamespace(start=0.0, end=4.0,
                        text="สวัสดีครับ วันนี้จะมาพูดเรื่องนิสัย",
                        avg_logprob=-0.4, no_speech_prob=0.05,
                        compression_ratio=1.2),
        SimpleNamespace(start=4.0, end=8.0, text="ติดติดติด มันค่าย",   # bug #45 B
                        avg_logprob=-0.3, no_speech_prob=0.1,
                        compression_ratio=1.5),
        SimpleNamespace(start=8.0, end=9.0, text="ขอบคุณค่ะ ขอบคุณค่ะ",  # bug #44
                        avg_logprob=-0.3, no_speech_prob=0.1,
                        compression_ratio=1.1),
    ]
    calls: list = []

    class FakeEngine:
        def __init__(self, opts):
            self.options = opts

        def transcribe(self, path, *, video_id, duration_seconds,
                       progress_callback=None):
            calls.append((str(path), video_id, duration_seconds))
            return SimpleNamespace(language="th", segments=segs)

    monkeypatch.setattr("app.transcription.whisper_engine.WhisperEngine", FakeEngine)
    monkeypatch.setattr(RecordPage, "refresh_devices", lambda self: None)
    page = RecordPage(_cfg("openwebui"))
    # bug #46 C: โหมด auto — full pass ไม่ต้องสืบทอด lock realtime; engine ใหม่
    # ไม่มี detect_language_votes (fake) -> vote ว่าง -> ปล่อย auto + เตือน
    # _translate_enabled = False (ค่า default): เทสต์นี้โฟกัส gate/payload;
    # เส้น translation ของ full pass ทดสอบแยกใน test_full_pass_translate_*

    results: list = []
    statuses: list[str] = []
    page._bridge.fullpass_result.connect(results.append)
    page._bridge.fullpass_status.connect(statuses.append)
    page._run_full_pass(Path("x.wav"), 9.0)

    assert len(results) == 1 and statuses                    # มีสถานะระหว่างทำ
    out_segs, dur, trans = results[0]
    assert dur == 9.0 and trans == {}                        # ไม่ได้เปิดแปล
    assert out_segs == [(0.0, 4.0, "สวัสดีครับ วันนี้จะมาพูดเรื่องนิสัย")]
    assert calls == [("x.wav", "record-full", 9.0)]          # call ทั้งไฟล์ครั้งเดียว
    assert any("Settings" in s for s in statuses)            # vote ไม่ผ่าน -> เตือน


def test_full_pass_falls_back_on_engine_error(qapp, monkeypatch):
    """bug #45 A: full pass ล้มเหลว -> emit fullpass_error (GUI คงฉบับ realtime)."""
    from pathlib import Path

    from app.ui.record_page import RecordPage

    class BrokenEngine:
        def __init__(self, opts):
            pass

        def transcribe(self, path, **kw):
            raise RuntimeError("model corrupted")

    monkeypatch.setattr("app.transcription.whisper_engine.WhisperEngine", BrokenEngine)
    monkeypatch.setattr(RecordPage, "refresh_devices", lambda self: None)
    page = RecordPage(_cfg("openwebui"))

    errs: list[str] = []
    results: list = []
    page._bridge.fullpass_error.connect(errs.append)
    page._bridge.fullpass_result.connect(results.append)
    page._run_full_pass(Path("x.wav"), 9.0)

    assert results == []
    assert len(errs) == 1 and "model corrupted" in errs[0]


def test_full_pass_auto_votes_language_from_whole_file(qapp, monkeypatch):
    """bug #46 C: โหมด auto — full pass ไม่สืบทอด lock realtime (ที่อาจมาจาก
    เพลงช่วงต้น เช่น 'es' 0.27) แต่ detect หลาย slice จากทั้งไฟล์แล้วบังคับ
    ภาษาผู้ชนะให้ engine (หลักฐาน: record_20261217_082809.wav)."""
    from pathlib import Path
    from types import SimpleNamespace

    from app.ui.record_page import RecordPage

    segs = [SimpleNamespace(start=0.0, end=4.0,
                            text="สวัสดีครับ วันนี้จะมาสรุปเนื้อหาทั้งไฟล์",
                            avg_logprob=-0.3, no_speech_prob=0.1,
                            compression_ratio=1.1)]
    seen: dict = {}

    class VoteEngine:
        def __init__(self, opts):
            self.options = opts

        def detect_language_votes(self, path):
            seen["detector_path"] = str(path)
            # ผล probe จริงของไฟล์ปัญหา: เพลงช่วงต้น -> th ท้ายไฟล์ 0.85-0.90
            return [("th", 0.90), ("th", 0.85), ("te", 0.23), ("th", 0.88)]

        def transcribe(self, path, *, video_id, duration_seconds,
                       progress_callback=None):
            seen["language_at_transcribe"] = self.options.language
            return SimpleNamespace(language="th", segments=segs)

    monkeypatch.setattr(RecordPage, "refresh_devices", lambda self: None)
    page = RecordPage(_cfg("openwebui"))
    # lock เก่าจาก realtime = 'es' (ตัวการ bug #46) — full pass ต้องทับ
    page._stt_engine = VoteEngine(SimpleNamespace(language="es"))
    page._locked_language = "es"

    results: list = []
    page._bridge.fullpass_result.connect(results.append)
    page._run_full_pass(Path("rec.wav"), 530.0)

    assert seen["detector_path"] == "rec.wav"
    assert seen["language_at_transcribe"] == "th"   # ทับ es เก่าด้วยผล vote ทั้งไฟล์
    assert results and len(results[0][0]) == 1


def test_full_pass_config_language_overrides_voting(qapp, monkeypatch):
    """bug #46 C: ภาษาที่ผู้ใช้ระบุใน Settings = เคารพตามเดิม — ไม่ vote,
    ไม่ทับค่าที่ผู้ใช้เลือก (แรงกว่า lock realtime ค้าง)."""
    from pathlib import Path
    from types import SimpleNamespace

    from app.ui.record_page import RecordPage

    seen: dict = {}

    class NoVoteEngine:
        def __init__(self, opts):
            self.options = opts

        def detect_language_votes(self, path):
            raise AssertionError("config language ต้องไม่เรียก vote")

        def transcribe(self, path, *, video_id, duration_seconds,
                       progress_callback=None):
            seen["language_at_transcribe"] = self.options.language
            return SimpleNamespace(language="en", segments=[])

    monkeypatch.setattr(RecordPage, "refresh_devices", lambda self: None)
    cfg = _cfg("openwebui")
    cfg.stt_language = "en"
    page = RecordPage(cfg)
    page._stt_engine = NoVoteEngine(SimpleNamespace(language="th"))

    page._run_full_pass(Path("rec.wav"), 10.0)
    assert seen["language_at_transcribe"] == "en"


def test_full_pass_inconclusive_vote_leaves_auto_and_warns(qapp, monkeypatch):
    """bug #46 C: vote กระจายไม่ผ่านเกณฑ์ (hallucination ทั้งไฟล์) ->
    ปล่อย engine auto-detect + เตือนผู้ใช้ในสถานะ (ไม่บังคับภาษาผิด)."""
    from pathlib import Path
    from types import SimpleNamespace

    from app.ui.record_page import RecordPage

    seen: dict = {}

    class ScatterEngine:
        def __init__(self, opts):
            self.options = opts

        def detect_language_votes(self, path):
            return [("es", 0.27), ("ko", 0.30), ("jw", 0.33), ("te", 0.23)]

        def transcribe(self, path, *, video_id, duration_seconds,
                       progress_callback=None):
            seen["language_at_transcribe"] = self.options.language
            return SimpleNamespace(language="th", segments=[])

    monkeypatch.setattr(RecordPage, "refresh_devices", lambda self: None)
    page = RecordPage(_cfg("openwebui"))
    page._stt_engine = ScatterEngine(SimpleNamespace(language="es"))

    statuses: list[str] = []
    page._bridge.fullpass_status.connect(statuses.append)
    page._run_full_pass(Path("rec.wav"), 10.0)

    assert seen["language_at_transcribe"] == ""          # ปล่อย auto + เตือน
    assert any("Settings" in s for s in statuses)        # เตือนให้ตั้งภาษาใน Settings


def test_full_pass_result_updates_gui_state(qapp, monkeypatch):
    """bug #45 A: slot แทนที่ _segments/_translations + rebuild transcript view."""
    from app.ui.record_page import RecordPage

    monkeypatch.setattr(RecordPage, "refresh_devices", lambda self: None)
    page = RecordPage(_cfg("openwebui"))
    # ของเดิม (ฉบับ realtime) ต้องถูกแทนทั้งหมด
    page._segments = [(0.0, 5.0, "ข้อความ realtime เดิม")]
    page._translations[(0.0, 5.0)] = "old"

    page._on_fullpass_result(([(1.0, 4.0, "ฉบับเต็มสะอาด")], 12.0,
                              {(1.0, 4.0): "clean full"}))
    assert page._segments == [(1.0, 4.0, "ฉบับเต็มสะอาด")]
    assert page._translations == {(1.0, 4.0): "clean full"}
    assert page._recorded_duration == 12.0
    text = page.transcript.toPlainText()
    assert "ฉบับเต็มสะอาด" in text and "realtime เดิม" not in text
    assert "clean full" in text and "old" not in text


def test_bug47_full_pass_retries_without_vad_when_gate_keeps_nothing(qapp, monkeypatch):
    """บั๊ก #47 B: ผ่าน gate แล้วไม่เหลือท่อน + ไฟล์ >20s + เปิด VAD → ถอดซ้ำ
    โดย vad=False — หลักฐาน: ไฟล์อัดโดน silence padding (บั๊ก capture) → VAD
    ลบ ~92% → 12 ท่อนที่รอดมี nsp=0.63 > gate 0.60 → ฉบับว่างทั้งที่ไฟล์มีเสียงพูด."""
    from pathlib import Path
    from types import SimpleNamespace

    from app.ui.record_page import RecordPage

    calls: list = []

    class VadVictimEngine:
        def __init__(self, opts):
            self.options = opts

        def transcribe(self, path, *, video_id, duration_seconds, vad=None,
                       progress_callback=None):
            calls.append(vad)
            if vad is None:
                # ตาม config (VAD on): ท่อนเดียวที่รอดมี nsp เกิน gate
                return SimpleNamespace(
                    language="th", language_probability=0.79,
                    segments=[SimpleNamespace(
                        start=0.0, end=4.0,
                        text="โปรเจ็คใหญ่ๆที่เราเห็นกันทุกวันเนี้ย",
                        avg_logprob=-0.66, no_speech_prob=0.63,
                        compression_ratio=1.3)])
            # retry vad=False: ได้ท่อนสะอาดผ่าน gate
            return SimpleNamespace(
                language="th", language_probability=0.90,
                segments=[SimpleNamespace(
                    start=1.0, end=5.0, text="ท่อนสะอาดจากการถอดแบบไม่ผ่าน VAD",
                    avg_logprob=-0.35, no_speech_prob=0.08,
                    compression_ratio=1.1)])

    monkeypatch.setattr(RecordPage, "refresh_devices", lambda self: None)
    page = RecordPage(_cfg("openwebui"))
    page._stt_engine = VadVictimEngine(SimpleNamespace(vad=True, language=""))

    results: list = []
    statuses: list[str] = []
    page._bridge.fullpass_result.connect(results.append)
    page._bridge.fullpass_status.connect(statuses.append)
    page._run_full_pass(Path("rec.wav"), 60.0)

    assert calls == [None, False]              # ครั้งแรกตาม config, retry ปิด VAD
    assert len(results) == 1
    out_segs, dur, _trans = results[0]
    assert dur == 60.0
    assert out_segs == [(1.0, 5.0, "ท่อนสะอาดจากการถอดแบบไม่ผ่าน VAD")]
    assert any("VAD" in s for s in statuses)   # ผู้ใช้เห็นสถานะระหว่าง retry


def test_bug47_no_vad_retry_for_short_file(qapp, monkeypatch):
    """บั๊ก #47 B: ไฟล์สั้น (< 20s) ที่ถอดได้ 0 ท่อน = อาจเงียบจริง —
    ไม่ retry (เคสทดสอบ/คลิปสั้นไม่ต้องเสียเวลาสองเท่า)."""
    from pathlib import Path
    from types import SimpleNamespace

    from app.ui.record_page import RecordPage

    calls: list = []

    class EmptyEngine:
        def __init__(self, opts):
            self.options = opts

        def transcribe(self, path, *, video_id, duration_seconds, vad=None,
                       progress_callback=None):
            calls.append(vad)
            return SimpleNamespace(language="th", language_probability=0.5,
                                   segments=[])

    monkeypatch.setattr(RecordPage, "refresh_devices", lambda self: None)
    page = RecordPage(_cfg("openwebui"))
    page._stt_engine = EmptyEngine(SimpleNamespace(vad=True, language=""))

    results: list = []
    page._bridge.fullpass_result.connect(results.append)
    page._run_full_pass(Path("rec.wav"), 10.0)

    assert calls == [None]                     # ไม่ retry
    assert results and results[0][0] == []     # ฉบับว่างส่งตามเดิม (GUI แสดง placeholder)


def test_bug47_no_vad_retry_when_vad_already_off(qapp, monkeypatch):
    """บั๊ก #47 B: config ปิด VAD อยู่แล้ว — 0 ท่อนคือความจริงของไฟล์,
    ไม่ retry ซ้ำสิ่งที่รันไปแล้ว."""
    from pathlib import Path
    from types import SimpleNamespace

    from app.ui.record_page import RecordPage

    calls: list = []

    class EmptyNoVadEngine:
        def __init__(self, opts):
            self.options = opts

        def transcribe(self, path, *, video_id, duration_seconds, vad=None,
                       progress_callback=None):
            calls.append(vad)
            return SimpleNamespace(language="th", language_probability=0.5,
                                   segments=[])

    monkeypatch.setattr(RecordPage, "refresh_devices", lambda self: None)
    page = RecordPage(_cfg("openwebui"))
    page._stt_engine = EmptyNoVadEngine(SimpleNamespace(vad=False, language=""))

    results: list = []
    page._bridge.fullpass_result.connect(results.append)
    page._run_full_pass(Path("rec.wav"), 60.0)

    assert calls == [None]


def test_bug47_vad_retry_failure_keeps_first_result(qapp, monkeypatch):
    """บั๊ก #47 B: retry ล้มเหลว (exception) — ไม่ทับผล pass แรก:
    ยัง emit fullpass_result (ฉบับว่างตามจริง) ไม่ใช่ fullpass_error."""
    from pathlib import Path
    from types import SimpleNamespace

    from app.ui.record_page import RecordPage

    calls: list = []

    class RetryFailsEngine:
        def __init__(self, opts):
            self.options = opts

        def transcribe(self, path, *, video_id, duration_seconds, vad=None,
                       progress_callback=None):
            calls.append(vad)
            if vad is None:
                return SimpleNamespace(language="th", language_probability=0.5,
                                       segments=[])
            raise RuntimeError("retry boom")

    monkeypatch.setattr(RecordPage, "refresh_devices", lambda self: None)
    page = RecordPage(_cfg("openwebui"))
    page._stt_engine = RetryFailsEngine(SimpleNamespace(vad=True, language=""))

    errs: list[str] = []
    results: list = []
    page._bridge.fullpass_error.connect(errs.append)
    page._bridge.fullpass_result.connect(results.append)
    page._run_full_pass(Path("rec.wav"), 60.0)

    assert calls == [None, False]
    assert errs == []                          # pass แรกสำเร็จ — ไม่ใช่ error ทั้งเซสชัน
    assert len(results) == 1 and results[0][0] == []


def test_bug47_full_pass_logs_outcome(qapp, monkeypatch, caplog):
    """บั๊ก #47 C: ผล full-pass ต้องมองเห็นใน app.log (เดิม loggers ของแอป
    เงียบทั้งเส้น full-pass → วินิจฉัยยาก): ภาษา+vote, จำนวน raw segment,
    สถิติ gate และเส้นทาง retry."""
    import logging
    from pathlib import Path
    from types import SimpleNamespace

    from app.ui.record_page import RecordPage

    segs = [SimpleNamespace(start=0.0, end=4.0,
                            text="ท่อนไทยผ่านเกณฑ์ทั้งหมด",
                            avg_logprob=-0.3, no_speech_prob=0.05,
                            compression_ratio=1.1)]

    class QuietEngine:
        def __init__(self, opts):
            self.options = opts

        def detect_language_votes(self, path):
            return [("th", 0.90), ("th", 0.85)]

        def transcribe(self, path, *, video_id, duration_seconds, vad=None,
                       progress_callback=None):
            return SimpleNamespace(language="th", language_probability=0.9,
                                   segments=segs)

    monkeypatch.setattr(RecordPage, "refresh_devices", lambda self: None)
    page = RecordPage(_cfg("openwebui"))
    page._stt_engine = QuietEngine(SimpleNamespace(vad=True, language=""))
    caplog.set_level(logging.INFO, logger="app.ui.record_page")

    page._run_full_pass(Path("rec.wav"), 42.0)

    text = caplog.text
    assert "full-pass start" in text
    assert "language vote" in text and "'th'" in text
    assert "transcribe(vad=True)" in text
    assert "kept=1" in text
    assert "full-pass done" in text


def test_full_pass_translate_stops_on_non_transient(qapp, monkeypatch):
    """bug #45 A: แปลฉบับเต็ม — auth error = หยุดทันที + รายงานครั้งเดียว
    (กติกาเดียวกับ _run_translation; ไม่มี fallback ข้าม provider)."""
    from app.core.errors import ProviderAuthError
    from app.ui.record_page import RecordPage

    class AuthFail:
        def __init__(self, provider):
            self.calls = 0

        async def translate(self, text, target):
            self.calls += 1
            raise ProviderAuthError("HTTP 401")

    created: list = []

    class Counting(AuthFail):
        def __init__(self, provider):
            super().__init__(provider)
            created.append(self)

    monkeypatch.setattr("app.providers.manager.create_provider",
                        lambda cfg: object())
    monkeypatch.setattr("app.translation.service.TranslationService", Counting)
    monkeypatch.setattr(RecordPage, "refresh_devices", lambda self: None)
    page = RecordPage(_cfg("openwebui"))
    page._translate_lang_choice = "en"

    errs: list[str] = []
    page._bridge.translation_error.connect(errs.append)
    out = page._full_pass_translate([(0.0, 4.0, "ท่อนหนึ่ง"), (4.0, 8.0, "ท่อนสอง")])

    assert out == {}                          # ไม่มีท่อนไหนแปลสำเร็จ
    assert len(errs) == 1 and "API key" in errs[0]
    assert created[0].calls == 1              # non-transient -> ไม่ retry ท่อนที่ 2


def test_bug48_full_pass_reports_progress(qapp, monkeypatch):
    """บั๊ก #48 A: ระหว่างถอดฉบับเต็มต้องแสดงความคืบหน้า % ในสถานะ (เดิมสถานะ
    นิ่งหลายสิบนาที -> ผู้ใช้เข้าใจว่าแอปค้าง); throttle ทีละ 5% และ clamp
    ค่า outside range (0..1) ไม่ให้เพี้ยน."""
    from pathlib import Path
    from types import SimpleNamespace

    from app.ui.record_page import RecordPage

    segs = [SimpleNamespace(start=0.0, end=4.0,
                            text="ท่อนไทยผ่านเกณฑ์ทั้งหมด",
                            avg_logprob=-0.3, no_speech_prob=0.05,
                            compression_ratio=1.1)]

    class ProgressEngine:
        def __init__(self, opts):
            self.options = opts

        def transcribe(self, path, *, video_id, duration_seconds,
                       progress_callback=None, vad=None):
            if progress_callback is not None:
                # ค่า outside range ต้องถูก clamp + throttle ต้องกันเด้งถี่
                for frac in (-0.2, 0.01, 0.049, 0.05, 0.31, 0.62, 1.4):
                    progress_callback(frac)
            return SimpleNamespace(language="th", language_probability=0.9,
                                   segments=segs)

    monkeypatch.setattr(RecordPage, "refresh_devices", lambda self: None)
    page = RecordPage(_cfg("openwebui"))
    page._stt_engine = ProgressEngine(SimpleNamespace(vad=False,
                                                      language="th"))

    statuses: list[str] = []
    page._bridge.fullpass_status.connect(statuses.append)
    page._run_full_pass(Path("rec.wav"), 42.0)

    joined = "\n".join(statuses)
    assert "5%" in joined                     # 0.05 ถึงเกณฑ์ (+5 จาก 0%)
    assert "31%" in joined and "62%" in joined
    assert "100%" in joined                   # 1.4 clamp เป็น 100%
    assert "140%" not in joined               # clamp บนทำงานจริง
    assert "-20%" not in joined               # clamp ล่างทำงานจริง


def test_bug48_fullpass_eta_format():
    """บั๊ก #48 A: ETA text ของ full-pass (pure helper) — หลักฐาน probe:
    full-pass บน CPU ≈ 3-4 เท่าของความยาวไฟล์ → ต้องบอกผู้ใช้ว่าเหลืออีก
    กี่นาที/วินาที ไม่ใช่นิ่งเงียบหลายสิบนาที."""
    from app.ui.record_page import format_fullpass_eta

    # ช่วงต้นประเมินไม่แม่น -> ไม่แสดง
    assert format_fullpass_eta(100.0, 0.05) == ""
    assert format_fullpass_eta(0.0, 0.5) == ""       # ยังไม่ได้เริ่มจับเวลา
    # เหลือ < 5 วินาที -> ไม่แสดง (ใกล้เสร็จแล้ว)
    assert format_fullpass_eta(100.0, 0.99) == ""
    # นาที: 50% ของ 20 นาที -> เหลือ ~10 นาที
    assert format_fullpass_eta(600.0, 0.5) == " — คาดว่าเหลืออีก ~10 นาที"
    # วินาที: 8 วิผ่านมาที่ 50% -> เหลือ ~8 วินาที
    assert "8 วินาที" in format_fullpass_eta(8.0, 0.5)
    # ปัดเป็นนาทีเมื่อ >= 60 วิ (100 วิ -> ~2 นาที)
    assert format_fullpass_eta(100.0, 0.5) == " — คาดว่าเหลืออีก ~2 นาที"


def test_bug48_save_unlocked_when_wav_autosaved(qapp, monkeypatch):
    """บั๊ก #48 B: ปุ่มบันทึก .wav/.md ปลดล็อกทันทีที่ auto-save .wav ลงดิสก์ —
    ผู้ใช้บันทึกฉบับ realtime ได้ระหว่าง full-pass ยังรัน (เดิมล็อกจนจบ
    full-pass ซึ่งไฟล์ยาวใช้หลายสิบนาที ดูเหมือนแอปค้าง)."""
    from pathlib import Path

    from app.ui.record_page import RecordPage

    monkeypatch.setattr(RecordPage, "refresh_devices", lambda self: None)
    page = RecordPage(_cfg("openwebui"))
    assert not page.btn_save_wav.isEnabled()
    assert not page.btn_save_md.isEnabled()

    page._bridge.auto_saved.emit(r"C:\fake\record_x.wav")  # เส้นทาง worker
    assert page.btn_save_wav.isEnabled()
    assert page.btn_save_md.isEnabled()
    assert page._recorded_wav == Path(r"C:\fake\record_x.wav")
    assert page._auto_saved_path == r"C:\fake\record_x.wav"

    # จบเซสชันแบบสำเร็จ -> ยังคงปลดล็อก (ผู้ใช้กดบันทึกหลัง full-pass ได้)
    page._bridge.recorder_done.emit(r"C:\fake\recording.wav", 10.0)
    assert page.btn_save_wav.isEnabled()


def test_bug48_save_relocked_on_record_error(qapp, monkeypatch):
    """บั๊ก #48 B (ด้านความปลอดภัย): อัดล้มเหลวหลัง auto-save แล้ว ->
    _finish_ui(error=True) ต้องล็อกปุ่มบันทึกคืน (ไม่มีไฟล์ที่สมบูรณ์ให้บันทึก)."""
    from app.ui.record_page import RecordPage

    monkeypatch.setattr(RecordPage, "refresh_devices", lambda self: None)
    page = RecordPage(_cfg("openwebui"))
    page._bridge.auto_saved.emit(r"C:\fake\r.wav")
    assert page.btn_save_wav.isEnabled()

    page._bridge.recorder_error.emit("boom")
    assert not page.btn_save_wav.isEnabled()
    assert not page.btn_save_md.isEnabled()

