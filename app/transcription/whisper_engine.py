"""faster-whisper wrapper — local STT, CPU int8 default, model configurable."""
from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path

from ..core.errors import STTModelUnavailable, TranscriptionFailed
from ..core.models import Segment, Transcript


@dataclass
class STTOptions:
    model: str = "small"          # name (downloaded) or local dir path
    device: str = "auto"          # auto | cpu | cuda
    compute_type: str = "int8"
    language: str = ""            # "" = auto; or "th"/"en"
    vad: bool = True
    beam_size: int = 5


def resolve_local_model(model: str) -> str:
    """Local-first model resolution (dev checkout + frozen layout, T501).

    - path ที่มีอยู่จริง → ใช้ตามนั้น
    - ชื่อโมเดล (เช่น 'small') และมี tools/models/faster-whisper-<name> → ใช้ dir ในเครื่อง
    - ไม่พบ → คืนค่าเดิม (ให้ faster-whisper ดึงจาก Hub/cache ตามปกติ)
    """
    from ..core.paths import resource_root

    p = Path(model)
    if p.is_dir():
        return str(p)
    root = resource_root()
    local = root / "tools" / "models" / f"faster-whisper-{model}"
    if local.is_dir():
        return str(local)
    return model


def available_stt_models() -> list[str]:
    """Round 2: รายชื่อโมเดล STT ที่พบในเครื่อง (สแกน tools/models/faster-whisper-*)

    คืนชื่อโมเดล (ตัด prefix `faster-whisper-` ออก) เรียงตามตัวอักษร — ใช้เติม
    combo ใน Settings/wizard ให้ผู้ใช้เลือกได้เฉพาะที่มีจริง + ระบุว่าตัวที่
    configuration เลือกไว้แต่ไม่พบในเครื่อง
    """
    from ..core.paths import resource_root

    root = resource_root() / "tools" / "models"
    if not root.is_dir():
        return []
    names: list[str] = []
    for d in sorted(root.iterdir()):
        if d.is_dir() and d.name.startswith("faster-whisper-"):
            names.append(d.name[len("faster-whisper-"):])
    return names


def pick_language_vote(votes: list[tuple[str, float]], *,
                       weak_votes: int = 2, weak_prob: float = 0.50,
                       strong_prob: float = 0.75) -> str:
    """บั๊ก #46 C: คัดภาษาจากเสียงโหวตหลาย slice ของไฟล์ทั้งไฟล์ (pure — test ได้).

    เหตุผลที่มีฟังก์ชันนี้: faster-whisper detect ภาษาจาก ~30 วิแรกเท่านั้น —
    วิดีโอที่มีเพลง/BGM ช่วงต้นจะ detect ผิด (evidence: record_20261217_082809.wav
    detect 'te' 0.23 จากช่วงต้นที่เป็นเพลง แต่ช่วงท้ายเป็นไทย 0.90) จึงสุ่ม
    detect หลายจุดแล้วลงคะแนนเสียง

    เกณฑ์ชนะ (ค่าจูนจาก probe หน้าต่าง 5 วิ 96 หน้าต่างของไฟล์ปัญหา 2026-12-17):
    - เสียงข้างมาก: ภาษาใด ≥ weak_votes คะแนน และ prob สูงสุดของภาษานั้น ≥ weak_prob
    - หรือเสียงเดี่ยวแรง: ภาษาใด prob ≥ strong_prob แม้คะแนนน้อย (slice พูดจริงชนะ
      slice เพลงที่โหวตกระจาย)
    - ไม่ผ่านเกณฑ์ -> "" ( caller ให้ engine auto-detect ตามเดิม + เตือนผู้ใช้ )
    """
    counts: dict[str, int] = {}
    best: dict[str, float] = {}
    for lang, prob in votes:
        if not lang:
            continue
        counts[lang] = counts.get(lang, 0) + 1
        best[lang] = max(best.get(lang, 0.0), float(prob))
    if not counts:
        return ""
    ranked = sorted(counts, key=lambda lang: (counts[lang], best[lang]),
                    reverse=True)
    top = ranked[0]
    if counts[top] >= weak_votes and best[top] >= weak_prob:
        return top
    strong = [lang for lang in ranked if best[lang] >= strong_prob]
    if strong:
        return max(strong, key=lambda lang: best[lang])
    return ""


class WhisperEngine:
    """Lazy-loads faster-whisper. Not thread-safe: one engine per worker."""

    def __init__(self, options: STTOptions | None = None):
        self.options = options or STTOptions()
        self._model = None

    def load(self):
        if self._model is not None:
            return self._model
        try:
            from faster_whisper import WhisperModel
        except ImportError as e:  # pragma: no cover
            raise STTModelUnavailable("faster-whisper ไม่ได้ติดตั้ง") from e
        opts = self.options
        device = opts.device
        compute = opts.compute_type
        if device == "auto":
            device, compute = "cpu", "int8" if compute == "default" else compute
        model_path = resolve_local_model(opts.model)
        try:
            self._model = WhisperModel(model_path, device=device, compute_type=compute)
        except Exception as e:
            raise STTModelUnavailable(f"โหลดโมเดล '{model_path}' ไม่ได้: {e}") from e
        return self._model

    def transcribe(
        self,
        audio_path: str | Path,
        *,
        video_id: str,
        duration_seconds: float,
        progress_callback=None,
        cancel_check=None,
        initial_prompt: str = "",
        vad: bool | None = None,
    ) -> Transcript:
        model = self.load()
        opts = self.options
        kwargs: dict = {}
        if initial_prompt:
            # Round 4.1: context สลับจากหน้าต่างก่อนหน้า (Record realtime) —
            # ช่วยประโยคถูกตัดกลางขอบหน้าต่าง + ลดภาษาสลับตอน auto-detect
            kwargs["initial_prompt"] = initial_prompt[:400]
        # บั๊ก #47 B: override VAD รายครั้งได้ (full-pass retry โดยไม่แตะ
        # options ที่อาจถูกใช้ร่วม — None = ใช้ตาม config)
        vad_filter = opts.vad if vad is None else vad
        try:
            segments_iter, info = model.transcribe(
                str(audio_path),
                language=opts.language or None,
                vad_filter=vad_filter,
                beam_size=opts.beam_size,
                **kwargs,
            )
        except Exception as e:
            raise TranscriptionFailed(str(e)) from e

        segs: list[Segment] = []
        last_progress = 0.0
        for seg in segments_iter:
            if cancel_check and cancel_check():
                # preserve partial artifacts when valid (blueprint 8.2)
                break
            segs.append(Segment(id=len(segs), start=round(float(seg.start), 2),
                                end=round(float(seg.end), 2), text=seg.text.strip(),
                                # บั๊ก #43: เก็บ confidence ไว้ให้ gate ฝั่ง Record ใช้
                                # (getattr = ปลอดภัยกับ fake segment ในเทสต์)
                                avg_logprob=getattr(seg, "avg_logprob", None),
                                no_speech_prob=getattr(seg, "no_speech_prob", None),
                                # บั๊ก #44: compression ratio ไว้ gate ข้อความซ้ำ/loop
                                compression_ratio=getattr(seg, "compression_ratio", None)))
            now = time.time()
            if progress_callback and now - last_progress > 0.5:
                frac = min(0.99, float(seg.end) / duration_seconds) if duration_seconds > 0 else 0.0
                progress_callback(frac)
                last_progress = now

        language = info.language or opts.language or ""
        # บั๊ก #46: เก็บความมั่นใจของการ detect ไว้ให้ gate ฝั่ง Record ใช้
        # (force ภาษาแล้ว = 1.0; detect ไม่ผ่าน threshold = prob ต่ำ — faster-whisper
        # fallback คืนภาษาที่ "น่าจะใช่ที่สุด" เสมอ จึงต้องดู prob คู่กับ language)
        language_probability = getattr(info, "language_probability", None)
        t = Transcript(
            video_id=video_id,
            duration_seconds=duration_seconds,
            language=language,
            segments=segs,
            language_probability=(float(language_probability)
                                  if language_probability is not None else None),
        )
        if segs:
            t.validate()
        return t

    def detect_language_votes(
        self,
        audio_path: str | Path,
        *,
        positions: tuple[float, ...] = (0.05, 0.35, 0.60, 0.85),
        slice_seconds: float = 30.0,
    ) -> list[tuple[str, float]]:
        """บั๊ก #46 C: สุ่ม detect ภาษาหลายจุดของไฟล์เสียง -> [(lang, prob), ...].

        - decode ไฟล์ครั้งเดียว (16kHz) แล้วตัด slice ยาว slice_seconds ที่ตำแหน่ง
          positions (สัดส่วนของไฟล์) — ไฟล์สั้นกว่า slice ใช้ทั้งไฟล์ slice เดียว
        - เปิด VAD ให้ slice ที่เป็นเพลง/เงียบล้วน abstain (ไม่โหวตภาษาเพี้ยน)
        - slice ที่วิเคราะห์ไม่ได้ (exception/สั้นเกิน) = abstain เงียบๆ
        - คืน [] ถ้าอ่านไฟล์ไม่ได้ — caller (full pass) จะ fallback เป็น auto + เตือน
        """
        model = self.load()
        try:
            from faster_whisper import decode_audio
        except ImportError:  # pragma: no cover
            return []
        try:
            # decode_audio คืน ndarray เดียว (sampling_rate ตามที่ขอ) — ไม่ใช่ tuple
            audio = decode_audio(str(audio_path), sampling_rate=16000)
        except Exception:
            return []
        n = len(audio)
        if n == 0:
            return []
        chunk_len = max(int(slice_seconds * 16000), 1)
        min_len = int(10 * 16000)  # ต่ำกว่า 10 วิ = เสียงน้อยเกิน ให้ abstain
        votes: list[tuple[str, float]] = []
        seen_starts: set[int] = set()
        for frac in positions:
            start = (min(int(frac * (n - chunk_len)), n - chunk_len)
                     if n > chunk_len else 0)
            if start in seen_starts:
                continue
            seen_starts.add(start)
            chunk = audio[start:start + chunk_len]
            if len(chunk) < min_len:
                continue
            try:
                lang, prob, _probs = model.detect_language(
                    audio=chunk, vad_filter=True)
            except Exception:
                continue  # slice นี้วิเคราะห์ไม่ได้ (VAD ไม่เจอเสียง/ไฟล์เสีย)
            if lang and prob is not None:
                votes.append((str(lang), float(prob)))
        return votes
