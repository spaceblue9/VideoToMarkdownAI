"""ลบงาน (job) + ไฟล์ที่เกี่ยวข้อง — ความต้องการผู้ใช้ 2026-12-14.

คำขอ: "ในหน้า Queue ไม่มีปุ่มในการลบ Queue งานครับ และเวลาลบ Queue งานให้ลบไฟล์
ที่เกี่ยวข้องด้วยครับ"

ไฟล์ที่เกี่ยวข้องกับงาน (จาก artifacts table + output_path):
- output Markdown (`.md`) + โฟลเดอร์ `<stem>_frames/` ข้างมัน (vision assets)
- ไฟล์ artifact ใน temp dir `videomd_audio_*` (audio.wav/transcript.json/chapters.json/
  vision_notes.json/frames) — ปกติ pipeline ลบใน `finally` แล้ว แต่process ที่ถูก kill
  ค้างได้ → ตรงนี้เก็บกวาดซ้ำ (missing = ไม่ใช่ error)

กฎความปลอดภัย (ตระกูล AC-18 — ไม่ทำลายข้อมูลผู้ใช้เงียบ ๆ):
- **ไม่แตะวิดีโอต้นฉบับเด็ดขาด** (ลบเฉพาะไฟล์ที่ job สร้าง)
- งานที่กำลังรันลบไม่ได้ (ต้องยกเลิกก่อน) — ตรวจซ้ำตอน delete ด้วย
- ลบไฟล์ก่อนแล้วค่อยลบ DB row — ไฟล์ถูกลบไม่ได้ (ล็อก/สิทธิ์) → abort ทั้งก้อน
  (DB ไม่แตะ → ผู้ใช้ลองใหม่ได้ไม่เสียสถานะ)
- ลำดับลบ DB ตาม FK: artifacts → jobs → videos (ลบ video row เฉพาะเมื่อไม่มี job อื่นอ้าง)
"""
from __future__ import annotations

import shutil
from dataclasses import dataclass, field
from pathlib import Path

from ..core.errors import AppError
from .db import Database
from .job_repository import JobRepository
from .video_repository import VideoRepository

# สถานะที่ถือว่ากำลังรัน — ห้ามลบระหว่างนี้ (ตรงกับ RUN_STATES ใน queue_view)
RUN_STATES = frozenset(("probing", "extracting", "transcribing", "summarizing", "rendering"))

_TEMP_DIR_PREFIX = "videomd_audio_"


@dataclass
class DeletePlan:
    """สิ่งที่จะถูกลบ — UI ใช้แสดงใน confirm dialog ก่อนตัดสินใจ."""

    job_id: str
    files: list[Path] = field(default_factory=list)   # ไฟล์ที่มีอยู่จริง จะ unlink
    dirs: list[Path] = field(default_factory=list)    # โฟลเดอร์ที่มีอยู่จริง จะ rmtree
    output_path: str | None = None
    video_path: str | None = None  # ต้นฉบับ — ไม่ถูกลบ (แสดงใน dialog ให้user เห็น)

    def all_targets(self) -> list[str]:
        return [str(p) for p in (*self.files, *self.dirs)]


def _temp_root(p: Path) -> Path | None:
    """ถ้า p อยู่ใต้ temp dir ชื่อ videomd_audio_* → คืน temp dir นั้น (top-level)."""
    for parent in p.parents:
        if parent.name.startswith(_TEMP_DIR_PREFIX):
            return parent
    return None


def plan_job_delete(db: Database, job_id: str) -> DeletePlan:
    """รวบรวมไฟล์/job ที่จะลบ — ยังไม่แตะอะไร (ใช้แสดง confirm dialog ได้).

    Raises:
        AppError (E_JOB_DELETE): ไม่พบ job หรือ job กำลังรัน
    """
    jobs = JobRepository(db)
    job = jobs.get(job_id)
    if job is None:
        raise AppError(f"ไม่พบงาน: {job_id}", code="E_JOB_DELETE",
                       user_message_th="ลบงานไม่สำเร็จ — ไม่พบงานนี้ในฐานข้อมูล")
    if job.state in RUN_STATES:
        raise AppError(f"งานกำลังรัน ({job.state})", code="E_JOB_DELETE",
                       user_message_th="งานนี้กำลังทำงานอยู่ — กรุณายกเลิกก่อนแล้วค่อยลบ")

    plan = DeletePlan(job_id=job_id, output_path=job.output_path)
    video = VideoRepository(db).get(job.video_id) if job.video_id else None
    if video is not None:
        plan.video_path = video.file_path
    source = Path(video.file_path) if video is not None else None

    seen_files: set[Path] = set()
    seen_dirs: set[Path] = set()

    def add_file(p: Path) -> None:
        if source is not None and p == source:
            return  # NEVER delete the source video (guard เผื่อ artifact ผิดปกติ)
        if p not in seen_files:
            seen_files.add(p)
            plan.files.append(p)

    def add_dir(d: Path) -> None:
        if d not in seen_dirs:
            seen_dirs.add(d)
            plan.dirs.append(d)

    # 1) output Markdown + frames directory ข้างมัน
    if job.output_path:
        out = Path(job.output_path)
        if out.is_file():
            add_file(out)
        frames = out.with_name(f"{out.stem}_frames")
        if frames.is_dir():
            add_dir(frames)

    # 2) artifacts — temp dir → rmtree ทั้งโฟลเดอร์; ไฟล์อื่น (ที่มีอยู่จริง) → unlink
    for art in jobs.artifacts(job_id):
        p = Path(art.path)
        troot = _temp_root(p)
        if troot is not None:
            if troot.is_dir():
                add_dir(troot)
        elif p.is_file():
            add_file(p)
        # ไฟล์หายแล้ว (cleanup ไปแล้ว/ถูก kill กลางทาง) → ข้ามเงียบ ๆ

    return plan


def delete_job_with_files(db: Database, job_id: str) -> DeletePlan:
    """ลบงานจริง: ไฟล์ก่อน → DB row ทีหลัง (abort ทั้งก้อนถ้าไฟล์ถูกลบไม่ได้).

    Returns:
        DeletePlan ของสิ่งที่ลบ (ไฟล์/โฟลเดอร์ที่ระบุใน plan — บางรายการอาจไม่มีอยู่แล้ว)

    Raises:
        AppError (E_JOB_DELETE): ไม่พบ job / กำลังรัน / ลบไฟล์ไม่สำเร็จ (DB ไม่ถูกแตะ)
    """
    plan = plan_job_delete(db, job_id)  # ตรวจ state ซ้ำ (กัน race ระหว่าง plan → delete)

    errors: list[str] = []
    for f in plan.files:
        try:
            f.unlink(missing_ok=True)
        except OSError as e:
            errors.append(f"{f}: {e}")
    for d in plan.dirs:
        try:
            shutil.rmtree(d)
        except FileNotFoundError:
            pass  # ถูกลบไปก่อนหน้า — OK
        except OSError as e:
            errors.append(f"{d}: {e}")
    if errors:
        raise AppError("ลบไฟล์ไม่สำเร็จ: " + "; ".join(errors), code="E_JOB_DELETE",
                       user_message_th="ลบไฟล์ที่เกี่ยวข้องไม่สำเร็จ — งานยังอยู่ตามเดิม "
                                       "(ปิดไฟล์ที่ถูกล็อกแล้วลองใหม่)")

    # DB row — ลำดับตาม FK: artifacts → jobs → videos (video row เฉพาะเมื่อเป็น job สุดท้าย)
    job = JobRepository(db).get(job_id)
    assert job is not None  # plan_job_delete ตรวจแล้ว
    video_id = job.video_id
    db.execute("DELETE FROM artifacts WHERE job_id=?", (job_id,))
    db.execute("DELETE FROM jobs WHERE job_id=?", (job_id,))
    remaining = db.query("SELECT 1 FROM jobs WHERE video_id=?", (video_id,))
    if not remaining:
        db.execute("DELETE FROM videos WHERE video_id=?", (video_id,))
    return plan
