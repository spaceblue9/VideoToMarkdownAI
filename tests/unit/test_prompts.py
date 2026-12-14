"""Prompt contract tests — MockProvider dispatch + garble-free prompt text.

Regression guard: an edit once removed the CHAPTERS_JSON/OVERVIEW_JSON tokens
from the prompts, silently breaking MockProvider dispatch (3 e2e tests failed).
"""
from __future__ import annotations

from app.summarization.prompts import (
    CHAPTERS_PROMPT,
    OVERVIEW_PROMPT,
    SYSTEM_SUMMARIZER_TH,
    chapter_user_prompt,
    chunk_system_prompt,
    overview_user_prompt,
)

# same ranges as scripts/check_encoding.py
GARBLE = "\u4e00-\u9fff\u3400-\u4dbf\uac00-\ud7af\u01a0-\u01bf\u1e00-\u1eff\u0400-\u04ff\u0370-\u03ff"


def test_chapters_prompt_has_mock_dispatch_token():
    assert "CHAPTERS_JSON" in chapter_user_prompt("[id=0 t=0-5] test")


def test_overview_prompt_has_mock_dispatch_token():
    assert "OVERVIEW_JSON" in overview_user_prompt("### บททดสอบ")


def test_prompts_have_untrusted_data_markers():
    cp = chapter_user_prompt("chunk")
    assert "--- BEGIN TRANSCRIPT CHUNK ---" in cp
    assert "--- END TRANSCRIPT CHUNK ---" in cp
    op = overview_user_prompt("chapters")
    assert "--- BEGIN CHAPTER SUMMARIES ---" in op
    assert "--- END CHAPTER SUMMARIES ---" in op


def test_prompts_garble_free():
    import re

    pat = re.compile(f"[{GARBLE}]")
    for name, text in [
        ("system", chunk_system_prompt()),
        ("chapters_tpl", CHAPTERS_PROMPT),
        ("overview_tpl", OVERVIEW_PROMPT),
        ("system_const", SYSTEM_SUMMARIZER_TH),
    ]:
        assert not pat.search(text), f"garble chars in {name}"
