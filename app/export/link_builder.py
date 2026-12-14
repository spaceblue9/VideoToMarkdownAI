"""videomd:// URI builder — canonical timestamp deep-link.

Scheme: videomd | host: open | query keys: id, t เท่านั้น
- id: allowlist [A-Za-z0-9_-]{1,80}
- t: finite non-negative number
"""
from __future__ import annotations

import math
from urllib.parse import urlencode

from ..core.models import VIDEO_ID_RE

SCHEME = "videomd"
HOST = "open"


def build_link(video_id: str, seconds: float) -> str:
    if not VIDEO_ID_RE.match(video_id or ""):
        raise ValueError(f"video_id ไม่ผ่าน allowlist: {video_id!r}")
    if not math.isfinite(seconds) or seconds < 0:
        raise ValueError(f"seconds ไม่ถูกต้อง: {seconds!r}")
    t = int(round(seconds))
    query = urlencode({"id": video_id, "t": t})
    return f"{SCHEME}://{HOST}?{query}"


def escape_markdown_text(text: str) -> str:
    """Escape characters that break Markdown links/headings in titles."""
    out = []
    for ch in text:
        if ch in "[]()<>#*_`|\\":
            out.append("\\" + ch)
        elif ch == "\n":
            out.append(" ")
        else:
            out.append(ch)
    return "".join(out)


def chapter_heading_link(title: str, video_id: str, seconds: float, display_time: str) -> str:
    safe_title = escape_markdown_text(title)
    link = build_link(video_id, seconds)
    return f"### [▶ {display_time} — {safe_title}]({link})"
