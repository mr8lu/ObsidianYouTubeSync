# YouTube Wrapped Architecture & Operations Guide

## Overview

`wrapped` is a multi-user web application that turns Google Takeout YouTube watch history into a personalized Year-in-Review recap while sharing video metadata and Gemini topic classifications across users.

## Privacy & In-Memory Upload Policy

- **Raw upload bytes are never stored on disk**: When a user uploads `watch-history.json`, `watch-history.html`, or a Takeout `.zip` archive to `POST /api/uploads`, the stream (capped at 50 MB) is parsed strictly in memory via `wrapped.takeout.parse_takeout` and the raw bytes are discarded immediately after parsing.
- **Session & Share Token Hashing**: Raw session tokens and public share tokens are never persisted in SQLite. Only their `sha256` hex digests are stored in `sessions.token_hash` and `share_links.token_hash`.
- **Per-User Data Isolation**: Every user-specific table (`uploads`, `watch_events`, `recaps`, `share_links`, `jobs`) is keyed by `user_id` derived exclusively from the authenticated session cookie. All data-access helpers in `wrapped.db` require `user_id` as their first argument.
- **Public Share Sanitization**: `GET /api/public/share/{token}` returns only aggregate recap counts and top channel/topic summaries. It never exposes user IDs, email addresses, or per-event watch timestamps/titles. Display names are shown only when the user explicitly opts in (`share_display_name=true`), defaulting otherwise to `"A YouTube Wrapped beta user"`.
- **Self-Service Erasure**: `DELETE /api/me/data` deletes all of the authenticated user's watch events, uploads, recaps, share links, and jobs while leaving shared video caches and other users' data intact.

## Running the Backend & Admin CLI

### Admin CLI (`python -m wrapped.cli`)

```bash
# Create an admin user (prompts for password without echoing, or reads --password-file)
uv run python -m wrapped.cli create-admin --email admin@example.com

# Generate an invite code (default: single use)
uv run python -m wrapped.cli create-invite --uses 1 --days 7 --note "beta tester"

# List invites and users
uv run python -m wrapped.cli list-invites
uv run python -m wrapped.cli list-users

# Delete a user and all associated data
uv run python -m wrapped.cli delete-user --email user@example.com

# Inspect or moderate ontology topic proposals
uv run python -m wrapped.cli list-proposals --status pending
uv run python -m wrapped.cli approve-proposal 1
uv run python -m wrapped.cli reject-proposal 2
```

### FastAPI Server

The server binds strictly to `127.0.0.1:8765` by default and refuses `0.0.0.0`.

```bash
uv run python -m wrapped.app
# or
uv run uvicorn wrapped.app:app --host 127.0.0.1 --port 8765
```

### Frontend Build (`web/`)

The React + Vite + TypeScript frontend lives in `web/` and builds static assets into `web/dist`, which FastAPI serves at `/` with SPA fallback (including `/s/:token` share links) and immutable cache headers for content-hashed assets under `/assets/`.

```bash
cd web
NODE_OPTIONS=--max-old-space-size=512 npm install
NODE_OPTIONS=--max-old-space-size=512 npm run typecheck
NODE_OPTIONS=--max-old-space-size=512 npm run build
```

