"""Video metadata enrichment into the shared videos table and per-event watch minutes estimation.

Notes on estimated watch time:
Google Takeout watch-history exports record when a video was started (`watched_at`),
not how long the viewer stayed on the video. Therefore, `minutes_watched` per event
is an ESTIMATE computed as:
    max(floor_sec, min(video_duration_sec, gap_to_next_watch_sec, max_cap_sec)) / 60.0
The recap explicitly reports the percentage of watch time derived from estimated
video durations (`percent_estimated`) vs measured durations.
"""

from __future__ import annotations

import logging
import os
import re
import sqlite3
import statistics
from datetime import timedelta
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple

import requests

from wrapped import db, sample

logger = logging.getLogger(__name__)

YOUTUBE_VIDEOS_API_URL = "https://www.googleapis.com/youtube/v3/videos"

# Fallback heuristic durations in seconds
HEURISTIC_SHORT_SEC = 36       # 0.6 min
HEURISTIC_MUSIC_SEC = 240      # 4.0 min
HEURISTIC_DEFAULT_SEC = 660    # 11.0 min median YouTube video

# Gap-based per-event watch time bounds
EVENT_MIN_FLOOR_SEC = 15       # At least 15 seconds if rapidly skipping
EVENT_MAX_GAP_CAP_SEC = 4 * 3600  # Cap any single watch event at 4 hours

# Retry window for estimated durations
ESTIMATED_RETRY_DAYS = 7

_ISO_DURATION_RE = re.compile(
    r"^P(?:(?P<days>\d+)D)?"
    r"(?:T(?:(?P<hours>\d+)H)?(?:(?P<minutes>\d+)M)?(?:(?P<seconds>\d+)S)?)?$",
    re.IGNORECASE,
)


def parse_iso8601_duration(iso_str: Optional[str]) -> Optional[int]:
    """Parse an ISO 8601 duration string (e.g. 'PT1H2M10S', 'PT4M', 'P1DT2H') into total seconds."""
    if not iso_str or not isinstance(iso_str, str):
        return None
    cleaned = iso_str.strip()
    if not cleaned:
        return None
    m = _ISO_DURATION_RE.match(cleaned)
    if not m:
        return None
    if not any(m.group(g) is not None for g in ("days", "hours", "minutes", "seconds")):
        return None
    days = int(m.group("days") or 0)
    hours = int(m.group("hours") or 0)
    minutes = int(m.group("minutes") or 0)
    seconds = int(m.group("seconds") or 0)
    total = days * 86400 + hours * 3600 + minutes * 60 + seconds
    return max(0, total)


def fetch_youtube_api_batch(
    video_ids: Sequence[str],
    api_key: str,
    timeout: float = 8.0,
) -> Dict[str, Dict[str, Any]]:
    """Fetch up to 50 video durations/snippets per call from YouTube Data API v3."""
    out: Dict[str, Dict[str, Any]] = {}
    if not api_key or not video_ids:
        return out

    ids_list = [v for v in dict.fromkeys(video_ids) if v]
    for i in range(0, len(ids_list), 50):
        chunk = ids_list[i : i + 50]
        try:
            resp = requests.get(
                YOUTUBE_VIDEOS_API_URL,
                params={
                    "part": "contentDetails,snippet",
                    "id": ",".join(chunk),
                    "key": api_key,
                },
                timeout=timeout,
            )
            if resp.status_code != 200:
                logger.warning("YouTube Data API returned HTTP %s", resp.status_code)
                continue
            payload = resp.json()
            for item in payload.get("items", []) or []:
                vid = item.get("id")
                if not vid:
                    continue
                c_details = item.get("contentDetails") or {}
                snippet = item.get("snippet") or {}
                dur = parse_iso8601_duration(c_details.get("duration"))
                if dur is not None and dur > 0:
                    out[vid] = {
                        "duration_sec": dur,
                        "title": snippet.get("title"),
                        "channel_name": snippet.get("channelTitle"),
                        "channel_id": snippet.get("channelId"),
                        "category": snippet.get("categoryId"),
                    }
        except Exception as exc:
            logger.warning("YouTube Data API batch fetch error: %s", exc)
    return out


def fetch_ytdlp_metadata_no_cookies(
    video_id: str,
    timeout: float = 5.0,
) -> Optional[Dict[str, Any]]:
    """Fetch video metadata via yt-dlp WITHOUT cookies, skip_download, short socket timeout, no playlist."""
    try:
        import yt_dlp  # type: ignore[import-untyped]

        ydl_opts = {
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
            "noplaylist": True,
            "socket_timeout": timeout,
            "extract_flat": False,
        }
        url = f"https://www.youtube.com/watch?v={video_id}"
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            if not info or not isinstance(info, dict):
                return None
            dur = info.get("duration")
            if dur is None or int(dur) <= 0:
                return None
            return {
                "duration_sec": int(dur),
                "title": info.get("title"),
                "channel_name": info.get("channel") or info.get("uploader"),
                "channel_id": info.get("channel_id") or info.get("uploader_id"),
            }
    except Exception as exc:
        logger.debug("yt-dlp metadata fetch failed for %s: %s", video_id, exc)
        return None


def compute_fallback_duration_sec(
    conn: sqlite3.Connection,
    *,
    is_short: bool = False,
    is_music: bool = False,
    channel_id: Optional[str] = None,
    channel_name: Optional[str] = None,
) -> int:
    """
    Documented fallback duration heuristic:
    1. If marked as a Short -> 36s (0.6 min).
    2. If marked as YouTube Music -> 240s (4.0 min).
    3. If the channel has known (non-estimated) video durations in `videos`, use their median.
    4. Otherwise -> 660s (11.0 min median YouTube video).
    """
    if is_short:
        return HEURISTIC_SHORT_SEC
    if is_music:
        return HEURISTIC_MUSIC_SEC

    known_durations: List[int] = []
    if channel_id:
        rows = conn.execute(
            """
            SELECT duration_sec FROM videos
            WHERE channel_id = ? AND duration_sec IS NOT NULL AND duration_sec > 0
              AND duration_source IN ('youtube_api', 'ytdlp', 'synthetic')
            """,
            (channel_id,),
        ).fetchall()
        known_durations = [int(r["duration_sec"]) for r in rows]

    if not known_durations and channel_name:
        rows = conn.execute(
            """
            SELECT duration_sec FROM videos
            WHERE channel_name = ? AND duration_sec IS NOT NULL AND duration_sec > 0
              AND duration_source IN ('youtube_api', 'ytdlp', 'synthetic')
            """,
            (channel_name,),
        ).fetchall()
        known_durations = [int(r["duration_sec"]) for r in rows]

    if known_durations:
        return int(round(statistics.median(known_durations)))

    return HEURISTIC_DEFAULT_SEC


def _should_skip_cached_video(row: Optional[sqlite3.Row], now_dt: Any) -> bool:
    """
    Return True if the video already has a valid cached duration that should not be refetched:
    - Never refetch a video with a non-estimated duration ('youtube_api', 'ytdlp', 'synthetic').
    - Retry 'estimated' ones at most once per 7 days (failures are cached as 'estimated' with fetched_at).
    """
    if row is None:
        return False
    dur = row["duration_sec"]
    source = row["duration_source"]
    if dur is not None and int(dur) > 0 and source in ("youtube_api", "ytdlp", "synthetic"):
        return True
    if source == "estimated" and dur is not None and int(dur) > 0:
        fetched_at = db.parse_iso(row["fetched_at"])
        if fetched_at is not None and (now_dt - fetched_at) < timedelta(days=ESTIMATED_RETRY_DAYS):
            return True
    return False


def enrich_videos_for_user(
    conn: sqlite3.Connection,
    user_id: int,
    upload_id: Optional[int] = None,
    progress_cb: Optional[Callable[[int, int], None]] = None,
) -> Dict[str, int]:
    """
    Enrich video rows in the shared `videos` table for all distinct videos in a user's watch_events.
    Prefers Takeout fields for title and channel.
    """
    params: List[Any] = [int(user_id)]
    where = "WHERE user_id = ?"
    if upload_id is not None:
        where += " AND upload_id = ?"
        params.append(int(upload_id))

    event_rows = conn.execute(
        f"""
        SELECT
            video_id,
            MAX(title) AS takeout_title,
            MAX(channel_name) AS takeout_channel_name,
            MAX(channel_id) AS takeout_channel_id,
            MAX(is_music) AS is_music,
            MAX(is_short) AS is_short
        FROM watch_events
        {where}
        GROUP BY video_id
        """,
        params,
    ).fetchall()

    total = len(event_rows)
    if total == 0:
        return {"total": 0, "cached": 0, "youtube_api": 0, "ytdlp": 0, "synthetic": 0, "estimated": 0}

    now_dt = db.utc_now()
    now_iso = now_dt.isoformat()
    api_key = os.environ.get("YOUTUBE_API_KEY", "").strip()
    use_ytdlp = os.environ.get("WRAPPED_YTDLP", "").strip() == "1"

    stats = {"total": total, "cached": 0, "youtube_api": 0, "ytdlp": 0, "synthetic": 0, "estimated": 0}
    to_fetch: List[Dict[str, Any]] = []

    for r in event_rows:
        vid = r["video_id"]
        existing = conn.execute("SELECT * FROM videos WHERE video_id = ?", (vid,)).fetchone()
        if _should_skip_cached_video(existing, now_dt):
            # Backfill missing title/channel from Takeout if needed while keeping cached duration
            t_title = r["takeout_title"] or (existing["title"] if existing else None)
            t_cname = r["takeout_channel_name"] or (existing["channel_name"] if existing else None)
            t_cid = r["takeout_channel_id"] or (existing["channel_id"] if existing else None)
            if existing and (t_title != existing["title"] or t_cname != existing["channel_name"]):
                conn.execute(
                    "UPDATE videos SET title = ?, channel_name = ?, channel_id = ? WHERE video_id = ?",
                    (t_title, t_cname, t_cid, vid),
                )
            stats["cached"] += 1
        else:
            to_fetch.append(dict(r))

    # Source (a): YouTube Data API v3 in batches of 50 if YOUTUBE_API_KEY is set
    api_results: Dict[str, Dict[str, Any]] = {}
    if api_key and to_fetch:
        api_results = fetch_youtube_api_batch([item["video_id"] for item in to_fetch], api_key=api_key)

    processed = stats["cached"]
    for item in to_fetch:
        vid = item["video_id"]
        takeout_title = item["takeout_title"]
        takeout_cname = item["takeout_channel_name"]
        takeout_cid = item["takeout_channel_id"]
        is_music = bool(item["is_music"])
        is_short = bool(item["is_short"])

        dur_sec: Optional[int] = None
        dur_source: Optional[str] = None
        api_meta = api_results.get(vid)

        # Precedence (a): YouTube Data API v3
        if api_meta and api_meta.get("duration_sec"):
            dur_sec = int(api_meta["duration_sec"])
            dur_source = "youtube_api"
            stats["youtube_api"] += 1

        # Precedence (b): yt-dlp without cookies (only when WRAPPED_YTDLP=1)
        if dur_sec is None and use_ytdlp:
            ydl_meta = fetch_ytdlp_metadata_no_cookies(vid)
            if ydl_meta and ydl_meta.get("duration_sec"):
                dur_sec = int(ydl_meta["duration_sec"])
                dur_source = "ytdlp"
                stats["ytdlp"] += 1
                if not takeout_title and ydl_meta.get("title"):
                    takeout_title = ydl_meta["title"]
                if not takeout_cname and ydl_meta.get("channel_name"):
                    takeout_cname = ydl_meta["channel_name"]
                if not takeout_cid and ydl_meta.get("channel_id"):
                    takeout_cid = ydl_meta["channel_id"]

        # Precedence (c): Synthetic duration table (only for synthetic sample video ids)
        if dur_sec is None and vid in sample.SYNTHETIC_VIDEO_DURATIONS:
            dur_sec = int(sample.SYNTHETIC_VIDEO_DURATIONS[vid])
            dur_source = "synthetic"
            stats["synthetic"] += 1

        # Precedence (d): Fallback heuristic estimate
        if dur_sec is None:
            dur_sec = compute_fallback_duration_sec(
                conn,
                is_short=is_short,
                is_music=is_music,
                channel_id=takeout_cid,
                channel_name=takeout_cname,
            )
            dur_source = "estimated"
            stats["estimated"] += 1

        # Prefer Takeout fields for title and channel
        final_title = takeout_title or (api_meta.get("title") if api_meta else None) or vid
        final_cname = takeout_cname or (api_meta.get("channel_name") if api_meta else None)
        final_cid = takeout_cid or (api_meta.get("channel_id") if api_meta else None)
        final_cat = api_meta.get("category") if api_meta else None

        conn.execute(
            """
            INSERT INTO videos (
                video_id, title, channel_name, channel_id, duration_sec, duration_source, category, fetched_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(video_id) DO UPDATE SET
                title = COALESCE(excluded.title, videos.title),
                channel_name = COALESCE(excluded.channel_name, videos.channel_name),
                channel_id = COALESCE(excluded.channel_id, videos.channel_id),
                duration_sec = excluded.duration_sec,
                duration_source = excluded.duration_source,
                category = COALESCE(excluded.category, videos.category),
                fetched_at = excluded.fetched_at
            """,
            (vid, final_title, final_cname, final_cid, dur_sec, dur_source, final_cat, now_iso),
        )
        processed += 1
        if progress_cb is not None:
            progress_cb(processed, total)

    return stats


def estimate_event_watch_seconds(
    events: Sequence[Dict[str, Any]],
    floor_sec: int = EVENT_MIN_FLOOR_SEC,
    max_gap_cap_sec: int = EVENT_MAX_GAP_CAP_SEC,
) -> List[Dict[str, Any]]:
    """
    Estimate watch seconds/minutes for a chronological sequence of a single user's watch events.
    Each event dict should have `watched_at` (ISO string or datetime) and `duration_sec` (optional int).
    Formula per event:
      watch_sec = min(video_duration_sec, max(floor_sec, min(gap_until_next_event_sec, max_gap_cap_sec)))
    """
    if not events:
        return []

    parsed: List[Tuple[int, Any, Dict[str, Any]]] = []
    for idx, ev in enumerate(events):
        w_raw = ev.get("watched_at")
        dt = w_raw if hasattr(w_raw, "timestamp") else db.parse_iso(str(w_raw))
        parsed.append((idx, dt, dict(ev)))

    parsed.sort(key=lambda item: (item[1].timestamp() if item[1] is not None else 0.0, item[0]))

    results: List[Tuple[int, Dict[str, Any]]] = []
    n = len(parsed)
    for i, (orig_idx, dt, ev_copy) in enumerate(parsed):
        raw_dur = ev_copy.get("duration_sec")
        if raw_dur is None or int(raw_dur) <= 0:
            if ev_copy.get("is_short"):
                vid_dur = HEURISTIC_SHORT_SEC
            elif ev_copy.get("is_music"):
                vid_dur = HEURISTIC_MUSIC_SEC
            else:
                vid_dur = HEURISTIC_DEFAULT_SEC
            dur_source = ev_copy.get("duration_source") or "estimated"
        else:
            vid_dur = int(raw_dur)
            dur_source = ev_copy.get("duration_source") or "estimated"

        effective_cap = min(vid_dur, max_gap_cap_sec)
        if i + 1 < n and dt is not None and parsed[i + 1][1] is not None:
            gap_sec = max(0.0, (parsed[i + 1][1] - dt).total_seconds())
            capped_gap = min(gap_sec, float(max_gap_cap_sec))
            watch_sec = min(float(effective_cap), max(float(floor_sec), capped_gap))
        else:
            watch_sec = float(effective_cap)

        ev_copy["estimated_watch_sec"] = round(watch_sec, 2)
        ev_copy["estimated_minutes"] = round(watch_sec / 60.0, 4)
        ev_copy["duration_sec"] = vid_dur
        ev_copy["duration_source"] = dur_source
        ev_copy["is_estimated_duration"] = dur_source == "estimated"
        results.append((orig_idx, ev_copy))

    results.sort(key=lambda item: item[0])
    return [item[1] for item in results]
