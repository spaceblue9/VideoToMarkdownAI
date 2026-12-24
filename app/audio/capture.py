"""Round 3: audio capture (WASAPI loopback) — system audio -> wav + realtime windows.

Design evidence: spike 2026-12-15 (TASK_STATUS log):
- pyaudiowpatch enumerate loopback devices (isLoopbackDevice)
- WASAPI loopback ไม่สร้าง frame เมื่อไม่มีเสียงเล่น -> stream.read() บล็อกอนันต์
  → fix ที่พิสูจน์แล้ว: เช็ค get_read_available() + เติม silence เมื่อว่าง
- backend แยกใส่ได้ (DI) เพื่อทดสอบโดยไม่ต้องมีอุปกรณ์เสียงจริง

บั๊ก #47 (2026-12-17): ลูปเดิมเขียนไฟล์ทีละบล็อก FRAMES_PER_READ frame เสมอ —
ระดับ buffer ของ loopback แกว่งอยู่รอบๆค่า median ต่ำกว่า 1024 เฟรม (วัดจริง:
958) → ~53% ของรอบเขียน silence ทับที่เสียงจริงค้างใน buffer → ไฟล์บวม ~2.1x
+ transcript ว่าง; ลูปใหม่เป็น wall-clock driven (ดู Recorder.run)
"""
from __future__ import annotations

import array
import logging
import math
import queue
import threading
import time
import wave
from dataclasses import dataclass
from pathlib import Path

log = logging.getLogger(__name__)

#: ความยาวหน้าต่างเสียง (วินาที) สำหรับ realtime STT
WINDOW_SECONDS = 5.0
#: จำนวน frame ต่อการอ่านหนึ่งครั้ง (ขนาด buffer ของ stream + เพดาน silence pad)
FRAMES_PER_READ = 1024
#: บั๊ก #47: เพดาน frame ต่อการอ่านหนึ่งครั้ง — partial read ได้เสมอใน PortAudio
MAX_READ_FRAMES = 4096
#: บั๊ก #47: ช่องว่างต่ำสุดก่อนเติม silence blockถัดไป (วินาที) — กัน busy-pad
PAD_INTERVAL_SECONDS = 0.02
#: บั๊ก #47: sleep เมื่อไม่มีอะไรต้องทำ (วินาที)
IDLE_SLEEP_SECONDS = 0.005
#: ช่องว่าง minimum ที่ถือว่าควรส่งเข้า STT (วินาที) — ท่อนท้ายสั้นๆข้ามได้
MIN_TAIL_SECONDS = 0.5


@dataclass
class LoopbackDevice:
    index: int
    name: str
    channels: int
    sample_rate: int


@dataclass
class AudioWindow:
    """หน้าต่างเสียงที่เก็บแล้ว — path = wav ชั่วคราว, offset = วินาทีจากเริ่มอัด."""
    index: int
    offset_seconds: float
    wav_path: Path


def default_backend():
    """import pyaudiowpatch ตอนเรียก (โมดูลหลักไม่ต้องมี package ก็ import ได้)."""
    import pyaudiowpatch as pyaudio

    return pyaudio


def list_loopback_devices(backend=None) -> list[LoopbackDevice]:
    """อุปกรณ์ WASAPI loopback ทั้งหมดในเครื่อง (default output ของผู้ใช้เปลี่ยนได้)."""
    backend = backend or default_backend()
    pa = backend.PyAudio()
    try:
        out: list[LoopbackDevice] = []
        for i in range(pa.get_device_count()):
            info = pa.get_device_info_by_index(i)
            if info.get("isLoopbackDevice") and int(info.get("maxInputChannels", 0)) > 0:
                out.append(LoopbackDevice(
                    index=i,
                    name=str(info["name"]),
                    channels=int(info["maxInputChannels"]),
                    sample_rate=int(info["defaultSampleRate"]),
                ))
        return out
    finally:
        pa.terminate()


def default_loopback(backend=None) -> LoopbackDevice | None:
    """อุปกรณ์ loopback ของ default output (ผู้ใช้กด Record ได้ทันทีไม่ต้องเลือก)."""
    backend = backend or default_backend()
    pa = backend.PyAudio()
    try:
        info = pa.get_default_wasapi_loopback()
        return LoopbackDevice(
            index=int(info["index"]),
            name=str(info["name"]),
            channels=int(info["maxInputChannels"]),
            sample_rate=int(info["defaultSampleRate"]),
        )
    except Exception:
        return None
    finally:
        pa.terminate()


def rms_level(data: bytes) -> float:
    """ระดับเสียง 0..1 จาก int16 samples (ใช้กับ level meter ใน UI)."""
    a = array.array("h")
    a.frombytes(data)
    if not a:
        return 0.0
    rms = math.sqrt(sum(v * v for v in a) / len(a))
    return min(1.0, rms / 32768.0)


class Recorder:
    """อัด loopback -> wav + ส่ง AudioWindow เข้า queue เป็นระยะ (รันใน worker thread).

    Loop ตาม spike: ถ้ามี frame พร้อม -> อ่าน; ถ้าไม่มี (เงียบ) -> เติม silence
    เพื่อ timeline ถูกต้อง + ไม่บล็อกอนันต์; on_level/on_window เป็น callback
    (เรียกจาก thread ของ Recorder — ผู้เรียกต้อง thread-safe เอง).
    """

    def __init__(self, device: LoopbackDevice, out_path: Path, windows_dir: Path,
                 *, backend=None, window_seconds: float = WINDOW_SECONDS,
                 stop_event: threading.Event | None = None, on_level=None):
        self.device = device
        self.out_path = Path(out_path)
        self.windows_dir = Path(windows_dir)
        self.window_seconds = window_seconds
        self.stop_event = stop_event or threading.Event()
        self._backend = backend
        self._on_level = on_level  # callback(rms 0..1) — เรียกจาก thread นี้เอง
        self.window_queue: queue.Queue[AudioWindow | None] = queue.Queue()

    # -- internals -------------------------------------------------------
    def _write_wav(self, path: Path, frames: list[bytes]) -> None:
        with wave.open(str(path), "wb") as w:
            w.setnchannels(self.device.channels)
            w.setsampwidth(2)
            w.setframerate(self.device.sample_rate)
            for f in frames:
                w.writeframes(f)

    def run(self) -> float:
        """อัดจนกว่า stop_event จะถูกตั้ง — คืนความยาวที่อัดได้ (วินาที).

        บั๊ก #47 (2026-12-17): ลูปเดิมเขียนทีละบล็อก FRAMES_PER_READ frame
        ทุก iteration — ถ้า get_read_available() < FRAMES_PER_READ (วัดจริงบน
        เครื่องผู้ใช้: ระดับ buffer ของ WASAPI loopback แกว่ง median ~958 เฟรม
        < 1024) จะเขียน silence ครบทั้งบล็อกแม้เสียงจริงค้างอยู่ใน buffer
        → ไฟล์บวม ~2.1x + silence แทรกสลับเสียงจริงตลอดไฟล์ → VAD/gate
        ถอดไม่ออก → transcript ว่างเปล่า

        ลูปแก้ (prototype probe47_fixedloop.py ตรวจสอบแล้วบนเครื่องจริง:
        เคสโทนเทสต์ ratio 1.000 + correlation กับต้นทาง 1.000 + ไม่มี gap;
        เคสเงียบ ratio 0.997 ไม่บล็อก):
        - อ่าน min(avail, MAX_READ_FRAMES) ทุกครั้งที่ มี frame พร้อม
          (PortAudio รับ n < frames_per_buffer ได้; frame สะสมระหว่าง
          get_read_available() -> read() เสมอ → ไม่ over-block)
        - เติม silence เฉพาะเมื่อ stream ว่าง + ตาม wall clock ไม่ทัน
          + ผ่าน PAD_INTERVAL_SECONDS นับจาก pad ล่าสุด
        - แบ่งหน้าต่างที่ขอบเขตเฟรมแม่นยำ → หน้าต่าง k ครอบเวลาไฟล์
          [k*window_seconds, (k+1)*window_seconds) เป๊ะ (offset ไม่เพี้ยน)
        """
        from ..licensing import require_active

        require_active()
        backend = self._backend or default_backend()
        dev = self.device
        pa = backend.PyAudio()
        bytes_per_frame = dev.channels * 2
        silence = b"\x00" * FRAMES_PER_READ * bytes_per_frame
        frames_per_window = max(
            1, int(round(dev.sample_rate * self.window_seconds)))
        window_bytes = frames_per_window * bytes_per_frame
        try:
            stream = pa.open(format=backend.paInt16, channels=dev.channels,
                             rate=dev.sample_rate, input=True,
                             input_device_index=dev.index,
                             frames_per_buffer=FRAMES_PER_READ)
        except Exception:
            pa.terminate()
            raise
        self.out_path.parent.mkdir(parents=True, exist_ok=True)
        self.windows_dir.mkdir(parents=True, exist_ok=True)
        window_index = 0
        total_frames = 0
        real_frames = 0        # เฟรมที่มาจาก stream จริง (diagnostic ใน log)
        pending = bytearray()  # เฟรมที่เขียนแล้วแต่ยังไม่ถูกตัดเข้าหน้าต่าง
        t0 = time.monotonic()
        last_pad = t0
        try:
            with wave.open(str(self.out_path), "wb") as w:
                w.setnchannels(dev.channels)
                w.setsampwidth(2)
                w.setframerate(dev.sample_rate)
                while not self.stop_event.is_set():
                    avail = stream.get_read_available()
                    if avail > 0:
                        n = min(avail, MAX_READ_FRAMES)
                        data = stream.read(n, exception_on_overflow=False)
                        w.writeframes(data)
                        pending += data
                        total_frames += n
                        real_frames += n
                        if self._on_level is not None:
                            self._on_level(rms_level(data))
                    else:
                        # spike finding: loopback ไม่สร้าง frame เมื่อเงียบ —
                        # ห้าม read บล็อก; เติมตาม wall clock เฉพาะตามไม่ทัน (บั๊ก #47)
                        now = time.monotonic()
                        behind = int((now - t0) * dev.sample_rate) - total_frames
                        if behind > 0 and (now - last_pad) >= PAD_INTERVAL_SECONDS:
                            pad_frames = min(behind, FRAMES_PER_READ)
                            pad = silence[:pad_frames * bytes_per_frame]
                            w.writeframes(pad)
                            pending += pad
                            total_frames += pad_frames
                            last_pad = now
                            if self._on_level is not None:
                                self._on_level(0.0)
                        else:
                            time.sleep(IDLE_SLEEP_SECONDS)
                    # ตัดหน้าต่างที่ขอบเขตแม่นยำ — offset_seconds ตรงกับเวลาไฟล์เสมอ
                    while len(pending) >= window_bytes:
                        self._emit_window(window_index,
                                          [bytes(pending[:window_bytes])])
                        del pending[:window_bytes]
                        window_index += 1
        finally:
            try:
                stream.stop_stream()
                stream.close()
            finally:
                pa.terminate()
        duration = total_frames / dev.sample_rate
        log.info("recorder finished: file=%.1fs (เสียงจริง %.1fs, silence pad %.1fs, "
                 "หน้าต่าง %d)", duration, real_frames / dev.sample_rate,
                 (total_frames - real_frames) / dev.sample_rate, window_index)
        # ท่อนท้าย: ส่งเข้า STT ถ้าไม่สั้นเกิน (กัน noise สั้นๆตอนเริ่ม/หยุด)
        # สำคัญ: ต้องส่งก่อน sentinel — STT consumer หยุดที่ None ตัวแรก
        tail_seconds = len(pending) / (dev.sample_rate * bytes_per_frame)
        if pending and tail_seconds >= MIN_TAIL_SECONDS:
            self._emit_window(window_index, [bytes(pending)])
        self.window_queue.put(None)  # sentinel: capture จบแล้ว
        return duration

    def _emit_window(self, index: int, frames: list[bytes]) -> None:
        path = self.windows_dir / f"window_{index:04d}.wav"
        self._write_wav(path, frames)
        self.window_queue.put(AudioWindow(
            index=index, offset_seconds=index * self.window_seconds, wav_path=path))


def offset_segments(segments, offset_seconds: float):
    """เลื่อน start/end ของ segment ตาม offset ของหน้าต่าง (pure — test ได้ง่าย)."""
    out = []
    for s in segments:
        out.append((round(s.start + offset_seconds, 2),
                    round(s.end + offset_seconds, 2),
                    s.text))
    return out
