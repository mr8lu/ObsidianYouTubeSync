"""Admin CLI for YouTube Wrapped (python -m wrapped.cli)."""

from __future__ import annotations

import argparse
import getpass
import json
import os
import secrets
import sqlite3
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv

from wrapped import auth, db, enrich, sample, tagger, takeout

DEFAULT_CREDENTIALS_PATH = Path.home() / "workspace" / "personal" / "youtube-wrapped-demo-credentials.txt"
DEMO_USER_EMAIL = "demo@wrapped.local"
SECOND_USER_EMAIL = "isolated@wrapped.local"


def _read_password(password_file: Optional[str]) -> str:
    if password_file:
        if password_file == "-":
            return sys.stdin.readline().strip()
        return Path(password_file).read_text(encoding="utf-8").splitlines()[0].strip()
    if not sys.stdin.isatty():
        return sys.stdin.readline().strip()
    pw = getpass.getpass("Admin password (min 10 chars, not echoed): ")
    return pw.strip()


def _create_or_reset_user(
    conn: sqlite3.Connection,
    *,
    email: str,
    password: str,
    display_name: str,
    share_display_name: bool = True,
) -> Dict[str, Any]:
    pw_hash = auth.hash_password(password)
    existing = db.get_user_by_email(conn, email)
    if existing is not None:
        uid = int(existing["id"])
        db.delete_all_data_for_user(uid, conn)
        conn.execute("DELETE FROM sessions WHERE user_id = ?", (uid,))
        conn.execute(
            """
            UPDATE users
            SET password_hash = ?, display_name = ?, share_display_name = ?, timezone = 'America/New_York'
            WHERE id = ?
            """,
            (pw_hash, display_name, 1 if share_display_name else 0, uid),
        )
        return db.get_user_by_id(conn, uid)  # type: ignore[return-value]
    return db.create_user(
        conn,
        email=email,
        password_hash=pw_hash,
        display_name=display_name,
        is_admin=False,
        share_display_name=share_display_name,
        timezone_name="America/New_York",
    )


def _ingest_records_for_user(
    conn: sqlite3.Connection,
    *,
    user_id: int,
    filename: str,
    records: List[Dict[str, Any]],
    year: int = 2026,
    gemini_client: Optional[Any] = None,
) -> Dict[str, Any]:
    """Run the same upload parse -> store -> enrich -> tag -> recap pipeline as POST /api/uploads."""
    raw_bytes = json.dumps(records, ensure_ascii=False).encode("utf-8")
    parsed = takeout.parse_takeout(raw_bytes)
    del raw_bytes

    stats_dict = parsed.stats.model_dump()
    upload_rec = db.create_upload_for_user(
        user_id,
        conn,
        filename=filename,
        status="enriching",
        stats=stats_dict,
    )
    upload_id = int(upload_rec["id"])
    inserted = db.insert_watch_events_for_user(
        user_id,
        conn,
        upload_id=upload_id,
        events=parsed.events,
    )
    stats_dict["inserted"] = inserted
    conn.execute(
        "UPDATE uploads SET stats_json = ? WHERE id = ? AND user_id = ?",
        (json.dumps(stats_dict), upload_id, user_id),
    )
    job_rec = db.create_job_for_user(
        user_id,
        conn,
        kind="enrich_upload",
        status="running",
        progress=5,
        total=100,
        message=f"Enriching upload {upload_id}",
    )
    job_id = int(job_rec["id"])

    enrich_stats = enrich.enrich_videos_for_user(
        conn,
        user_id=user_id,
        upload_id=upload_id,
    )
    db.update_job_for_user(
        user_id,
        conn,
        job_id,
        status="running",
        progress=50,
        total=100,
        message="Tagging topics with Gemini...",
    )
    tag_stats = tagger.tag_videos_for_user(
        conn,
        user_id=user_id,
        upload_id=upload_id,
        client=gemini_client,
    )
    recap_rec = db.get_or_create_recap_for_user(
        user_id,
        conn,
        year=year,
        topics_status_message=tag_stats.get("message"),
    )

    final_job_status = "partial" if tag_stats.get("status") == "partial_daily_cap" else "ready"
    final_msg = f"Ready (enriched {enrich_stats.get('total', 0)} videos; {tag_stats.get('message', '')})"
    db.update_upload_status_for_user(user_id, conn, upload_id, status="ready")
    db.update_job_for_user(
        user_id,
        conn,
        job_id,
        status=final_job_status,
        progress=100,
        total=100,
        message=final_msg,
    )
    return {
        "upload_id": upload_id,
        "job_id": job_id,
        "recap_id": int(recap_rec["id"]),
        "inserted_events": inserted,
        "enrich_stats": enrich_stats,
        "tag_stats": tag_stats,
    }


def _write_credentials_file(
    cred_path: Path,
    *,
    demo_email: str,
    demo_password: str,
    second_email: str,
    second_password: str,
    invite_codes: List[str],
) -> None:
    """Write credentials and invite codes using os.open with mode 0o600 (never echoed)."""
    cred_path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# YouTube Wrapped Demo & Beta Credentials (file mode 0600)",
        f"DEMO_EMAIL={demo_email}",
        f"DEMO_PASSWORD={demo_password}",
        f"SECOND_EMAIL={second_email}",
        f"SECOND_PASSWORD={second_password}",
    ]
    for idx, code in enumerate(invite_codes, start=1):
        lines.append(f"INVITE_CODE_{idx}={code}")
    nl = chr(10)
    content = nl.join(lines) + nl

    fd = os.open(str(cred_path), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        os.chmod(str(cred_path), 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(content)
    except Exception:
        try:
            os.close(fd)
        except OSError:
            pass
        raise


def seed_demo(
    conn: sqlite3.Connection,
    *,
    credentials_path: Optional[Path] = None,
    load_env: bool = True,
    gemini_client: Optional[Any] = None,
) -> Dict[str, Any]:
    """
    Seed (or reset) the primary demo user (seed=42), a second isolated user (seed=99, small history),
    and 3 unused beta invite codes, writing all secrets only to credentials_path with mode 0600.
    """
    if load_env:
        load_dotenv()

    target_cred_path = (credentials_path or DEFAULT_CREDENTIALS_PATH).expanduser().resolve()
    demo_pw = secrets.token_urlsafe(20)
    second_pw = secrets.token_urlsafe(20)

    demo_user = _create_or_reset_user(
        conn,
        email=DEMO_USER_EMAIL,
        password=demo_pw,
        display_name="Demo Explorer",
        share_display_name=True,
    )
    second_user = _create_or_reset_user(
        conn,
        email=SECOND_USER_EMAIL,
        password=second_pw,
        display_name="Isolated Reviewer",
        share_display_name=False,
    )

    invite_codes: List[str] = []
    for i in range(1, 4):
        inv = db.create_invite(conn, max_uses=1, days=30, note=f"beta-tester-{i}")
        invite_codes.append(str(inv["code"]))

    _write_credentials_file(
        target_cred_path,
        demo_email=DEMO_USER_EMAIL,
        demo_password=demo_pw,
        second_email=SECOND_USER_EMAIL,
        second_password=second_pw,
        invite_codes=invite_codes,
    )

    # Primary demo user: full synthetic 2026 history (seed 42, ~900 events across 60 fictional videos)
    demo_records = sample.generate_synthetic_records(seed=42, target_events=900)
    demo_result = _ingest_records_for_user(
        conn,
        user_id=int(demo_user["id"]),
        filename="synthetic-watch-history-seed42.json",
        records=demo_records,
        year=2026,
        gemini_client=gemini_client,
    )

    # Second synthetic user: different seed (seed 99), small history (36 events) for isolation check
    second_records = sample.generate_synthetic_records(seed=99, target_events=120)[:36]
    second_result = _ingest_records_for_user(
        conn,
        user_id=int(second_user["id"]),
        filename="synthetic-watch-history-seed99.json",
        records=second_records,
        year=2026,
        gemini_client=gemini_client,
    )

    return {
        "credentials_path": str(target_cred_path),
        "demo_user_id": int(demo_user["id"]),
        "second_user_id": int(second_user["id"]),
        "invites_created": len(invite_codes),
        "demo": demo_result,
        "second": second_result,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="wrapped.cli", description="YouTube Wrapped Admin CLI")
    parser.add_argument("--db", default=None, help="Override SQLite DB path (default: WRAPPED_DB or data/wrapped.db)")
    sub = parser.add_subparsers(dest="command", required=True)

    p_admin = sub.add_parser("create-admin", help="Create or promote an admin user")
    p_admin.add_argument("--email", required=True, help="Admin email address")
    p_admin.add_argument("--display-name", default="Admin", help="Display name")
    p_admin.add_argument("--password-file", default=None, help="Read password from file (or - for stdin)")

    p_inv = sub.add_parser("create-invite", help="Create a signup invite code")
    p_inv.add_argument("--uses", type=int, default=1, help="Max uses (default: 1)")
    p_inv.add_argument("--days", type=int, default=None, help="Expiry in days (optional)")
    p_inv.add_argument("--note", default=None, help="Note for invite")
    p_inv.add_argument("--code", default=None, help="Optional custom invite code")

    sub.add_parser("list-invites", help="List all invite codes")
    sub.add_parser("list-users", help="List all users")

    p_del = sub.add_parser("delete-user", help="Delete a user and all their data")
    p_del.add_argument("--email", required=True, help="User email address to delete")

    p_app = sub.add_parser("approve-proposal", help="Approve an ontology topic proposal")
    p_app.add_argument("id", type=int, help="Proposal ID")

    p_rej = sub.add_parser("reject-proposal", help="Reject an ontology topic proposal")
    p_rej.add_argument("id", type=int, help="Proposal ID")

    p_lprop = sub.add_parser("list-proposals", help="List ontology topic proposals")
    p_lprop.add_argument("--status", default=None, choices=["pending", "approved", "rejected"], help="Filter by status")

    p_seed = sub.add_parser("seed-demo", help="Seed or reset demo accounts, invites, and synthetic 2026 recap")
    p_seed.add_argument(
        "--credentials-file",
        type=Path,
        default=DEFAULT_CREDENTIALS_PATH,
        help="Path to write mode-0600 credentials file (never printed to stdout)",
    )

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    with db.db_session(args.db) as conn:
        if args.command == "create-admin":
            pw = _read_password(args.password_file)
            pw_hash = auth.hash_password(pw)
            existing = db.get_user_by_email(conn, args.email)
            if existing:
                conn.execute(
                    "UPDATE users SET password_hash = ?, is_admin = 1, display_name = ? WHERE id = ?",
                    (pw_hash, args.display_name, existing["id"]),
                )
                print(f"Updated admin user: {args.email.strip().lower()} (id={existing['id']})")
            else:
                user = db.create_user(
                    conn,
                    email=args.email,
                    password_hash=pw_hash,
                    display_name=args.display_name,
                    is_admin=True,
                )
                print(f"Created admin user: {user['email']} (id={user['id']})")
            return 0

        if args.command == "create-invite":
            inv = db.create_invite(
                conn,
                max_uses=args.uses,
                days=args.days,
                note=args.note,
                code=args.code,
            )
            print(inv["code"])
            return 0

        if args.command == "list-invites":
            invites = db.list_all_invites(conn)
            print(json.dumps(invites, indent=2))
            return 0

        if args.command == "list-users":
            users = db.list_all_users(conn)
            print(json.dumps(users, indent=2))
            return 0

        if args.command == "delete-user":
            deleted = db.delete_user_by_email(conn, args.email)
            if not deleted:
                print(f"User not found: {args.email}", file=sys.stderr)
                return 1
            print(f"Deleted user: {args.email.strip().lower()}")
            return 0

        if args.command == "approve-proposal":
            prop = db.approve_ontology_proposal(conn, args.id)
            print(json.dumps(prop, indent=2))
            return 0

        if args.command == "reject-proposal":
            prop = db.reject_ontology_proposal(conn, args.id)
            print(json.dumps(prop, indent=2))
            return 0

        if args.command == "list-proposals":
            props = db.list_ontology_proposals(conn, status=args.status)
            print(json.dumps(props, indent=2))
            return 0

        if args.command == "seed-demo":
            summary = seed_demo(conn, credentials_path=args.credentials_file)
            print(f"Credentials file written (mode 0600): {summary['credentials_path']}")
            print(
                f"Seeded demo user ({DEMO_USER_EMAIL}, events={summary['demo']['inserted_events']}, "
                f"tag_status={summary['demo']['tag_stats']['status']}) and second user "
                f"({SECOND_USER_EMAIL}, events={summary['second']['inserted_events']}) "
                f"with {summary['invites_created']} unused beta invite codes."
            )
            return 0

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
