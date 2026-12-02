"""Tests for wrapped/aggregates.py: streaks across month boundaries, busiest hour in user tz, top channels ordering, fun cards thresholds, and share payload aggregate sanitization."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from wrapped import aggregates, auth, db, enrich
from wrapped.app import app


@pytest.fixture()
def temp_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    db_file = tmp_path / "test_aggregates.db"
    monkeypatch.setenv("WRAPPED_DB", str(db_file))
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("YOUTUBE_API_KEY", raising=False)
    monkeypatch.delenv("WRAPPED_YTDLP", raising=False)
    db.init_db(db_file)
    return db_file


def test_streaks_across_month_boundary_and_current_streak() -> None:
    # Jan 30, Jan 31, Feb 1, Feb 2 -> 4-day streak across Jan/Feb boundary
    # Plus Dec 29, Dec 30, Dec 31 -> 3-day current streak at year end
    days = [
        date(2026, 1, 10),
        date(2026, 1, 30),
        date(2026, 1, 31),
        date(2026, 2, 1),
        date(2026, 2, 2),
        date(2026, 6, 15),
        date(2026, 12, 29),
        date(2026, 12, 30),
        date(2026, 12, 31),
    ]
    res = aggregates.compute_streaks(days, 2026)
    assert res["longest_streak"] == {
        "length": 4,
        "start": "2026-01-30",
        "end": "2026-02-02",
    }
    assert res["current_streak"] == {
        "length": 3,
        "start": "2026-12-29",
        "end": "2026-12-31",
    }


def test_busiest_hour_in_user_timezone_and_top_channels_ordering(temp_db: Path) -> None:
    with db.db_session(temp_db) as conn:
        # User in America/Los_Angeles (UTC-8 in winter, UTC-7 in summer)
        user = db.create_user(
            conn,
            "tzuser@example.com",
            auth.hash_password("strongPassword123"),
            display_name="PacificViewer",
            timezone_name="America/Los_Angeles",
        )
        up = db.create_upload_for_user(user["id"], conn, "watch-history.json")

        # Insert 3 distinct videos in shared `videos`:
        # vLong: 3600s (60 min) on ChannelLong (watched once)
        # vShort: 300s (5 min) on ChannelFrequent (watched 3 times -> 15 min total)
        now_iso = db.iso_now()
        conn.execute(
            "INSERT INTO videos (video_id, title, channel_name, duration_sec, duration_source, fetched_at) VALUES (?, ?, ?, ?, ?, ?)",
            ("vLong000001", "Deep 60m Lecture", "ChannelLong", 3600, "youtube_api", now_iso),
        )
        conn.execute(
            "INSERT INTO videos (video_id, title, channel_name, duration_sec, duration_source, fetched_at) VALUES (?, ?, ?, ?, ?, ?)",
            ("vShort00002", "Quick 5m Clip", "ChannelFrequent", 300, "estimated", now_iso),
        )

        # Watch events in UTC:
        # 2026-01-15T06:30:00Z -> in America/Los_Angeles (UTC-8) this is 2026-01-14 22:30:00 PST (hour 22!)
        # And 3 short watches at 2026-01-20 18:00, 19:00, 20:00 UTC (10:00, 11:00, 12:00 PST)
        db.insert_watch_events_for_user(
            user["id"],
            conn,
            up["id"],
            [
                {
                    "video_id": "vLong000001",
                    "title": "Deep 60m Lecture",
                    "channel_name": "ChannelLong",
                    "watched_at": "2026-01-15T06:30:00Z",
                },
                {
                    "video_id": "vShort00002",
                    "title": "Quick 5m Clip",
                    "channel_name": "ChannelFrequent",
                    "watched_at": "2026-01-20T18:00:00Z",
                },
                {
                    "video_id": "vShort00002",
                    "title": "Quick 5m Clip",
                    "channel_name": "ChannelFrequent",
                    "watched_at": "2026-01-20T19:00:00Z",
                },
                {
                    "video_id": "vShort00002",
                    "title": "Quick 5m Clip",
                    "channel_name": "ChannelFrequent",
                    "watched_at": "2026-01-20T20:00:00Z",
                },
            ],
        )

        recap = aggregates.compute_year_in_review(conn, user["id"], year=2026)

    assert recap["timezone"] == "America/Los_Angeles"
    assert recap["totals"]["watches"] == 4
    assert recap["totals"]["unique_videos"] == 2
    assert recap["totals"]["unique_channels"] == 2
    assert recap["totals"]["estimated_minutes"] == 75.0
    assert recap["totals"]["estimated_hours"] == 1.25
    # 15 min estimated out of 75 min total = 20.0%
    assert recap["totals"]["percent_estimated"] == 20.0

    # Busiest hour in America/Los_Angeles is hour 22 (60 minutes watched), NOT UTC hour 6
    assert recap["busiest_hour"]["hour"] == 22
    assert recap["busiest_hour"]["minutes"] == 60.0

    # Busiest day in America/Los_Angeles is 2026-01-14 (when 2026-01-15T06:30:00Z occurred locally)
    assert recap["busiest_day"]["date"] == "2026-01-14"
    assert recap["busiest_day"]["minutes"] == 60.0

    # Top channels by minutes vs by watches ordering
    assert [c["name"] for c in recap["top_channels_by_minutes"]] == ["ChannelLong", "ChannelFrequent"]
    assert [c["name"] for c in recap["top_channels_by_watches"]] == ["ChannelFrequent", "ChannelLong"]

    # Most rewatched video is vShort00002 (3 watches)
    assert recap["most_rewatched_video"]["video_id"] == "vShort00002"
    assert recap["most_rewatched_video"]["watches"] == 3


def test_fun_cards_thresholds_and_topic_weighting_and_public_share_payload(temp_db: Path) -> None:
    with db.db_session(temp_db) as conn:
        inv = db.create_invite(conn, max_uses=1)["code"]

    client = TestClient(app)
    client.post(
        "/api/auth/signup",
        json={
            "invite_code": inv,
            "email": "funcards@example.com",
            "password": "funcardsPassword123",
            "display_name": "NightExplorer",
        },
    )
    # Set timezone to UTC so local hours equal UTC hours
    client.patch("/api/me", json={"timezone": "UTC"})

    with db.db_session(temp_db) as conn:
        user = db.get_user_by_email(conn, "funcards@example.com")
        assert user is not None
        uid = user["id"]
        up = db.create_upload_for_user(uid, conn, "watch-history.json")
        now_iso = db.iso_now()

        # Pre-populate videos and video_tags
        conn.execute(
            "INSERT INTO videos (video_id, title, channel_name, duration_sec, duration_source, fetched_at) VALUES (?, ?, ?, ?, ?, ?)",
            ("vTechSum01", "Summer AI Agents", "NeuralLab", 1800, "youtube_api", now_iso),
        )
        conn.execute(
            "INSERT INTO videos (video_id, title, channel_name, duration_sec, duration_source, fetched_at) VALUES (?, ?, ?, ?, ?, ?)",
            ("vSciWin002", "Quantum Gravity", "PhysicsHub", 600, "youtube_api", now_iso),
        )
        conn.execute(
            """
            INSERT INTO video_tags (video_id, summary, topics_json, entities_json, formats_json, model, tagged_at, ontology_version)
            VALUES (?, ?, ?, ?, ?, 'gemini-2.5-flash', ?, '1.0')
            """,
            (
                "vTechSum01",
                "Building AI agents in summer.",
                json.dumps(["technology/ai/ai-agents"]),
                json.dumps({"person": ["Andrej Karpathy"], "place": ["San Francisco"], "work": ["Llama 3"]}),
                json.dumps(["Tutorial"]),
                now_iso,
            ),
        )
        conn.execute(
            """
            INSERT INTO video_tags (video_id, summary, topics_json, entities_json, formats_json, model, tagged_at, ontology_version)
            VALUES (?, ?, ?, ?, ?, 'gemini-2.5-flash', ?, '1.0')
            """,
            (
                "vSciWin002",
                "Quantum gravity lecture.",
                json.dumps(["science/physics/quantum-physics"]),
                json.dumps({"person": ["Richard Feynman"]}),
                json.dumps(["Lecture"]),
                now_iso,
            ),
        )

        # 2 of 4 watches are between 00:00 and 04:00 UTC -> 50% late night (> 15% threshold -> Night Owl triggered)
        # Summer watches in July for technology/ai/ai-agents -> Topic of the Summer triggered
        db.insert_watch_events_for_user(
            uid,
            conn,
            up["id"],
            [
                {
                    "video_id": "vTechSum01",
                    "title": "Summer AI Agents",
                    "channel_name": "NeuralLab",
                    "watched_at": "2026-07-10T01:30:00Z",
                },
                {
                    "video_id": "vTechSum01",
                    "title": "Summer AI Agents",
                    "channel_name": "NeuralLab",
                    "watched_at": "2026-07-11T02:15:00Z",
                },
                {
                    "video_id": "vTechSum01",
                    "title": "Summer AI Agents",
                    "channel_name": "NeuralLab",
                    "watched_at": "2026-07-12T15:00:00Z",
                },
                {
                    "video_id": "vSciWin002",
                    "title": "Quantum Gravity",
                    "channel_name": "PhysicsHub",
                    "watched_at": "2026-02-01T14:00:00Z",
                },
            ],
        )

    recap = client.get("/api/recap?year=2026&refresh=true").json()
    assert recap["late_night_share_pct"] == 50.0
    card_ids = {c["id"] for c in recap["fun_cards"]}
    assert "night_owl" in card_ids
    assert "binge_day" in card_ids
    assert "explorer" in card_ids
    assert "loyal_fan" in card_ids
    assert "topic_of_the_summer" in card_ids
    assert "personality" in card_ids

    # Verify top domain is technology (3 * 30m = 90m vs 10m for science)
    assert recap["top_domains"][0]["id"] == "technology"
    assert recap["top_domains"][0]["minutes"] == 90.0
    assert recap["top_categories"][0]["id"] == "technology/ai"
    assert recap["top_topics"][0]["id"] == "technology/ai/ai-agents"
    assert recap["top_entities"]["people"][0]["name"] == "Andrej Karpathy"
    assert recap["top_formats"][0]["format"] == "Tutorial"

    # Share payload has only aggregates (no first_video_of_year, no most_rewatched_video, no email, no user_id)
    share = client.post("/api/share", json={"year": 2026}).json()
    pub = client.get(f"/api/public/share/{share['token']}").json()
    pub_recap = pub["recap"]
    assert set(pub_recap.keys()).issubset(db.SANITIZED_AGGREGATE_RECAP_KEYS)
    assert "first_video_of_year" not in pub_recap
    assert "most_rewatched_video" not in pub_recap
    assert "email" not in pub_recap
    assert "user_id" not in pub_recap
    assert pub_recap["fun_cards"] == recap["fun_cards"]
