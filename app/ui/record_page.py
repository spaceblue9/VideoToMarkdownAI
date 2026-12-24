"""Round 3: หน้า Record — อัดเสียงจากลำโพง (WASAPI loopback) + realtime transcription.

Round 4: + realtime translation (checkbox + ภาษาเป้าหมาย) — ข้อความที่ STT ถอดได้
จะถูกส่งไปแปลที่ provider ที่ผู้ใช้ตั้งไว้ (มี privacy gate + badge แสดงปลายทางชัดๆ)

Architecture (หลักฐาน spike 2026-12-15 + บั๊ก #31):
- capture thread: Recorder.run() อัด wav + ส่ง AudioWindow เข้า queue
- STT thread: ดึงแต่ละหน้าต่าง -> WhisperEngine -> emit segment (offset + start/end)
- translation thread (Round 4): กิน segment ที่ STT emit -> provider.generate -> emit คำแปล
- worker thread ห้ามแตะ widget ตรง: ทุกอย่างผ่าน bridge (QObject + Signal,
   queued connection ไป GUI thread — แพทเทิร์นเดียวกับ QueuePage._RefreshBridge)
- privacy: เสียงไม่ออกนอกเครื่อง (STT local); ข้อความจะออกนอกเครื่องเฉพาะเมื่อ
   ผู้ใช้เปิด checkbox แปล และผ่าน gate (provider ตั้งไว้ + cloud opt-in ถ้าเป็น cloud)

บั๊ก #43 (2026-12-15): คุณภาพถอดเสียง + ความทนทานการแปล
- SegmentGate + language lock: ล็อกภาษาทั้งเซสชันจากหน้าต่างแรกที่มีเสียงพูด
  (เดิม auto-detect ต่อหน้าต่าง 5 วิ → จีน/อังกฤษปนไทย) + confidence/script gate
  ตัดท่อนเพลง/ไม่ชัด/สคริปต์แปลกปลอม (stats จาก faster-whisper → Segment)
- translation worker: error transient (TLS/network) retry ท่อนละ 2s/5s —
  server restart ชั่วคราวไม่ตายทั้งเซสชันอีก; error TLS มีคำชี้แนะ CA bundle

บั๊ก #45 (2026-12-17): คุณภาพฉบับเต็มของหน้า Record
- A full-pass: กด Stop แล้วถอดเสียงทั้งเซสชันใน pass เดียว (แพทเทิร์นเดียวกับ
  Queue ที่ผู้ใช้ยืนยันแล้วว่าครบถ้วนกว่า) แทนที่ฉบับ realtime ใน GUI + export
- B repeated_unit: จับคำไทยสั้นที่วนซ้ำ ("ติดติดติด" — normalize ตัดสระแล้ว
  เหลือหน่วย < min_unit หลบตรวจทั้งข้อความ) — ตรวจรายคำ + คำเดิม >= 3 ครั้ง
- C auto-save .wav: สำเนาไฟล์เสียงไว้ถาวร (output_dir หรือ recordings ใน
  appdata) เผื่อวินิจฉัยคุณภาพเสียงอัดในอนาคต
"""
from __future__ import annotations

import logging
import queue
import tempfile
import threading
import time
from pathlib import Path

from PySide6 import QtCore, QtWidgets

from ..core.config import AppConfig
from ..core.models import format_timestamp
from ..translation.service import (
    LANG_CHOICE_AUTO,
    LANG_CHOICE_EN,
    LANG_CHOICE_TH,
    translation_availability,
)

log = logging.getLogger(__name__)

#: บั๊ก #47 B: ความยาวไฟล์ต่ำสุด (วินาที) ที่จึง retry full-pass โดยปิด VAD —
#: ไฟล์สั้นที่เงียบจริงไม่ควรเสียเวลาถอดซ้ำใน pass ที่สอง
FULL_PASS_VAD_FALLBACK_MIN_SECONDS = 20.0


def format_fullpass_eta(elapsed_s: float, frac: float) -> str:
    """บั๊ก #48 A: ประเมินเวลาที่เหลือของ full-pass (pure — test ได้ง่าย).

    หลักฐานเครื่องผู้ใช้ (medium+int8 บน CPU, probe 2026-12-17): full-pass ใช้
    เวลา ~3-4 เท่าของความยาวไฟล์ (ไฟล์ 6.4 นาที ≈ 22+ นาที) และ VAD on/off
    ไม่ได้ช่วย (ต้นเหตุ = cost ของโมเดลต่อ 30s window) — ถ้าไม่แสดง ETA
    ผู้ใช้จะเข้าใจว่าแอปค้าง; ช่วงต้น (frac <= 0.10) ประเมินไม่แม่นพอ
    จึงไม่แสดง, ที่เหลือ < 5 วินาทีก็ไม่แสดง
    """
    if frac <= 0.10 or elapsed_s <= 0.0:
        return ""
    remain = elapsed_s / frac * (1.0 - frac)
    if remain < 5.0:
        return ""
    if remain >= 60.0:
        return f" — คาดว่าเหลืออีก ~{remain / 60.0:.0f} นาที"
    return f" — คาดว่าเหลืออีก ~{remain:.0f} วินาที"


def rolling_context(texts: list[str], max_chars: int = 200) -> str:
    """Round 4.1: context จากท่อนที่ถอดแล้วล่าสุด (pure — test ได้ง่าย).

    ใช้เป็น initial_prompt ของหน้าต่างถัดไป — ต่อบทความข้ามหน้าต่าง กันประโยค
    ถูกตัดกลางขอบ + ภาษาไม่สลับตอน auto-detect ต่อหน้าต่าง
    """
    joined = " ".join(t.strip() for t in texts if t and t.strip())
    return joined[-max_chars:] if joined else ""


class RepeatGuard:
    """บั๊ก #42: กัน Whisper hallucination loop บนหน้า Record.

    เสียงเพลง/เงียบ/คุณภาพต่ำ ทำให้โมเดล output ข้อความเดิมหรือคล้ายเดิมซ้ำ
    ข้ามหน้าต่าง 5 วิ (พบจาก manual check: ประโยคเดิมซ้ำ 7-12 ครั้งต่อเนื่อง
    หลายสิบวินาที) — guard นี้เก็บเฉพาะ occurrence แรกแล้วตัดที่คล้ายกับ
    ข้อความที่เก็บไว้ล่าสุดเกินเกณฑ์ (SequenceMatcher ratio >= similarity)

    ข้อความที่ถูกตัดจะไม่ถูกส่งเข้า rolling_context ด้วย (กัน context ป้อน
    fuel ให้ loop) และ trade-off: ท่อนซ้ำโดยเจตนา (เช่น ท่อนฮุกเพลง) จะถูก
    ยุบเหลือครั้งเดียว — เหมาะกับเนื้อหาบรรยาย/เสียงพูดซึ่งเป็น use case หลัก

    pure + stateful ในตัว — test ได้ไม่ต้องมี audio จริง
    """

    def __init__(self, similarity: float = 0.80, history: int = 2):
        # บั๊ก #44: 0.85 -> 0.80 — จับ near-duplicate ไทยได้กว้างขึ้นเล็กน้อย;
        # ส่วน chain ข้ามหน้าต่าง ("ขอบคุณค่ะ" -> "...ขอบคุณค่ะ ขอบคุณค่ะ")
        # ใช้ containment rule ใน accept() เพราะ ratio ของ SequenceMatcher
        # แบบ containment = 2n/(m+n) ~ 0.67 ซึ่งต่ำกว่า threshold ใดๆ ที่ไม่ตัดประโยคใหม่
        self._similarity = similarity
        self._history = max(1, history)
        self._recent: list[str] = []

    @staticmethod
    def _normalize(text: str) -> str:
        # เก็บเฉพาะอักษร/ตัวเลข lowercase — ตัดเว้นวรรค/เครื่องหมาย/ตัวพิมพ์
        return "".join(ch for ch in text.lower() if ch.isalnum())

    #: containment rule (bug #44 B): phrase เดิมยาว >= นี้ (หลัง normalize)
    #: แล้วถูก containment ในข้อความใหม่ = chain hallucination โตขึ้นทีละคำ
    #: ("ขอบคุณค่ะ" -> "ขอบคุณค่ะ ขอบคุณค่ะ" -> ...) — SequenceMatcher ratio
    #: แบบ containment = 2n/(m+n) ~ 0.67 จึง escape threshold ใดๆ ที่ไม่ตัดประโยคใหม่
    #: หมายเหตุ: normalize ตัดสระ/การันต์ (Mn) ทิ้ง -> "ขอบคุณค่ะ" เหลือ 7 ตัว
    #: จึงตั้ง 6 (คำสั้นๆ อย่าง "นิสัย" เหลือ 3 — ยังปลอดภัยจาก false positive)
    _MIN_CONTAIN_LEN = 6

    def accept(self, text: str) -> bool:
        """True = ข้อความใหม่ (ให้แสดง); False = ซ้ำข้อความล่าสุด (ให้ตัดทิ้ง)."""
        import difflib

        norm = self._normalize(text)
        if not norm:
            return False
        for prev in self._recent:
            if difflib.SequenceMatcher(None, norm, prev).ratio() >= self._similarity:
                return False
            # bug #44 B: ข้อความใหม่มีข้อความเดิมครบทั้งก้อน (โตจาก phrase เดิม)
            if (len(prev) >= self._MIN_CONTAIN_LEN and prev in norm
                    and norm != prev):
                return False
        self._recent.append(norm)
        if len(self._recent) > self._history:
            del self._recent[0]
        return True


# --- บั๊ก #43: confidence + script gate + language lock (หน้า Record) ---------
# อาการที่แก้ (screenshot 2026-12-15): บรรยาย/พูดไทยแต่ STT output จีน/ญี่ปุ่น/
# เกาหลีปนสลับกับไทย + ท่อนอังกฤษที่ไม่เกี่ยวกับเนื้อหา — ต้นเหตุ: stt_language=''
# (auto) ทำให้ Whisper detect ภาษาแยกต่อหน้าต่าง 5 วิ + ท่อนเพลง/ไม่ชัดถูกแสดงไว้

#: ช่วง unicode ของสคริปต์หลัก — ใช้ตรวจ "ภาษาแปลกปลอม" เทียบภาษาที่ล็อกไว้
_SCRIPT_RANGES: tuple[tuple[str, tuple[tuple[int, int], ...]], ...] = (
    ("thai", ((0x0E00, 0x0E7F),)),
    ("latin", ((0x0041, 0x005A), (0x0061, 0x007A), (0x00C0, 0x024F))),
    ("han", ((0x3400, 0x4DBF), (0x4E00, 0x9FFF), (0xF900, 0xFAFF))),
    ("kana", ((0x3040, 0x309F), (0x30A0, 0x30FF), (0xFF66, 0xFF9D))),
    ("hangul", ((0x1100, 0x11FF), (0x3130, 0x318F), (0xAC00, 0xD7AF))),
    ("cyrillic", ((0x0400, 0x04FF),)),
    ("arabic", ((0x0600, 0x06FF),)),
)

#: สคริปต์ที่คาดหวังต่อภาษา — ภาษาไทยมักปนคำอังกฤษ/ตัวเลขได้ จึงรวม latin ด้วย
_LANG_SCRIPTS: dict[str, set[str]] = {
    "th": {"thai", "latin"},
    "en": {"latin"},
    "ja": {"han", "kana", "latin"},
    "zh": {"han", "latin"},
    "ko": {"hangul", "latin"},
    "ru": {"cyrillic", "latin"},
}


def script_of(ch: str) -> str | None:
    """ชื่อสคริปต์ของอักษรตัวเดียว (pure) — ไม่รู้จักคืน None."""
    o = ord(ch)
    for name, ranges in _SCRIPT_RANGES:
        for lo, hi in ranges:
            if lo <= o <= hi:
                return name
    return None


def foreign_ratio(text: str, expected: set[str]) -> float:
    """สัดส่วนอักษร (alpha) ที่อยู่นอกสคริปต์ที่คาดหวัง 0..1 (pure).

    อักษรที่ตรวจสคริปต์ไม่ได้ (เช่น Greek) ไม่นับเข้าทั้งสองข้าง — กันตัดผิด;
    ข้อความที่ไม่มีอักษรเลยคืน 0.0 (ไม่ถูก gate จากสคริปต์)
    """
    total = foreign = 0
    for ch in text:
        if not ch.isalpha():
            continue
        s = script_of(ch)
        if s is None:
            continue
        total += 1
        if s not in expected:
            foreign += 1
    return foreign / total if total else 0.0


def repeated_unit(text: str, min_unit: int = 3) -> bool:
    """True = ข้อความ (หลัง normalize) คือหน่วยเดิมซ้ำ >= 2 ครั้งติดกัน (pure).

    บั๊ก #44: hallucination แบบเพลง/เสียงค้างมักวนคำสั้น (เช่น "ขอบคุณค่ะ"
    x2-3 ต่อท่อน) — ตรวจแบบ exact-periodic ก่อน ไม่ต้องพึ่ง stats;
    ข้อความที่ซ้ำแบบมีคำแทรก (gzip compression_ratio) จัดการที่ gate ต่อ

    บั๊ก #45 B: ตรวจทั้งข้อความจับคำไทยสั้นไม่ได้ — normalize ตัดสระ/การันต์
    (Mn) ทิ้ง "ติด" เหลือ "ตด" (2 ตัว < min_unit 3) และคำซ้ำอยู่กลางประโยค
    ("ติดติดติด มันค่าย" — evidence manual check 2026-12-17) จึงตรวจเพิ่ม 2 ทาง:
    (ก) หน่วยเดิมซ้ำ >= 3 ครั้งภายในคำเดียว (min_unit 2 ต่อ token)
    (ข) คำเดิม (> 1 อักษรดิบ) ปรากฏ >= 3 ครั้งในประโยคเดียวกัน
    """
    norm = RepeatGuard._normalize(text)
    n = len(norm)
    if (n >= min_unit * 2
            and any(n % u == 0 and norm == norm[:u] * (n // u)
                    for u in range(min_unit, n // 2 + 1))):
        return True
    # --- bug #45 B: ตรวจรายคำ ---
    counts: dict[str, int] = {}
    for tok in text.split():
        tnorm = RepeatGuard._normalize(tok)
        m = len(tnorm)
        if m >= 4 and any(m % u == 0 and m // u >= 3 and tnorm == tnorm[:u] * (m // u)
                          for u in range(2, m // 3 + 1)):
            return True
        raw = tok.lower()
        if len(raw) >= 2:
            counts[raw] = counts.get(raw, 0) + 1
            if counts[raw] >= 3:
                return True
    return False


class SegmentGate:
    """บั๊ก #43: gate คุณภาพข้อความเป็นท่อน + ล็อกภาษาทั้งเซสชัน (pure + stateful).

    - **language lock**: โหมด auto — บั๊ก #46 B เปลี่ยนจาก "ล็อกทันทีที่หน้าต่าง
      แรกที่ speech-like" เป็น **consensus**: ภาษาที่ต้องมีหน้าต่างเสียงตรงกัน
      ≥ consensus_votes หน้าต่าง (ดู observe_language) — หน้าต่างเพลงที่ detect
      กระจัดกระจายจะล็อกไม่ได้, เสียงจริงที่ language สอดคล้องจะล็อกเร็ว
      → Whisper ไม่ detect ภาษาแยกต่อหน้าต่างอีก (จีน/อังกฤษปนไทยหมดไป)
    - **confidence gate**: ตัด segment ที่ no_speech_prob > max_no_speech หรือ
      avg_logprob < min_logprob (เพลง/เสียงไม่ชัด — hallucination มักอยู่ที่นี่)
    - **script gate**: ภาษาที่ล็อกแล้ว + ท่อนที่อักษรส่วนใหญ่เป็นสคริปต์แปลก
      (เช่น จีน/ญี่ปุ่น/เกาหลีสลับมากลางบทไทย) → ตัด
    - stats เป็น None (engine ปลอม/เทสต์) → ข้าม confidence gate (ไม่ตัด)
    """

    def __init__(self, language: str = "", *, max_no_speech: float = 0.60,
                 min_logprob: float = -1.30, foreign_ratio: float = 0.5,
                 min_alpha: int = 2, max_compression: float = 2.6,
                 min_lock_prob: float = 0.35, strong_prob: float = 0.50,
                 consensus_votes: int = 2):
        self.locked_language = language      # จาก config ถ้าผู้ใช้ระบุไว้
        self.lock_source = "config" if language else ""  # config | auto | ""
        self._max_no_speech = max_no_speech
        self._min_logprob = min_logprob
        self._foreign_ratio = foreign_ratio
        self._min_alpha = min_alpha
        # บั๊ก #44:gzip compression ratio เกินค่านี้ = ข้อความวนซ้ำ (hallucination);
        # จูนจากผลวัดจริง (region probe 2026-12-15): บรรยายไทยจริง compr สูงสุด
        # 2.39 -> ตั้ง 2.6 (ไม่ตัดของจริง, จับ loop หนักซึ่งมัก > 2.7; upstream FW ใช้ 2.4)
        self._max_compression = max_compression
        # บั๊ก #46 B: พารามิเตอร์ consensus lock — จูนจาก probe หน้าต่าง 5 วิ
        # 96 หน้าต่างของไฟล์ปัญหา (record_20261217_082809.wav, 2026-12-17):
        # hallucination เพลง = es 0.27 (ใต้ floor) + detect กระจาย; เสียงไทยจริง =
        # th 0.72-0.95 สอดคล้องกัน → ล็อกที่ ~60 วิของไฟล์นั้น
        self._min_lock_prob = min_lock_prob
        self._strong_prob = strong_prob
        self._consensus_votes = consensus_votes
        self._lang_votes: dict[str, int] = {}
        self.dropped_unclear = 0
        self.dropped_foreign = 0
        self.dropped_repetitive = 0

    @property
    def expected_scripts(self) -> set[str]:
        if not self.locked_language:
            return set()
        return _LANG_SCRIPTS.get(self.locked_language, {"latin"})

    def is_speech_like(self, avg_logprob: float | None,
                       no_speech_prob: float | None) -> bool:
        """True = น่าจะเป็นเสียงพูดจริง (stats ไม่มี = เชื่อว่าใช่ — ไม่ตัด)."""
        too_silent = no_speech_prob is not None and no_speech_prob > self._max_no_speech
        too_unconfident = avg_logprob is not None and avg_logprob < self._min_logprob
        return not (too_silent or too_unconfident)

    def observe_language(self, language: str, segments,
                         probability: float | None = None) -> bool:
        """บั๊ก #46 B: consensus lock — ต้อง ≥ consensus_votes หน้าต่างเสียงตรงกัน.

        กฎเดิม (#43) ล็อกทันทีที่หน้าต่างแรกที่มี segment speech-like — หลักฐานปัญหา
        (เซสชัน 2026-12-17 08:19): หน้าต่าง 5 วิแรกเป็นเพลง → Whisper hallucinate
        'es' ที่ probability 0.27 (segment ผ่าน confidence gate nsp/lp) → ล็อก
        สเปนทั้งเซสชัน + full-pass ทั้งที่วิดีโอเป็นไทย; faster-whisper detect
        ไม่ผ่าน threshold 0.5 จะ fallback คืนภาษา "น่าจะใช่ที่สุด" เสมอ (prob ต่ำ)
        — เดิม engine ทิ้งความมั่นใจนี้ทิ้ง

        หน้าต่างได้ 1 คะแนนเมื่อมี segment และ:
        - probability เป็น None (engine ไม่รายงาน — fake/เทสต์): นับแบบเดิม
        - หรือ probability >= min_lock_prob และ (มี segment speech-like
          หรือ probability >= strong_prob) — hallucination เพลงที่ detect
          กระจาย (te/jw/en/ko...) จะสะสมคะแนนไม่ทัน เสียงจริงที่ language
          ตรงกันจะครบ consensus เร็ว

        True = เพิ่งล็อก (เปลี่ยนภาษาที่ล็อกแล้วไม่ได้)
        """
        if self.locked_language or not language or not segments:
            return False
        if probability is not None:
            if probability < self._min_lock_prob:
                return False
            speech_like = any(self.is_speech_like(getattr(s, "avg_logprob", None),
                                                  getattr(s, "no_speech_prob", None))
                              for s in segments)
            if not (speech_like or probability >= self._strong_prob):
                return False
        self._lang_votes[language] = self._lang_votes.get(language, 0) + 1
        if self._lang_votes[language] >= self._consensus_votes:
            self.locked_language = language
            self.lock_source = "auto"
            return True
        return False

    def keep(self, text: str, avg_logprob: float | None = None,
             no_speech_prob: float | None = None,
             compression_ratio: float | None = None) -> bool:
        """True = แสดง/ส่งต่อ; False = ตัด (นับสถิติตามเหตุผล).

        ลำดับ: confidence -> ความซ้ำ (exact-unit หรือ compression ratio) -> สคริปต์
        """
        if not self.is_speech_like(avg_logprob, no_speech_prob):
            self.dropped_unclear += 1
            return False
        # บั๊ก #44 A: ข้อความวนซ้ำ — exact unit ซ้ำ หรือ gzip ratio สูง
        if repeated_unit(text):
            self.dropped_repetitive += 1
            return False
        if (compression_ratio is not None
                and compression_ratio > self._max_compression):
            self.dropped_repetitive += 1
            return False
        if self.locked_language:
            if self.locked_language in ("th", "en"):
                # บั๊ก #44 C: strict — ภาษาไทย/อังกฤษไม่ควรมีอักษรสคริปต์อื่นเลย
                # แม้เพียงตัวเดียว (จับปนไซริลลิก 1-2 ตัวที่ escape ratio gate เดิม)
                if any(s not in self.expected_scripts
                       for ch in text if ch.isalpha()
                       for s in (script_of(ch),) if s is not None):
                    self.dropped_foreign += 1
                    return False
            else:
                known_alpha = sum(1 for ch in text if ch.isalpha() and script_of(ch))
                if (known_alpha >= self._min_alpha
                        and foreign_ratio(text, self.expected_scripts) > self._foreign_ratio):
                    self.dropped_foreign += 1
                    return False
        return True


def gate_info_text(gate: SegmentGate) -> str:
    """บรรทัดสถานะ gate สำหรับ GUI (pure — test ได้): ภาษาที่ล็อก + จำนวนที่ตัด."""
    parts: list[str] = []
    if gate.locked_language:
        label = "ล็อกตามการตั้งค่า" if gate.lock_source == "config" else "ล็อกทั้งเซสชัน"
        parts.append(f"ภาษา: {gate.locked_language} ({label})")
    elif gate.lock_source == "":
        # บั๊ก #46 B: แสดงความคืบหน้า consensus (ผู้ใช้เห็นว่ากำลังนับคะแนนภาษา)
        top = max(gate._lang_votes.items(), key=lambda kv: kv[1], default=None)
        if top:
            parts.append(f"กำลังยืนยันภาษา {top[0]} "
                         f"({min(top[1], gate._consensus_votes)}/{gate._consensus_votes})")
        else:
            parts.append("กำลังระบุภาษาจากช่วงเสียงแรก (จะล็อกภาษาทั้งเซสชันเมื่อพบเสียงพูด)")
    total = (gate.dropped_unclear + gate.dropped_foreign
             + gate.dropped_repetitive)
    if total:
        parts.append(f"ตัดท่อนที่ไม่ควรแสดง {total} (ไม่ชัด/เพลง {gate.dropped_unclear}, "
                     f"ซ้ำ {gate.dropped_repetitive}, สคริปต์แปลก {gate.dropped_foreign})")
    return " · ".join(parts)


def build_transcript_markdown(segments: list[tuple[float, float, str]],
                              duration_seconds: float,
                              translations: dict[tuple[float, float], str] | None = None
                              ) -> str:
    """Transcript เป็น Markdown (timestamp คลิก-อ่านได้) — ใช้ทั้ง export และ preview.

    translations (Round 4): map (start, end) -> คำแปล; แสดงเป็นบรรทัดย่อยใต้ท่อนต้นฉบับ.
    """
    lines = [
        "---",
        "title: Realtime Transcript (Record)",
        f"duration_seconds: {round(duration_seconds, 1)}",
        f"generated: {time.strftime('%Y-%m-%d %H:%M:%S')}",
        "---",
        "",
        "# Realtime Transcript",
        "",
    ]
    translations = translations or {}
    for start, end, text in segments:
        lines.append(f"- **[{format_timestamp(start)} → {format_timestamp(end)}]** {text}")
        tr = translations.get((start, end))
        if tr:
            lines.append(f"  - **แปล:** {tr}")
    if not segments:
        lines.append("_(ไม่พบข้อความเสียงระหว่าง การอัด)_")
    return "\n".join(lines) + "\n"


def auto_save_record_wav(wav_path: Path, output_dir: str, stamp: str) -> Path | None:
    """บั๊ก #45 C: สำเนา .wav ของเซสชันไว้ที่ถาวรโดยอัตโนมัติ (pure-ish — test ได้).

    เหตุผล: เสียงอัดผ่าน loopback คุณภาพขึ้นกับเครื่องที่เล่น และตอนวินิจฉัย
    ปัญหา STT ในอนาคตเราต้อง re-probe เสียงเดิม — แต่ไฟล์เดิมอยู่ใน temp dir
    ที่ถูกลบเมื่อปิด app (ผู้ใช้ต้องกด "บันทึกไฟล์เสียง" ทุกครั้งซึ่งมักลืม)

    บันทึกที่ cfg.output_dir ถ้าตั้งไว้ ไม่งั้น %LOCALAPPDATA%\\VideoToMarkdownAI
    \\recordings\\ — ความล้มเหลว (disk full/no permission) คืน None ไม่ interrupt
    การอัด/ถอดเสียง
    """
    try:
        if output_dir and output_dir.strip():
            dest_dir = Path(output_dir.strip())
        else:
            from ..core.config import app_data_dir
            dest_dir = app_data_dir() / "recordings"
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / f"record_{stamp}.wav"
        dest.write_bytes(wav_path.read_bytes())
        return dest
    except OSError:
        return None


class _RecordBridge(QtCore.QObject):
    """Worker thread -> GUI thread: level meter, segment, สถานะจบ, error (bug #31 pattern)."""

    level = QtCore.Signal(float)          # 0..1
    segment = QtCore.Signal(float, float, str)  # start, end, text
    recorder_error = QtCore.Signal(str)
    recorder_done = QtCore.Signal(str, float)   # wav path, duration
    translation = QtCore.Signal(float, float, str)   # Round 4: start, end, translated
    translation_error = QtCore.Signal(str)          # Round 4: fail_once -> หยุดแปล (ไม่ spam)
    stt_info = QtCore.Signal(str)                   # บั๊ก #43: สถานะ gate/ภาษา (เปลี่ยนเมื่อไหร่ค่อย emit)
    # บั๊ก #45: full-pass ท้ายเซสชัน + auto-save wav
    fullpass_status = QtCore.Signal(str)            # สถานะระหว่างสรุปฉบับเต็ม
    fullpass_result = QtCore.Signal(object)         # payload: (segments, duration, translations)
    fullpass_error = QtCore.Signal(str)             # ฉบับเต็มล้มเหลว -> คงฉบับ realtime
    auto_saved = QtCore.Signal(str)                 # path .wav ที่ save อัตโนมัติแล้ว


class RecordPage(QtWidgets.QWidget):
    def __init__(self, cfg: AppConfig):
        super().__init__()
        self.cfg = cfg
        self._bridge = _RecordBridge(self)
        self._bridge.level.connect(self._on_level)
        self._bridge.segment.connect(self._on_segment)
        self._bridge.recorder_error.connect(self._on_error)
        self._bridge.recorder_done.connect(self._on_done)
        self._bridge.translation.connect(self._on_translation)
        self._bridge.translation_error.connect(self._on_translation_error)
        self._bridge.stt_info.connect(self._on_stt_info)
        self._bridge.fullpass_status.connect(self._on_fullpass_status)
        self._bridge.fullpass_result.connect(self._on_fullpass_result)
        self._bridge.fullpass_error.connect(self._on_fullpass_error)
        self._bridge.auto_saved.connect(self._on_auto_saved)

        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()
        self._stt_stop = threading.Event()
        self._recorded_wav: Path | None = None
        self._recorded_duration = 0.0
        self._segments: list[tuple[float, float, str]] = []
        # Round 4: translation state — key = (start, end) ของท่อนต้นฉบับ
        self._translations: dict[tuple[float, float], str] = {}
        self._translate_queue: queue.Queue[tuple | None] = queue.Queue()
        self._translate_thread: threading.Thread | None = None
        self._translate_enabled = False
        self._translate_lang_choice = LANG_CHOICE_AUTO
        # บั๊ก #45: สถานะ full-pass ท้ายเซสชัน — _stt_engine/_locked_language
        # ถูก set โดย worker thread (อ่านได้หลัง join = happens-before ปลอดภัย)
        self._stt_engine = None
        self._locked_language = ""
        self._fullpass_error = ""
        self._auto_saved_path = ""

        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(28, 24, 28, 24)
        lay.setSpacing(12)
        h = QtWidgets.QLabel("Record — อัดเสียงจากลำโพง")
        h.setObjectName("h2")
        hint = QtWidgets.QLabel(
            "ถอดเสียง (STT) ทำงานในเครื่องเท่านั้น — เสียงไม่ออกนอกเครื่อง; "
            "ระหว่างอัดข้อความจะขึ้นแบบ realtime")
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        lay.addWidget(h)
        lay.addWidget(hint)

        # --- การ์ดควบคุม ---
        card = QtWidgets.QFrame()
        card.setObjectName("card")
        cl = QtWidgets.QVBoxLayout(card)
        cl.setContentsMargins(20, 16, 20, 16)
        cl.setSpacing(10)
        ct = QtWidgets.QLabel("การอัดเสียง")
        ct.setObjectName("cardTitle")
        cl.addWidget(ct)

        row_dev = QtWidgets.QHBoxLayout()
        row_dev.addWidget(QtWidgets.QLabel("แหล่งเสียง (loopback):"))
        self.device_combo = QtWidgets.QComboBox()
        self.device_combo.setSizeAdjustPolicy(QtWidgets.QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.device_combo.setMinimumContentsLength(20)
        self.btn_refresh = QtWidgets.QPushButton("รีเฟรช")
        self.btn_refresh.clicked.connect(self.refresh_devices)
        row_dev.addWidget(self.device_combo, 1)
        row_dev.addWidget(self.btn_refresh)
        cl.addLayout(row_dev)

        row_ctrl = QtWidgets.QHBoxLayout()
        self.btn_record = QtWidgets.QPushButton("Record")
        self.btn_record.setObjectName("primary")
        self.btn_stop = QtWidgets.QPushButton("Stop")
        self.elapsed = QtWidgets.QLabel("00:00")
        self.elapsed.setObjectName("h2")
        self.level_bar = QtWidgets.QProgressBar()
        self.level_bar.setRange(0, 100)
        self.level_bar.setTextVisible(False)
        self.btn_record.clicked.connect(self.start_recording)
        self.btn_stop.clicked.connect(self.stop_recording)
        row_ctrl.addWidget(self.btn_record)
        row_ctrl.addWidget(self.btn_stop)
        row_ctrl.addWidget(self.elapsed)
        row_ctrl.addWidget(self.level_bar, 1)
        cl.addLayout(row_ctrl)
        # --- Round 4: realtime translation (opt-in ชัดเจน + badge ปลายทาง) ---
        row_tr = QtWidgets.QHBoxLayout()
        self.translate_check = QtWidgets.QCheckBox("แปล realtime")
        self.translate_lang = QtWidgets.QComboBox()
        self.translate_lang.addItem("อัตโนมัติ (สลับตามภาษาต้นฉบับ)", LANG_CHOICE_AUTO)
        self.translate_lang.addItem("อังกฤษ", LANG_CHOICE_EN)
        self.translate_lang.addItem("ไทย", LANG_CHOICE_TH)
        self.translate_check.toggled.connect(self.refresh_translation_gate)
        row_tr.addWidget(self.translate_check)
        row_tr.addWidget(self.translate_lang)
        row_tr.addStretch(1)
        cl.addLayout(row_tr)
        self.translate_dest = QtWidgets.QLabel("")
        self.translate_dest.setObjectName("hint")
        self.translate_dest.setWordWrap(True)
        cl.addWidget(self.translate_dest)
        # สถานะการถอดเสียงค้าง (bug #41): Stop แล้ว STT ยังถอด backlog ต่อ
        self.status_label = QtWidgets.QLabel("")
        self.status_label.setObjectName("hint")
        self.status_label.setWordWrap(True)
        cl.addWidget(self.status_label)
        lay.addWidget(card)

        # --- บั๊ก #43: สถานะ gate การถอด (ภาษาที่ล็อก + จำนวนท่อนที่ตัด) ---
        self.stt_info = QtWidgets.QLabel("")
        self.stt_info.setObjectName("hint")
        self.stt_info.setWordWrap(True)
        lay.addWidget(self.stt_info)

        # --- transcript realtime ---
        self.transcript = QtWidgets.QPlainTextEdit()
        self.transcript.setReadOnly(True)
        self.transcript.setPlaceholderText(
            "ข้อความที่ถอดได้จะแสดงที่นี่แบบ realtime (ช่วงละ ~5 วินาที)")
        lay.addWidget(self.transcript, 1)

        # --- save (เปิดหลังอัดจบ) ---
        row_save = QtWidgets.QHBoxLayout()
        self.btn_save_wav = QtWidgets.QPushButton("บันทึกไฟล์เสียง (.wav)…")
        self.btn_save_md = QtWidgets.QPushButton("บันทึก Transcript (.md)…")
        self.btn_save_wav.clicked.connect(self._save_wav)
        self.btn_save_md.clicked.connect(self._save_md)
        row_save.addWidget(self.btn_save_wav)
        row_save.addWidget(self.btn_save_md)
        row_save.addStretch(1)
        lay.addLayout(row_save)

        self._timer = QtCore.QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._tick_elapsed)
        self._start_time = 0.0

        self.refresh_devices()
        self.refresh_translation_gate()
        self.set_running(False)
        self._set_save_enabled(False)

    # ------------------------------------------------------------------
    # device list
    def refresh_devices(self):
        from ..audio.capture import default_loopback, list_loopback_devices

        self.device_combo.clear()
        try:
            devices = list_loopback_devices()
        except Exception as e:  # ไม่มี package / ไม่มีอุปกรณ์
            self.device_combo.addItem("(ไม่พบอุปกรณ์ loopback)", None)
            self._device_hint(str(e))
            return
        if not devices:
            self.device_combo.addItem("(ไม่พบอุปกรณ์ loopback)", None)
            return
        for d in devices:
            self.device_combo.addItem(f"{d.name} ({d.sample_rate} Hz)", d)
        dl = default_loopback()
        if dl is not None:
            idx = self.device_combo.findData(dl)
            if idx >= 0:
                self.device_combo.setCurrentIndex(idx)

    def _device_hint(self, msg: str):
        self.transcript.setPlaceholderText(f"โหลดรายการอุปกรณ์ไม่สำเร็จ: {msg}")

    # ------------------------------------------------------------------
    # Round 4: translation gate (privacy — ผู้ใช้ต้องเห็นปลายทางก่อนเปิดใช้)
    def refresh_translation_gate(self):
        """อัปเดต badge ปลายทาง + ล็อก/ปลดล็อก combo; ถ้า gate ไม่ผ่านและผู้ใช้
        ติ๊กเปิดอยู่ → ปลดติ๊กให้ (ไม่ปล่อยมีการแปลเงียบๆ ที่ผู้ใช้ไม่ตั้งใจ)."""
        ok, reason, dest = translation_availability(self.cfg)
        self.translate_lang.setEnabled(ok)
        if ok:
            self.translate_dest.setText(
                f"การแปลจะส่งข้อความ (ไม่ใช่ไฟล์เสียง) ไปที่: {dest} — "
                "ตรวจสอบว่า trusting provider นี้ก่อนเปิดใช้")
            if not self.translate_check.isEnabled():
                self.translate_check.setEnabled(True)
        else:
            self.translate_dest.setText(f"การแปลใช้ไม่ได้: {reason}")
            if self.translate_check.isChecked():
                self.translate_check.blockSignals(True)
                self.translate_check.setChecked(False)
                self.translate_check.blockSignals(False)

    # ------------------------------------------------------------------
    # record control
    def start_recording(self):
        from ..licensing import ui_require_active

        if not ui_require_active(self):
            return
        dev = self.device_combo.currentData()
        if dev is None:
            QtWidgets.QMessageBox.warning(self, "Record", "ไม่พบอุปกรณ์ loopback — กดรีเฟรชแล้วลองใหม่")
            return
        self.transcript.clear()
        self._segments = []
        self._translations = {}
        self._recorded_wav = None
        self._recorded_duration = 0.0
        self._stop_event.clear()
        self._stt_stop.clear()
        # Round 4: snapshot สถานะแปลตอนเริ่ม (คอนโทรลล็อกระหว่างอัด — ค่าไม่เปลี่ยนกลางทาง)
        self._translate_enabled = self.translate_check.isChecked()
        self._translate_lang_choice = self.translate_lang.currentData() or LANG_CHOICE_AUTO
        # บั๊ก #45: รีเซ็ตสถานะ full-pass/wav ของเซสชันก่อน
        self._stt_engine = None
        self._locked_language = ""
        self._fullpass_error = ""
        self._auto_saved_path = ""
        while not self._translate_queue.empty():
            self._translate_queue.get_nowait()
        self.set_running(True)
        self._set_save_enabled(False)
        self._start_time = time.time()
        self.elapsed.setText("00:00")
        self.status_label.setText("")
        self.stt_info.setText("")
        self._timer.start()
        if self._translate_enabled:
            self._translate_thread = threading.Thread(target=self._run_translation,
                                                      name="videomd-translate", daemon=True)
            self._translate_thread.start()
        self._thread = threading.Thread(target=self._run_recorder, args=(dev,),
                                        name="videomd-record", daemon=True)
        self._thread.start()

    def stop_recording(self):
        self._stop_event.set()
        self.btn_stop.setEnabled(False)  # กันกดซ้ำระหว่างรอ worker ปิดตัว
        # bug #41: การอัดจบทันทีที่กด Stop — จับเวลาเลย ไม่ต้องรอ STT ถอด backlog
        # (ถ้ารอจนถอดหมด ผู้ใช้จะเห็นเวลายังเดิน + ข้อความยังขึ้นต่อ ดูเหมือนยังไม่หยุด)
        self._timer.stop()
        secs = int(time.time() - self._start_time)
        self.elapsed.setText(f"{secs // 60:02d}:{secs % 60:02d}")
        self.status_label.setText("กด Stop แล้ว — กำลังถอดเสียงส่วนที่เหลือ (ข้อความจะขึ้นต่อจนครบ)…")

    def set_running(self, running: bool):
        """Gating ปุ่ม/combo ตามสถานะ — แยกเป็นเมธอดเพื่อทดสอบได้ไม่ต้องมี thread จริง."""
        self.btn_record.setEnabled(not running)
        self.btn_stop.setEnabled(running)
        self.device_combo.setEnabled(not running)
        self.btn_refresh.setEnabled(not running)
        # Round 4: คอนโทรลล็อกระหว่างอัด (ค่า snapshot ไปแล้วตอน start);
        # ปลดล็อกตาม gate จริงของ provider (ไม่ enabled ซ้อนเมื่อ gate ไม่ผ่าน)
        if running:
            self.translate_check.setEnabled(False)
            self.translate_lang.setEnabled(False)
        else:
            self.translate_check.setEnabled(True)
            self.refresh_translation_gate()

    def _tick_elapsed(self):
        secs = int(time.time() - self._start_time)
        self.elapsed.setText(f"{secs // 60:02d}:{secs % 60:02d}")

    # ------------------------------------------------------------------
    # worker threads (capture + STT) — ไม่แตะ widget ตรง (bug #31)
    def _run_recorder(self, dev):
        from ..audio.capture import Recorder

        tmpdir = Path(tempfile.mkdtemp(prefix="videomd_record_"))
        wav_path = tmpdir / "recording.wav"
        windows_dir = tmpdir / "windows"
        rec = Recorder(dev, wav_path, windows_dir, stop_event=self._stop_event,
                       on_level=self._bridge.level.emit)
        try:
            # STT thread: กินหน้าต่างจาก queue -> transcribe -> emit
            stt = threading.Thread(target=self._run_stt, args=(rec.window_queue,),
                                   name="videomd-stt", daemon=True)
            stt.start()
            duration = rec.run()  # บล็อกจน stop_event (sentinel ออกใน finally ของ run)
            # บั๊ก #47 C: diagnostics — ความยาวไฟล์ vs เวลา wall (ratio >> 1 = อัดเสีย)
            wall = time.time() - self._start_time
            log.info("record capture finished: wall=%.1fs file=%.1fs ratio=%.3f",
                     wall, duration, (duration / wall) if wall > 0 else 0.0)
            self._stt_stop.set()
            stt.join(timeout=300)
            self._recorded_duration = duration
            # บั๊ก #45 C: สำเนา .wav ไว้ถาวรเผื่อวินิจฉัย (worker thread — ไม่แตะ widget)
            saved = auto_save_record_wav(wav_path, self.cfg.output_dir,
                                         time.strftime("%Y%m%d_%H%M%S"))
            if saved is not None:
                self._bridge.auto_saved.emit(str(saved))
            # บั๊ก #45 A: สรุปฉบับเต็ม pass เดียว (ก่อน recorder_done เพื่อให้
            # GUI แสดงสถานะครบ) — บั๊ก #48 B: ปุ่มบันทึกถูกเปิดตั้งแต่
            # auto_saved (_on_auto_saved) ไม่รอจนจบ full-pass อีก
            self._run_full_pass(wav_path, duration)
            self._bridge.recorder_done.emit(str(wav_path), duration)
        except Exception as e:
            self._stt_stop.set()
            self._bridge.recorder_error.emit(str(e))

    def _run_stt(self, window_queue):
        from ..audio.capture import WINDOW_SECONDS, offset_segments
        from ..transcription.whisper_engine import STTOptions, WhisperEngine

        try:
            engine = WhisperEngine(STTOptions(
                model=self.cfg.stt_model,
                device=self.cfg.stt_device,
                compute_type=self.cfg.stt_compute_type,
                language=self.cfg.stt_language,
                vad=self.cfg.stt_vad,
            ))
        except Exception:
            self._finish_translation_queue()
            return
        # บั๊ก #45 A: เก็บ engine ไว้ให้ full-pass ท้ายเซสชันใช้ต่อ
        # (โมเดลโหลดแล้ว + ภาษาถูก lock ในเซสชันนี้แล้ว — thread เดิม join แล้วจึงปลอดภัย)
        self._stt_engine = engine
        context = ""  # Round 4.1: initial_prompt ต่อเนื่องข้ามหน้าต่าง STT
        guard = RepeatGuard()  # บั๊ก #42: ตัด hallucination loop (ข้อความซ้ำข้ามหน้าต่าง)
        # บั๊ก #43: ผู้ใช้ระบุภาษาไว้ (stt_language) = ล็อกตั้งแต่ต้น; "" = auto -> ล็อกเอง
        gate = SegmentGate(language=(self.cfg.stt_language or "").strip().lower())
        last_info: str | None = None
        while True:
            try:
                item = window_queue.get(timeout=0.2)
            except Exception:  # queue.Empty
                if self._stt_stop.is_set() and window_queue.empty():
                    break
                continue
            if item is None:
                break
            try:
                # Round 4.1: สลับ context หน้าต่างก่อนเป็น initial_prompt
                t = engine.transcribe(item.wav_path, video_id="record-live",
                                      duration_seconds=WINDOW_SECONDS,
                                      initial_prompt=context)
            except Exception:
                continue
            # บั๊ก #43/#46: language lock — consensus หลายหน้าต่าง (ไม่ล็อกจาก
            # หน้าต่างเดียวเพราะเพลง hallucinate ภาษาผิดได้; ดู SegmentGate)
            if gate.observe_language(getattr(t, "language", "") or "", t.segments,
                                     getattr(t, "language_probability", None)):
                opts = getattr(engine, "options", None)
                if opts is not None and not opts.language:
                    opts.language = gate.locked_language
            texts: list[str] = []
            for seg, (start, end, _text) in zip(t.segments,
                                                offset_segments(t.segments,
                                                                item.offset_seconds),
                                                strict=True):
                if not seg.text.strip():
                    continue
                # บั๊ก #43: gate — ตัดท่อนไม่ชัด/เพลง + ท่อนสคริปต์แปลกปลอม
                # บั๊ก #44: + ความซ้ำ (exact unit / compression ratio)
                if not gate.keep(seg.text, getattr(seg, "avg_logprob", None),
                                 getattr(seg, "no_speech_prob", None),
                                 getattr(seg, "compression_ratio", None)):
                    continue
                # บั๊ก #42: guard.accept() = False -> ข้อความซ้ำ (loop) ไม่แสดง
                # และไม่เข้า context (ตัด fuel ของ loop) และไม่เข้าคิวแปล
                if not guard.accept(seg.text):
                    continue
                texts.append(seg.text)
                self._bridge.segment.emit(start, end, seg.text)
                if self._translate_enabled:
                    self._translate_queue.put((start, end, seg.text))
            if texts:
                context = rolling_context(texts[-2:])
            # บั๊ก #43: รายงานสถานะ gate ให้ GUI (emit เฉพาะเมื่อเปลี่ยน — ไม่ spam)
            info = gate_info_text(gate)
            if info != last_info:
                last_info = info
                self._bridge.stt_info.emit(info)
        # บั๊ก #45 A: ภาษาที่ล็อกทั้งเซสชัน -> full-pass ใช้บังคับ engine ด้วย
        self._locked_language = gate.locked_language
        self._finish_translation_queue()

    def _run_full_pass(self, wav_path: Path, duration: float):
        """บั๊ก #45 A: หลังอัดจบ ถอดเสียงทั้งเซสชันใน pass เดียวแทนฉบับ realtime.

        อาการที่แก้ (manual check 2026-12-17): เส้นทาง realtime ถอดแยกหน้าต่าง 5 วิ
        + เสียงผ่าน loopback → บางท่อนเพี้ยน ("charter" กลายเป็นคำไทย) ทั้งที่ probe
        ไฟล์ต้นฉบับได้ข้อความสะอาด — full pass แบบเดียวกับ Queue (ผู้ใช้ยืนยันว่า
        "ได้ใจความครบถ้วนกว่า") ให้ฉบับที่สะอาดกว่ามาแทนใน GUI + export

        - ใช้ engine จาก thread STT ถ้ามี (โหลดแล้ว — ประหยัดเวลาโหลดโมเดล);
          ไม่มี (STT engine fail ตั้งแต่ต้น) → สร้างใหม่
        - บั๊ก #46 C: ภาษาในโหมด auto = สันนิษฐานจากทั้งไฟล์ใหม่ทุกครั้ง
          (detect_language หลาย slice + pick_language_vote) ไม่สืบทอด lock
          realtime; ภาษาใน config = บังคับตามเดิม; vote ไม่ผ่านเกณฑ์ = auto + เตือน
        - ผ่าน SegmentGate + RepeatGuard ชุดเดียวกับ realtime (logic เดิมที่ test แล้ว)
        - เปิดแปล realtime ไว้ → แปลฉบับเต็มซ้ำด้วย (กติกา transient retry เดิม;
          ไม่มี fallback ข้าม provider — AC-10)
        - error → emit fullpass_error: GUI คงฉบับ realtime ไว้ (ไม่มีข้อมูลหาย)
        """
        from ..transcription.whisper_engine import (
            STTOptions,
            WhisperEngine,
            pick_language_vote,
        )

        self._bridge.fullpass_status.emit(
            "กำลังสรุปฉบับเต็ม: ถอดเสียงทั้งเซสชันใน pass เดียว "
            "(บน CPU ใช้เวลาหลายเท่าความยาวไฟล์ — จะแสดง % และความคืบหน้าด้านล่าง, "
            "ระหว่างรอบันทึกฉบับ realtime หรือใช้เมนูอื่นได้)")
        cfg_lang = (self.cfg.stt_language or "").strip().lower()
        log.info("full-pass start: file=%s duration=%.1fs cfg_lang=%r",
                 wav_path, duration, cfg_lang)
        engine = self._stt_engine
        if engine is None:
            try:
                engine = WhisperEngine(STTOptions(
                    model=self.cfg.stt_model,
                    device=self.cfg.stt_device,
                    compute_type=self.cfg.stt_compute_type,
                    language=cfg_lang,
                    vad=self.cfg.stt_vad,
                ))
            except Exception as e:
                log.error("full-pass: สร้าง engine STT ไม่ได้: %s", e)
                self._bridge.fullpass_error.emit(f"สร้าง engine STT ไม่ได้: {e}")
                return
        # บั๊ก #46 C: โหมด auto ไม่สืบทอด language lock จาก realtime —
        # สันนิษฐานภาษาจากทั้งไฟล์ (detect หลาย slice + ลงคะแนน) เพราะ lock
        # เก่าอาจมาจากเสียงเพลงช่วงต้น (หลักฐาน: เซสชัน 2026-12-17 08:19
        # ล็อก 'es' ที่ prob 0.27 → ทั้งฉบับสเปน ทั้งที่วิดีโอไทย);
        # ภาษาที่ผู้ใช้ระบุใน config = เคารพตามเดิม (ไม่ vote)
        effective_language = cfg_lang
        if not effective_language:
            detector = getattr(engine, "detect_language_votes", None)
            try:
                votes = detector(wav_path) if callable(detector) else []
            except Exception:
                votes = []
            effective_language = pick_language_vote(votes)
            log.info("full-pass language vote: votes=%r -> %r",
                     votes, effective_language or "(auto)")
            if not effective_language:
                self._bridge.fullpass_status.emit(
                    "ไม่พอสันนิษฐานภาษาได้แบบมั่นใจ — ฉบับเต็มอาจปนภาษา; "
                    "ถ้าผลผิด ให้ตั้งภาษาใน Settings แล้วอัด/ถอดใหม่")
        opts = getattr(engine, "options", None)
        if opts is not None:
            # รีเซ็ต lock ที่ค้างจาก realtime (บั๊ก #46 C) — ใช้ภาษาที่
            # สันนิษฐานจากทั้งไฟล์; "" = ปล่อย engine auto-detect ตามเดิม
            opts.language = effective_language
        vad_enabled = bool(getattr(opts, "vad", False))
        # บั๊ก #48 A: แสดงความคืบหน้าการถอดฉบับเต็มในสถานะ (เดิมสถานะนิ่ง
        # หลายสิบนาที → ผู้ใช้เข้าใจว่าแอปค้าง; throttle ทีละ 5% + ETA จาก
        # หลักฐาน probe: full-pass บน CPU ≈ 3-4 เท่าของความยาวไฟล์)
        prog_state = {"pct": -5, "t0": time.time()}

        def _progress(frac: float) -> None:
            frac = max(0.0, min(1.0, frac))
            pct = int(frac * 100)
            if pct >= prog_state["pct"] + 5:
                prog_state["pct"] = pct
                eta = format_fullpass_eta(time.time() - prog_state["t0"], frac)
                self._bridge.fullpass_status.emit(
                    f"กำลังถอดฉบับเต็ม… {pct}%{eta} — อย่าเพิ่งปิดแอป "
                    "(กดบันทึกไฟล์เสียง/Transcript ได้แล้ว = บันทึกฉบับ realtime)")

        try:
            t = engine.transcribe(wav_path, video_id="record-full",
                                  duration_seconds=duration,
                                  progress_callback=_progress)
        except Exception as e:
            log.exception("full-pass: transcribe ล้มเหลว: %s", wav_path)
            self._bridge.fullpass_error.emit(str(e))
            return
        log.info("full-pass transcribe(vad=%s): %d raw segments, language=%s prob=%s",
                 vad_enabled, len(t.segments), getattr(t, "language", ""),
                 getattr(t, "language_probability", None))
        segs, gate = self._gate_full_pass_segments(t, effective_language)
        # บั๊ก #47 B: ตาข่ายปลอดภัย VAD — หลักฐาน: ไฟล์อัดโดน silence padding
        # ~52% (บั๊ก capture) → VAD ลบ ~92% → 12 ท่อนที่รอดมี nsp=0.63 > gate
        # 0.60 → 0 ท่อน → transcript ว่างเปล่าทั้งที่ไฟล์มีเสียงพูด; ถ้าผ่าน
        # gate แล้วไม่เหลือท่อนเลย + ไฟล์ยาวพอ + เปิด VAD อยู่ → ถอดซ้ำโดย
        # ปิด VAD (ผ่าน gate/guard ชุดเดิม) — ไม่ให้เกิดฉบับว่างจากสาเหตุนี้
        if (not segs and vad_enabled
                and duration >= FULL_PASS_VAD_FALLBACK_MIN_SECONDS):
            self._bridge.fullpass_status.emit(
                "VAD อาจลบเสียงทั้งไฟล์ — กำลังถอดซ้ำแบบไม่ผ่าน VAD…")
            log.warning("full-pass: 0 segments after gate (duration=%.1fs, "
                        "vad=True) -> retry ด้วย vad=False", duration)
            try:
                t2 = engine.transcribe(wav_path, video_id="record-full",
                                       duration_seconds=duration, vad=False,
                                       progress_callback=_progress)
                log.info("full-pass retry(vad=False): %d raw segments",
                         len(t2.segments))
                segs, gate = self._gate_full_pass_segments(t2, effective_language)
            except Exception as e:
                # pass แรกสำเร็จ (แค่ว่าง) — retry ล้มเหลวไม่ทับผลแรก;
                # ผู้ใช้ยังเห็นฉบับ realtime/ว่างตามเดิม + มี log ให้วินิจฉัย
                log.exception("full-pass: retry vad=False ล้มเหลว: %s", e)
        log.info("full-pass gate: kept=%d dropped(unclear=%d foreign=%d repetitive=%d)",
                 len(segs), gate.dropped_unclear, gate.dropped_foreign,
                 gate.dropped_repetitive)
        translations: dict[tuple[float, float], str] = {}
        if self._translate_enabled:
            translations = self._full_pass_translate(segs)
        log.info("full-pass done: %d segments, translate=%s",
                 len(segs), bool(translations))
        self._bridge.fullpass_result.emit((segs, duration, translations))

    @staticmethod
    def _gate_full_pass_segments(t, language: str):
        """บั๊ก #43/#44/#46: gate + guard ชุดเดียวกับ realtime (pure filtering).

        คืน (segs, gate) — gate เผื่อสถิติ dropped ไว้ให้ log ใช้วินิจฉัย
        """
        gate = SegmentGate(language=language)
        guard = RepeatGuard()
        segs: list[tuple[float, float, str]] = []
        for seg in t.segments:
            if not seg.text.strip():
                continue
            if not gate.keep(seg.text, getattr(seg, "avg_logprob", None),
                             getattr(seg, "no_speech_prob", None),
                             getattr(seg, "compression_ratio", None)):
                continue
            if not guard.accept(seg.text):
                continue
            segs.append((seg.start, seg.end, seg.text))
        return segs, gate

    def _full_pass_translate(self,
                             segs: list[tuple[float, float, str]]
                             ) -> dict[tuple[float, float], str]:
        """บั๊ก #45 A: แปลท่อนของฉบับ full-pass (กติกาเดียวกับ _run_translation).

        คืน map (start, end) -> คำแปลเฉพาะท่อนที่แปลสำเร็จ; error ไม่ transient
        หรือ transient ติดต่อกันครบ limits → หยุดแปลที่เหลือ (การถอดเสียงไม่กระทบ)
        """
        import asyncio

        from ..providers.manager import create_provider
        from ..translation.service import (
            MAX_TRANSIENT_CONSECUTIVE,
            TRANSIENT_RETRY_DELAYS,
            TranslationService,
            describe_translation_error,
            is_transient_translation_error,
            resolve_target_lang,
        )

        try:
            service = TranslationService(create_provider(self.cfg.provider))
        except Exception as e:
            self._bridge.translation_error.emit(f"แปลฉบับเต็ม: สร้าง provider ไม่ได้: {e}")
            return {}
        out: dict[tuple[float, float], str] = {}
        failed = False
        consecutive = 0
        for start, end, text in segs:
            if failed:
                break
            last_err: Exception | None = None
            attempt = 0
            while True:
                try:
                    target = resolve_target_lang(text, self._translate_lang_choice)
                    tr = asyncio.run(service.translate(text, target))
                    if tr:
                        out[(start, end)] = tr
                    last_err = None
                    break
                except Exception as e:
                    if (is_transient_translation_error(e)
                            and attempt < len(TRANSIENT_RETRY_DELAYS)):
                        attempt += 1
                        last_err = e
                        time.sleep(TRANSIENT_RETRY_DELAYS[attempt - 1])
                        continue
                    last_err = e
                    break
            if last_err is not None:
                consecutive += 1
                if (not is_transient_translation_error(last_err)
                        or consecutive >= MAX_TRANSIENT_CONSECUTIVE):
                    failed = True
                    self._bridge.translation_error.emit(
                        describe_translation_error(last_err))
        return out

    def _finish_translation_queue(self):
        """ส่ง sentinel ให้ translation thread — ต้องถูกเรียกทุก exit path ของ STT."""
        if self._translate_enabled:
            self._translate_queue.put(None)

    def _run_translation(self):
        """Round 4 worker: แปลท่อนที่ STT emit ผ่าน provider (asyncio.run ต่อคำเรียก).

        กติกา: ไม่มี implicit fallback ข้าม provider (AC-10) — แต่บั๊ก #43:
        error ชั่วคราว (TLS/network/timeout/5xx — server restart ชั่วคราวเคย
        ตายทั้งเซสชันจากคำเรียกเดียว) จะ retry ท่อนเดิมก่อน (backoff 2s/5s);
        จะหยุดแปลทั้งเซสชันเมื่อ: (ก) error ไม่ transient (auth/config/format)
        ทันที หรือ (ข) transient ติดต่อกันครบ MAX_TRANSIENT_CONSECUTIVE ท่อน
        การอัด/ถอดเสียงยังทำงานต่อเสมอ.
        """
        import asyncio

        from ..providers.manager import create_provider
        from ..translation.service import (
            MAX_TRANSIENT_CONSECUTIVE,
            TRANSIENT_RETRY_DELAYS,
            TranslationService,
            describe_translation_error,
            is_transient_translation_error,
            resolve_target_lang,
        )

        try:
            provider = create_provider(self.cfg.provider)
            service = TranslationService(provider)
        except Exception as e:
            self._bridge.translation_error.emit(f"สร้าง provider ไม่ได้: {e}")
            self._drain_translate_queue()
            return
        failed = False
        consecutive = 0
        while True:
            item = self._translate_queue.get()
            if item is None:
                break
            if failed:
                continue  # drain เก็บของค้างโดยไม่เรียก provider ต่อ
            start, end, text = item
            last_err: Exception | None = None
            attempt = 0
            while True:
                try:
                    target = resolve_target_lang(text, self._translate_lang_choice)
                    out = asyncio.run(service.translate(text, target))
                    if out:
                        self._bridge.translation.emit(start, end, out)
                    last_err = None
                    break
                except Exception as e:
                    if (is_transient_translation_error(e)
                            and attempt < len(TRANSIENT_RETRY_DELAYS)):
                        attempt += 1
                        last_err = e
                        time.sleep(TRANSIENT_RETRY_DELAYS[attempt - 1])
                        continue
                    last_err = e
                    break
            if last_err is not None:
                consecutive += 1
                if (not is_transient_translation_error(last_err)
                        or consecutive >= MAX_TRANSIENT_CONSECUTIVE):
                    failed = True
                    self._bridge.translation_error.emit(
                        describe_translation_error(last_err))

    def _drain_translate_queue(self):
        while True:
            try:
                self._translate_queue.get_nowait()
            except Exception:
                return

    # ------------------------------------------------------------------
    # bridge slots (GUI thread)
    def _on_level(self, value: float):
        self.level_bar.setValue(int(max(0.0, min(1.0, value)) * 100))

    def _on_segment(self, start: float, end: float, text: str):
        self._segments.append((start, end, text))
        self.transcript.appendPlainText(
            f"[{format_timestamp(start)} → {format_timestamp(end)}] {text}")

    def _on_translation(self, start: float, end: float, text: str):
        """Round 4: คำแปลแสดงเป็นบรรทัดย่อยใต้ท่อนต้นฉบับ (indented)."""
        self._translations[(start, end)] = text
        self.transcript.appendPlainText(f"        ⟶ {text}")

    def _on_translation_error(self, msg: str):
        self.translate_dest.setText(f"การแปลหยุดทำงาน (การอัดยังไปต่อ): {msg}")

    def _on_stt_info(self, text: str):
        """บั๊ก #43: สถานะ gate — ภาษาที่ล็อก + จำนวนท่อนที่ตัด (อัปเดตเอง)."""
        self.stt_info.setText(text)

    def _on_fullpass_status(self, text: str):
        """บั๊ก #45 A: สถานะระหว่างสรุปฉบับเต็ม (แสดงแทนสถานะ 'กำลังถอด backlog')."""
        self.status_label.setText(text)

    def _on_fullpass_result(self, payload):
        """บั๊ก #45 A: แทนที่ transcript realtime ด้วยฉบับ full-pass (GUI + export)."""
        segs, duration, translations = payload
        self._segments = list(segs)
        self._translations = dict(translations)
        if duration:
            self._recorded_duration = duration
        self.transcript.clear()
        for start, end, text in segs:
            self.transcript.appendPlainText(
                f"[{format_timestamp(start)} → {format_timestamp(end)}] {text}")
            tr = translations.get((start, end))
            if tr:
                self.transcript.appendPlainText(f"        ⟶ {tr}")

    def _on_fullpass_error(self, msg: str):
        """บั๊ก #45 A: ฉบับเต็มล้มเหลว — คงฉบับ realtime; errors จะต่อท้ายสถานะจบ."""
        self._fullpass_error = msg
        self.status_label.setText(
            f"สรุปฉบับเต็มไม่สำเร็จ: {msg} — แสดงฉบับ realtime แทน")

    def _on_auto_saved(self, path: str):
        """บั๊ก #45 C: จด path .wav ที่ save อัตโนมัติ (แสดงในสถานะตอนอัดเสร็จ).

        บั๊ก #48 B: ปลดล็อกปุ่มบันทึกทันทีที่ .wav ลงดิสก์ — ผู้ใช้บันทึกฉบับ
        realtime ได้โดยไม่ต้องรอ full-pass จบ (สถานะบรรทัดบนยังเตือนว่าจะถูก
        แทนที่ด้วยฉบับสะอาดเมื่อเสร็จ; ก่อนหน้านี้ปุ่มล็อกจนจบ full-pass ซึ่ง
        บนไฟล์ยาวๆ ใช้เวลาหลายสิบนาที ดูเหมือนแอปค้าง)
        """
        self._auto_saved_path = path
        self._recorded_wav = Path(path)
        self._set_save_enabled(True)

    def _on_error(self, msg: str):
        self._finish_ui(f"อัดไม่สำเร็จ: {msg}", error=True)

    def _on_done(self, wav_path: str, duration: float):
        self._recorded_wav = Path(wav_path)
        self._recorded_duration = duration
        msg = (f"อัดเสร็จ ({format_timestamp(duration)}) — "
               "บันทึกไฟล์เสียงหรือ Transcript ได้")
        # บั๊ก #45: ต่อท้ายผลพลอยได้ของ post-processing ให้ผู้ใช้เห็นครบในที่เดียว
        if self._fullpass_error:
            msg += f"\nหมายเหตุ: สรุปฉบับเต็มไม่สำเร็จ ({self._fullpass_error}) — แสดงฉบับ realtime"
        if self._auto_saved_path:
            msg += f"\nบันทึกเสียงอัตโนมัติไว้ที่: {self._auto_saved_path}"
        self._finish_ui(msg, error=False)

    def _finish_ui(self, status: str, error: bool):
        self._timer.stop()
        self.set_running(False)
        self._set_save_enabled(not error and self._recorded_wav is not None)
        self.status_label.setText(status)

    def _set_save_enabled(self, enabled: bool):
        self.btn_save_wav.setEnabled(enabled)
        self.btn_save_md.setEnabled(enabled)

    # ------------------------------------------------------------------
    # save
    def _save_wav(self):
        if self._recorded_wav is None:
            return
        path, _ = QtWidgets.QFileDialog.getSaveFileName(
            self, "บันทึกไฟล์เสียง", "recording.wav", "WAV audio (*.wav)")
        if not path:
            return
        try:
            Path(path).write_bytes(self._recorded_wav.read_bytes())
            QtWidgets.QMessageBox.information(self, "Record", f"บันทึกแล้ว: {path}")
        except OSError as e:
            QtWidgets.QMessageBox.warning(self, "Record", f"บันทึกไม่สำเร็จ: {e}")

    def _save_md(self):
        if self._recorded_wav is None:
            return
        path, _ = QtWidgets.QFileDialog.getSaveFileName(
            self, "บันทึก Transcript", "transcript.md", "Markdown (*.md)")
        if not path:
            return
        try:
            md = build_transcript_markdown(self._segments, self._recorded_duration,
                                           self._translations)
            Path(path).write_text(md, encoding="utf-8")
            QtWidgets.QMessageBox.information(self, "Record", f"บันทึกแล้ว: {path}")
        except OSError as e:
            QtWidgets.QMessageBox.warning(self, "Record", f"บันทึกไม่สำเร็จ: {e}")
