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
    """bug #43: ล็อกจากหน้าต่างแรกที่ speech-like — หน้าต่างเพลงไม่ล็อก, ล็อกแล้วไม่เปลี่ยน."""
    from types import SimpleNamespace

    from app.ui.record_page import SegmentGate

    speech = [SimpleNamespace(avg_logprob=-0.4, no_speech_prob=0.05)]
    music = [SimpleNamespace(avg_logprob=-2.5, no_speech_prob=0.90)]

    g = SegmentGate()  # auto
    assert g.observe_language("zh", music) is False       # หน้าต่างเพลง = ไม่ล็อกภาษาผิด
    assert g.locked_language == ""
    assert g.observe_language("th", speech) is True       # หน้าต่างพูดจริง -> ล็อก
    assert g.locked_language == "th" and g.lock_source == "auto"
    assert g.observe_language("en", speech) is False      # ล็อกแล้ว — ไม่เปลี่ยนอีก
    assert g.locked_language == "th"

    g_cfg = SegmentGate("th")  # ผู้ใช้ระบุภาษาไว้ = ล็อกตั้งแต่ต้น ไม่ถูกทับ
    assert g_cfg.observe_language("en", speech) is False
    assert g_cfg.locked_language == "th" and g_cfg.lock_source == "config"


def test_gate_info_text():
    """bug #43: บรรทัดสถานะ GUI — ภาษาที่ล็อก (auto/config) + จำนวนที่ตัด."""
    from types import SimpleNamespace

    from app.ui.record_page import SegmentGate, gate_info_text

    g = SegmentGate()
    assert "กำลังระบุภาษา" in gate_info_text(g)

    g.observe_language("th", [SimpleNamespace(avg_logprob=-0.4, no_speech_prob=0.05)])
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


def test_gate_info_text_counts_repetitive():
    """bug #44: แถวสถานะ GUI นับจำนวนที่ตัดเพราะความซ้ำ."""
    from app.ui.record_page import SegmentGate, gate_info_text

    g = SegmentGate("th")
    g.keep("ขอบคุณค่ะ ขอบคุณค่ะ", -0.3, 0.1, 1.1)   # exact unit  # ซ้ำ
    g.keep("ข้อความยาวมาก ซ้ำซ้อนแบบ gzip สูง", -0.3, 0.1, 3.5)  # ratio  # ซ้ำ
    txt = gate_info_text(g)
    assert "ซ้ำ 2" in txt


def test_run_stt_gate_locks_language_and_drops_garbage(qapp, monkeypatch):
    """bug #43 ระดับ flow: หน้าต่าง 1 ไทยพูด -> ล็อก th + ส่งให้ engine;
    หน้าต่าง 2 จีน(logprob ปกติแต่สคริปต์แปลก) + ไม่ชัด -> ตัดทั้งคู่;
    หน้าต่าง 3 ไทย -> เก็บ. RepeatGuard ไม่ interfere."""
    import queue
    from types import SimpleNamespace

    from app.ui.record_page import RecordPage

    windows = [
        ("th", [SimpleNamespace(start=0.0, end=4.0,
                                text="สวัสดีครับ วันนี้จะมาพูดเรื่องนิสัย",
                                avg_logprob=-0.4, no_speech_prob=0.05)]),
        ("zh", [SimpleNamespace(start=0.0, end=2.0, text="感叹那是好",  # guard:allow-cjk
                                avg_logprob=-0.4, no_speech_prob=0.05),
                SimpleNamespace(start=2.5, end=4.0, text="西瓜",  # guard:allow-cjk
                                avg_logprob=-2.5, no_speech_prob=0.9)]),
        ("th", [SimpleNamespace(start=0.0, end=4.0,
                                text="นิสัยเป็นผลลัพธ์ของพฤติกรรมที่ซ้ำๆ",
                                avg_logprob=-0.3, no_speech_prob=0.04)]),
    ]
    engines: list = []

    class FakeEngine:
        def __init__(self, opts):
            self.options = opts  # ชื่อเดียวกับ WhisperEngine options จริง — _run_stt ดัน lock เข้าที่นี่
            self.calls = 0
            engines.append(self)

        def transcribe(self, path, *, video_id, duration_seconds, initial_prompt=""):
            lang, segs = windows[self.calls]
            self.calls += 1
            return SimpleNamespace(language=lang, segments=segs)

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
    for i in range(3):
        q.put(SimpleNamespace(wav_path="x.wav", offset_seconds=i * 5.0))
    q.put(None)
    page._run_stt(q)

    assert emitted == ["สวัสดีครับ วันนี้จะมาพูดเรื่องนิสัย",
                       "นิสัยเป็นผลลัพธ์ของพฤติกรรมที่ซ้ำๆ"]
    assert len(engines) == 1 and engines[0].calls == 3
    assert engines[0].options.language == "th"   # lock ถูกดันเข้า engine หลังหน้าต่างแรก
    assert any("ภาษา: th" in i for i in infos)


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
