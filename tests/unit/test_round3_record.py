"""Round 3 (Meetily-inspired): Record — WASAPI loopback capture + realtime STT.

หลักฐาน spike 2026-12-15 (TASK_STATUS): loopback ไม่สร้าง frame เมื่อเงียบ →
read บล็อกอนันต์; เทสต์ล็อกพฤติกรรม "เติม silence เมื่อ available < frames"
ด้วย fake backend (ไม่ต้องมีอุปกรณ์เสียงจริง).

บั๊ก #47 (2026-12-17): ลูปเดิมเขียนไฟล์ทีละบล็อก 1024 frame เสมอ → เมื่อ
available แกว่งต่ำกว่า 1024 (วัดจริง: median 958) จะเขียน silence ทับเสียง
จริงค้างใน buffer → ไฟล์บวม ~2.1x + transcript ว่าง; เทสต์ใหม่ล็อกพฤติกรรม
wall-clock driven: partial read ทุกกอบ, pad เฉพาะเมื่อ stream ว่าง + ตามไม่ทัน
wall clock, หน้าต่างตัดที่ขอบเขตเวลาไฟล์แม่นยำ
"""
from __future__ import annotations

import array
import time
import wave

import pytest

from app.audio.capture import (
    FRAMES_PER_READ,
    MAX_READ_FRAMES,
    AudioWindow,
    LoopbackDevice,
    Recorder,
    list_loopback_devices,
    offset_segments,
    rms_level,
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


class CountingStop:
    """stop flag ที่ set ตัวเองหลัง N ครั้ง — ลูป capture ทำงานจำกัดแบบ deterministic."""

    def __init__(self, n: int):
        self.n = n
        self.i = 0

    def is_set(self) -> bool:
        self.i += 1
        return self.i > self.n


class FakeStream:
    """จำลอง loopback stream: มี frame ให้ Y ครั้งแรก, จากนั้น 'เงียบ' (available=0)."""

    def __init__(self, chunks: list[bytes], silence_after: int | None = None):
        self._chunks = list(chunks)
        self._silence_after = len(self._chunks) if silence_after is None else silence_after
        self._served = 0
        self.closed = False

    def get_read_available(self) -> int:
        return FRAMES_PER_READ if self._served < self._silence_after else 0

    def read(self, n, exception_on_overflow=False):
        self._served += 1
        return self._chunks[self._served - 1]

    def stop_stream(self):
        pass

    def close(self):
        self.closed = True


class _FakeAudio:
    """สิ่งที่ backend.PyAudio() คืน (จำลอง pa.PyAudio())"""

    def __init__(self, stream):
        self._stream = stream
        self.terminated = False

    def open(self, **kw):
        return self._stream

    def terminate(self):
        self.terminated = True


class FakePA:
    """จำลอง module pyaudiowpatch: มี paInt16 + PyAudio()"""

    paInt16 = 8

    def __init__(self, stream):
        self._stream = stream
        self.audio = _FakeAudio(stream)

    def PyAudio(self):
        return self.audio


class TimeStop:
    """stop flag ที่ set ตัวเองหลังผ่านเวลาจริง N วินาที — ทดสอบลูปแบบ wall-clock."""

    def __init__(self, seconds: float):
        self._t0 = time.monotonic()
        self._seconds = seconds

    def is_set(self) -> bool:
        return (time.monotonic() - self._t0) >= self._seconds


class RealtimeStream:
    """จำลอง loopback ที่ส่งเสียง at real-time rate (probe #47k: 0.994x):
    เฟรมถูกสร้างตามเวลาจริง — ระดับ available แกว่งต่ำสลับสูงไม่เคยคงที่
    (ของจริง: median ~958 จาก 1024 ที่ขอ)"""

    def __init__(self, sample_rate: int, channels: int, value: int = 777):
        self._sr = sample_rate
        self._ch = channels
        self._value = value
        self._t0 = time.monotonic()
        self._served = 0
        self.closed = False

    def get_read_available(self) -> int:
        produced = int((time.monotonic() - self._t0) * self._sr)
        return max(0, produced - self._served)

    def read(self, n, exception_on_overflow=False):
        avail = self.get_read_available()
        n = min(n, avail)  # safety: frame สะสมเสมอ — n ที่ขอต้องได้ครบ
        self._served += n
        a = array.array("h", [self._value] * (n * self._ch))
        return a.tobytes()

    def stop_stream(self):
        pass

    def close(self):
        self.closed = True


class FixedAvailStream:
    """available คงที่ค่าเดิมเสมอ — ใช้ทดสอบเพดาน MAX_READ_FRAMES ของการอ่าน."""

    def __init__(self, avail: int, channels: int = 2):
        self._avail = avail
        self._ch = channels
        self.requests: list[int] = []
        self.closed = False

    def get_read_available(self) -> int:
        return self._avail

    def read(self, n, exception_on_overflow=False):
        self.requests.append(n)
        return b"\x00" * (n * self._ch * 2)

    def stop_stream(self):
        pass

    def close(self):
        self.closed = True


DEV = LoopbackDevice(index=9, name="Fake [Loopback]", channels=2, sample_rate=8000)


def _chunk(value: int = 1000) -> bytes:
    import array

    a = array.array("h", [value] * (FRAMES_PER_READ * DEV.channels))
    return a.tobytes()


def test_rms_level_known_samples():
    assert rms_level(b"") == 0.0
    assert abs(rms_level(_chunk(32767)) - 1.0) < 0.01
    assert rms_level(_chunk(0)) == 0.0


def test_list_loopback_devices_filters_and_maps():
    class InfoPA:
        def PyAudio(self):  # จำลอง module: backend.PyAudio() -> pa
            return self

        def get_device_count(self):
            return 4

        def get_device_info_by_index(self, i):
            return [
                {"name": "mic", "maxInputChannels": 2, "defaultSampleRate": 48000.0},
                {"name": "spk [Loopback]", "isLoopbackDevice": True,
                 "maxInputChannels": 2, "defaultSampleRate": 44100.0},
                {"name": "dead [Loopback]", "isLoopbackDevice": True,
                 "maxInputChannels": 0, "defaultSampleRate": 48000.0},
                {"name": "mon [Loopback]", "isLoopbackDevice": True,
                 "maxInputChannels": 2, "defaultSampleRate": 48000.0},
            ][i]

        def terminate(self):
            pass

    devs = list_loopback_devices(backend=InfoPA())
    assert [d.name for d in devs] == ["spk [Loopback]", "mon [Loopback]"]
    assert devs[0].sample_rate == 44100 and devs[0].channels == 2


def test_recorder_writes_wav_and_emits_windows(tmp_path):
    """อัดตาม chunk จริง + เติม silence เมื่อ 'เงียบ' (spike finding) + ส่งหน้าต่างเข้า queue."""
    chunk = _chunk()
    stream = FakeStream([chunk] * 3, silence_after=3)  # 3 chunk จริง แล้วเงียบ
    stop = CountingStop(10)  # ลูป ~10 ครั้ง: 3 chunk + silence padding
    rec = Recorder(DEV, tmp_path / "rec.wav", tmp_path / "windows",
                   backend=FakePA(stream), stop_event=stop, window_seconds=0.05)
    # 8000Hz / 1024 frames ≈ 7.8 chunk/วินาที → 0.05s ≈ 0.4 → frames_per_window = max(1,..)=1
    duration = rec.run()
    # wav ต้องมีอยู่จริง + อ่านกลับได้
    with wave.open(str(tmp_path / "rec.wav"), "rb") as w:
        assert w.getnchannels() == 2 and w.getframerate() == 8000
        assert w.getnframes() >= 10
    # queue: sentinel ต้องมาท้ายสุด + มีหน้าต่างอย่างน้อยหนึ่ง
    items = []
    while True:
        item = rec.window_queue.get_nowait()
        if item is None:
            break
        items.append(item)
    assert items and all(isinstance(i, AudioWindow) for i in items)
    assert items[0].offset_seconds == 0.0
    assert items[-1].wav_path.exists()
    assert duration > 0


def test_recorder_silence_pads_follow_wall_clock_without_blocking(tmp_path):
    """stream เงียบตั้งแต่ต้น (available=0 เสมอ) — ลูปต้องยังเดิน (ไม่ read
    บล็อก — spike finding) และ silence pad ต้องเดินตาม wall clock ไม่ใช่ต่อรอบ
    ลูป: ลูปเดิมเขียน 1024 frame ทุกครั้งที่ sleep 20ms → ไฟล์บวม ~6.4x ที่
    8kHz (บั๊ก #47); ลูปใหม่เติมตาม 'ตามไม่ทัน wall clock' เท่านั้น."""
    stream = FakeStream([], silence_after=0)
    stop = TimeStop(0.25)
    rec = Recorder(DEV, tmp_path / "rec.wav", tmp_path / "windows",
                   backend=FakePA(stream), stop_event=stop, window_seconds=10.0)
    t0 = time.monotonic()
    duration = rec.run()
    wall = time.monotonic() - t0
    assert duration > 0  # silence ยังนับเป็นเวลาจริง
    ratio = duration / wall if wall > 0 else 0.0
    # ไฟล์ต้องยาว ≈ เวลา wall (ลูปเดิม ~6.4x — คนละโลก ชัดเจน)
    assert 0.6 <= ratio <= 1.4, f"ratio={ratio:.2f} — pad ไม่ตาม wall clock"


def test_bug47_partial_stream_is_captured_not_padded(tmp_path):
    """บั๊ก #47 (ต้นเหตุ): stream ส่งเสียง at real-time rate แต่ available
    แกว่งไม่คงที่ — ลูปเดิมอ่านไม่ครบ/เขียน silence ทับเสียงจริงค้างใน
    buffer (ไฟล์บวม ~2.1x + เสียงจริงหาย); ลูปใหม่ต้องอ่าน partial ได้ครบ
    (ratio ≈ 1.0) และในไฟล์ต้องเป็นเสียงจริง ไม่ใช่ silence."""
    stream = RealtimeStream(DEV.sample_rate, DEV.channels)
    stop = TimeStop(0.3)
    rec = Recorder(DEV, tmp_path / "rec.wav", tmp_path / "windows",
                   backend=FakePA(stream), stop_event=stop, window_seconds=10.0)
    t0 = time.monotonic()
    duration = rec.run()
    wall = time.monotonic() - t0
    ratio = duration / wall if wall > 0 else 0.0
    assert 0.8 <= ratio <= 1.25, f"ratio={ratio:.2f} — ไฟล์ไม่เดินตามเวลา wall"
    with wave.open(str(tmp_path / "rec.wav"), "rb") as w:
        data = w.readframes(w.getnframes())
    a = array.array("h")
    a.frombytes(data)
    assert a
    nonzero = sum(1 for v in a if v != 0)
    # เสียงจริงต้องอยู่ในไฟล์ (ลูปเดิม: silence เกือบทั้งไฟล์ — เสียงจริง ~14%)
    assert nonzero > len(a) * 0.5, "เสียงจริงถูกเขียนทับด้วย silence (บั๊ก #47)"


def test_bug47_read_is_capped_at_max_read_frames(tmp_path):
    """บั๊ก #47: อ่านครั้งละ min(avail, MAX_READ_FRAMES) — buffer ล้นก็ตัดเป็น
    ก้อน ไม่ให้การอ่านหนึ่งครั้งใช้เวลานานเกินจน stop ตอบสนองช้า."""
    stream = FixedAvailStream(avail=100_000)
    stop = TimeStop(0.05)
    rec = Recorder(DEV, tmp_path / "rec.wav", tmp_path / "windows",
                   backend=FakePA(stream), stop_event=stop, window_seconds=10.0)
    rec.run()
    assert stream.requests, "ต้องมีการอ่าน stream อย่างน้อยหนึ่งครั้ง"
    assert all(n == MAX_READ_FRAMES for n in stream.requests)
    assert stream.closed  # cleanup ต้องยังทำงานเหมือนเดิม


def test_bug47_windows_use_exact_file_boundaries(tmp_path):
    """บั๊ก #47: หน้าต่างถูกตัดที่ขอบเขตเวลาไฟล์แม่นยำ — แต่ละหน้าต่างยาว
    window_seconds เป๊ะ และ offset = index * window_seconds (timestamp ไม่เพี้ยน;
    ลูปเดิมนับเป็นบล็อก 1024 → ความยาวหน้าต่างขึ้นกับ sample_rate ปัดเศษ)."""
    stream = RealtimeStream(DEV.sample_rate, DEV.channels)
    stop = TimeStop(0.35)
    rec = Recorder(DEV, tmp_path / "rec.wav", tmp_path / "windows",
                   backend=FakePA(stream), stop_event=stop, window_seconds=0.1)
    rec.run()
    items = []
    while True:
        item = rec.window_queue.get_nowait()
        if item is None:
            break
        items.append(item)
    assert len(items) >= 2  # 0.35s ≈ 3 หน้าต่าง 0.1s (เครื่องช้าอาจได้ 2)
    expected_frames = int(round(DEV.sample_rate * 0.1))  # 800 ที่ 8kHz
    for i, item in enumerate(items):
        assert item.offset_seconds == pytest.approx(i * 0.1)
        with wave.open(str(item.wav_path), "rb") as w:
            assert w.getnframes() == expected_frames


def test_recorder_tail_below_min_is_skipped(tmp_path):
    """ท่อนท้ายสั้นกว่า MIN_TAIL_SECONDS ต้องไม่ถูกส่งเข้า STT (กัน noise ตอนเริ่ม/หยุด)."""
    chunk = _chunk()
    stream = FakeStream([chunk], silence_after=1)  # จริง 1 chunk แล้วเงียบ
    stop = CountingStop(3)  # รวม silence = 3 chunk = 0.384s < MIN_TAIL_SECONDS (0.5)
    rec = Recorder(DEV, tmp_path / "rec.wav", tmp_path / "windows",
                   backend=FakePA(stream), stop_event=stop, window_seconds=10.0)
    rec.run()
    items = []
    while True:
        item = rec.window_queue.get_nowait()
        if item is None:
            break
        items.append(item)
    assert items == []  # tail ถูกข้าม — มีแค่ sentinel


def test_recorder_tail_above_min_is_emitted(tmp_path):
    """ท่อนท้าย >= MIN_TAIL_SECONDS ต้องถูกส่งเข้า STT (ข้อความจริงไม่หาย)."""
    chunk = _chunk()
    stream = FakeStream([chunk] * 5, silence_after=5)
    stop = CountingStop(6)  # 6 chunk = 0.768s >= 0.5
    rec = Recorder(DEV, tmp_path / "rec.wav", tmp_path / "windows",
                   backend=FakePA(stream), stop_event=stop, window_seconds=10.0)
    rec.run()
    items = []
    while True:
        item = rec.window_queue.get_nowait()
        if item is None:
            break
        items.append(item)
    assert len(items) == 1
    assert items[0].offset_seconds == 0.0
    assert items[0].wav_path.exists()


def test_offset_segments_shifts_times():
    class S:
        def __init__(self, start, end, text):
            self.start, self.end, self.text = start, end, text

    out = offset_segments([S(1.0, 2.5, "ก"), S(3.0, 4.0, "ข")], 10.0)
    assert out == [(11.0, 12.5, "ก"), (13.0, 14.0, "ข")]


def test_build_transcript_markdown():
    from app.ui.record_page import build_transcript_markdown

    md = build_transcript_markdown([(0.0, 5.0, "สวัสดี"), (5.0, 9.0, "ครับ")], 9.0)
    assert md.startswith("---")
    assert "title: Realtime Transcript (Record)" in md
    assert "**[00:00:00 → 00:00:05]** สวัสดี" in md
    empty = build_transcript_markdown([], 0.0)
    assert "ไม่พบข้อความเสียง" in empty


def test_record_page_gating(qapp, monkeypatch):
    """ปุ่ม/combo ต้องล็อกระหว่างอัด + ปลดล็อกหลังอัด (ทดสอบไม่ต้องมี thread จริง)."""
    from app.core.config import AppConfig
    from app.ui.record_page import RecordPage

    monkeypatch.setattr(RecordPage, "refresh_devices", lambda self: None)
    page = RecordPage(AppConfig())
    assert page.btn_record.isEnabled() and not page.btn_stop.isEnabled()
    assert page.btn_save_wav.isEnabled() is False  # ยังไม่มีการอัด
    page.set_running(True)
    assert not page.btn_record.isEnabled() and page.btn_stop.isEnabled()
    assert not page.device_combo.isEnabled() and not page.btn_refresh.isEnabled()
    page.set_running(False)
    assert page.btn_record.isEnabled() and not page.btn_stop.isEnabled()
    page._set_save_enabled(True)
    assert page.btn_save_wav.isEnabled() and page.btn_save_md.isEnabled()


def test_bug41_stop_freezes_timer_and_shows_status(qapp, monkeypatch):
    """บั๊ก #41: กด Stop แล้วจับเวลาต้องหยุดเดินทันที + สถานะบอกว่ากำลังถอดส่วนที่เหลือ.

    เดิม: UI รอ STT thread ถอด backlog จนหมดก่อนค่อย upate สถานะ →
    ผู้ใช้เห็นเวลายังเดิน + ข้อความยังขึ้นต่อ ดูเหมือนยังไม่หยุด (evidence: screenshot).
    """
    import time

    from app.core.config import AppConfig
    from app.ui.record_page import RecordPage

    monkeypatch.setattr(RecordPage, "refresh_devices", lambda self: None)
    page = RecordPage(AppConfig())
    page._start_time = time.time() - 65  # จำลองอัดมา 65 วินาที
    page._timer.start()
    assert page._timer.isActive()

    page.stop_recording()

    assert page._timer.isActive() is False          # เวลายังเดิน = bug
    assert page.elapsed.text() == "01:05"           # จับเวลา ณ จุดที่กด Stop
    assert page.btn_stop.isEnabled() is False
    assert "กำลังถอดเสียงส่วนที่เหลือ" in page.status_label.text()
    assert page._stop_event.is_set()
