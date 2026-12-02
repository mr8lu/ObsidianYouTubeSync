"""Admin CLI for YouTube Wrapped (python -m wrapped.cli)."""

from __future__ import annotations

import argparse
import getpass
import json
import sys
from pathlib import Path
from typing import List, Optional

from wrapped import auth, db


def _read_password(password_file: Optional[str]) -> str:
    if password_file:
        if password_file == "-":
            return sys.stdin.readline().strip()
        return Path(password_file).read_text(encoding="utf-8").splitlines()[0].strip()
    if not sys.stdin.isatty():
        return sys.stdin.readline().strip()
    pw = getpass.getpass("Admin password (min 10 chars, not echoed): ")
    return pw.strip()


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

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
