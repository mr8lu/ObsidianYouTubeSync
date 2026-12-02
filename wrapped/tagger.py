"""Batched Gemini summarization and ontology topic tagging with shared cache, rate limiting, and cost caps."""

from __future__ import annotations

import json
import logging
import os
import sqlite3
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Sequence

from google import genai
from google.genai import types
from pydantic import BaseModel, Field
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_random_exponential

from wrapped import db, ontology

logger = logging.getLogger(__name__)

DEFAULT_GEMINI_MODEL = "gemini-2.5-flash"
BATCH_SIZE = 20
DEFAULT_GEMINI_RPM = 10
DEFAULT_MAX_TAG_VIDEOS = 150
DEFAULT_DAILY_TAG_CAP = 2000


class EntityFacets(BaseModel):
    Person: List[str] = Field(default_factory=list)
    Organization: List[str] = Field(default_factory=list)
    Place: List[str] = Field(default_factory=list)
    Creator: List[str] = Field(default_factory=list)
    Product: List[str] = Field(default_factory=list)
    Event: List[str] = Field(default_factory=list)
    Work: List[str] = Field(default_factory=list)


class ProposedTopicItem(BaseModel):
    parent_category_id: str
    label: str
    confidence: float = 0.0
    reason: str = ""


class VideoTagOutput(BaseModel):
    video_id: str
    summary: str = Field(description="One-sentence summary of the video.")
    topics: List[str] = Field(
        default_factory=list,
        description="1 to 3 topic node ids from the ontology (e.g. 'technology/ai-ml/llms').",
    )
    entities: EntityFacets = Field(default_factory=EntityFacets)
    formats: List[str] = Field(default_factory=list)
    proposed_topics: List[ProposedTopicItem] = Field(default_factory=list)


class BatchTagResponse(BaseModel):
    videos: List[VideoTagOutput] = Field(default_factory=list)


class TokenBucket:
    """Thread-safe token bucket limiter for Gemini requests per minute (RPM)."""

    def __init__(self, rpm: float = DEFAULT_GEMINI_RPM) -> None:
        self.rpm = max(0.1, float(rpm))
        self.capacity = max(1.0, self.rpm)
        self.tokens = self.capacity
        self.refill_rate = self.rpm / 60.0  # tokens per second
        self.last_refill = time.monotonic()
        self._lock = threading.Lock()

    def acquire(self, sleep_fn: Callable[[float], None] = time.sleep) -> float:
        """Consume 1 token, sleeping if necessary; returns seconds slept."""
        with self._lock:
            now = time.monotonic()
            elapsed = max(0.0, now - self.last_refill)
            self.tokens = min(self.capacity, self.tokens + elapsed * self.refill_rate)
            self.last_refill = now

            if self.tokens >= 1.0:
                self.tokens -= 1.0
                return 0.0

            deficit = 1.0 - self.tokens
            wait_sec = deficit / self.refill_rate
            self.tokens = 0.0
            self.last_refill = now + wait_sec

        if wait_sec > 0:
            sleep_fn(wait_sec)
        return wait_sec


def _is_retryable_gemini_error(exc: BaseException) -> bool:
    """Retry on HTTP 429 (rate limit) and 5xx server errors."""
    code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
    if isinstance(code, int) and (code == 429 or 500 <= code < 600):
        return True
    msg = str(exc).lower()
    return any(tok in msg for tok in ("429", "resource_exhausted", "rate limit", "500", "502", "503", "504", "unavailable"))


def load_active_ontology(conn: sqlite3.Connection) -> ontology.Ontology:
    """Load base ontology merged with approved overlay nodes from ontology_nodes_extra."""
    rows = conn.execute(
        "SELECT id, label, parent_id AS parent, level, aliases_json, status FROM ontology_nodes_extra WHERE status = 'active'"
    ).fetchall()
    extra = []
    for r in rows:
        try:
            aliases = json.loads(r["aliases_json"] or "[]")
        except Exception:
            aliases = []
        extra.append(
            {
                "id": r["id"],
                "label": r["label"],
                "parent": r["parent"],
                "level": int(r["level"]),
                "aliases": aliases if isinstance(aliases, list) else [],
                "status": "active",
            }
        )
    return ontology.load_ontology(extra_nodes=extra if extra else None)


def count_daily_tagged_videos(conn: sqlite3.Connection) -> int:
    """Count videos tagged in `video_tags` on today's UTC date."""
    today_prefix = db.utc_now().strftime("%Y-%m-%d")
    row = conn.execute(
        "SELECT COUNT(*) AS cnt FROM video_tags WHERE tagged_at LIKE ? AND (error IS NULL OR error = '')",
        (f"{today_prefix}%",),
    ).fetchone()
    return int(row["cnt"] or 0) if row else 0


def select_candidate_videos_for_user(
    conn: sqlite3.Connection,
    user_id: int,
    onto_version: str,
    upload_id: Optional[int] = None,
    max_videos: int = DEFAULT_MAX_TAG_VIDEOS,
    force: bool = False,
) -> Dict[str, Any]:
    """
    Select distinct videos for a user ordered by watch count DESC, then recency (MAX(watched_at) DESC).
    Skips videos already cached in `video_tags` with the current `ontology_version` unless `force=True`.
    Caps the number of videos to tag at `max_videos`.
    """
    params: List[Any] = [int(user_id)]
    where = "WHERE we.user_id = ?"
    if upload_id is not None:
        where += " AND we.upload_id = ?"
        params.append(int(upload_id))

    rows = conn.execute(
        f"""
        SELECT
            we.video_id,
            COALESCE(v.title, MAX(we.title)) AS title,
            COALESCE(v.channel_name, MAX(we.channel_name)) AS channel_name,
            COUNT(*) AS watch_count,
            MAX(we.watched_at) AS last_watched_at,
            vt.ontology_version AS cached_onto_version,
            vt.summary AS cached_summary,
            vt.error AS cached_error
        FROM watch_events we
        LEFT JOIN videos v ON v.video_id = we.video_id
        LEFT JOIN video_tags vt ON vt.video_id = we.video_id
        {where}
        GROUP BY we.video_id
        ORDER BY watch_count DESC, last_watched_at DESC, we.video_id ASC
        """,
        params,
    ).fetchall()

    total_distinct = len(rows)
    already_cached = 0
    untagged: List[Dict[str, Any]] = []

    for r in rows:
        is_cached = (
            not force
            and r["cached_summary"] is not None
            and not r["cached_error"]
            and r["cached_onto_version"] == onto_version
        )
        if is_cached:
            already_cached += 1
        else:
            untagged.append(
                {
                    "video_id": r["video_id"],
                    "title": r["title"] or r["video_id"],
                    "channel_name": r["channel_name"] or "",
                    "watch_count": int(r["watch_count"]),
                    "last_watched_at": r["last_watched_at"],
                }
            )

    selected = untagged[: max(0, int(max_videos))]
    skipped_by_cap = max(0, len(untagged) - len(selected))
    return {
        "total_distinct": total_distinct,
        "already_cached": already_cached,
        "selected": selected,
        "skipped_by_cap": skipped_by_cap,
    }


def build_batch_prompt(videos: Sequence[Dict[str, Any]], onto: ontology.Ontology) -> str:
    """Build the batched Gemini prompt with ontology.compact_hint(include_topics=True)."""
    allowed_formats = ", ".join(onto.formats)
    hint = onto.compact_hint(include_topics=True)
    items_payload = []
    for v in videos:
        entry: Dict[str, Any] = {
            "video_id": v["video_id"],
            "title": v.get("title") or "",
            "channel_name": v.get("channel_name") or "",
        }
        if v.get("description"):
            entry["description"] = str(v["description"])[:1000]
        if v.get("transcript"):
            entry["transcript"] = str(v["transcript"])[:3000]
        items_payload.append(entry)

    nl = chr(10)
    lines = [
        "Analyze each YouTube video below and return a JSON object matching the BatchTagResponse schema.",
        "For every input video:",
        "1. Preserve the exact `video_id`.",
        "2. Write a concise one-sentence `summary`.",
        "3. Pick 1 to 3 specific topic node ids in `topics` from the universal ontology below (use full node ids like 'technology/ai-ml/llms' or 'music/electronic/synthwave').",
        "4. Populate `entities` across facets (Person, Organization, Place, Creator, Product, Event, Work) when clearly identifiable.",
        f"5. Pick 1 to 2 `formats` strictly from: [{allowed_formats}].",
        "6. Only if no level-3 topic fits well, suggest up to 1 item in `proposed_topics` with an existing level-2 `parent_category_id`, `label`, `confidence` (0..1), and `reason`.",
        "",
        "Universal Ontology (domain: category[leaf_topics]):",
        hint,
        "",
        "Videos to tag:",
        json.dumps(items_payload, ensure_ascii=False),
    ]
    return nl.join(lines)


@retry(
    retry=retry_if_exception(_is_retryable_gemini_error),
    wait=wait_random_exponential(multiplier=1.0, max=15.0),
    stop=stop_after_attempt(3),
    reraise=True,
)
def call_gemini_batch(
    client: Any,
    model_name: str,
    prompt: str,
) -> BatchTagResponse:
    """Invoke Gemini structured output for a batch of up to 20 videos."""
    response = client.models.generate_content(
        model=model_name,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=BatchTagResponse,
        ),
    )
    if getattr(response, "parsed", None) is not None and isinstance(response.parsed, BatchTagResponse):
        return response.parsed
    return BatchTagResponse.model_validate_json(response.text)


def _normalize_video_tag_output(
    item: VideoTagOutput,
    onto: ontology.Ontology,
) -> Dict[str, Any]:
    """Resolve topic node ids (dropping unknowns), filter formats, and normalize entity facets."""
    resolved_topics: List[str] = []
    seen_topics = set()
    for raw_t in item.topics or []:
        node = onto.resolve(raw_t)
        if node is not None and node.id not in seen_topics:
            seen_topics.add(node.id)
            resolved_topics.append(node.id)
        if len(resolved_topics) >= 3:
            break

    allowed_formats_map: Dict[str, str] = {}
    for f in onto.formats:
        allowed_formats_map[f.lower()] = f
        allowed_formats_map[ontology.slugify(f)] = f
    clean_formats: List[str] = []
    for raw_f in item.formats or []:
        f_clean = (raw_f or "").strip().lower()
        f_slug = ontology.slugify(f_clean)
        canonical = allowed_formats_map.get(f_clean) or allowed_formats_map.get(f_slug)
        if canonical and canonical not in clean_formats:
            clean_formats.append(canonical)

    raw_entities_dict = item.entities.model_dump() if isinstance(item.entities, EntityFacets) else dict(item.entities or {})
    clean_entities = ontology.normalize_entities(raw_entities_dict)

    return {
        "video_id": item.video_id,
        "summary": (item.summary or "").strip() or "Watched on YouTube.",
        "topics": resolved_topics,
        "entities": clean_entities,
        "formats": clean_formats,
        "proposed_topics": list(item.proposed_topics or []),
    }


def tag_videos_for_user(
    conn: sqlite3.Connection,
    user_id: int,
    upload_id: Optional[int] = None,
    *,
    client: Optional[Any] = None,
    force: bool = False,
    token_bucket: Optional[TokenBucket] = None,
    progress_cb: Optional[Callable[[int, int], None]] = None,
) -> Dict[str, Any]:
    """
    Tag a user's videos in batches of up to 20 via Gemini, storing results in shared `video_tags`
    and validated proposals in `ontology_proposals`.
    """
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if client is None and not api_key:
        return {
            "status": "skipped_no_key",
            "topics_available": False,
            "tagged": 0,
            "cached": 0,
            "proposals_added": 0,
            "message": "GEMINI_API_KEY not configured; topics unavailable",
        }

    onto = load_active_ontology(conn)
    model_name = os.environ.get("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL
    max_tag_videos = int(os.environ.get("WRAPPED_MAX_TAG_VIDEOS", str(DEFAULT_MAX_TAG_VIDEOS)))
    daily_cap = int(os.environ.get("WRAPPED_DAILY_TAG_CAP", str(DEFAULT_DAILY_TAG_CAP)))
    rpm = float(os.environ.get("WRAPPED_GEMINI_RPM", str(DEFAULT_GEMINI_RPM)))
    use_transcripts = os.environ.get("WRAPPED_TRANSCRIPTS", "").strip() == "1"

    selection = select_candidate_videos_for_user(
        conn,
        user_id=user_id,
        onto_version=onto.version,
        upload_id=upload_id,
        max_videos=max_tag_videos,
        force=force,
    )
    candidates: List[Dict[str, Any]] = selection["selected"]
    already_cached: int = selection["already_cached"]

    if not candidates:
        return {
            "status": "ready",
            "topics_available": True,
            "tagged": 0,
            "cached": already_cached,
            "proposals_added": 0,
            "skipped_by_cap": selection["skipped_by_cap"],
            "message": "All selected videos already cached",
        }

    # Global daily cap check
    tagged_today = count_daily_tagged_videos(conn)
    remaining_daily = max(0, daily_cap - tagged_today)
    hit_daily_cap = False
    if len(candidates) > remaining_daily:
        candidates = candidates[:remaining_daily]
        hit_daily_cap = True

    if not candidates:
        return {
            "status": "partial_daily_cap",
            "topics_available": already_cached > 0,
            "tagged": 0,
            "cached": already_cached,
            "proposals_added": 0,
            "skipped_by_cap": selection["skipped_by_cap"],
            "message": f"Daily Gemini tag cap ({daily_cap}) reached; finished with partial topic coverage",
        }

    if client is None:
        client = genai.Client(api_key=api_key)

    bucket = token_bucket or TokenBucket(rpm=rpm)
    tagged_count = 0
    proposals_added = 0
    total_to_tag = len(candidates)

    for i in range(0, total_to_tag, BATCH_SIZE):
        batch = candidates[i : i + BATCH_SIZE]
        if use_transcripts:
            try:
                import sync as sync_mod

                for v in batch:
                    try:
                        v["transcript"] = sync_mod.get_transcript(v["video_id"])
                    except Exception:
                        v["transcript"] = None
            except Exception:
                pass

        bucket.acquire()
        prompt = build_batch_prompt(batch, onto)
        batch_resp = call_gemini_batch(client, model_name=model_name, prompt=prompt)

        by_id: Dict[str, VideoTagOutput] = {item.video_id: item for item in (batch_resp.videos or [])}
        now_iso = db.iso_now()

        for v in batch:
            vid = v["video_id"]
            item_out = by_id.get(vid)
            if item_out is None:
                continue
            norm = _normalize_video_tag_output(item_out, onto)
            conn.execute(
                """
                INSERT INTO video_tags (
                    video_id, summary, topics_json, entities_json, formats_json,
                    model, tagged_at, error, ontology_version
                ) VALUES (?, ?, ?, ?, ?, ?, ?, NULL, ?)
                ON CONFLICT(video_id) DO UPDATE SET
                    summary = excluded.summary,
                    topics_json = excluded.topics_json,
                    entities_json = excluded.entities_json,
                    formats_json = excluded.formats_json,
                    model = excluded.model,
                    tagged_at = excluded.tagged_at,
                    error = NULL,
                    ontology_version = excluded.ontology_version
                """,
                (
                    vid,
                    norm["summary"],
                    json.dumps(norm["topics"]),
                    json.dumps(norm["entities"]),
                    json.dumps(norm["formats"]),
                    model_name,
                    now_iso,
                    onto.version,
                ),
            )
            tagged_count += 1

            for prop in norm["proposed_topics"]:
                try:
                    validated = onto.validate_proposal(
                        parent_id=prop.parent_category_id,
                        label=prop.label,
                        confidence=prop.confidence,
                        description=prop.reason,
                    )
                    slug = validated.id.split("/")[-1]
                    db.create_ontology_proposal(
                        conn,
                        parent_id=validated.parent,
                        label=validated.label,
                        slug=slug,
                        confidence=validated.confidence,
                        reason=prop.reason,
                        user_id=int(user_id),
                        video_id=vid,
                        status="pending",
                    )
                    proposals_added += 1
                except ValueError:
                    # Invalid or duplicate proposal is safely ignored
                    continue

        if progress_cb is not None:
            progress_cb(min(i + len(batch), total_to_tag), total_to_tag)

    status_code = "partial_daily_cap" if hit_daily_cap else "ready"
    msg = (
        f"Daily Gemini tag cap ({daily_cap}) reached; tagged {tagged_count} videos (partial coverage)"
        if hit_daily_cap
        else f"Tagged {tagged_count} videos ({already_cached} cached)"
    )
    return {
        "status": status_code,
        "topics_available": True,
        "tagged": tagged_count,
        "cached": already_cached,
        "proposals_added": proposals_added,
        "skipped_by_cap": selection["skipped_by_cap"],
        "message": msg,
    }
