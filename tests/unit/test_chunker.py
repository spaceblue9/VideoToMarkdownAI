"""Chunking tests — token-aware, preserve segment ids, overlap, oversized segments."""
from __future__ import annotations

from app.core.models import Segment
from app.summarization.chunker import _approx_tokens, _split_long_text, chunk_segments


def seg(i, text, start=None):
    s = float(i) * 10 if start is None else start
    return Segment(id=i, start=s, end=s + 9.0, text=text)


def test_empty():
    assert chunk_segments([]) == []


def test_single_chunk_when_small():
    segs = [seg(i, f"ข้อความที่ {i}") for i in range(5)]
    chunks = chunk_segments(segs, max_chars=10000)
    assert len(chunks) == 1
    assert [s.id for s in chunks[0].segments] == [0, 1, 2, 3, 4]


def test_splits_by_max_chars_preserving_ids():
    segs = [seg(i, "ก" * 500) for i in range(10)]
    chunks = chunk_segments(segs, max_chars=1200, overlap_segments=0)
    assert len(chunks) >= 2
    # every original segment appears in at least one chunk, ids preserved
    seen = set()
    for c in chunks:
        for s in c.segments:
            seen.add(s.id)  # overlap may repeat ids across chunks
    assert seen == set(range(10))


def test_overlap_carry():
    segs = [seg(i, "ข" * 400) for i in range(8)]
    chunks = chunk_segments(segs, max_chars=900, overlap_segments=2)
    # consecutive chunks should share tail segments
    if len(chunks) >= 2:
        a_ids = {s.id for s in chunks[0].segments}
        b_ids = {s.id for s in chunks[1].segments}
        assert a_ids & b_ids, "overlap segments must carry across chunks"


def test_never_splits_normal_segment():
    segs = [seg(i, "ค" * 300) for i in range(4)]
    chunks = chunk_segments(segs, max_chars=1000)
    for c in chunks:
        for s in c.segments:
            assert s.text == "ค" * 300  # full text intact


def test_oversized_single_segment_split():
    big = seg(0, "จ" * 5000)
    big = Segment(0, 0.0, 5000.0, " ".join(["คำ"] * 2000))  # 2000 words ~ lots of chars
    chunks = chunk_segments([big], max_chars=800)
    assert len(chunks) >= 2
    joined = " ".join(s.text for c in chunks for s in c.segments)
    # content preserved (words all present)
    assert joined.count("คำ") >= 1995


def test_split_long_text_boundaries():
    text = "word " * 500
    pieces = _split_long_text(seg(0, text), 200)
    assert all(len(p) <= 200 for p in pieces)
    assert "".join("".join(pieces).split()) == "".join(text.split())


def test_approx_tokens_mixed():
    t = "สวัสดี hello World abcdefgh"
    assert _approx_tokens(t) > 0
    assert _approx_tokens("") == 0


def test_prompt_text_format():
    c = chunk_segments([seg(3, "ทดสอบ")], max_chars=1000)[0]
    text = c.to_prompt_text()
    assert "[id=3 t=" in text
    assert "ทดสอบ" in text
