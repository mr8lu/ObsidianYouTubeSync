"""Tests for wrapped/tagger.py (mocking Gemini completely): batching size, cache hit skips, unknown topics dropped, proposals validated into pending, cap selects top N by watch count, missing key path, and daily cap."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, List

import pytest

from wrapped import auth, db, ontology, tagger


class FakeModelsAPI:
    def __init__(self, handler: Any) -> None:
        self._handler = handler
        self.calls: List[dict[str, Any]] = []

    def generate_content(self, model: str, contents: str, config: Any) -> Any:
        self.calls.append({"model": model, "contents": contents, "config": config})
        return self._handler(model, contents, config)


class FakeGeminiClient:
    def __init__(self, handler: Any) -> None:
        self.models = FakeModelsAPI(handler)


class FakeResponse:
    def __init__(self, payload: tagger.BatchTagResponse) -> None:
        self.parsed = payload
        self.text = payload.model_dump_json()


@pytest.fixture()
def temp_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    db_file = tmp_path / "test_tagger.db"
    monkeypatch.setenv("WRAPPED_DB", str(db_file))
    monkeypatch.setenv("GEMINI_API_KEY", "fake-test-gemini-key-do-not-call-real")
    monkeypatch.setenv("WRAPPED_GEMINI_RPM", "6000")
    db.init_db(db_file)
    return db_file


def _extract_batch_video_ids(prompt: str) -> List[str]:
    marker = "Videos to tag:" + chr(10)
    idx = prompt.find(marker)
    assert idx != -1
    raw_json = prompt[idx + len(marker) :].strip()
    items = json.loads(raw_json)
    return [it["video_id"] for it in items]


def test_missing_gemini_api_key_skips_gracefully(
    temp_db: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with db.db_session(temp_db) as conn:
        user = db.create_user(conn, "nokey@example.com", auth.hash_password("strongPassword123"))
        up = db.create_upload_for_user(user["id"], conn, "watch-history.json")
        db.insert_watch_events_for_user(
            user["id"],
            conn,
            up["id"],
            [
                {
                    "video_id": "vNoKey1",
                    "title": "Some Video",
                    "channel_name": "Chan",
                    "watched_at": "2026-03-01T10:00:00Z",
                }
            ],
        )
        res = tagger.tag_videos_for_user(conn, user["id"])
        assert res["status"] == "skipped_no_key"
        assert res["topics_available"] is False
        assert res["tagged"] == 0
        assert "topics unavailable" in res["message"].lower()


def test_batching_size_20_and_cache_hit_skips(temp_db: Path) -> None:
    # Insert 25 distinct videos -> should make 2 Gemini calls (20 + 5), then 0 on second run
    with db.db_session(temp_db) as conn:
        user = db.create_user(conn, "batch@example.com", auth.hash_password("strongPassword123"))
        up = db.create_upload_for_user(user["id"], conn, "watch-history.json")
        events = [
            {
                "video_id": f"vidBatch{i:03d}",
                "title": f"Video Title {i}",
                "channel_name": "BatchChan",
                "watched_at": f"2026-03-{(i % 28) + 1:02d}T12:00:00Z",
            }
            for i in range(25)
        ]
        db.insert_watch_events_for_user(user["id"], conn, up["id"], events)

    batch_sizes: List[int] = []

    def handler(model: str, contents: str, config: Any) -> FakeResponse:
        vids = _extract_batch_video_ids(contents)
        batch_sizes.append(len(vids))
        out = tagger.BatchTagResponse(
            videos=[
                tagger.VideoTagOutput(
                    video_id=vid,
                    summary=f"Summary for {vid}.",
                    topics=["technology/ai-ml/llms"],
                    formats=["tutorial"],
                )
                for vid in vids
            ]
        )
        return FakeResponse(out)

    fake_client = FakeGeminiClient(handler)

    with db.db_session(temp_db) as conn:
        r1 = tagger.tag_videos_for_user(conn, user["id"], client=fake_client)
        assert r1["tagged"] == 25
        assert r1["cached"] == 0
        assert batch_sizes == [20, 5]

        # Second call with same ontology version hits shared cache and makes 0 new Gemini requests
        r2 = tagger.tag_videos_for_user(conn, user["id"], client=fake_client)
        assert r2["tagged"] == 0
        assert r2["cached"] == 25
        assert len(fake_client.models.calls) == 2


def test_unknown_topics_dropped_and_proposals_validated_into_pending(temp_db: Path) -> None:
    with db.db_session(temp_db) as conn:
        user = db.create_user(conn, "prop@example.com", auth.hash_password("strongPassword123"))
        up = db.create_upload_for_user(user["id"], conn, "watch-history.json")
        db.insert_watch_events_for_user(
            user["id"],
            conn,
            up["id"],
            [
                {
                    "video_id": "vidProp001",
                    "title": "Neuromorphic Spiking Compilers",
                    "channel_name": "Neural Forge Lab",
                    "watched_at": "2026-04-10T10:00:00Z",
                }
            ],
        )

    def handler(model: str, contents: str, config: Any) -> FakeResponse:
        return FakeResponse(
            tagger.BatchTagResponse(
                videos=[
                    tagger.VideoTagOutput(
                        video_id="vidProp001",
                        summary="Deep dive into neuromorphic spiking compilers.",
                        topics=[
                            "technology/ai/llms",
                            "completely/made-up/nonexistent-node-xyz",
                            "science/physics/quantum-physics",
                        ],
                        entities=tagger.EntityFacets(
                            Person=["geoffrey hinton"],
                            Place=["Toronto"],
                            Work=["Attention Is All You Need"],
                        ),
                        formats=["lecture", "not-a-valid-format"],
                        proposed_topics=[
                            # Valid proposal under level-2 category technology/ai
                            tagger.ProposedTopicItem(
                                parent_category_id="technology/ai",
                                label="Neuromorphic Spiking Compilers",
                                confidence=0.88,
                                reason="Distinct emerging hardware-software co-design subfield",
                            ),
                            # Invalid proposal under level-1 domain (must be rejected by validate_proposal)
                            tagger.ProposedTopicItem(
                                parent_category_id="technology",
                                label="Bad Level Proposal",
                                confidence=0.75,
                                reason="Parent is level 1",
                            ),
                        ],
                    )
                ]
            )
        )

    fake_client = FakeGeminiClient(handler)
    with db.db_session(temp_db) as conn:
        res = tagger.tag_videos_for_user(conn, user["id"], client=fake_client)
        assert res["tagged"] == 1
        assert res["proposals_added"] == 1

        vt = conn.execute("SELECT * FROM video_tags WHERE video_id = 'vidProp001'").fetchone()
        saved_topics = json.loads(vt["topics_json"])
        assert saved_topics == ["technology/ai/large-language-models", "science/physics/quantum-physics"]

        saved_formats = json.loads(vt["formats_json"])
        assert saved_formats == ["Lecture"]

        saved_entities = json.loads(vt["entities_json"])
        assert saved_entities["person"] == ["Geoffrey Hinton"]
        assert saved_entities["place"] == ["Toronto"]
        assert saved_entities["work"] == ["Attention Is All You Need"]

        proposals = db.list_ontology_proposals(conn, status="pending")
        assert len(proposals) == 1
        assert proposals[0]["parent_id"] == "technology/ai"
        assert proposals[0]["label"] == "Neuromorphic Spiking Compilers"
        assert proposals[0]["slug"] == "neuromorphic-spiking-compilers"
        assert proposals[0]["status"] == "pending"


def test_cost_cap_selects_top_n_by_watch_count_then_recency_and_daily_cap(
    temp_db: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("WRAPPED_MAX_TAG_VIDEOS", "3")

    with db.db_session(temp_db) as conn:
        user = db.create_user(conn, "cap@example.com", auth.hash_password("strongPassword123"))
        up = db.create_upload_for_user(user["id"], conn, "watch-history.json")
        # 5 distinct videos with varying watch counts & recency:
        # vTop1: 3 watches
        # vTop2: 2 watches (more recent: May 10)
        # vTop3: 2 watches (older: May 01)
        # vSkip4: 1 watch (May 20)
        # vSkip5: 1 watch (Apr 01)
        events = [
            {"video_id": "vTop1", "title": "Top 1", "channel_name": "C", "watched_at": "2026-05-01T10:00:00Z"},
            {"video_id": "vTop1", "title": "Top 1", "channel_name": "C", "watched_at": "2026-05-02T10:00:00Z"},
            {"video_id": "vTop1", "title": "Top 1", "channel_name": "C", "watched_at": "2026-05-03T10:00:00Z"},
            {"video_id": "vTop2", "title": "Top 2", "channel_name": "C", "watched_at": "2026-05-09T10:00:00Z"},
            {"video_id": "vTop2", "title": "Top 2", "channel_name": "C", "watched_at": "2026-05-10T10:00:00Z"},
            {"video_id": "vTop3", "title": "Top 3", "channel_name": "C", "watched_at": "2026-04-30T10:00:00Z"},
            {"video_id": "vTop3", "title": "Top 3", "channel_name": "C", "watched_at": "2026-05-01T10:00:00Z"},
            {"video_id": "vSkip4", "title": "Skip 4", "channel_name": "C", "watched_at": "2026-05-20T10:00:00Z"},
            {"video_id": "vSkip5", "title": "Skip 5", "channel_name": "C", "watched_at": "2026-04-01T10:00:00Z"},
        ]
        db.insert_watch_events_for_user(user["id"], conn, up["id"], events)

    tagged_order: List[str] = []

    def handler(model: str, contents: str, config: Any) -> FakeResponse:
        vids = _extract_batch_video_ids(contents)
        tagged_order.extend(vids)
        return FakeResponse(
            tagger.BatchTagResponse(
                videos=[
                    tagger.VideoTagOutput(
                        video_id=v,
                        summary="Tagged summary.",
                        topics=["technology/ai-ml/llms"],
                    )
                    for v in vids
                ]
            )
        )

    fake_client = FakeGeminiClient(handler)
    with db.db_session(temp_db) as conn:
        res = tagger.tag_videos_for_user(conn, user["id"], client=fake_client)
        assert res["tagged"] == 3
        assert res["skipped_by_cap"] == 2
        assert tagged_order == ["vTop1", "vTop2", "vTop3"]

        # Now set global daily cap to 4 when 3 are already tagged today -> only 1 more (vSkip4) can be tagged
        monkeypatch.setenv("WRAPPED_DAILY_TAG_CAP", "4")
        res_daily = tagger.tag_videos_for_user(conn, user["id"], client=fake_client)
        assert res_daily["status"] == "partial_daily_cap"
        assert res_daily["tagged"] == 1
        assert "daily gemini tag cap" in res_daily["message"].lower()
