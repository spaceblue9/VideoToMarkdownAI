"""Job + artifact repositories."""
from __future__ import annotations

import sqlite3

from ..core.models import ArtifactRecord, JobRecord, new_artifact_id, new_job_id, utc_now_iso
from .db import Database


class JobRepository:
    def __init__(self, db: Database):
        self.db = db

    def create(self, video_id: str, *, provider_id: str | None = None,
               model_id: str | None = None, config_fingerprint: str | None = None) -> JobRecord:
        job = JobRecord(job_id=new_job_id(), video_id=video_id,
                        provider_id=provider_id, model_id=model_id,
                        config_fingerprint=config_fingerprint)
        job.assert_state()
        self.db.execute(
            """INSERT INTO jobs (job_id, video_id, state, progress, provider_id, model_id,
                                 config_fingerprint, created_at, updated_at)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            (job.job_id, job.video_id, job.state, job.progress, job.provider_id, job.model_id,
             job.config_fingerprint, job.created_at, job.updated_at),
        )
        return job

    def get(self, job_id: str) -> JobRecord | None:
        rows = self.db.query("SELECT * FROM jobs WHERE job_id=?", (job_id,))
        return self._row_to_record(rows[0]) if rows else None

    def list_by_state(self, *states: str) -> list[JobRecord]:
        if not states:
            rows = self.db.query("SELECT * FROM jobs ORDER BY created_at")
        else:
            qs = ",".join("?" for _ in states)
            rows = self.db.query(f"SELECT * FROM jobs WHERE state IN ({qs}) ORDER BY created_at", states)
        return [self._row_to_record(r) for r in rows]

    def list_all(self) -> list[JobRecord]:
        return self.list_by_state()

    def set_state(self, job_id: str, state: str, progress: float | None = None,
                  **fields) -> None:
        job = JobRecord(job_id=job_id, video_id="", state=state)  # validate state only
        job.assert_state()
        sets = ["state=?", "updated_at=?"]
        vals: list = [state, utc_now_iso()]
        if progress is not None:
            sets.append("progress=?")
            vals.append(max(0.0, min(1.0, progress)))
        for k in ("provider_id", "model_id", "config_fingerprint", "error_code",
                  "error_message", "output_path"):
            if k in fields:
                sets.append(f"{k}=?")
                vals.append(fields[k])
        vals.append(job_id)
        self.db.execute(f"UPDATE jobs SET {', '.join(sets)} WHERE job_id=?", tuple(vals))

    def mark_failed(self, job_id: str, error_code: str, error_message: str) -> None:
        self.set_state(job_id, "failed", error_code=error_code, error_message=error_message[:2000])

    def mark_completed(self, job_id: str, output_path: str) -> None:
        self.set_state(job_id, "completed", progress=1.0, output_path=output_path)

    def recover_interrupted(self) -> int:
        """ Startup recovery: running states -> resumable 'queued'/'paused' (AC-11)."""
        cur = self.db.execute(
            """UPDATE jobs SET state='paused', updated_at=?
               WHERE state IN ('probing','extracting','transcribing','summarizing','rendering')""",
            (utc_now_iso(),),
        )
        return cur.rowcount

    def add_artifact(self, job_id: str, kind: str, path: str, checksum: str | None = None) -> ArtifactRecord:
        art = ArtifactRecord(artifact_id=new_artifact_id(), job_id=job_id, kind=kind,
                             path=str(path), checksum=checksum)
        self.db.execute(
            """INSERT INTO artifacts (artifact_id, job_id, kind, path, checksum, created_at)
               VALUES (?,?,?,?,?,?)""",
            (art.artifact_id, art.job_id, art.kind, art.path, art.checksum, art.created_at),
        )
        return art

    def artifacts(self, job_id: str) -> list[ArtifactRecord]:
        rows = self.db.query("SELECT * FROM artifacts WHERE job_id=? ORDER BY created_at", (job_id,))
        return [ArtifactRecord(artifact_id=r["artifact_id"], job_id=r["job_id"], kind=r["kind"],
                               path=r["path"], checksum=r["checksum"], created_at=r["created_at"])
                for r in rows]

    @staticmethod
    def _row_to_record(row: sqlite3.Row) -> JobRecord:
        return JobRecord(
            job_id=row["job_id"], video_id=row["video_id"], state=row["state"],
            progress=row["progress"], provider_id=row["provider_id"], model_id=row["model_id"],
            config_fingerprint=row["config_fingerprint"], error_code=row["error_code"],
            error_message=row["error_message"], output_path=row["output_path"],
            created_at=row["created_at"], updated_at=row["updated_at"],
        )
