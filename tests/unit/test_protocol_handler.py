"""Adversarial tests for videomd:// URI validation (AC-07, T201)."""
from __future__ import annotations

import pytest

from app.core.errors import InvalidProtocolUri
from app.player.protocol_handler import parse_uri


def test_valid_uri():
    p = parse_uri("videomd://open?id=vid_001&t=1110")
    assert p.video_id == "vid_001"
    assert p.seconds == 1110.0


def test_valid_float_t():
    p = parse_uri("videomd://open?id=abc-123_XYZ&t=93.75")
    assert p.seconds == pytest.approx(93.75)


def test_max_duration_enforced():
    with pytest.raises(InvalidProtocolUri):
        parse_uri("videomd://open?id=vid_001&t=99999", max_duration_seconds=100)


@pytest.mark.parametrize(
    "uri",
    [
        "",
        "videomd://open",  # missing query
        "videomd://open?id=vid_001",  # missing t
        "videomd://open&t=5",  # missing id
        "http://open?id=vid_001&t=5",  # wrong scheme
        "https://evil.example/open?id=x&t=1",
        "videomd://evil?id=x&t=1",  # wrong host
        "videomd://open?id=../../windows&t=1",  # path traversal in id
        "videomd://open?id=vid;rm -rf&t=1",  # shell metachar in id
        "videomd://open?id=vid 001&t=1",  # space in id
        "videomd://open?id=%2e%2e%2fetc&t=1",  # encoded traversal
        "videomd://open?id=vid_001&t=-5",  # negative t
        "videomd://open?id=vid_001&t=abc",  # non-numeric t
        "videomd://open?id=vid_001&t=nan",  # NaN
        "videomd://open?id=vid_001&t=inf",  # inf
        "videomd://open?id=vid_001&t=5&cmd=calc.exe",  # extra query key
        "videomd://open?id=vid_001&redirect=http://evil",  # redirect key
        "C:\\Windows\\System32\\calc.exe",  # raw path
        "cmd.exe /c calc",  # raw command
        "videomd://open?id=" + "a" * 81 + "&t=1",  # id too long
        "videomd://open?id=vid&x=1&t=1",  # unknown key
        "videomd:open?id=vid_001&t=1",  # missing //
        "file:///c:/windows/system32/calc.exe",  # file scheme
    ],
)
def test_invalid_uris_rejected(uri):
    with pytest.raises(InvalidProtocolUri):
        parse_uri(uri)


def test_userinfo_rejected():
    with pytest.raises(InvalidProtocolUri):
        parse_uri("videomd://user:pass@open?id=vid_001&t=5")


def test_port_rejected():
    with pytest.raises(InvalidProtocolUri):
        parse_uri("videomd://open:8080?id=vid_001&t=5")


def test_fragment_rejected():
    with pytest.raises(InvalidProtocolUri):
        parse_uri("videomd://open?id=vid_001&t=5#frag")


def test_valid_id_allowlist_chars():
    p = parse_uri("videomd://open?id=aZ09_-9Z&t=0")
    assert p.video_id == "aZ09_-9Z"
