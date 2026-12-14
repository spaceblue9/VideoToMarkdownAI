"""resolve_local_model — local-first STT model resolution tests."""
from __future__ import annotations

from pathlib import Path

import pytest

from app.transcription.whisper_engine import resolve_local_model

REPO_LOCAL = Path(__file__).resolve().parents[2] / "tools" / "models" / "faster-whisper-small"


def test_existing_path_passthrough(tmp_path):
    assert resolve_local_model(str(tmp_path)) == str(tmp_path)


def test_unknown_name_unchanged():
    name = "definitely-not-a-local-model"
    assert resolve_local_model(name) == name


@pytest.mark.skipif(not REPO_LOCAL.is_dir(), reason="local model not provisioned")
def test_local_name_resolves_to_tools_dir():
    resolved = resolve_local_model("small")
    assert Path(resolved).is_dir()
    assert resolved == str(REPO_LOCAL)
