"""Tests for wrapped/enrich.py: ISO duration parsing, source precedence, cache, fallback estimate, and per-event gap minutes."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path
from typing import Any, Dict

import pytest

from wrapped import auth, db, enrich, sample


@pytest.fixture()
def temp_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    db_file = tmp_path / "test_enrich.db"
    monkeypatch.setenv("WRAPPED_DB", str(db_file))
    monkeypatch.delenv("YOUTUBE_API_KEY", raising=False)
    monkeypatch.delenv("WRAPPED_YTDLP", raising=False)
    db.init_db(db_file)
    return db_file


def test_parse_iso8601_duration() -> None:
    assert enrich.parse_iso8601_duration("PT15M33S") == 15 * 60 + 33
    assert enrich.parse_iso8601_duration("PT1H2M10S") == 3600 + 120 + 10
    assert enrich.parse_iso8601_duration("PT45S") == 45
    assert enrich.parse_iso8601_duration("PT4M") == 240
    assert enrich.parse_iso8601_duration("P1DT2H") == 86400 + 7200
    assert enrich.parse_iso8601_duration("") is None
    assert enrich.parse_iso8601_duration(None) is None
    assert enrich.parse_iso8601_duration("INVALID") is None


def test_source_precedence_and_takeout_field_preference(
    temp_db: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with db.db_session(temp_db) as conn:
        user = db.create_user(conn, "u@example.com", auth.hash_password("strongPassword123"))
        up = db.create_upload_for_user(user["id"], conn, "watch-history.json")
        db.insert_watch_events_for_user(
            user["id"],
            conn,
            up["id"],
            [
                # 1. Resolved by YouTube Data API v3
                {
                    "video_id": "vidApi00001",
                    "title": "Takeout Title Kept Over API",
                    "channel_name": "Takeout Channel Kept",
                    "channel_id": "UCtakeout1",
                    "watched_at": "2026-03-01T10:00:00Z",
                    "is_music": False,
                    "is_short": False,
                },
                # 2. Resolved by yt-dlp when WRAPPED_YTDLP=1
                {
                    "video_id": "vidYtdlp002",
                    "title": "Ytdlp Video",
                    "channel_name": "Ytdlp Channel",
                    "channel_id": "UCytdlp2",
                    "watched_at": "2026-03-01T11:00:00Z",
                    "is_music": False,
                    "is_short": False,
                },
                # 3. Resolved by synthetic duration table
                {
                    "video_id": "syn26Vid001",
                    "title": "Synthetic Router Video",
                    "channel_name": "Neural Forge Lab (Fictional)",
                    "channel_id": "UCfict01NeuralForgeLab01",
                    "watched_at": "2026-03-01T12:00:00Z",
                    "is_music": False,
                    "is_short": False,
                },
                # 4. Fallback estimate (music -> 240s, short -> 36s, default -> 660s)
                {
                    "video_id": "vidEstMus04",
                    "title": "Unknown Indie Track",
                    "channel_name": "Indie Music Channel",
                    "channel_id": "UCmusic4",
                    "watched_at": "2026-03-01T13:00:00Z",
                    "is_music": True,
                    "is_short": False,
                },
                {
                    "video_id": "vidEstSht05",
                    "title": "Unknown Quick Short",
                    "channel_name": "Shorts Channel",
                    "channel_id": "UCshort5",
                    "watched_at": "2026-03-01T13:05:00Z",
                    "is_short": True,
                    "is_music": False,
                },
                {
                    "video_id": "vidEstDef06",
                    "title": "Unknown Regular Video",
                    "channel_name": "Regular Channel",
                    "channel_id": "UCreg6",
                    "watched_at": "2026-03-01T14:00:00Z",
                    "is_short": False,
                    "is_music": False,
                },
            ],
        )

    monkeypatch.setenv("YOUTUBE_API_KEY", "fake-yt-key-for-mock")
    monkeypatch.setenv("WRAPPED_YTDLP", "1")

    def fake_yt_api(video_ids: Any, api_key: str, timeout: float = 8.0) -> Dict[str, Dict[str, Any]]:
        return {
            "vidApi00001": {
                "duration_sec": 777,
                "title": "API Title Should Not Override Takeout",
                "channel_name": "API Channel Should Not Override Takeout",
                "channel_id": "UCapiOverride",
                "category": "28",
            }
        }

    def fake_ytdlp(video_id: str, timeout: float = 5.0) -> Any:
        if video_id == "vidYtdlp002":
            return {"duration_sec": 555, "title": "Ytdlp Title", "channel_name": "Ytdlp Chan"}
        return None

    monkeypatch.setattr(enrich, "fetch_youtube_api_batch", fake_yt_api)
    monkeypatch.setattr(enrich, "fetch_ytdlp_metadata_no_cookies", fake_ytdlp)

    with db.db_session(temp_db) as conn:
        stats = enrich.enrich_videos_for_user(conn, user["id"])
        assert stats["youtube_api"] == 1
        assert stats["ytdlp"] == 1
        assert stats["synthetic"] == 1
        assert stats["estimated"] == 3

        r_api = conn.execute("SELECT * FROM videos WHERE video_id = 'vidApi00001'").fetchone()
        assert r_api["duration_sec"] == 777
        assert r_api["duration_source"] == "youtube_api"
        assert r_api["title"] == "Takeout Title Kept Over API"
        assert r_api["channel_name"] == "Takeout Channel Kept"

        r_ydl = conn.execute("SELECT * FROM videos WHERE video_id = 'vidYtdlp002'").fetchone()
        assert r_ydl["duration_sec"] == 555
        assert r_ydl["duration_source"] == "ytdlp"

        r_syn = conn.execute("SELECT * FROM videos WHERE video_id = 'syn26Vid001'").fetchone()
        assert r_syn["duration_sec"] == sample.SYNTHETIC_VIDEO_DURATIONS["syn26Vid001"]
        assert r_syn["duration_source"] == "synthetic"

        r_mus = conn.execute("SELECT * FROM videos WHERE video_id = 'vidEstMus04'").fetchone()
        assert r_mus["duration_sec"] == 240
        assert r_mus["duration_source"] == "estimated"

        r_sht = conn.execute("SELECT * FROM videos WHERE video_id = 'vidEstSht05'").fetchone()
        assert r_sht["duration_sec"] == 36
        assert r_sht["duration_source"] == "estimated"

        r_def = conn.execute("SELECT * FROM videos WHERE video_id = 'vidEstDef06'").fetchone()
        assert r_def["duration_sec"] == 660
        assert r_def["duration_source"] == "estimated"


def test_cache_skips_non_estimated_and_retries_estimated_only_after_7_days(
    temp_db: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with db.db_session(temp_db) as conn:
        user = db.create_user(conn, "cache@example.com", auth.hash_password("strongPassword123"))
        up = db.create_upload_for_user(user["id"], conn, "watch-history.json")
        db.insert_watch_events_for_user(
            user["id"],
            conn,
            up["id"],
            [
                {
                    "video_id": "vidMeasured",
                    "title": "Measured Video",
                    "channel_name": "Chan",
                    "watched_at": "2026-04-01T10:00:00Z",
                },
                {
                    "video_id": "vidEstimated",
                    "title": "Estimated Video",
                    "channel_name": "Chan",
                    "watched_at": "2026-04-01T11:00:00Z",
                },
            ],
        )
        now_iso = db.iso_now()
        conn.execute(
            "INSERT INTO videos (video_id, title, channel_name, duration_sec, duration_source, fetched_at) VALUES (?, ?, ?, ?, ?, ?)",
            ("vidMeasured", "Measured Video", "Chan", 900, "youtube_api", now_iso),
        )
        conn.execute(
            "INSERT INTO videos (video_id, title, channel_name, duration_sec, duration_source, fetched_at) VALUES (?, ?, ?, ?, ?, ?)",
            ("vidEstimated", "Estimated Video", "Chan", 660, "estimated", now_iso),
        )

    api_calls: list[list[str]] = []
    monkeypatch.setenv("YOUTUBE_API_KEY", "fake-key")

    def fake_yt_api(video_ids: Any, api_key: str, timeout: float = 8.0) -> Dict[str, Dict[str, Any]]:
        api_calls.append(list(video_ids))
        return {"vidEstimated": {"duration_sec": 1234}}

    monkeypatch.setattr(enrich, "fetch_youtube_api_batch", fake_yt_api)

    # 1. Both are fresh (< 7 days for estimated, permanent for youtube_api) -> 0 API calls
    with db.db_session(temp_db) as conn:
        s1 = enrich.enrich_videos_for_user(conn, user["id"])
        assert s1["cached"] == 2
        assert api_calls == []

    # 2. Age both rows by 8 days: vidMeasured is STILL never refetched; vidEstimated IS retried
    old_iso = (db.utc_now() - timedelta(days=8)).isoformat()
    with db.db_session(temp_db) as conn:
        conn.execute("UPDATE videos SET fetched_at = ?", (old_iso,))
        s2 = enrich.enrich_videos_for_user(conn, user["id"])
        assert s2["cached"] == 1
        assert s2["youtube_api"] == 1
        assert api_calls == [["vidEstimated"]]
        updated = conn.execute("SELECT * FROM videos WHERE video_id = 'vidEstimated'").fetchone()
        assert updated["duration_sec"] == 1234
        assert updated["duration_source"] == "youtube_api"


def test_minutes_per_event_gap_logic() -> None:
    events = [
        # Event 1: 20-minute video (1200s), next watch is 5 minutes (300s) later -> capped to 300s (5.0 min)
        {
            "video_id": "v1",
            "watched_at": "2026-05-10T10:00:00Z",
            "duration_sec": 1200,
            "duration_source": "youtube_api",
        },
        # Event 2: 20-minute video (1200s), next watch is 2 seconds later -> floor applied (15s = 0.25 min)
        {
            "video_id": "v2",
            "watched_at": "2026-05-10T10:05:00Z",
            "duration_sec": 1200,
            "duration_source": "youtube_api",
        },
        # Event 3: 10-minute video (600s), next watch is 2 hours later -> uses full video duration 600s (10.0 min)
        {
            "video_id": "v3",
            "watched_at": "2026-05-10T10:05:02Z",
            "duration_sec": 600,
            "duration_source": "estimated",
        },
        # Event 4: final event (no next event) -> uses full video duration (240s = 4.0 min)
        {
            "video_id": "v4",
            "watched_at": "2026-05-10T12:05:02Z",
            "duration_sec": 240,
            "duration_source": "synthetic",
        },
    ]
    enriched = enrich.estimate_event_watch_seconds(events)
    assert enriched[0]["estimated_watch_sec"] == 300.0
    assert enriched[0]["estimated_minutes"] == 5.0
    assert enriched[0]["is_estimated_duration"] is False

    assert enriched[1]["estimated_watch_sec"] == float(enrich.EVENT_MIN_FLOOR_SEC)
    assert enriched[1]["estimated_minutes"] == 0.25

    assert enriched[2]["estimated_watch_sec"] == 600.0
    assert enriched[2]["estimated_minutes"] == 10.0
    assert enriched[2]["is_estimated_duration"] is True

    assert enriched[3]["estimated_watch_sec"] == 240.0
    assert enriched[3]["estimated_minutes"] == 4.0
