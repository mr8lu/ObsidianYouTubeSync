"""Tests for strict per-user data isolation across uploads, jobs, recaps, share links, and deletion."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from wrapped import db
from wrapped.app import app


@pytest.fixture()
def temp_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    db_file = tmp_path / "test_isolation.db"
    monkeypatch.setenv("WRAPPED_DB", str(db_file))
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("YOUTUBE_API_KEY", raising=False)
    monkeypatch.delenv("WRAPPED_YTDLP", raising=False)
    db.init_db(db_file)
    return db_file


def _make_takeout_json(entries: list[tuple[str, str, str, str]]) -> bytes:
    payload = [
        {
            "header": "YouTube",
            "title": f"Watched {title}",
            "titleUrl": f"https://www.youtube.com/watch?v={vid}",
            "subtitles": [{"name": channel, "url": f"https://www.youtube.com/@{channel}"}],
            "time": ts,
        }
        for vid, title, channel, ts in entries
    ]
    return json.dumps(payload).encode("utf-8")


def test_multi_user_isolation_and_data_deletion(temp_db: Path) -> None:
    with db.db_session(temp_db) as conn:
        inv_a = db.create_invite(conn, max_uses=1)["code"]
        inv_b = db.create_invite(conn, max_uses=1)["code"]

    client_a = TestClient(app)
    client_b = TestClient(app)

    ra = client_a.post(
        "/api/auth/signup",
        json={
            "invite_code": inv_a,
            "email": "user_a@example.com",
            "password": "passwordUserA123",
            "display_name": "Alice A",
        },
    )
    assert ra.status_code == 200

    rb = client_b.post(
        "/api/auth/signup",
        json={
            "invite_code": inv_b,
            "email": "user_b@example.com",
            "password": "passwordUserB123",
            "display_name": "Bob B",
        },
    )
    assert rb.status_code == 200

    # User A uploads 2 watches in 2026
    fixture_a = _make_takeout_json(
        [
            ("aaaaaaaaaaa", "Alice Video One", "AliceChannel1", "2026-03-10T12:00:00Z"),
            ("aaaaaaaaaab", "Alice Video Two", "AliceChannel2", "2026-04-15T18:30:00Z"),
        ]
    )
    up_a = client_a.post(
        "/api/uploads",
        files={"file": ("alice-history.json", fixture_a, "application/json")},
    )
    assert up_a.status_code == 200
    job_a_id = up_a.json()["job_id"]
    upload_a_id = up_a.json()["upload_id"]

    # User B uploads 3 different watches in 2026
    fixture_b = _make_takeout_json(
        [
            ("bbbbbbbbbbb", "Bob Video One", "BobChannel1", "2026-05-01T09:00:00Z"),
            ("bbbbbbbbbbc", "Bob Video Two", "BobChannel1", "2026-05-02T10:00:00Z"),
            ("bbbbbbbbbbd", "Bob Video Three", "BobChannel3", "2026-06-20T20:00:00Z"),
        ]
    )
    up_b = client_b.post(
        "/api/uploads",
        files={"file": ("bob-history.json", fixture_b, "application/json")},
    )
    assert up_b.status_code == 200
    job_b_id = up_b.json()["job_id"]

    # 1. B cannot see A's uploads
    b_uploads = client_b.get("/api/uploads").json()["uploads"]
    assert len(b_uploads) == 1
    assert b_uploads[0]["filename"] == "bob-history.json"
    assert all(u["id"] != upload_a_id for u in b_uploads)

    # 2. B cannot fetch A's job by id (must return 404, not 403 leakage)
    r_b_fetch_a_job = client_b.get(f"/api/jobs/{job_a_id}")
    assert r_b_fetch_a_job.status_code == 404
    assert client_a.get(f"/api/jobs/{job_a_id}").status_code == 200
    assert client_b.get(f"/api/jobs/{job_b_id}").status_code == 200

    # 3. Recaps are strictly scoped to each user's watch events
    recap_a = client_a.get("/api/recap?year=2026").json()
    recap_b = client_b.get("/api/recap?year=2026").json()
    assert recap_a["total_watches"] == 2
    assert recap_a["unique_videos"] == 2
    assert recap_a["unique_channels"] == 2
    assert {c["name"] for c in recap_a["top_channels"]} == {"AliceChannel1", "AliceChannel2"}

    assert recap_b["total_watches"] == 3
    assert recap_b["unique_videos"] == 3
    assert recap_b["unique_channels"] == 2
    assert {c["name"] for c in recap_b["top_channels"]} == {"BobChannel1", "BobChannel3"}

    # 4. Share links are isolated: B cannot see A's share list or revoke A's share link
    share_a = client_a.post("/api/share", json={"year": 2026}).json()
    share_b = client_b.post("/api/share", json={"year": 2026}).json()

    b_shares = client_b.get("/api/share").json()["shares"]
    assert len(b_shares) == 1
    assert b_shares[0]["id"] == share_b["id"]

    # B attempting to revoke A's share link by ID or token returns 404 and leaves A's share link active
    assert client_b.delete(f"/api/share/{share_a['id']}").status_code == 404
    assert client_b.delete(f"/api/share/{share_a['token']}").status_code == 404
    assert client_a.get(f"/api/public/share/{share_a['token']}").status_code == 200

    # 5. DELETE /api/me/data for B deletes all of B's data while leaving A completely intact
    del_b = client_b.delete("/api/me/data")
    assert del_b.status_code == 200
    assert del_b.json()["deleted"]["watch_events"] == 3

    assert client_b.get("/api/uploads").json()["uploads"] == []
    assert client_b.get("/api/share").json()["shares"] == []
    assert client_b.get(f"/api/jobs/{job_b_id}").status_code == 404
    assert client_b.get("/api/recap?year=2026").json()["total_watches"] == 0
    assert client_b.get(f"/api/public/share/{share_b['token']}").status_code == 404

    # A's uploads, jobs, recap, and public share link are completely intact
    a_uploads = client_a.get("/api/uploads").json()["uploads"]
    assert len(a_uploads) == 1
    assert a_uploads[0]["id"] == upload_a_id
    assert client_a.get(f"/api/jobs/{job_a_id}").status_code == 200
    assert client_a.get("/api/recap?year=2026").json()["total_watches"] == 2
    assert client_a.get(f"/api/public/share/{share_a['token']}").status_code == 200
