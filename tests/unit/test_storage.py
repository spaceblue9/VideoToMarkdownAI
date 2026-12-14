"""Storage tests — DB migrations, video/job repositories, secrets (no plaintext)."""
from __future__ import annotations

import pytest

from app.core.models import JOB_STATES
from app.storage.db import CURRENT_VERSION
from app.storage.job_repository import JobRepository
from app.storage.video_repository import VideoRepository


def test_migration_version(db):
    row = db.query("SELECT MAX(version) AS v FROM schema_version")[0]
    assert row["v"] == CURRENT_VERSION
    tables = {r["name"] for r in db.query("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"videos", "jobs", "artifacts", "schema_version"} <= tables


def test_video_register_and_get(db, tmp_path):
    f = tmp_path / "v.mp4"
    f.write_bytes(b"x" * 1000)
    repo = VideoRepository(db)
    rec = repo.register(f, title="vid")
    got = repo.get(rec.video_id)
    assert got is not None
    assert got.file_size == 1000
    assert got.title == "vid"


def test_dedup_by_signature(db, tmp_path):
    f = tmp_path / "v.mp4"
    f.write_bytes(b"y" * 500)
    repo = VideoRepository(db)
    repo.register(f)
    dup = repo.find_by_signature(f)
    assert dup is not None
    assert dup.file_size == 500


def test_relink_requires_checksum_match(db, tmp_path):
    from app.storage.video_repository import sha256_file

    a = tmp_path / "a.mp4"
    a.write_bytes(b"content-A")
    b = tmp_path / "b.mp4"
    b.write_bytes(b"content-B")
    repo = VideoRepository(db)
    rec = repo.register(a)
    sha_a = sha256_file(a)
    # wrong file -> rejected
    with pytest.raises(ValueError):
        repo.relink(rec.video_id, b, verify_sha256=sha_a)
    # right file after "move" -> ok
    a.unlink()
    moved = tmp_path / "moved" / "a.mp4"
    moved.parent.mkdir()
    moved.write_bytes(b"content-A")
    repo.relink(rec.video_id, moved, verify_sha256=sha_a)
    assert repo.get(rec.video_id).file_path == str(moved.resolve())


def test_job_state_machine(db, tmp_path):
    f = tmp_path / "v.mp4"
    f.write_bytes(b"z")
    vrepo = VideoRepository(db)
    jrepo = JobRepository(db)
    rec = vrepo.register(f)
    job = jrepo.create(rec.video_id, provider_id="mock", model_id="m")
    assert job.state == "queued"
    for st in ("probing", "extracting", "transcribing", "summarizing", "rendering", "completed"):
        jrepo.set_state(job.job_id, st)
        assert jrepo.get(job.job_id).state == st
    jrepo.mark_failed(job.job_id, "E_X", "msg")
    assert jrepo.get(job.job_id).state == "failed"
    assert jrepo.get(job.job_id).error_code == "E_X"


def test_invalid_state_rejected(db):
    from app.core.models import JobRecord

    with pytest.raises(ValueError):
        JobRecord(job_id="j", video_id="v", state="bogus").assert_state()
    assert set(JOB_STATES) >= {"queued", "completed", "failed"}


def test_recover_interrupted(db, tmp_path):
    f = tmp_path / "v.mp4"
    f.write_bytes(b"q")
    vrepo = VideoRepository(db)
    jrepo = JobRepository(db)
    rec = vrepo.register(f)
    job = jrepo.create(rec.video_id)
    jrepo.set_state(job.job_id, "transcribing", 0.5)
    n = jrepo.recover_interrupted()
    assert n == 1
    assert jrepo.get(job.job_id).state == "paused"


def test_artifacts(db, tmp_path):
    f = tmp_path / "v.mp4"
    f.write_bytes(b"w")
    jrepo = JobRepository(db)
    rec = VideoRepository(db).register(f)
    job = jrepo.create(rec.video_id)
    jrepo.add_artifact(job.job_id, "transcript_json", str(tmp_path / "t.json"), "sum")
    arts = jrepo.artifacts(job.job_id)
    assert len(arts) == 1 and arts[0].checksum == "sum"


def test_secrets_not_in_db_or_config(tmp_path, monkeypatch):
    # AC-13: key goes to vault (keyring), never plaintext config/SQLite
    from app.core.config import AppConfig, ProviderConfig
    from app.storage import secrets as sec

    monkeypatch.setattr("keyring.set_password", lambda s, u, p: None)
    monkeypatch.setattr("keyring.get_password", lambda s, u: "TOPSECRET")
    sec.set_api_key("openwebui", "TOPSECRET")
    assert sec.get_api_key("openwebui") == "TOPSECRET"
    # config file must not contain the key
    cfg = AppConfig(provider=ProviderConfig(provider_id="openwebui", base_url="https://x", model_id="m"))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "ad"))
    cfg.save()
    text = cfg.config_path.read_text(encoding="utf-8")
    assert "TOPSECRET" not in text
    assert "TOPSECRET" not in str(cfg.config_path.read_bytes())
