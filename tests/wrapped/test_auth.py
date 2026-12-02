"""Tests for authentication, invite codes, sessions, rate limiting, and admin CLI."""

from __future__ import annotations

import json
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from wrapped import auth, cli, db
from wrapped.app import app


@pytest.fixture()
def temp_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    db_file = tmp_path / "test_auth.db"
    monkeypatch.setenv("WRAPPED_DB", str(db_file))
    db.init_db(db_file)
    return db_file


def test_signup_requires_valid_invite_and_enforces_single_use(temp_db: Path) -> None:
    client = TestClient(app)

    # 1. Missing/invalid invite fails
    r_bad = client.post(
        "/api/auth/signup",
        json={
            "invite_code": "nonexistent-code",
            "email": "Alice@Example.com",
            "password": "supersecretpassword123",
            "display_name": "Alice",
        },
    )
    assert r_bad.status_code == 400
    assert "Invalid invite code" in r_bad.json()["detail"]

    # 2. Short password (< 10 chars) fails without consuming invite
    with db.db_session(temp_db) as conn:
        inv = db.create_invite(conn, max_uses=1, note="single-use-test")
        code = inv["code"]

    r_short = client.post(
        "/api/auth/signup",
        json={
            "invite_code": code,
            "email": "Alice@Example.com",
            "password": "short",
        },
    )
    assert r_short.status_code == 400
    assert "at least 10 characters" in r_short.json()["detail"]

    # 3. Valid signup succeeds, lowercases email, sets httpOnly cookie, stores only sha256 session token
    r_ok = client.post(
        "/api/auth/signup",
        json={
            "invite_code": code,
            "email": "Alice@Example.com",
            "password": "supersecretpassword123",
            "display_name": "Alice",
        },
    )
    assert r_ok.status_code == 200
    user_data = r_ok.json()["user"]
    assert user_data["email"] == "alice@example.com"
    assert "password_hash" not in user_data

    raw_cookie = r_ok.cookies.get(auth.SESSION_COOKIE_NAME)
    assert raw_cookie
    with db.db_session(temp_db) as conn:
        sess_rows = conn.execute("SELECT token_hash FROM sessions").fetchall()
        assert len(sess_rows) == 1
        assert sess_rows[0]["token_hash"] == db.sha256_hex(raw_cookie)
        assert sess_rows[0]["token_hash"] != raw_cookie

    # 4. Reusing single-use invite fails
    r_reuse = client.post(
        "/api/auth/signup",
        json={
            "invite_code": code,
            "email": "bob@example.com",
            "password": "anothersecretpassword123",
        },
    )
    assert r_reuse.status_code == 400
    assert "already been used" in r_reuse.json()["detail"]


def test_expired_invite_rejected(temp_db: Path) -> None:
    client = TestClient(app)
    with db.db_session(temp_db) as conn:
        inv = db.create_invite(conn, max_uses=1, days=-1)

    res = client.post(
        "/api/auth/signup",
        json={
            "invite_code": inv["code"],
            "email": "late@example.com",
            "password": "supersecretpassword123",
        },
    )
    assert res.status_code == 400
    assert "expired" in res.json()["detail"].lower()


def test_wrong_password_and_login_rate_limit(temp_db: Path) -> None:
    client = TestClient(app)
    with db.db_session(temp_db) as conn:
        inv = db.create_invite(conn, max_uses=1)

    client.post(
        "/api/auth/signup",
        json={
            "invite_code": inv["code"],
            "email": "victim@example.com",
            "password": "correcthorsebatterystaple",
        },
    )
    client.cookies.clear()

    # 10 failed attempts return 401
    for _ in range(auth.RATE_LIMIT_MAX_ATTEMPTS):
        r = client.post(
            "/api/auth/login",
            json={"email": "victim@example.com", "password": "wrongpassword123"},
        )
        assert r.status_code == 401

    # 11th attempt even with right password is blocked with 429 Too Many Requests
    r_blocked = client.post(
        "/api/auth/login",
        json={"email": "victim@example.com", "password": "correcthorsebatterystaple"},
    )
    assert r_blocked.status_code == 429
    assert "too many failed login attempts" in r_blocked.json()["detail"].lower()


def test_session_expiry_and_logout(temp_db: Path) -> None:
    client = TestClient(app)
    with db.db_session(temp_db) as conn:
        inv = db.create_invite(conn, max_uses=1)

    r_signup = client.post(
        "/api/auth/signup",
        json={
            "invite_code": inv["code"],
            "email": "sess@example.com",
            "password": "correcthorsebatterystaple",
        },
    )
    assert r_signup.status_code == 200
    assert client.get("/api/me").status_code == 200

    # Logout deletes session in DB
    r_logout = client.post("/api/auth/logout")
    assert r_logout.status_code == 200
    assert client.get("/api/me").status_code == 401

    # Login again, then expire the session in DB
    r_login = client.post(
        "/api/auth/login",
        json={"email": "sess@example.com", "password": "correcthorsebatterystaple"},
    )
    assert r_login.status_code == 200
    assert client.get("/api/me").status_code == 200

    past_iso = (db.utc_now() - timedelta(minutes=5)).isoformat()
    with db.db_session(temp_db) as conn:
        conn.execute("UPDATE sessions SET expires_at = ?", (past_iso,))

    assert client.get("/api/me").status_code == 401


def test_cli_commands(temp_db: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    pw_file = tmp_path / "pw.txt"
    pw_file.write_text("adminStrongPassword99!", encoding="utf-8")

    assert cli.main(["create-admin", "--email", "admin@example.com", "--password-file", str(pw_file)]) == 0
    out_admin = capsys.readouterr().out
    assert "admin@example.com" in out_admin
    assert "adminStrongPassword99!" not in out_admin

    assert cli.main(["create-invite", "--uses", "2", "--days", "7", "--note", "cli-test"]) == 0
    inv_code = capsys.readouterr().out.strip()
    assert len(inv_code) >= 8

    assert cli.main(["list-invites"]) == 0
    invites = json.loads(capsys.readouterr().out)
    assert any(i["code"] == inv_code and i["max_uses"] == 2 for i in invites)

    assert cli.main(["list-users"]) == 0
    users = json.loads(capsys.readouterr().out)
    assert len(users) == 1
    assert users[0]["email"] == "admin@example.com"
    assert users[0]["is_admin"] is True

    # Proposals workflow via CLI
    with db.db_session(temp_db) as conn:
        p1 = db.create_ontology_proposal(conn, "technology/ai-ml", "Agentic Workflows", "agentic-workflows", 0.91)
        p2 = db.create_ontology_proposal(conn, "technology/ai-ml", "Noisy Tag", "noisy-tag", 0.25)

    assert cli.main(["approve-proposal", str(p1["id"])]) == 0
    capsys.readouterr()
    assert cli.main(["reject-proposal", str(p2["id"])]) == 0
    capsys.readouterr()
    assert cli.main(["list-proposals", "--status", "approved"]) == 0
    approved = json.loads(capsys.readouterr().out)
    assert len(approved) == 1
    assert approved[0]["slug"] == "agentic-workflows"

    assert cli.main(["delete-user", "--email", "admin@example.com"]) == 0
    capsys.readouterr()
    assert cli.main(["list-users"]) == 0
    assert json.loads(capsys.readouterr().out) == []


def test_cli_seed_demo(
    temp_db: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(cli, "load_dotenv", lambda *a, **kw: False)
    monkeypatch.setenv("GEMINI_API_KEY", "")
    cred_file = tmp_path / "demo-credentials.txt"

    assert cli.main(["seed-demo", "--credentials-file", str(cred_file)]) == 0
    stdout = capsys.readouterr().out
    assert str(cred_file) in stdout

    assert cred_file.is_file()
    assert (cred_file.stat().st_mode & 0o777) == 0o600

    kv = {}
    for line in cred_file.read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            kv[k.strip()] = v.strip()

    assert kv["DEMO_EMAIL"] == "demo@wrapped.local"
    assert len(kv["DEMO_PASSWORD"]) >= 16
    assert kv["SECOND_EMAIL"] == "isolated@wrapped.local"
    assert len(kv["SECOND_PASSWORD"]) >= 16
    assert kv["DEMO_PASSWORD"] not in stdout
    assert kv["SECOND_PASSWORD"] not in stdout
    for idx in (1, 2, 3):
        code = kv[f"INVITE_CODE_{idx}"]
        assert len(code) >= 8
        assert code not in stdout

    client = TestClient(app)
    r_login = client.post(
        "/api/auth/login",
        json={"email": kv["DEMO_EMAIL"], "password": kv["DEMO_PASSWORD"]},
    )
    assert r_login.status_code == 200
    r_recap = client.get("/api/recap")
    assert r_recap.status_code == 200
    data = r_recap.json()
    assert data["year"] == 2026
    assert data["total_watches"] > 800
    assert len(data["top_channels"]) > 0

