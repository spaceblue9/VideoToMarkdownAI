"""Round 3: audio capture (WASAPI loopback) — system audio -> wav + realtime windows.

Design evidence: spike 2026-12-15 (TASK_STATUS log):
- pyaudiowpatch enumerate loopback devices (isLoopbackDevice)
- WASAPI loopback ไม่สร้าง frame เมื่อไม่มีเสียงเล่น -> stream.read() บล็อกอนันต์
  → fix ที่พิสูจน์แล้ว: เช็ค get_read_available() + เติม silence เมื่อว่าง
- backend แยกใส่ได้ (DI) เพื่อทดสอบโดยไม่ต้องมีอุปกรณ์เสียงจริง
"""
from __future__ import annotations

import array
import math
import queue
import threading
import time
import wave
from dataclasses import dataclass
from pathlib import Path

#: ความยาวหน้าต่างเสียง (วินาที) สำหรับ realtime STT
WINDOW_SECONDS = 5.0
#: จำนวน frame ต่อการอ่านหนึ่งครั้ง
FRAMES_PER_READ = 1024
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
        """อัดจนกว่า stop_event จะถูกตั้ง — คืนความยาวที่อัดได้ (วินาที)."""
        backend = self._backend or default_backend()
        dev = self.device
        pa = backend.PyAudio()
        silence = b"\x00" * FRAMES_PER_READ * dev.channels * 2
        frames_per_window = max(
            1, int(round(dev.sample_rate * self.window_seconds / FRAMES_PER_READ)))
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
        window_frames: list[bytes] = []
        window_index = 0
        total_frames = 0
        try:
            with wave.open(str(self.out_path), "wb") as w:
                w.setnchannels(dev.channels)
                w.setsampwidth(2)
                w.setframerate(dev.sample_rate)
                while not self.stop_event.is_set():
                    if stream.get_read_available() >= FRAMES_PER_READ:
                        data = stream.read(FRAMES_PER_READ, exception_on_overflow=False)
                    else:
                        # spike finding: loopback ไม่สร้าง frame เมื่อเงียบ — ห้าม read บล็อก
                        time.sleep(0.02)
                        data = silence
                    w.writeframes(data)
                    total_frames += 1
                    window_frames.append(data)
                    if self._on_level is not None:
                        self._on_level(rms_level(data))
                    if len(window_frames) >= frames_per_window:
                        self._emit_window(window_index, window_frames)
                        window_index += 1
                        window_frames = []
        finally:
            try:
                stream.stop_stream()
                stream.close()
            finally:
                pa.terminate()
        duration = total_frames * FRAMES_PER_READ / dev.sample_rate
        # ท่อนท้าย: ส่งเข้า STT ถ้าไม่สั้นเกิน (กัน noise สั้นๆตอนเริ่ม/หยุด)
        # สำคัญ: ต้องส่งก่อน sentinel — STT consumer หยุดที่ None ตัวแรก
        if window_frames and duration % self.window_seconds >= MIN_TAIL_SECONDS:
            self._emit_window(window_index, window_frames)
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
