"""Video ID resolver — map videomd id -> file path via SQLite; relink when missing."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from ..core.errors import VideoNotFound
from ..storage.db import Database
from ..storage.video_repository import VideoRepository


@dataclass
class ResolvedVideo:
    video_id: str
    file_path: Path
    exists: bool
    candidates: list[Path]  # relink candidates (same filename elsewhere) if file missing


class VideoResolver:
    def __init__(self, db: Database):
        self.repo = VideoRepository(db)

    def resolve(self, video_id: str) -> ResolvedVideo:
        rec = self.repo.get(video_id)
        if rec is None:
            raise VideoNotFound(f"ไม่มี video_id '{video_id}' ใน mapping")
        p = Path(rec.file_path)
        if p.exists():
            return ResolvedVideo(video_id=video_id, file_path=p, exists=True, candidates=[])
        candidates = _search_candidates(p.name)
        return ResolvedVideo(video_id=video_id, file_path=p, exists=False, candidates=candidates)


def _search_candidates(filename: str, roots: list[Path] | None = None, max_results: int = 10) -> list[Path]:
    """Search common user folders for a file with the same name (relink suggestions)."""
    import os

    results: list[Path] = []
    if roots is None:
        home = Path(os.environ.get("USERPROFILE", str(Path.home())))
        roots = [home / "Videos", home / "Downloads", home / "Desktop", Path("D:/")]
    for root in roots:
        if not root.is_dir():
            continue
        try:
            for dirpath, dirnames, filenames in os.walk(root):
                depth = len(Path(dirpath).relative_to(root).parts)
                if depth >= 4:
                    dirnames[:] = []
                    continue
                dirnames[:] = [d for d in dirnames if not d.startswith((".", "$"))]
                if filename in filenames:
                    results.append(Path(dirpath) / filename)
                    if len(results) >= max_results:
                        return results
        except (PermissionError, OSError):
            continue
    return results
