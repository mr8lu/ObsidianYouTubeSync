"""SQLite schema, connection helpers, versioned migrations, and user-scoped data access."""

from __future__ import annotations

import hashlib
import json
import os
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Generator, Iterable, List, Optional, Sequence, Tuple, Union

DEFAULT_DB_PATH = "data/wrapped.db"


def get_db_path(db_path: Optional[Union[str, Path]] = None) -> Path:
    """Resolve SQLite database path from argument or WRAPPED_DB env var."""
    if db_path is not None:
        return Path(db_path)
    raw = os.environ.get("WRAPPED_DB", DEFAULT_DB_PATH).strip() or DEFAULT_DB_PATH
    return Path(raw)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def iso_now() -> str:
    return utc_now().isoformat()


def to_iso(dt: Union[datetime, str]) -> str:
    if isinstance(dt, datetime):
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).isoformat()
    return str(dt)


def parse_iso(val: Optional[str]) -> Optional[datetime]:
    if not val:
        return None
    s = val.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def sha256_hex(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


MIGRATIONS: List[Tuple[int, str, str]] = [
    (
        1,
        "initial_wrapped_schema",
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            display_name TEXT,
            share_display_name INTEGER NOT NULL DEFAULT 0,
            is_admin INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS invites (
            code TEXT PRIMARY KEY,
            created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
            created_at TEXT NOT NULL,
            expires_at TEXT,
            max_uses INTEGER NOT NULL DEFAULT 1,
            uses INTEGER NOT NULL DEFAULT 0,
            note TEXT
        );

        CREATE TABLE IF NOT EXISTS sessions (
            token_hash TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            created_at TEXT NOT NULL,
            expires_at TEXT NOT NULL,
            user_agent TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_sessions_user_id ON sessions(user_id);

        CREATE TABLE IF NOT EXISTS uploads (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            filename TEXT NOT NULL,
            created_at TEXT NOT NULL,
            status TEXT NOT NULL CHECK (status IN ('parsed', 'enriching', 'ready', 'error')),
            stats_json TEXT NOT NULL DEFAULT '{}',
            error TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_uploads_user_id ON uploads(user_id, created_at DESC);

        CREATE TABLE IF NOT EXISTS watch_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            upload_id INTEGER REFERENCES uploads(id) ON DELETE CASCADE,
            video_id TEXT NOT NULL,
            title TEXT NOT NULL,
            channel_name TEXT,
            channel_url TEXT,
            channel_id TEXT,
            watched_at TEXT NOT NULL,
            is_music INTEGER NOT NULL DEFAULT 0,
            is_short INTEGER NOT NULL DEFAULT 0,
            UNIQUE (user_id, video_id, watched_at)
        );
        CREATE INDEX IF NOT EXISTS idx_watch_events_user_watched ON watch_events(user_id, watched_at);

        CREATE TABLE IF NOT EXISTS videos (
            video_id TEXT PRIMARY KEY,
            title TEXT,
            channel_name TEXT,
            channel_id TEXT,
            duration_sec INTEGER,
            duration_source TEXT CHECK (
                duration_source IS NULL OR duration_source IN ('youtube_api', 'ytdlp', 'synthetic', 'estimated')
            ),
            category TEXT,
            fetched_at TEXT
        );

        CREATE TABLE IF NOT EXISTS video_tags (
            video_id TEXT PRIMARY KEY,
            summary TEXT,
            topics_json TEXT NOT NULL DEFAULT '[]',
            entities_json TEXT NOT NULL DEFAULT '{}',
            formats_json TEXT NOT NULL DEFAULT '[]',
            model TEXT,
            tagged_at TEXT,
            error TEXT
        );

        CREATE TABLE IF NOT EXISTS ontology_nodes_extra (
            id TEXT PRIMARY KEY,
            label TEXT NOT NULL,
            parent_id TEXT NOT NULL,
            level INTEGER NOT NULL DEFAULT 3,
            aliases_json TEXT NOT NULL DEFAULT '[]',
            status TEXT NOT NULL DEFAULT 'active',
            added_at TEXT NOT NULL,
            source_proposal_id INTEGER
        );

        CREATE TABLE IF NOT EXISTS ontology_proposals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
            video_id TEXT,
            parent_id TEXT NOT NULL,
            label TEXT NOT NULL,
            slug TEXT NOT NULL,
            confidence REAL NOT NULL DEFAULT 0.0,
            reason TEXT,
            status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'rejected')),
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS recaps (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            year INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            data_json TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_recaps_user_year ON recaps(user_id, year, created_at DESC);

        CREATE TABLE IF NOT EXISTS share_links (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            token_hash TEXT NOT NULL UNIQUE,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            recap_id INTEGER NOT NULL REFERENCES recaps(id) ON DELETE CASCADE,
            created_at TEXT NOT NULL,
            revoked_at TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_share_links_user ON share_links(user_id, created_at DESC);

        CREATE TABLE IF NOT EXISTS jobs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            kind TEXT NOT NULL,
            status TEXT NOT NULL,
            progress INTEGER NOT NULL DEFAULT 0,
            total INTEGER NOT NULL DEFAULT 0,
            message TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_jobs_user ON jobs(user_id, created_at DESC);

        CREATE TABLE IF NOT EXISTS login_attempts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT NOT NULL,
            ip TEXT NOT NULL,
            attempted_at TEXT NOT NULL,
            success INTEGER NOT NULL DEFAULT 0
        );
        CREATE INDEX IF NOT EXISTS idx_login_attempts_email ON login_attempts(email, attempted_at);
        CREATE INDEX IF NOT EXISTS idx_login_attempts_ip ON login_attempts(ip, attempted_at);
        """,
    ),
    (
        2,
        "add_user_timezone_and_tag_ontology_version",
        """
        ALTER TABLE users ADD COLUMN timezone TEXT NOT NULL DEFAULT 'America/New_York';
        ALTER TABLE video_tags ADD COLUMN ontology_version TEXT;
        """,
    ),
]


def connect(db_path: Optional[Union[str, Path]] = None) -> sqlite3.Connection:
    """Open a SQLite connection configured with WAL mode, foreign keys, and Row factory."""
    target = get_db_path(db_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), timeout=30.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    conn.execute("PRAGMA busy_timeout=5000;")
    return conn


def init_db(db_path: Optional[Union[str, Path]] = None) -> None:
    """Ensure schema_migrations table exists and apply pending versioned migrations."""
    conn = connect(db_path)
    try:
        with conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version INTEGER PRIMARY KEY,
                    name TEXT NOT NULL,
                    applied_at TEXT NOT NULL
                );
                """
            )
            applied = {
                int(row["version"])
                for row in conn.execute("SELECT version FROM schema_migrations").fetchall()
            }
            for version, name, sql in MIGRATIONS:
                if version not in applied:
                    conn.executescript(sql)
                    conn.execute("PRAGMA foreign_keys=ON;")
                    conn.execute(
                        "INSERT INTO schema_migrations (version, name, applied_at) VALUES (?, ?, ?)",
                        (version, name, iso_now()),
                    )
    finally:
        conn.close()


@contextmanager
def db_session(
    db_path: Optional[Union[str, Path]] = None,
) -> Generator[sqlite3.Connection, None, None]:
    """Context manager yielding an initialized SQLite connection that commits on exit."""
    init_db(db_path)
    conn = connect(db_path)
    try:
        with conn:
            yield conn
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# User & Invite management
# ---------------------------------------------------------------------------


def create_user(
    conn: sqlite3.Connection,
    email: str,
    password_hash: str,
    display_name: Optional[str] = None,
    is_admin: bool = False,
    share_display_name: bool = False,
    timezone_name: str = "America/New_York",
) -> Dict[str, Any]:
    clean_email = email.strip().lower()
    now = iso_now()
    tz_clean = (timezone_name or "America/New_York").strip() or "America/New_York"
    cur = conn.execute(
        """
        INSERT INTO users (email, password_hash, display_name, share_display_name, is_admin, timezone, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            clean_email,
            password_hash,
            (display_name or "").strip() or None,
            1 if share_display_name else 0,
            1 if is_admin else 0,
            tz_clean,
            now,
        ),
    )
    user_id = int(cur.lastrowid)
    return get_user_by_id(conn, user_id)  # type: ignore[return-value]


def get_user_by_id(conn: sqlite3.Connection, user_id: int) -> Optional[Dict[str, Any]]:
    row = conn.execute(
        "SELECT id, email, password_hash, display_name, share_display_name, is_admin, timezone, created_at FROM users WHERE id = ?",
        (user_id,),
    ).fetchone()
    if not row:
        return None
    d = dict(row)
    d["is_admin"] = bool(d["is_admin"])
    d["share_display_name"] = bool(d["share_display_name"])
    d["share_display_name_opt_in"] = bool(d["share_display_name"])
    d["timezone"] = d.get("timezone") or "America/New_York"
    return d


def get_user_by_email(conn: sqlite3.Connection, email: str) -> Optional[Dict[str, Any]]:
    clean_email = email.strip().lower()
    row = conn.execute(
        "SELECT id, email, password_hash, display_name, share_display_name, is_admin, timezone, created_at FROM users WHERE email = ?",
        (clean_email,),
    ).fetchone()
    if not row:
        return None
    d = dict(row)
    d["is_admin"] = bool(d["is_admin"])
    d["share_display_name"] = bool(d["share_display_name"])
    d["share_display_name_opt_in"] = bool(d["share_display_name"])
    d["timezone"] = d.get("timezone") or "America/New_York"
    return d


def list_all_users(conn: sqlite3.Connection) -> List[Dict[str, Any]]:
    rows = conn.execute(
        "SELECT id, email, display_name, share_display_name, is_admin, timezone, created_at FROM users ORDER BY id ASC"
    ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["is_admin"] = bool(d["is_admin"])
        d["share_display_name"] = bool(d["share_display_name"])
        d["share_display_name_opt_in"] = bool(d["share_display_name"])
        d["timezone"] = d.get("timezone") or "America/New_York"
        out.append(d)
    return out


def update_user_settings_for_user(
    user_id: int,
    conn: sqlite3.Connection,
    display_name: Optional[str] = None,
    timezone_name: Optional[str] = None,
    share_display_name: Optional[bool] = None,
) -> Optional[Dict[str, Any]]:
    existing = get_user_by_id(conn, int(user_id))
    if not existing:
        return None
    new_display = existing.get("display_name")
    if display_name is not None:
        new_display = display_name.strip() or None
    new_tz = existing.get("timezone") or "America/New_York"
    if timezone_name is not None:
        new_tz = timezone_name.strip() or "America/New_York"
    new_share = existing.get("share_display_name", False)
    if share_display_name is not None:
        new_share = bool(share_display_name)
    conn.execute(
        """
        UPDATE users
        SET display_name = ?, timezone = ?, share_display_name = ?
        WHERE id = ?
        """,
        (new_display, new_tz, 1 if new_share else 0, int(user_id)),
    )
    return get_user_by_id(conn, int(user_id))


def delete_user_by_id(conn: sqlite3.Connection, user_id: int) -> bool:
    """Delete a user account and all its user-scoped data and sessions."""
    uid = int(user_id)
    delete_all_data_for_user(uid, conn)
    conn.execute("DELETE FROM sessions WHERE user_id = ?", (uid,))
    cur = conn.execute("DELETE FROM users WHERE id = ?", (uid,))
    return cur.rowcount > 0


def delete_user_by_email(conn: sqlite3.Connection, email: str) -> bool:
    clean_email = email.strip().lower()
    user = get_user_by_email(conn, clean_email)
    if not user:
        return False
    return delete_user_by_id(conn, int(user["id"]))


def create_invite(
    conn: sqlite3.Connection,
    max_uses: int = 1,
    days: Optional[int] = None,
    note: Optional[str] = None,
    created_by: Optional[int] = None,
    code: Optional[str] = None,
) -> Dict[str, Any]:
    invite_code = (code or secrets.token_urlsafe(12)).strip()
    now_dt = utc_now()
    expires_at = (now_dt + timedelta(days=int(days))).isoformat() if days is not None else None
    conn.execute(
        """
        INSERT INTO invites (code, created_by, created_at, expires_at, max_uses, uses, note)
        VALUES (?, ?, ?, ?, ?, 0, ?)
        """,
        (invite_code, created_by, now_dt.isoformat(), expires_at, int(max_uses), note),
    )
    row = conn.execute("SELECT * FROM invites WHERE code = ?", (invite_code,)).fetchone()
    return dict(row)


def get_invite(conn: sqlite3.Connection, code: str) -> Optional[Dict[str, Any]]:
    row = conn.execute("SELECT * FROM invites WHERE code = ?", (code.strip(),)).fetchone()
    return dict(row) if row else None


def list_all_invites(conn: sqlite3.Connection) -> List[Dict[str, Any]]:
    rows = conn.execute("SELECT * FROM invites ORDER BY created_at DESC").fetchall()
    return [dict(r) for r in rows]


def consume_invite(conn: sqlite3.Connection, code: str) -> Dict[str, Any]:
    """Validate and atomically increment invite usage, raising ValueError if invalid."""
    inv = get_invite(conn, code)
    if not inv:
        raise ValueError("Invalid invite code")
    if inv["uses"] >= inv["max_uses"]:
        raise ValueError("Invite code has already been used")
    if inv["expires_at"]:
        exp_dt = parse_iso(inv["expires_at"])
        if exp_dt is not None and utc_now() >= exp_dt:
            raise ValueError("Invite code has expired")
    cur = conn.execute(
        "UPDATE invites SET uses = uses + 1 WHERE code = ? AND uses < max_uses",
        (inv["code"],),
    )
    if cur.rowcount == 0:
        raise ValueError("Invite code has already been used")
    return get_invite(conn, inv["code"])  # type: ignore[return-value]


# ---------------------------------------------------------------------------
# User-scoped data access (every function takes user_id as first argument)
# ---------------------------------------------------------------------------


def create_upload_for_user(
    user_id: int,
    conn: sqlite3.Connection,
    filename: str,
    status: str = "parsed",
    stats: Optional[Dict[str, Any]] = None,
    error: Optional[str] = None,
) -> Dict[str, Any]:
    now = iso_now()
    stats_json = json.dumps(stats or {})
    cur = conn.execute(
        """
        INSERT INTO uploads (user_id, filename, created_at, status, stats_json, error)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (int(user_id), filename, now, status, stats_json, error),
    )
    upload_id = int(cur.lastrowid)
    return get_upload_for_user(user_id, conn, upload_id)  # type: ignore[return-value]


def update_upload_status_for_user(
    user_id: int,
    conn: sqlite3.Connection,
    upload_id: int,
    status: str,
    error: Optional[str] = None,
) -> bool:
    cur = conn.execute(
        "UPDATE uploads SET status = ?, error = ? WHERE id = ? AND user_id = ?",
        (status, error, int(upload_id), int(user_id)),
    )
    return cur.rowcount > 0


def get_upload_for_user(
    user_id: int,
    conn: sqlite3.Connection,
    upload_id: int,
) -> Optional[Dict[str, Any]]:
    row = conn.execute(
        "SELECT id, user_id, filename, created_at, status, stats_json, error FROM uploads WHERE id = ? AND user_id = ?",
        (int(upload_id), int(user_id)),
    ).fetchone()
    if not row:
        return None
    d = dict(row)
    d["stats"] = json.loads(d.pop("stats_json") or "{}")
    return d


def list_uploads_for_user(
    user_id: int,
    conn: sqlite3.Connection,
) -> List[Dict[str, Any]]:
    rows = conn.execute(
        "SELECT id, user_id, filename, created_at, status, stats_json, error FROM uploads WHERE user_id = ? ORDER BY id DESC",
        (int(user_id),),
    ).fetchall()
    out: List[Dict[str, Any]] = []
    for r in rows:
        d = dict(r)
        d["stats"] = json.loads(d.pop("stats_json") or "{}")
        out.append(d)
    return out


def insert_watch_events_for_user(
    user_id: int,
    conn: sqlite3.Connection,
    upload_id: int,
    events: Iterable[Any],
) -> int:
    """Insert watch events for user_id only (deduping via UNIQUE(user_id, video_id, watched_at))."""
    uid = int(user_id)
    upid = int(upload_id)
    rows_to_insert = []
    for ev in events:
        if isinstance(ev, dict):
            vid = ev["video_id"]
            title = ev["title"]
            c_name = ev.get("channel_name")
            c_url = ev.get("channel_url")
            c_id = ev.get("channel_id")
            w_at = to_iso(ev["watched_at"])
            is_music = 1 if ev.get("is_music") else 0
            is_short = 1 if ev.get("is_short") else 0
        else:
            vid = ev.video_id
            title = ev.title
            c_name = ev.channel_name
            c_url = ev.channel_url
            c_id = ev.channel_id
            w_at = to_iso(ev.watched_at)
            is_music = 1 if ev.is_music else 0
            is_short = 1 if ev.is_short else 0
        rows_to_insert.append((uid, upid, vid, title, c_name, c_url, c_id, w_at, is_music, is_short))

    before = conn.total_changes
    conn.executemany(
        """
        INSERT OR IGNORE INTO watch_events (
            user_id, upload_id, video_id, title, channel_name, channel_url, channel_id,
            watched_at, is_music, is_short
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        rows_to_insert,
    )
    return conn.total_changes - before


def create_job_for_user(
    user_id: int,
    conn: sqlite3.Connection,
    kind: str,
    status: str = "queued",
    progress: int = 0,
    total: int = 0,
    message: Optional[str] = None,
) -> Dict[str, Any]:
    now = iso_now()
    cur = conn.execute(
        """
        INSERT INTO jobs (user_id, kind, status, progress, total, message, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (int(user_id), kind, status, int(progress), int(total), message, now, now),
    )
    job_id = int(cur.lastrowid)
    return get_job_for_user(user_id, conn, job_id)  # type: ignore[return-value]


def update_job_for_user(
    user_id: int,
    conn: sqlite3.Connection,
    job_id: int,
    status: Optional[str] = None,
    progress: Optional[int] = None,
    total: Optional[int] = None,
    message: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    existing = get_job_for_user(user_id, conn, job_id)
    if not existing:
        return None
    new_status = status if status is not None else existing["status"]
    new_progress = int(progress) if progress is not None else existing["progress"]
    new_total = int(total) if total is not None else existing["total"]
    new_message = message if message is not None else existing["message"]
    conn.execute(
        """
        UPDATE jobs
        SET status = ?, progress = ?, total = ?, message = ?, updated_at = ?
        WHERE id = ? AND user_id = ?
        """,
        (new_status, new_progress, new_total, new_message, iso_now(), int(job_id), int(user_id)),
    )
    return get_job_for_user(user_id, conn, job_id)


def get_job_for_user(
    user_id: int,
    conn: sqlite3.Connection,
    job_id: int,
) -> Optional[Dict[str, Any]]:
    row = conn.execute(
        """
        SELECT id, user_id, kind, status, progress, total, message, created_at, updated_at
        FROM jobs WHERE id = ? AND user_id = ?
        """,
        (int(job_id), int(user_id)),
    ).fetchone()
    return dict(row) if row else None


def compute_basic_recap_for_user(
    user_id: int,
    conn: sqlite3.Connection,
    year: Optional[int] = None,
) -> Dict[str, Any]:
    """Compute basic user-scoped recap aggregates from watch_events."""
    uid = int(user_id)
    params: List[Any] = [uid]
    where = "WHERE user_id = ?"
    if year is not None:
        start_prefix = f"{int(year):04d}-"
        where += " AND substr(watched_at, 1, 5) = ?"
        params.append(start_prefix)

    row = conn.execute(
        f"""
        SELECT
            COUNT(*) AS total_watches,
            COUNT(DISTINCT video_id) AS unique_videos,
            COUNT(DISTINCT COALESCE(channel_id, channel_name)) AS unique_channels,
            MIN(watched_at) AS first_watch,
            MAX(watched_at) AS last_watch,
            SUM(CASE WHEN is_music = 1 THEN 1 ELSE 0 END) AS music_watches,
            SUM(CASE WHEN is_short = 1 THEN 1 ELSE 0 END) AS short_watches
        FROM watch_events
        {where}
        """,
        params,
    ).fetchone()

    top_channels_rows = conn.execute(
        f"""
        SELECT channel_name AS name, COUNT(*) AS watch_count
        FROM watch_events
        {where} AND channel_name IS NOT NULL AND trim(channel_name) != ''
        GROUP BY channel_name
        ORDER BY watch_count DESC, channel_name ASC
        LIMIT 10
        """,
        params,
    ).fetchall()

    top_topics_rows = conn.execute(
        f"""
        SELECT vt.topics_json
        FROM watch_events we
        JOIN video_tags vt ON vt.video_id = we.video_id
        {where.replace('user_id', 'we.user_id').replace('watched_at', 'we.watched_at')}
        """,
        params,
    ).fetchall()
    topic_counts: Dict[str, int] = {}
    for tr in top_topics_rows:
        try:
            t_list = json.loads(tr["topics_json"] or "[]")
            if isinstance(t_list, list):
                for topic in t_list:
                    if isinstance(topic, str) and topic.strip():
                        topic_counts[topic] = topic_counts.get(topic, 0) + 1
        except Exception:
            continue
    top_topics = [
        {"topic": k, "count": v}
        for k, v in sorted(topic_counts.items(), key=lambda kv: (-kv[1], kv[0]))[:10]
    ]

    effective_year = int(year) if year is not None else utc_now().year
    return {
        "year": effective_year,
        "total_watches": int(row["total_watches"] or 0),
        "unique_videos": int(row["unique_videos"] or 0),
        "unique_channels": int(row["unique_channels"] or 0),
        "first_watch": row["first_watch"],
        "last_watch": row["last_watch"],
        "music_watches": int(row["music_watches"] or 0),
        "short_watches": int(row["short_watches"] or 0),
        "top_channels": [{"name": r["name"], "count": int(r["watch_count"])} for r in top_channels_rows],
        "top_topics": top_topics,
    }


def save_recap_for_user(
    user_id: int,
    conn: sqlite3.Connection,
    year: int,
    data: Dict[str, Any],
) -> Dict[str, Any]:
    now = iso_now()
    cur = conn.execute(
        "INSERT INTO recaps (user_id, year, created_at, data_json) VALUES (?, ?, ?, ?)",
        (int(user_id), int(year), now, json.dumps(data)),
    )
    recap_id = int(cur.lastrowid)
    row = conn.execute(
        "SELECT id, user_id, year, created_at, data_json FROM recaps WHERE id = ? AND user_id = ?",
        (recap_id, int(user_id)),
    ).fetchone()
    d = dict(row)
    d["data"] = json.loads(d.pop("data_json") or "{}")
    return d


def get_latest_recap_for_user(
    user_id: int,
    conn: sqlite3.Connection,
    year: Optional[int] = None,
) -> Optional[Dict[str, Any]]:
    has_events = conn.execute(
        "SELECT 1 FROM watch_events WHERE user_id = ? LIMIT 1",
        (int(user_id),),
    ).fetchone()
    if not has_events:
        return None
    if year is not None:
        row = conn.execute(
            "SELECT id, user_id, year, created_at, data_json FROM recaps WHERE user_id = ? AND year = ? ORDER BY id DESC LIMIT 1",
            (int(user_id), int(year)),
        ).fetchone()
    else:
        row = conn.execute(
            "SELECT id, user_id, year, created_at, data_json FROM recaps WHERE user_id = ? ORDER BY id DESC LIMIT 1",
            (int(user_id),),
        ).fetchone()
    if not row:
        return None
    d = dict(row)
    d["data"] = json.loads(d.pop("data_json") or "{}")
    return d


def get_or_create_recap_for_user(
    user_id: int,
    conn: sqlite3.Connection,
    year: Optional[int] = None,
    *,
    topics_status_message: Optional[str] = None,
) -> Dict[str, Any]:
    from wrapped import aggregates

    data = aggregates.compute_year_in_review(
        conn,
        int(user_id),
        year=year,
        topics_status_message=topics_status_message,
    )
    effective_year = int(data["year"])
    return save_recap_for_user(user_id, conn, year=effective_year, data=data)


def create_share_link_for_user(
    user_id: int,
    conn: sqlite3.Connection,
    year: Optional[int] = None,
) -> Dict[str, Any]:
    """Create a share token for the user's latest recap (computing one if needed), storing only sha256."""
    recap = get_latest_recap_for_user(user_id, conn, year=year)
    if recap is None:
        recap = get_or_create_recap_for_user(user_id, conn, year=year)

    raw_token = secrets.token_urlsafe(24)
    t_hash = sha256_hex(raw_token)
    now = iso_now()
    cur = conn.execute(
        """
        INSERT INTO share_links (token_hash, user_id, recap_id, created_at, revoked_at)
        VALUES (?, ?, ?, ?, NULL)
        """,
        (t_hash, int(user_id), int(recap["id"]), now),
    )
    share_id = int(cur.lastrowid)
    return {
        "id": share_id,
        "token": raw_token,
        "url_path": f"/s/{raw_token}",
        "recap_id": int(recap["id"]),
        "year": int(recap["year"]),
        "created_at": now,
        "revoked_at": None,
    }


def list_share_links_for_user(
    user_id: int,
    conn: sqlite3.Connection,
) -> List[Dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT sl.id, sl.token_hash, sl.recap_id, r.year, sl.created_at, sl.revoked_at
        FROM share_links sl
        JOIN recaps r ON r.id = sl.recap_id
        WHERE sl.user_id = ?
        ORDER BY sl.id DESC
        """,
        (int(user_id),),
    ).fetchall()
    return [dict(r) for r in rows]


def revoke_share_link_for_user(
    user_id: int,
    conn: sqlite3.Connection,
    share_identifier: Union[int, str],
) -> bool:
    """Revoke a user's share link by numeric id or token_hash/raw_token."""
    now = iso_now()
    s_str = str(share_identifier).strip()
    if s_str.isdigit():
        cur = conn.execute(
            "UPDATE share_links SET revoked_at = ? WHERE id = ? AND user_id = ? AND revoked_at IS NULL",
            (now, int(s_str), int(user_id)),
        )
        if cur.rowcount > 0:
            return True
    cur = conn.execute(
        "UPDATE share_links SET revoked_at = ? WHERE (token_hash = ? OR token_hash = ?) AND user_id = ? AND revoked_at IS NULL",
        (now, s_str, sha256_hex(s_str), int(user_id)),
    )
    return cur.rowcount > 0


SANITIZED_AGGREGATE_RECAP_KEYS = {
    "year",
    "timezone",
    "topics_available",
    "topic_coverage_pct",
    "totals",
    "total_watches",
    "unique_videos",
    "unique_channels",
    "estimated_minutes",
    "total_hours",
    "days_active",
    "percent_estimated",
    "music_watches",
    "short_watches",
    "shorts_count",
    "top_channels",
    "top_channels_by_minutes",
    "top_channels_by_watches",
    "top_domains",
    "top_categories",
    "top_topics",
    "top_entities",
    "top_formats",
    "streaks",
    "longest_streak",
    "current_streak",
    "busiest_day",
    "busiest_hour",
    "day_of_week_distribution",
    "weekday_counts",
    "hourly_histogram",
    "hour_counts",
    "monthly_minutes_series",
    "monthly_counts",
    "late_night_share_pct",
    "weekend_vs_weekday",
    "music_vs_video",
    "fun_cards",
    "archetype",
}


def get_public_share_by_token(
    conn: sqlite3.Connection,
    raw_token: str,
) -> Optional[Dict[str, Any]]:
    """Lookup active share link by raw token and return ONLY aggregate recap data."""
    t_hash = sha256_hex(raw_token.strip())
    row = conn.execute(
        """
        SELECT sl.revoked_at, sl.created_at, r.year, r.data_json, u.display_name, u.share_display_name
        FROM share_links sl
        JOIN recaps r ON r.id = sl.recap_id
        JOIN users u ON u.id = sl.user_id
        WHERE sl.token_hash = ?
        """,
        (t_hash,),
    ).fetchone()
    if not row or row["revoked_at"] is not None:
        return None

    raw_data = json.loads(row["data_json"] or "{}")
    safe_recap: Dict[str, Any] = {}
    for k in SANITIZED_AGGREGATE_RECAP_KEYS:
        if k in raw_data:
            safe_recap[k] = raw_data[k]

    if bool(row["share_display_name"]) and row["display_name"]:
        owner_label = str(row["display_name"]).strip()
    else:
        owner_label = "A YouTube Wrapped beta user"

    return {
        "display_name": owner_label,
        "year": int(row["year"]),
        "shared_at": row["created_at"],
        "recap": safe_recap,
    }


def delete_all_data_for_user(
    user_id: int,
    conn: sqlite3.Connection,
) -> Dict[str, int]:
    """Delete all watch_events, uploads, recaps, share_links, and jobs for user_id only."""
    uid = int(user_id)
    c_shares = conn.execute("DELETE FROM share_links WHERE user_id = ?", (uid,)).rowcount
    c_recaps = conn.execute("DELETE FROM recaps WHERE user_id = ?", (uid,)).rowcount
    c_events = conn.execute("DELETE FROM watch_events WHERE user_id = ?", (uid,)).rowcount
    c_uploads = conn.execute("DELETE FROM uploads WHERE user_id = ?", (uid,)).rowcount
    c_jobs = conn.execute("DELETE FROM jobs WHERE user_id = ?", (uid,)).rowcount
    return {
        "watch_events": c_events,
        "uploads": c_uploads,
        "recaps": c_recaps,
        "share_links": c_shares,
        "jobs": c_jobs,
    }


# ---------------------------------------------------------------------------
# Ontology proposals & extra nodes
# ---------------------------------------------------------------------------


def create_ontology_proposal(
    conn: sqlite3.Connection,
    parent_id: str,
    label: str,
    slug: str,
    confidence: float = 0.0,
    reason: Optional[str] = None,
    user_id: Optional[int] = None,
    video_id: Optional[str] = None,
    status: str = "pending",
) -> Dict[str, Any]:
    now = iso_now()
    cur = conn.execute(
        """
        INSERT INTO ontology_proposals (user_id, video_id, parent_id, label, slug, confidence, reason, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (user_id, video_id, parent_id, label, slug, float(confidence), reason, status, now),
    )
    pid = int(cur.lastrowid)
    row = conn.execute("SELECT * FROM ontology_proposals WHERE id = ?", (pid,)).fetchone()
    return dict(row)


def list_ontology_proposals(
    conn: sqlite3.Connection,
    status: Optional[str] = None,
) -> List[Dict[str, Any]]:
    if status:
        rows = conn.execute(
            "SELECT * FROM ontology_proposals WHERE status = ? ORDER BY id ASC",
            (status,),
        ).fetchall()
    else:
        rows = conn.execute("SELECT * FROM ontology_proposals ORDER BY id ASC").fetchall()
    return [dict(r) for r in rows]


def approve_ontology_proposal(conn: sqlite3.Connection, proposal_id: int) -> Dict[str, Any]:
    row = conn.execute("SELECT * FROM ontology_proposals WHERE id = ?", (int(proposal_id),)).fetchone()
    if not row:
        raise ValueError(f"Proposal {proposal_id} not found")
    prop = dict(row)
    node_id = f"{prop['parent_id']}/{prop['slug']}"
    now = iso_now()
    conn.execute(
        "UPDATE ontology_proposals SET status = 'approved' WHERE id = ?",
        (int(proposal_id),),
    )
    conn.execute(
        """
        INSERT OR REPLACE INTO ontology_nodes_extra (
            id, label, parent_id, level, aliases_json, status, added_at, source_proposal_id
        ) VALUES (?, ?, ?, 3, '[]', 'active', ?, ?)
        """,
        (node_id, prop["label"], prop["parent_id"], now, int(proposal_id)),
    )
    updated = conn.execute("SELECT * FROM ontology_proposals WHERE id = ?", (int(proposal_id),)).fetchone()
    return dict(updated)


def reject_ontology_proposal(conn: sqlite3.Connection, proposal_id: int) -> Dict[str, Any]:
    row = conn.execute("SELECT * FROM ontology_proposals WHERE id = ?", (int(proposal_id),)).fetchone()
    if not row:
        raise ValueError(f"Proposal {proposal_id} not found")
    conn.execute(
        "UPDATE ontology_proposals SET status = 'rejected' WHERE id = ?",
        (int(proposal_id),),
    )
    updated = conn.execute("SELECT * FROM ontology_proposals WHERE id = ?", (int(proposal_id),)).fetchone()
    return dict(updated)


