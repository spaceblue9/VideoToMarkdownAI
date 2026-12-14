"""SQLite database + migrations (simple, forward-only, versioned).

ไฟล์ DB: <app_data_dir>/videomd.db — ไม่ใช่ knowledge DB; เก็บเฉพาะ job state/mapping/cache
"""
from __future__ import annotations

import sqlite3
import threading
from pathlib import Path

from ..core.config import app_data_dir

MIGRATIONS: list[tuple[int, str]] = [
    (
        1,
        """
CREATE TABLE IF NOT EXISTS videos (
  video_id TEXT PRIMARY KEY,
  file_path TEXT NOT NULL,
  file_size INTEGER NOT NULL,
  file_mtime_ns INTEGER NOT NULL,
  sha256 TEXT,
  title TEXT,
  duration_seconds REAL,
  language TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS jobs (
  job_id TEXT PRIMARY KEY,
  video_id TEXT NOT NULL REFERENCES videos(video_id),
  state TEXT NOT NULL CHECK (state IN ('queued','probing','extracting','transcribing','summarizing','rendering','completed','failed','cancelled','paused')),
  progress REAL NOT NULL DEFAULT 0,
  provider_id TEXT,
  model_id TEXT,
  config_fingerprint TEXT,
  error_code TEXT,
  error_message TEXT,
  output_path TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS artifacts (
  artifact_id TEXT PRIMARY KEY,
  job_id TEXT NOT NULL REFERENCES jobs(job_id),
  kind TEXT NOT NULL,
  path TEXT NOT NULL,
  checksum TEXT,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_jobs_state ON jobs(state);
CREATE INDEX IF NOT EXISTS idx_jobs_video ON jobs(video_id);
""",
    ),
]

CURRENT_VERSION = MIGRATIONS[-1][0]


def default_db_path() -> Path:
    return app_data_dir() / "videomd.db"


class Database:
    """Thread-safe SQLite wrapper (WAL mode)."""

    def __init__(self, path: str | Path | None = None):
        self.path = Path(path) if path else default_db_path()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(str(self.path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA foreign_keys=ON")
        self.migrate()

    def migrate(self) -> None:
        with self._lock:
            # bootstrap version table first — it must exist before any SELECT
            self._conn.execute("CREATE TABLE IF NOT EXISTS schema_version (version INTEGER NOT NULL)")
            current = self._conn.execute("SELECT COALESCE(MAX(version), 0) FROM schema_version").fetchone()[0]
            for ver, sql in MIGRATIONS:
                if ver > current:
                    self._conn.executescript(sql)
                    self._conn.execute("DELETE FROM schema_version")
                    self._conn.execute("INSERT INTO schema_version (version) VALUES (?)", (ver,))
                    current = ver
            self._conn.commit()

    def execute(self, sql: str, params: tuple | dict = ()) -> sqlite3.Cursor:
        with self._lock:
            cur = self._conn.execute(sql, params)
            self._conn.commit()
            return cur

    def query(self, sql: str, params: tuple | dict = ()) -> list[sqlite3.Row]:
        with self._lock:
            return self._conn.execute(sql, params).fetchall()

    def close(self) -> None:
        with self._lock:
            self._conn.close()
