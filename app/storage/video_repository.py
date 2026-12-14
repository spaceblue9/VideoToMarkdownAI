"""Video repository — CRUD + fingerprint/dedup helpers."""
from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path

from ..core.models import VideoRecord, new_video_id, utc_now_iso
from .db import Database


def file_signature(path: str | Path) -> tuple[int, int]:
    """Fast file signature (size, mtime_ns) — not authoritative alone."""
    st = Path(path).stat()
    return st.st_size, st.st_mtime_ns


def sha256_file(path: str | Path, chunk_size: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            block = f.read(chunk_size)
            if not block:
                break
            h.update(block)
    return h.hexdigest()


class VideoRepository:
    def __init__(self, db: Database):
        self.db = db

    def register(
        self,
        file_path: str | Path,
        *,
        title: str | None = None,
        duration_seconds: float | None = None,
        language: str | None = None,
        compute_sha256: bool = False,
    ) -> VideoRecord:
        p = Path(file_path)
        if not p.exists():
            raise FileNotFoundError(str(p))
        size, mtime = file_signature(p)
        sha = sha256_file(p) if compute_sha256 else None
        rec = VideoRecord(
            video_id=new_video_id(),
            file_path=str(p.resolve()),
            file_size=size,
            file_mtime_ns=mtime,
            sha256=sha,
            title=title or p.stem,
            duration_seconds=duration_seconds,
            language=language,
        )
        self.db.execute(
            """INSERT INTO videos (video_id, file_path, file_size, file_mtime_ns, sha256,
                                   title, duration_seconds, language, created_at, updated_at)
               VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (rec.video_id, rec.file_path, rec.file_size, rec.file_mtime_ns, rec.sha256,
             rec.title, rec.duration_seconds, rec.language, rec.created_at, rec.updated_at),
        )
        return rec

    def get(self, video_id: str) -> VideoRecord | None:
        rows = self.db.query("SELECT * FROM videos WHERE video_id=?", (video_id,))
        if not rows:
            return None
        return self._row_to_record(rows[0])

    def find_by_signature(self, file_path: str | Path) -> VideoRecord | None:
        """Fast dedup check by (size, mtime). Caller must confirm before reuse."""
        size, mtime = file_signature(file_path)
        rows = self.db.query(
            "SELECT * FROM videos WHERE file_size=? AND file_mtime_ns=?", (size, mtime))
        return self._row_to_record(rows[0]) if rows else None

    def find_by_path(self, file_path: str | Path) -> VideoRecord | None:
        resolved = str(Path(file_path).resolve())
        rows = self.db.query("SELECT * FROM videos WHERE file_path=?", (resolved,))
        return self._row_to_record(rows[0]) if rows else None

    def update_metadata(self, video_id: str, *, duration_seconds: float | None = None,
                        language: str | None = None, sha256: str | None = None) -> None:
        self.db.execute(
            """UPDATE videos SET duration_seconds=COALESCE(?, duration_seconds),
                     language=COALESCE(?, language),
                     sha256=COALESCE(?, sha256),
                     updated_at=? WHERE video_id=?""",
            (duration_seconds, language, sha256, utc_now_iso(), video_id),
        )

    def relink(self, video_id: str, new_path: str | Path, *, verify_sha256: str | None = None) -> None:
        """Bind a moved video to its ID; never silently bind a different file."""
        p = Path(new_path)
        if not p.exists():
            raise FileNotFoundError(str(p))
        rec = self.get(video_id)
        if rec is None:
            raise KeyError(video_id)
        if verify_sha256 and sha256_file(p) != verify_sha256:
            raise ValueError("checksum ไม่ตรง — ห้าม relink ไฟล์ที่เนื้อหาต่างจากเดิม")
        self.db.execute(
            "UPDATE videos SET file_path=?, file_size=?, file_mtime_ns=?, updated_at=? WHERE video_id=?",
            (str(p.resolve()), p.stat().st_size, p.stat().st_mtime_ns, utc_now_iso(), video_id),
        )

    def all(self) -> list[VideoRecord]:
        return [self._row_to_record(r) for r in self.db.query("SELECT * FROM videos ORDER BY created_at")]

    @staticmethod
    def _row_to_record(row: sqlite3.Row) -> VideoRecord:
        return VideoRecord(
            video_id=row["video_id"], file_path=row["file_path"], file_size=row["file_size"],
            file_mtime_ns=row["file_mtime_ns"], sha256=row["sha256"], title=row["title"],
            duration_seconds=row["duration_seconds"], language=row["language"],
            created_at=row["created_at"], updated_at=row["updated_at"],
        )
