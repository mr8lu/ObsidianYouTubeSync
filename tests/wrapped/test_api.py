"""Tests for public share sanitization, in-memory upload without disk files, and bind host policy."""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from wrapped import app as app_mod
from wrapped import db
from wrapped.app import app

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


@pytest.fixture()
def temp_data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    db_file = data_dir / "wrapped.db"
    monkeypatch.setenv("WRAPPED_DB", str(db_file))
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("YOUTUBE_API_KEY", raising=False)
    monkeypatch.delenv("WRAPPED_YTDLP", raising=False)
    db.init_db(db_file)
    return data_dir


def test_upload_never_writes_raw_files_to_disk_and_supports_json_html_zip(temp_data_dir: Path) -> None:
    db_file = temp_data_dir / "wrapped.db"
    with db.db_session(db_file) as conn:
        inv_code = db.create_invite(conn, max_uses=1)["code"]

    client = TestClient(app)
    client.post(
        "/api/auth/signup",
        json={
            "invite_code": inv_code,
            "email": "uploader@example.com",
            "password": "secureUploadPassword123",
        },
    )

    # Snapshot files in data dir before uploads (only SQLite db + WAL/SHM files allowed)
    allowed_db_names = {"wrapped.db", "wrapped.db-wal", "wrapped.db-shm"}

    # 1. Upload JSON fixture
    json_bytes = (FIXTURES_DIR / "watch-history.json").read_bytes()
    r_json = client.post(
        "/api/uploads",
        files={"file": ("watch-history.json", json_bytes, "application/json")},
    )
    assert r_json.status_code == 200
    assert r_json.json()["stats"]["kept"] > 0

    # 2. Upload HTML fixture
    html_bytes = (FIXTURES_DIR / "watch-history.html").read_bytes()
    r_html = client.post(
        "/api/uploads",
        files={"file": ("watch-history.html", html_bytes, "text/html")},
    )
    assert r_html.status_code == 200
    assert r_html.json()["stats"]["kept"] > 0

    # 3. Upload Takeout ZIP containing watch-history.json in memory
    zbuf = io.BytesIO()
    with zipfile.ZipFile(zbuf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("Takeout/YouTube and YouTube Music/history/watch-history.json", json_bytes)
    r_zip = client.post(
        "/api/uploads",
        files={"file": ("takeout.zip", zbuf.getvalue(), "application/zip")},
    )
    assert r_zip.status_code == 200
    assert r_zip.json()["stats"]["kept"] > 0

    # Verify data directory has NO uploaded files written to disk
    files_after = {p.name for p in temp_data_dir.iterdir()}
    assert files_after.issubset(allowed_db_names), f"Unexpected files in data dir: {files_after - allowed_db_names}"


def test_public_share_returns_only_aggregate_keys_and_respects_display_name_opt_in(
    temp_data_dir: Path,
) -> None:
    db_file = temp_data_dir / "wrapped.db"
    with db.db_session(db_file) as conn:
        inv1 = db.create_invite(conn, max_uses=1)["code"]
        inv2 = db.create_invite(conn, max_uses=1)["code"]

    # User 1: default anonymous share (share_display_name=False)
    c1 = TestClient(app)
    c1.post(
        "/api/auth/signup",
        json={
            "invite_code": inv1,
            "email": "private_person@example.com",
            "password": "privatePassword123",
            "display_name": "SecretRealName",
            "share_display_name": False,
        },
    )
    json_bytes = (FIXTURES_DIR / "watch-history.json").read_bytes()
    c1.post("/api/uploads", files={"file": ("watch-history.json", json_bytes, "application/json")})

    # Inject a synthetic sensitive field into the stored recap JSON to verify sanitization strips it
    recap_1 = c1.get("/api/recap?year=2026").json()
    assert recap_1["total_watches"] > 0
    with db.db_session(db_file) as conn:
        row = conn.execute("SELECT id, data_json FROM recaps ORDER BY id DESC LIMIT 1").fetchone()
        tampered = db.json.loads(row["data_json"])
        tampered["email"] = "private_person@example.com"
        tampered["user_id"] = 1
        tampered["events"] = [{"title": "Private Watch Event", "watched_at": "2026-01-01T00:00:00Z"}]
        conn.execute("UPDATE recaps SET data_json = ? WHERE id = ?", (db.json.dumps(tampered), row["id"]))

    share_resp = c1.post("/api/share", json={"year": 2026})
    assert share_resp.status_code == 200
    share_info = share_resp.json()
    raw_token = share_info["token"]
    assert share_info["url_path"] == f"/s/{raw_token}"

    # Verify DB stores only sha256 of share token
    with db.db_session(db_file) as conn:
        sl_row = conn.execute("SELECT token_hash FROM share_links WHERE id = ?", (share_info["id"],)).fetchone()
        assert sl_row["token_hash"] == db.sha256_hex(raw_token)
        assert sl_row["token_hash"] != raw_token

    # Fetch public share endpoint without authentication
    anon_client = TestClient(app)
    pub = anon_client.get(f"/api/public/share/{raw_token}")
    assert pub.status_code == 200
    pub_body = pub.json()

    assert pub_body["display_name"] == "A YouTube Wrapped beta user"
    assert "SecretRealName" not in db.json.dumps(pub_body)
    assert "private_person@example.com" not in db.json.dumps(pub_body)
    assert "email" not in pub_body
    assert "user_id" not in pub_body

    recap_payload = pub_body["recap"]
    assert "email" not in recap_payload
    assert "user_id" not in recap_payload
    assert "events" not in recap_payload
    assert "first_watch" not in recap_payload
    assert "last_watch" not in recap_payload
    assert set(recap_payload.keys()).issubset(db.SANITIZED_AGGREGATE_RECAP_KEYS)

    # Revoking the share link disables public access
    assert c1.delete(f"/api/share/{share_info['id']}").status_code == 200
    assert anon_client.get(f"/api/public/share/{raw_token}").status_code == 404

    # User 2: opted in to share display_name (share_display_name=True)
    c2 = TestClient(app)
    c2.post(
        "/api/auth/signup",
        json={
            "invite_code": inv2,
            "email": "public_person@example.com",
            "password": "publicPassword123",
            "display_name": "OptedInCreator",
            "share_display_name": True,
        },
    )
    c2.post("/api/uploads", files={"file": ("watch-history.json", json_bytes, "application/json")})
    s2 = c2.post("/api/share", json={"year": 2026}).json()
    pub2 = anon_client.get(f"/api/public/share/{s2['token']}").json()
    assert pub2["display_name"] == "OptedInCreator"


def test_bind_host_refuses_0_0_0_0_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("WRAPPED_HOST", raising=False)
    monkeypatch.delenv("WRAPPED_ALLOW_PUBLIC_BIND", raising=False)
    assert app_mod.resolve_bind_host() == "127.0.0.1"

    monkeypatch.setenv("WRAPPED_HOST", "0.0.0.0")
    with pytest.raises(RuntimeError, match="Refusing to bind to 0.0.0.0"):
        app_mod.resolve_bind_host()


def test_health_and_security_headers(temp_data_dir: Path) -> None:
    client = TestClient(app)
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert "version" in body

    assert res.headers.get("X-Content-Type-Options") == "nosniff"
    assert res.headers.get("Referrer-Policy") == "no-referrer"
    assert res.headers.get("X-Frame-Options") == "DENY"
    csp = res.headers.get("Content-Security-Policy", "")
    assert "default-src 'self'" in csp
    assert "img-src 'self' data: blob:" in csp


def test_patch_me_and_delete_me_account_isolation(temp_data_dir: Path) -> None:
    db_file = temp_data_dir / "wrapped.db"
    with db.db_session(db_file) as conn:
        inv1 = db.create_invite(conn, max_uses=1)["code"]
        inv2 = db.create_invite(conn, max_uses=1)["code"]

    c1 = TestClient(app)
    c2 = TestClient(app)

    r1 = c1.post(
        "/api/auth/signup",
        json={
            "invite_code": inv1,
            "email": "delete_me@example.com",
            "password": "passwordDeleteMe123",
            "display_name": "BeforePatch",
        },
    )
    assert r1.status_code == 200
    assert r1.json()["user"]["timezone"] == "America/New_York"

    r2 = c2.post(
        "/api/auth/signup",
        json={
            "invite_code": inv2,
            "email": "survivor@example.com",
            "password": "passwordSurvivor123",
            "display_name": "Survivor",
        },
    )
    assert r2.status_code == 200

    # PATCH /api/me updates display_name, timezone, share_display_name_opt_in
    patch_res = c1.patch(
        "/api/me",
        json={
            "display_name": "AfterPatch",
            "timezone": "Asia/Tokyo",
            "share_display_name_opt_in": True,
        },
    )
    assert patch_res.status_code == 200
    u1 = patch_res.json()["user"]
    assert u1["display_name"] == "AfterPatch"
    assert u1["timezone"] == "Asia/Tokyo"
    assert u1["share_display_name_opt_in"] is True
    assert u1["share_display_name"] is True

    # Invalid timezone rejected with 400
    bad_tz = c1.patch("/api/me", json={"timezone": "Not/AZone"})
    assert bad_tz.status_code == 400

    # Upload data for both users
    json_bytes = (FIXTURES_DIR / "watch-history.json").read_bytes()
    c1.post("/api/uploads", files={"file": ("watch-history.json", json_bytes, "application/json")})
    c2.post("/api/uploads", files={"file": ("watch-history.json", json_bytes, "application/json")})

    s1 = c1.post("/api/share", json={"year": 2026}).json()
    s2 = c2.post("/api/share", json={"year": 2026}).json()

    # DELETE /api/me removes User 1 account, sessions, and all data while User 2 is untouched
    del_res = c1.delete("/api/me")
    assert del_res.status_code == 200
    assert del_res.json()["ok"] is True

    # User 1 session and public share are gone
    assert c1.get("/api/me").status_code == 401
    assert c2.get(f"/api/public/share/{s1['token']}").status_code == 404

    # User 2 account, uploads, and share remain intact
    assert c2.get("/api/me").status_code == 200
    assert len(c2.get("/api/uploads").json()["uploads"]) == 1
    assert c2.get(f"/api/public/share/{s2['token']}").status_code == 200


def test_spa_fallback_and_hashed_asset_caching(
    temp_data_dir: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_dist = tmp_path / "dist"
    assets_dir = fake_dist / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    (fake_dist / "index.html").write_text(
        "<!doctype html><html><head><title>YouTube Wrapped (beta)</title></head><body><div id='root'></div></body></html>",
        encoding="utf-8",
    )
    (assets_dir / "index-abc123.js").write_text("console.log('wrapped');", encoding="utf-8")
    monkeypatch.setattr(app_mod, "WEB_DIST_DIR", fake_dist)

    client = TestClient(app)

    r_root = client.get("/")
    assert r_root.status_code == 200
    assert "YouTube Wrapped (beta)" in r_root.text
    assert r_root.headers.get("Cache-Control") == "no-cache"

    r_share_deep = client.get("/s/test-token-123")
    assert r_share_deep.status_code == 200
    assert "YouTube Wrapped (beta)" in r_share_deep.text

    r_asset = client.get("/assets/index-abc123.js")
    assert r_asset.status_code == 200
    assert "immutable" in (r_asset.headers.get("Cache-Control") or "")

    r_api_404 = client.get("/api/does-not-exist")
    assert r_api_404.status_code == 404
    assert r_api_404.json()["detail"] == "Not Found"

