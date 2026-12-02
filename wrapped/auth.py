"""Authentication, invite signup, Argon2 password hashing, sessions, and login rate limiting."""

from __future__ import annotations

import os
import secrets
import sqlite3
from datetime import timedelta
from typing import Any, Dict, Optional

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, VerificationError, InvalidHashError
from fastapi import HTTPException, Request, Response, status

from wrapped import db

SESSION_COOKIE_NAME = "wrapped_session"
SESSION_TTL_DAYS = 14
MIN_PASSWORD_LENGTH = 10
RATE_LIMIT_MAX_ATTEMPTS = 10
RATE_LIMIT_WINDOW_MINUTES = 15

# Fast yet secure parameters suitable for a 2 GB RAM host
_HASHER = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1)


def hash_password(password: str) -> str:
    """Hash a plaintext password using argon2-cffi."""
    if len(password or "") < MIN_PASSWORD_LENGTH:
        raise ValueError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters")
    return _HASHER.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    """Verify a plaintext password against an Argon2 hash."""
    if not password_hash or not password:
        return False
    try:
        return bool(_HASHER.verify(password_hash, password))
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def is_cookie_secure() -> bool:
    val = os.environ.get("WRAPPED_COOKIE_SECURE", "").strip().lower()
    return val in ("1", "true", "yes", "on")


def set_session_cookie(response: Response, raw_token: str) -> None:
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=raw_token,
        httponly=True,
        samesite="lax",
        secure=is_cookie_secure(),
        max_age=SESSION_TTL_DAYS * 86400,
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        httponly=True,
        samesite="lax",
        secure=is_cookie_secure(),
        path="/",
    )


def create_session(
    conn: sqlite3.Connection,
    user_id: int,
    user_agent: Optional[str] = None,
    ttl_days: int = SESSION_TTL_DAYS,
) -> str:
    """Create a session row storing only sha256(token) and return raw token."""
    raw_token = secrets.token_urlsafe(32)
    t_hash = db.sha256_hex(raw_token)
    now = db.utc_now()
    expires_at = (now + timedelta(days=ttl_days)).isoformat()
    conn.execute(
        """
        INSERT INTO sessions (token_hash, user_id, created_at, expires_at, user_agent)
        VALUES (?, ?, ?, ?, ?)
        """,
        (t_hash, int(user_id), now.isoformat(), expires_at, user_agent),
    )
    return raw_token


def delete_session(conn: sqlite3.Connection, raw_token: Optional[str]) -> bool:
    if not raw_token:
        return False
    t_hash = db.sha256_hex(raw_token)
    cur = conn.execute("DELETE FROM sessions WHERE token_hash = ?", (t_hash,))
    return cur.rowcount > 0


def get_user_by_session_token(
    conn: sqlite3.Connection,
    raw_token: Optional[str],
) -> Optional[Dict[str, Any]]:
    """Lookup user from raw session token, deleting expired sessions automatically."""
    if not raw_token:
        return None
    t_hash = db.sha256_hex(raw_token)
    row = conn.execute(
        "SELECT token_hash, user_id, expires_at FROM sessions WHERE token_hash = ?",
        (t_hash,),
    ).fetchone()
    if not row:
        return None
    exp_dt = db.parse_iso(row["expires_at"])
    if exp_dt is None or db.utc_now() >= exp_dt:
        conn.execute("DELETE FROM sessions WHERE token_hash = ?", (t_hash,))
        return None
    return db.get_user_by_id(conn, int(row["user_id"]))


def check_rate_limit(
    conn: sqlite3.Connection,
    email: str,
    ip: str,
    max_attempts: int = RATE_LIMIT_MAX_ATTEMPTS,
    window_minutes: int = RATE_LIMIT_WINDOW_MINUTES,
) -> None:
    """Raise ValueError if email or IP has exceeded failed login attempts within window."""
    clean_email = (email or "").strip().lower()
    clean_ip = (ip or "127.0.0.1").strip()
    cutoff = (db.utc_now() - timedelta(minutes=window_minutes)).isoformat()

    email_failures = conn.execute(
        """
        SELECT COUNT(*) AS cnt FROM login_attempts
        WHERE email = ? AND attempted_at >= ? AND success = 0
        """,
        (clean_email, cutoff),
    ).fetchone()["cnt"]

    ip_failures = conn.execute(
        """
        SELECT COUNT(*) AS cnt FROM login_attempts
        WHERE ip = ? AND attempted_at >= ? AND success = 0
        """,
        (clean_ip, cutoff),
    ).fetchone()["cnt"]

    if int(email_failures) >= max_attempts or int(ip_failures) >= max_attempts:
        raise PermissionError("Too many failed login attempts. Please try again later.")


def record_login_attempt(
    conn: sqlite3.Connection,
    email: str,
    ip: str,
    success: bool,
) -> None:
    clean_email = (email or "").strip().lower()
    clean_ip = (ip or "127.0.0.1").strip()
    conn.execute(
        """
        INSERT INTO login_attempts (email, ip, attempted_at, success)
        VALUES (?, ?, ?, ?)
        """,
        (clean_email, clean_ip, db.iso_now(), 1 if success else 0),
    )


def signup_with_invite(
    conn: sqlite3.Connection,
    invite_code: str,
    email: str,
    password: str,
    display_name: Optional[str] = None,
    share_display_name: bool = False,
    user_agent: Optional[str] = None,
) -> tuple[Dict[str, Any], str]:
    """Validate invite, email, and password; create user and session in one transaction."""
    clean_email = (email or "").strip().lower()
    if not clean_email or "@" not in clean_email:
        raise ValueError("Valid email address is required")
    if len(password or "") < MIN_PASSWORD_LENGTH:
        raise ValueError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters")
    if not (invite_code or "").strip():
        raise ValueError("Invite code is required")

    if db.get_user_by_email(conn, clean_email) is not None:
        raise ValueError("Email is already registered")

    db.consume_invite(conn, invite_code.strip())
    pw_hash = hash_password(password)
    user = db.create_user(
        conn,
        email=clean_email,
        password_hash=pw_hash,
        display_name=display_name,
        is_admin=False,
        share_display_name=share_display_name,
    )
    token = create_session(conn, user["id"], user_agent=user_agent)
    return _public_user(user), token


def authenticate_user(
    conn: sqlite3.Connection,
    email: str,
    password: str,
    ip: str = "127.0.0.1",
    user_agent: Optional[str] = None,
) -> tuple[Dict[str, Any], str]:
    """Authenticate email + password with brute-force rate limit protection."""
    clean_email = (email or "").strip().lower()
    check_rate_limit(conn, clean_email, ip)

    user = db.get_user_by_email(conn, clean_email)
    if user is None or not verify_password(user["password_hash"], password):
        record_login_attempt(conn, clean_email, ip, success=False)
        conn.commit()
        raise ValueError("Invalid email or password")

    record_login_attempt(conn, clean_email, ip, success=True)
    token = create_session(conn, user["id"], user_agent=user_agent)
    return _public_user(user), token


def _public_user(user: Dict[str, Any]) -> Dict[str, Any]:
    share_flag = bool(user.get("share_display_name"))
    return {
        "id": int(user["id"]),
        "email": user["email"],
        "display_name": user.get("display_name"),
        "timezone": user.get("timezone") or "America/New_York",
        "share_display_name": share_flag,
        "share_display_name_opt_in": share_flag,
        "is_admin": bool(user.get("is_admin")),
        "created_at": user.get("created_at"),
    }


def get_current_user(request: Request) -> Dict[str, Any]:
    """FastAPI dependency returning the authenticated user from session cookie."""
    raw_token = request.cookies.get(SESSION_COOKIE_NAME)
    if not raw_token:
        auth_header = request.headers.get("Authorization") or ""
        if auth_header.lower().startswith("bearer "):
            raw_token = auth_header[7:].strip()

    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
        )

    with db.db_session() as conn:
        user = get_user_by_session_token(conn, raw_token)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired session",
            )
        return _public_user(user)
