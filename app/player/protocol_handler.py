"""videomd:// URI parser + strict validator (AC-07: adversarial-safe).

Acceptance rules (blueprint 6.1):
- scheme == videomd, host == open
- query keys allowed: id, t only
- id: [A-Za-z0-9_-]{1,80}
- t: finite non-negative number
 NEVER accepts executable path, shell command, raw local path, redirect, arbitrary args.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass
from urllib.parse import parse_qs, urlsplit

from ..core.errors import InvalidProtocolUri

ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,80}$")
ALLOWED_QUERY_KEYS = {"id", "t"}


@dataclass(frozen=True)
class ParsedUri:
    video_id: str
    seconds: float


def parse_uri(uri: str, *, max_duration_seconds: float | None = None) -> ParsedUri:
    if not isinstance(uri, str) or not uri:
        raise InvalidProtocolUri("uri ว่าง")
    if len(uri) > 4096:
        raise InvalidProtocolUri("uri ยาวเกินไป")
    try:
        parts = urlsplit(uri)
    except ValueError as e:
        raise InvalidProtocolUri(f"parse ไม่สำเร็จ: {e}") from e

    if parts.scheme.lower() != "videomd":
        raise InvalidProtocolUri(f"scheme ต้องเป็น videomd (got {parts.scheme!r})")
    if parts.hostname != "open":
        raise InvalidProtocolUri(f"host ต้องเป็น open (got {parts.netloc!r})")
    if parts.username or parts.password:
        raise InvalidProtocolUri("ไม่ยอมรับ userinfo ใน URI")
    if parts.port is not None:
        raise InvalidProtocolUri("ไม่ยอมรับ port ใน URI")
    if parts.fragment:
        raise InvalidProtocolUri("ไม่ยอมรับ fragment")
    if parts.path and parts.path != "/":
        raise InvalidProtocolUri("ไม่ยอมรับ path components")

    query = parse_qs(parts.query, strict_parsing=False)
    for key in query:
        if key not in ALLOWED_QUERY_KEYS:
            raise InvalidProtocolUri(f"query key ไม่ได้รับอนุญาต: {key!r}")
    if "id" not in query or "t" not in query:
        raise InvalidProtocolUri("ต้องมี query id และ t")
    video_id = query["id"][0]
    if not ID_RE.match(video_id):
        raise InvalidProtocolUri(f"id ไม่ผ่าน allowlist: {video_id!r}")
    try:
        t = float(query["t"][0])
    except (ValueError, TypeError) as e:
        raise InvalidProtocolUri(f"t ไม่ใช่ตัวเลข: {query['t'][0]!r}") from e
    if not math.isfinite(t) or t < 0:
        raise InvalidProtocolUri(f"t ต้องเป็นจำนวนไม่จำกัดและ >= 0 (got {t})")
    if max_duration_seconds is not None and t > max_duration_seconds + 1.0:
        raise InvalidProtocolUri(f"t เกิน duration จริง ({t} > {max_duration_seconds})")
    return ParsedUri(video_id=video_id, seconds=t)
