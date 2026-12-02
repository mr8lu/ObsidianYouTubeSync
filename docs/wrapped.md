# YouTube Wrapped (Beta): Architecture, Ontology, Privacy & Operations Guide

## What It Is

YouTube Wrapped is a self-hosted, invite-gated web application that transforms a Google Takeout YouTube watch-history export (`watch-history.json`, `watch-history.html`, or a Takeout `.zip` archive) into an interactive Year-in-Review story deck, analytical dashboard, downloadable 1080x1920 PNG poster, and optional sanitized public share link.

It extends `YouTubeSyncTool` with a FastAPI + SQLite backend (`wrapped/`) and a React + Vite + TypeScript single-page application (`web/`) served from a single process on `127.0.0.1:8765`.

---

## Architecture

```
Browser (http://localhost:8765)
   │
   ├── GET /, /story, /dashboard, /s/:token  ──► FastAPI static + SPA server (web/dist)
   └── /api/*                                ──► FastAPI REST endpoints (wrapped/app.py)
                                                    ├── Auth & Sessions (wrapped/auth.py, Argon2)
                                                    ├── In-Memory Takeout Parser (wrapped/takeout.py)
                                                    ├── Metadata Enrichment (wrapped/enrich.py)
                                                    ├── Batched Gemini Tagger (wrapped/tagger.py)
                                                    ├── Universal Ontology (wrapped/ontology/)
                                                    ├── Year-in-Review Aggregates (wrapped/aggregates.py)
                                                    └── SQLite WAL Storage (wrapped/db.py)
```

### Package Layout

- `wrapped/ontology/ontology.json`: Versioned universal topic taxonomy (20 domains, 125 categories, 352 leaf topics, 7 entity facets, 14 format facets) and `legacy_taxonomy_map` covering all 111 `taxonomy.py` tags.
- `wrapped/ontology/__init__.py`: Loader, structural validation, alias resolution, ancestor expansion, compact prompt hints, overlay merging (`ontology_nodes_extra`), and proposal validation.
- `wrapped/takeout.py`: Streaming in-memory parser for Google Takeout JSON, HTML, and ZIP archives with 200 MB unpacked safety limit, zip-slip protection, ad/removed/post filtering, and deduplication.
- `wrapped/sample.py`: Deterministic synthetic 2026 Takeout generator (40 fictional channels, 60 fictional videos, 900 events, 38-day summer streak).
- `wrapped/db.py`: SQLite connection manager (WAL mode, foreign keys, busy timeout), versioned schema migrations, and user-scoped data access layer.
- `wrapped/auth.py`: Invite-required signup, Argon2id password hashing (`argon2-cffi`), `httpOnly` `SameSite=Lax` sessions, and 10-attempts / 15-minute brute-force rate limiting per email and IP.
- `wrapped/enrich.py`: Video duration and channel metadata enrichment with 4-tier precedence (YouTube Data API v3 -> `yt-dlp` without cookies -> synthetic lookup table -> fallback heuristics) and per-event watch-time estimation.
- `wrapped/tagger.py`: Batched Gemini (`gemini-2.5-flash`) structured-output summarization and ontology topic tagging (20 videos per request) with token-bucket RPM rate limiting and per-upload / daily cost caps.
- `wrapped/aggregates.py`: Timezone-aware year-in-review statistics, streaks, hourly/weekday/monthly distributions, topic rollups across 3 hierarchy levels, and 7 fun archetype/highlight cards.
- `wrapped/app.py`: FastAPI application, security headers middleware, background job runner, and SPA static serving.
- `wrapped/cli.py`: Admin CLI (`python -m wrapped.cli`) for user/invite/proposal administration and demo seeding.
- `web/`: React 18 + Vite + TypeScript frontend (`AuthPage`, `UploadPage`, `StoryPage`, `DashboardPage`, `SharePage`, `PublicSharePage`, `SettingsPage`, `StoryDeck`, `Charts`, `DownloadPoster`).

---

## Universal Ontology Structure & How to Extend It

The ontology is a 3-level hierarchy with stable slash-separated slug IDs:

1. **Level 1 - Domain** (20 domains, e.g. `technology`, `science`, `music`, `gaming`, `food-and-drink`).
2. **Level 2 - Category** (125 categories, e.g. `technology/ai`, `music/electronic`, `food-and-drink/coffee-and-tea`).
3. **Level 3 - Topic** (352 leaf topics, e.g. `technology/ai/large-language-models`, `music/electronic/synthwave`).

In addition to hierarchical topics, each tagged video can carry:
- **Entity Facets** (`person`, `organization`, `place`, `creator`, `product`, `event`, `work`).
- **Format Facets** (e.g. `Tutorial`, `Deep Dive`, `Lecture`, `Podcast`, `Short`, `Music Video`, `Live Session`).

### Two Ways to Extend the Ontology

1. **Approve Gemini Topic Proposals via CLI (Live Database Overlay)**:
   When Gemini encounters a video that does not fit an existing level-3 leaf topic, it can propose a new level-3 topic under an existing level-2 category. Validated proposals are queued in `ontology_proposals` with `status='pending'` and never auto-applied.
   ```bash
   uv run python -m wrapped.cli list-proposals --status pending
   uv run python -m wrapped.cli approve-proposal <proposal_id>
   uv run python -m wrapped.cli reject-proposal <proposal_id>
   ```
   Approving a proposal inserts an active node into `ontology_nodes_extra`, which `tagger.load_active_ontology` merges automatically at runtime.

2. **Edit the Seed Ontology JSON**:
   Update `wrapped/ontology/seed/*.py` and regenerate `wrapped/ontology/ontology.json` via:
   ```bash
   uv run python -m wrapped.ontology.build_seed
   ```
   Or edit `wrapped/ontology/ontology.json` directly (bumping the `version` field when re-tagging is desired) and run `uv run pytest tests/wrapped/test_ontology.py` to validate parent references, uniqueness, and legacy tag resolution.

---

## Data & Privacy Model

- **Raw Upload Never Stored on Disk**: `POST /api/uploads` reads the uploaded `.json`, `.html`, or `.zip` stream (capped at 50 MB) strictly in memory, parses watch events via `wrapped.takeout.parse_takeout`, and immediately discards the raw bytes. No uploaded files are ever written to disk.
- **Strict Per-User Isolation**: Every user-specific table (`uploads`, `watch_events`, `recaps`, `share_links`, `jobs`) has a `user_id` column. All functions in `wrapped.db` require `user_id` as their first parameter and scope every SQL query with `WHERE user_id = ?`. No API endpoint accepts `user_id` from client input; identity comes solely from the session cookie.
- **Hashed Session & Share Tokens**: Raw session tokens and public share tokens are never stored in SQLite. Only `sha256(token)` hex digests are stored in `sessions.token_hash` and `share_links.token_hash`.
- **Shared Video Cache Across Users**: Video metadata (`videos`) and Gemini topic classifications (`video_tags`) are keyed by `video_id` with zero user-identifying columns. When User B watches a video already enriched or tagged for User A, the cached entry is reused immediately.
- **Sanitized Public Share Links**: `GET /api/public/share/{token}` is read-only and restricted to an explicit allowlist of aggregate recap fields (`SANITIZED_AGGREGATE_RECAP_KEYS`). It never includes email addresses, user IDs, upload filenames, or individual watch timestamps. The owner's display name is omitted unless `share_display_name` opt-in is enabled.
- **Self-Service Erasure ("Delete My Data" & "Delete Account")**:
  - `DELETE /api/me/data` deletes all of the user's `watch_events`, `uploads`, `recaps`, `share_links`, and `jobs`.
  - `DELETE /api/me` additionally deletes the user's sessions and account record.

---

## Cost Controls & Environment Variables

All secrets and runtime knobs are configured via environment variables (or `.env` loaded via `python-dotenv`):

| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `WRAPPED_DB` | `data/wrapped.db` | Path to the SQLite database file |
| `WRAPPED_HOST` | `127.0.0.1` | Bind host (`0.0.0.0` is refused unless `WRAPPED_ALLOW_PUBLIC_BIND=1`) |
| `WRAPPED_PORT` | `8765` | HTTP listen port |
| `WRAPPED_COOKIE_SECURE` | `0` | Set to `1` when serving behind HTTPS to mark session cookies `Secure` |
| `GEMINI_API_KEY` | *(optional)* | Gemini API key; if unset, topic tagging is skipped gracefully |
| `GEMINI_MODEL` | `gemini-2.5-flash` | Gemini model used for batched video summarization and topic tagging |
| `WRAPPED_GEMINI_RPM` | `10` | Token-bucket rate limit in requests per minute for Gemini calls |
| `WRAPPED_MAX_TAG_VIDEOS` | `150` | Maximum distinct videos tagged per upload (prioritized by watch count, then recency) |
| `WRAPPED_DAILY_TAG_CAP` | `2000` | Global daily cap on newly tagged videos across all users |
| `WRAPPED_TRANSCRIPTS` | `0` | Set to `1` to fetch video transcripts during tagging (off by default for speed/cost) |
| `YOUTUBE_API_KEY` | *(optional)* | YouTube Data API v3 key for batch duration lookups (50 IDs/request) |
| `WRAPPED_YTDLP` | `0` | Set to `1` to enable cookie-free `yt-dlp` duration lookups when YouTube API is unset |

---

## How to Run Locally

```bash
# 1. Install Python dependencies
uv sync --group dev

# 2. Build the React frontend (memory-capped for small hosts)
cd web
NODE_OPTIONS=--max-old-space-size=512 npm ci
NODE_OPTIONS=--max-old-space-size=512 npm run build
cd ..

# 3. Seed the demo account and synthetic 2026 recap (writes mode-0600 credentials file)
uv run python -m wrapped.cli seed-demo

# 4. Start the FastAPI server on 127.0.0.1:8765
uv run uvicorn wrapped.app:app --host 127.0.0.1 --port 8765 --workers 1
```

Then open `http://localhost:8765` in your browser.

---

## How to Run on the Bastion (SSH Port Forward)

The service binds exclusively to `127.0.0.1:8765` on the bastion droplet and is never exposed on a public interface. To access it from your workstation, run an SSH local port forward:

```bash
ssh -i <key> -N -L 8765:127.0.0.1:8765 danipan@107.170.71.156
```

Then open `http://localhost:8765` in your local browser and sign in with the credentials stored in `~/workspace/personal/youtube-wrapped-demo-credentials.txt` on the bastion.

---

## Admin CLI Usage

```bash
# Seed or reset the demo users (demo@wrapped.local + isolated@wrapped.local) and 3 beta invite codes
uv run python -m wrapped.cli seed-demo

# Create or update an admin user (prompts without echo, or reads --password-file)
uv run python -m wrapped.cli create-admin --email admin@example.com

# Generate an invite code for beta testers
uv run python -m wrapped.cli create-invite --uses 1 --days 14 --note "beta cohort"

# Inspect invites and users
uv run python -m wrapped.cli list-invites
uv run python -m wrapped.cli list-users

# Delete a user and all their user-scoped data
uv run python -m wrapped.cli delete-user --email user@example.com

# Moderate ontology topic proposals
uv run python -m wrapped.cli list-proposals --status pending
uv run python -m wrapped.cli approve-proposal 1
uv run python -m wrapped.cli reject-proposal 2
```

---

## Limitations

- **Watch Minutes Are Estimated**: Google Takeout watch-history exports record only the timestamp when a video was started (`watched_at`), not how long the viewer stayed on the video. Per-event watch duration is estimated as `min(video_duration_sec, max(15s, min(gap_to_next_watch_sec, 4h)))`.
- **Duration Coverage Without `YOUTUBE_API_KEY`**: When neither `YOUTUBE_API_KEY` nor `WRAPPED_YTDLP=1` is enabled (and a video is not in the synthetic sample table), fallback heuristics are used (36s for Shorts, 240s for YouTube Music, channel median if known, or 660s default). The recap displays `percent_estimated` so users always know the share of estimated durations.
- **Per-Upload Tagging Cap**: To bound latency and Gemini spend, at most `WRAPPED_MAX_TAG_VIDEOS` (default 150) distinct top-watched videos are sent to Gemini per upload.

---

## Open Decisions

1. **Beta User Hosting & Network Access**:
   - *Recommended*: Tailscale device/user invites to the bastion so beta testers access `127.0.0.1:8765` over the tailnet without public exposure.
   - *Alternative*: Cloudflare Tunnel to a dedicated subdomain (requires DNS approval and setting `WRAPPED_COOKIE_SECURE=1`).
2. **Beta Authentication Evolution**: Whether to keep invite-code + email/password authentication for the beta cohort or add OAuth / magic-link sign-in if deployed behind a public domain.
3. **Gemini Cost Caps**: Whether `WRAPPED_MAX_TAG_VIDEOS=150` and `WRAPPED_DAILY_TAG_CAP=2000` should be raised for power users with 5,000+ unique videos per year.
4. **Upload Privacy Policy**: Whether to offer an optional client-side year filter in the browser before uploading Takeout files.
5. **YouTube Data API v3 Key Provisioning**: Provisioning a restricted `YOUTUBE_API_KEY` on the bastion so real Takeout uploads get exact video durations in batches of 50 without relying on `yt-dlp` or heuristics.
