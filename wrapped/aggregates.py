"""Year-in-review recap aggregates computed in the user's IANA timezone."""

from __future__ import annotations

import json
import os
import sqlite3
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Sequence, Tuple
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from wrapped import db, enrich, ontology, tagger

DEFAULT_TIMEZONE = "America/New_York"
WEEKDAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
MONTH_NAMES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

DOMAIN_PERSONALITIES: Dict[str, Tuple[str, str]] = {
    "technology": ("The Systems Architect", "You gravitate toward circuits, codebases, and how complex tools work under the hood."),
    "science": ("The Cosmic Empiricist", "From quantum fields to deep biology, your queue is an ongoing laboratory."),
    "education-and-learning": ("The Perpetual Scholar", "You treat YouTube like an open seminar across languages, math, and deep study."),
    "business-and-finance": ("The Market Strategist", "Macro cycles, founder playbooks, and capital allocation anchor your feed."),
    "music": ("The Sonic Curator", "Rhythms, studio sessions, and late-night soundscapes power your daily flow."),
    "gaming": ("The Tactical Completionist", "Speedruns, systems design, and virtual worlds dominate your screen time."),
    "entertainment": ("The Culture Connoisseur", "Cinema essays, comedy sketches, and long-form conversations keep you hooked."),
    "arts-and-culture": ("The Humanist Chronicler", "History, philosophy, and visual craft shape your perspective."),
    "news-and-politics": ("The Civic Observer", "Policy, urbanism, and global currents stay front and center."),
    "sports": ("The Tape Analyst", "Tactics, telemetry, and peak athletic competition drive your watch list."),
    "health-and-fitness": ("The Kinetic Optimizer", "Training science, recovery, and longevity fuel your routine."),
    "nature-and-environment": ("The Wild Steward", "Ecosystems, earth science, and conservation anchor your curiosity."),
    "food-and-drink": ("The Culinary Alchemist", "Fermentation, espresso dialing, and kitchen technique inspire your palate."),
    "travel": ("The Horizon Seeker", "Rail passes, distant cities, and slow transit logs guide your imagination."),
    "hobbies-and-crafts": ("The Master Maker", "Joinery, workshop builds, and hands-on craftsmanship fill your queue."),
    "automotive": ("The Pit Lane Engineer", "Powertrains, telemetry, and garage diagnostics keep your gears turning."),
    "vlogs-and-personal": ("The Everyday Flaneur", "Cozy desk resets, ambient routines, and personal stories set your pace."),
}


def resolve_user_timezone(tz_name: Optional[str]) -> Tuple[str, ZoneInfo]:
    clean = (tz_name or DEFAULT_TIMEZONE).strip() or DEFAULT_TIMEZONE
    try:
        return clean, ZoneInfo(clean)
    except (ZoneInfoNotFoundError, ValueError):
        return DEFAULT_TIMEZONE, ZoneInfo(DEFAULT_TIMEZONE)


def compute_streaks(active_dates: Sequence[date], year: int) -> Dict[str, Any]:
    """
    Compute longest daily streak (start, end, length) across the sorted unique dates in `year`,
    plus current streak at year end (ending on the last active day of the year or Dec 31).
    """
    if not active_dates:
        return {
            "longest_streak": {"length": 0, "start": None, "end": None},
            "current_streak": {"length": 0, "start": None, "end": None},
        }

    unique_days = sorted(set(active_dates))
    best_len = 1
    best_start = unique_days[0]
    best_end = unique_days[0]

    curr_len = 1
    curr_start = unique_days[0]
    curr_end = unique_days[0]

    for i in range(1, len(unique_days)):
        if (unique_days[i] - unique_days[i - 1]).days == 1:
            curr_len += 1
            curr_end = unique_days[i]
        else:
            curr_len = 1
            curr_start = unique_days[i]
            curr_end = unique_days[i]
        if curr_len > best_len:
            best_len = curr_len
            best_start = curr_start
            best_end = curr_end

    return {
        "longest_streak": {
            "length": best_len,
            "start": best_start.isoformat(),
            "end": best_end.isoformat(),
        },
        "current_streak": {
            "length": curr_len,
            "start": curr_start.isoformat(),
            "end": curr_end.isoformat(),
        },
    }


def build_fun_cards(
    *,
    late_night_pct: float,
    busiest_day: Optional[Dict[str, Any]],
    distinct_domains_count: int,
    top_channel: Optional[Dict[str, Any]],
    top_channel_share_pct: float,
    summer_top_topic: Optional[Dict[str, Any]],
    top_domain_id: Optional[str],
    top_domain_label: Optional[str],
) -> List[Dict[str, Any]]:
    """Build rule-based fun cards, each with {id, title, value, blurb}."""
    cards: List[Dict[str, Any]] = []

    # 1. Night Owl (if late night share 00:00..04:00 is above 15%)
    if late_night_pct > 15.0:
        cards.append(
            {
                "id": "night_owl",
                "title": "Night Owl",
                "value": f"{late_night_pct:.1f}% after midnight",
                "blurb": "More than 15% of your watch sessions happened between midnight and 4 AM.",
            }
        )

    # 2. Binge Day (for busiest day)
    if busiest_day and busiest_day.get("date"):
        cards.append(
            {
                "id": "binge_day",
                "title": "Binge Day",
                "value": f"{busiest_day['date']} ({busiest_day['minutes']:.0f} min)",
                "blurb": f"Your peak day packed {busiest_day['watches']} videos and {busiest_day['minutes']:.1f} estimated minutes.",
            }
        )

    # 3. Explorer (for number of distinct domains)
    if distinct_domains_count > 0:
        cards.append(
            {
                "id": "explorer",
                "title": "Explorer",
                "value": f"{distinct_domains_count} domains",
                "blurb": f"You ventured across {distinct_domains_count} distinct knowledge domains in the universal ontology.",
            }
        )

    # 4. Loyal Fan (for top channel share)
    if top_channel and top_channel.get("name"):
        cards.append(
            {
                "id": "loyal_fan",
                "title": "Loyal Fan",
                "value": f"{top_channel['name']} ({top_channel_share_pct:.1f}%)",
                "blurb": f"Your #1 channel accounted for {top_channel_share_pct:.1f}% of your total watch time ({top_channel['minutes']:.0f} min).",
            }
        )

    # 5. Topic of the Summer (top topic in Jun..Aug)
    if summer_top_topic and summer_top_topic.get("label"):
        cards.append(
            {
                "id": "topic_of_the_summer",
                "title": "Topic of the Summer",
                "value": str(summer_top_topic["label"]),
                "blurb": f"From June through August, {summer_top_topic['label']} led your summer queue ({summer_top_topic['minutes']:.0f} min).",
            }
        )

    # 6. Personality label derived from top domain
    if top_domain_id and top_domain_id in DOMAIN_PERSONALITIES:
        p_label, p_blurb = DOMAIN_PERSONALITIES[top_domain_id]
    elif top_domain_label:
        p_label = f"The {top_domain_label} Aficionado"
        p_blurb = f"Your top domain this year was {top_domain_label}."
    else:
        p_label = "The Curious Viewer"
        p_blurb = "Your watch history spans an eclectic mix of creators and moments."

    cards.append(
        {
            "id": "personality",
            "title": "Viewer Personality",
            "value": p_label,
            "blurb": p_blurb,
        }
    )
    return cards


def _empty_recap(year: int, tz_name: str, topics_available: bool, status_msg: Optional[str] = None) -> Dict[str, Any]:
    return {
        "year": year,
        "timezone": tz_name,
        "topics_available": topics_available,
        "topics_status_message": status_msg or ("Ready" if topics_available else "Topics unavailable"),
        "topic_coverage_pct": 0.0,
        "totals": {
            "watches": 0,
            "unique_videos": 0,
            "unique_channels": 0,
            "estimated_minutes": 0.0,
            "estimated_hours": 0.0,
            "days_active": 0,
            "percent_estimated": 0.0,
            "watch_time_is_estimated": True,
        },
        "total_watches": 0,
        "unique_videos": 0,
        "unique_channels": 0,
        "estimated_minutes": 0.0,
        "total_hours": 0.0,
        "days_active": 0,
        "percent_estimated": 0.0,
        "music_watches": 0,
        "short_watches": 0,
        "shorts_count": 0,
        "top_channels": [],
        "top_channels_by_minutes": [],
        "top_channels_by_watches": [],
        "top_domains": [],
        "top_categories": [],
        "top_topics": [],
        "top_entities": {"people": [], "places": [], "works": [], "all": []},
        "top_formats": [],
        "streaks": {
            "longest_streak": {"length": 0, "start": None, "end": None},
            "current_streak": {"length": 0, "start": None, "end": None},
        },
        "longest_streak": {"length": 0, "start": None, "end": None},
        "current_streak": {"length": 0, "start": None, "end": None},
        "busiest_day": None,
        "busiest_hour": {"hour": 0, "watches": 0, "minutes": 0.0},
        "day_of_week_distribution": [{"day": d, "watches": 0, "minutes": 0.0} for d in WEEKDAY_NAMES],
        "weekday_counts": {d: 0 for d in WEEKDAY_NAMES},
        "hourly_histogram": [{"hour": h, "watches": 0, "minutes": 0.0} for h in range(24)],
        "hour_counts": {str(h): 0 for h in range(24)},
        "monthly_minutes_series": [{"month": m, "label": MONTH_NAMES[m - 1], "minutes": 0.0, "watches": 0} for m in range(1, 13)],
        "monthly_counts": {MONTH_NAMES[m - 1]: 0 for m in range(1, 13)},
        "most_rewatched_video": None,
        "first_video_of_year": None,
        "late_night_share_pct": 0.0,
        "weekend_vs_weekday": {"weekend_pct": 0.0, "weekday_pct": 0.0, "weekend_minutes": 0.0, "weekday_minutes": 0.0},
        "music_vs_video": {"music_pct": 0.0, "video_pct": 0.0, "music_minutes": 0.0, "video_minutes": 0.0},
        "fun_cards": [],
        "archetype": "The Curious Viewer",
        "available_years": [],
    }


def compute_year_in_review(
    conn: sqlite3.Connection,
    user_id: int,
    year: Optional[int] = None,
    *,
    topics_status_message: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Compute the full year-in-review recap for `user_id` and `year` (default: most recent year with data)
    in the user's configured IANA timezone.
    """
    uid = int(user_id)
    user = db.get_user_by_id(conn, uid)
    tz_name, tz_info = resolve_user_timezone(user.get("timezone") if user else None)

    rows = conn.execute(
        """
        SELECT
            we.id,
            we.video_id,
            COALESCE(we.title, v.title) AS title,
            COALESCE(we.channel_name, v.channel_name) AS channel_name,
            COALESCE(we.channel_id, v.channel_id) AS channel_id,
            we.watched_at,
            we.is_music,
            we.is_short,
            v.duration_sec,
            v.duration_source,
            vt.summary,
            vt.topics_json,
            vt.entities_json,
            vt.formats_json
        FROM watch_events we
        LEFT JOIN videos v ON v.video_id = we.video_id
        LEFT JOIN video_tags vt ON vt.video_id = we.video_id
        WHERE we.user_id = ?
        ORDER BY we.watched_at ASC, we.id ASC
        """,
        (uid,),
    ).fetchall()

    has_gemini_key = bool(os.environ.get("GEMINI_API_KEY", "").strip())

    if not rows:
        target_yr = int(year) if year is not None else db.utc_now().astimezone(tz_info).year
        return _empty_recap(target_yr, tz_name, topics_available=has_gemini_key, status_msg=topics_status_message)

    # Estimate per-event watch seconds across the user's full chronological stream first
    raw_events: List[Dict[str, Any]] = []
    for r in rows:
        dt_utc = db.parse_iso(r["watched_at"])
        if dt_utc is None:
            continue
        dt_local = dt_utc.astimezone(tz_info)
        d_raw = dict(r)
        d_raw["dt_utc"] = dt_utc
        d_raw["dt_local"] = dt_local
        d_raw["local_year"] = dt_local.year
        raw_events.append(d_raw)

    enriched_all = enrich.estimate_event_watch_seconds(raw_events)
    available_years = sorted({int(ev["local_year"]) for ev in enriched_all}, reverse=True)
    target_year = int(year) if year is not None else (available_years[0] if available_years else db.utc_now().year)

    year_events = [ev for ev in enriched_all if int(ev["local_year"]) == target_year]
    if not year_events:
        empty = _empty_recap(target_year, tz_name, topics_available=has_gemini_key, status_msg=topics_status_message)
        empty["available_years"] = available_years
        return empty

    onto = tagger.load_active_ontology(conn)

    total_watches = len(year_events)
    unique_video_ids = {ev["video_id"] for ev in year_events}
    unique_channels_set = {
        (ev.get("channel_id") or ev.get("channel_name") or "").strip()
        for ev in year_events
        if (ev.get("channel_id") or ev.get("channel_name") or "").strip()
    }

    total_minutes = 0.0
    estimated_source_minutes = 0.0
    active_dates_set = set()

    chan_minutes: Dict[str, float] = defaultdict(float)
    chan_watches: Dict[str, int] = defaultdict(int)

    day_minutes: Dict[date, float] = defaultdict(float)
    day_watches: Dict[date, int] = defaultdict(int)

    hour_minutes: Dict[int, float] = defaultdict(float)
    hour_watches: Dict[int, int] = defaultdict(int)

    dow_minutes: Dict[int, float] = defaultdict(float)
    dow_watches: Dict[int, int] = defaultdict(int)

    month_minutes: Dict[int, float] = defaultdict(float)
    month_watches: Dict[int, int] = defaultdict(int)

    vid_watches: Dict[str, int] = defaultdict(int)
    vid_minutes: Dict[str, float] = defaultdict(float)
    vid_meta: Dict[str, Dict[str, Any]] = {}

    late_night_minutes = 0.0
    late_night_watches = 0
    weekend_minutes = 0.0
    weekday_minutes = 0.0
    music_minutes = 0.0
    video_minutes = 0.0
    music_watches = 0
    shorts_count = 0

    tagged_watches = 0
    tagged_distinct_vids = set()

    domain_minutes: Dict[str, float] = defaultdict(float)
    domain_watches: Dict[str, int] = defaultdict(int)
    category_minutes: Dict[str, float] = defaultdict(float)
    category_watches: Dict[str, int] = defaultdict(int)
    leaf_minutes: Dict[str, float] = defaultdict(float)
    leaf_watches: Dict[str, int] = defaultdict(int)
    summer_topic_minutes: Dict[str, float] = defaultdict(float)

    entity_facet_minutes: Dict[str, Dict[str, float]] = defaultdict(lambda: defaultdict(float))
    entity_facet_watches: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))

    format_minutes: Dict[str, float] = defaultdict(float)
    format_watches: Dict[str, int] = defaultdict(int)

    for ev in year_events:
        mins = float(ev["estimated_minutes"])
        dt_loc: datetime = ev["dt_local"]
        d_loc: date = dt_loc.date()

        total_minutes += mins
        if ev.get("is_estimated_duration"):
            estimated_source_minutes += mins

        active_dates_set.add(d_loc)
        day_minutes[d_loc] += mins
        day_watches[d_loc] += 1

        hr = dt_loc.hour
        hour_minutes[hr] += mins
        hour_watches[hr] += 1

        dow = dt_loc.weekday()
        dow_minutes[dow] += mins
        dow_watches[dow] += 1

        mo = dt_loc.month
        month_minutes[mo] += mins
        month_watches[mo] += 1

        if 0 <= hr < 4:
            late_night_minutes += mins
            late_night_watches += 1

        if dow in (5, 6):
            weekend_minutes += mins
        else:
            weekday_minutes += mins

        if ev.get("is_music"):
            music_minutes += mins
            music_watches += 1
        else:
            video_minutes += mins

        if ev.get("is_short"):
            shorts_count += 1

        cname = (ev.get("channel_name") or "").strip()
        if cname:
            chan_minutes[cname] += mins
            chan_watches[cname] += 1

        vid = ev["video_id"]
        vid_watches[vid] += 1
        vid_minutes[vid] += mins
        if vid not in vid_meta:
            vid_meta[vid] = {
                "video_id": vid,
                "title": ev.get("title") or vid,
                "channel_name": cname or None,
            }

        # Topics, entities, formats from video_tags
        raw_topics_json = ev.get("topics_json")
        if raw_topics_json:
            try:
                t_list = json.loads(raw_topics_json)
            except Exception:
                t_list = []
            if isinstance(t_list, list) and t_list:
                tagged_watches += 1
                tagged_distinct_vids.add(vid)
                seen_doms = set()
                seen_cats = set()
                seen_leaves = set()
                for t_id in t_list:
                    node = onto.resolve(str(t_id))
                    if node is None:
                        continue
                    chain = onto.path(node.id)
                    for anc in chain:
                        if anc.level == 1 and anc.id not in seen_doms:
                            seen_doms.add(anc.id)
                            domain_minutes[anc.id] += mins
                            domain_watches[anc.id] += 1
                        elif anc.level == 2 and anc.id not in seen_cats:
                            seen_cats.add(anc.id)
                            category_minutes[anc.id] += mins
                            category_watches[anc.id] += 1
                        elif anc.level == 3 and anc.id not in seen_leaves:
                            seen_leaves.add(anc.id)
                            leaf_minutes[anc.id] += mins
                            leaf_watches[anc.id] += 1
                            if mo in (6, 7, 8):
                                summer_topic_minutes[anc.id] += mins
                    if node.level == 2 and mo in (6, 7, 8):
                        summer_topic_minutes[node.id] += mins

        raw_entities_json = ev.get("entities_json")
        if raw_entities_json:
            try:
                e_dict = json.loads(raw_entities_json)
            except Exception:
                e_dict = {}
            if isinstance(e_dict, dict):
                for facet_k, vals in e_dict.items():
                    f_low = str(facet_k).lower().strip()
                    if isinstance(vals, list):
                        for v_str in vals:
                            if isinstance(v_str, str) and v_str.strip():
                                entity_facet_minutes[f_low][v_str.strip()] += mins
                                entity_facet_watches[f_low][v_str.strip()] += 1

        raw_formats_json = ev.get("formats_json")
        if raw_formats_json:
            try:
                f_list = json.loads(raw_formats_json)
            except Exception:
                f_list = []
            if isinstance(f_list, list):
                for fmt in f_list:
                    if isinstance(fmt, str) and fmt.strip():
                        format_minutes[fmt.strip()] += mins
                        format_watches[fmt.strip()] += 1

    pct_estimated = round((estimated_source_minutes / total_minutes) * 100.0, 1) if total_minutes > 0 else 0.0
    total_hours = round(total_minutes / 60.0, 2)
    total_minutes_rounded = round(total_minutes, 1)

    # Top channels (top 10 by minutes and by watches)
    top_channels_by_minutes = [
        {
            "name": name,
            "minutes": round(chan_minutes[name], 1),
            "watches": chan_watches[name],
            "count": chan_watches[name],
            "share_pct": round((chan_minutes[name] / total_minutes) * 100.0, 1) if total_minutes > 0 else 0.0,
        }
        for name in sorted(chan_minutes.keys(), key=lambda k: (-chan_minutes[k], -chan_watches[k], k))[:10]
    ]
    top_channels_by_watches = [
        {
            "name": name,
            "watches": chan_watches[name],
            "count": chan_watches[name],
            "minutes": round(chan_minutes[name], 1),
            "share_pct": round((chan_minutes[name] / total_minutes) * 100.0, 1) if total_minutes > 0 else 0.0,
        }
        for name in sorted(chan_watches.keys(), key=lambda k: (-chan_watches[k], -chan_minutes[k], k))[:10]
    ]

    def _format_topic_ranking(minutes_map: Dict[str, float], watches_map: Dict[str, int], limit: int = 10) -> List[Dict[str, Any]]:
        out = []
        for nid in sorted(minutes_map.keys(), key=lambda k: (-minutes_map[k], -watches_map[k], k))[:limit]:
            node = onto.get_node(nid)
            label = node.label if node else nid
            out.append(
                {
                    "id": nid,
                    "topic": nid,
                    "label": label,
                    "minutes": round(minutes_map[nid], 1),
                    "watches": watches_map[nid],
                    "count": watches_map[nid],
                }
            )
        return out

    top_domains = _format_topic_ranking(domain_minutes, domain_watches, limit=10)
    top_categories = _format_topic_ranking(category_minutes, category_watches, limit=10)
    top_leaf_topics = _format_topic_ranking(leaf_minutes, leaf_watches, limit=10)
    if not top_leaf_topics and top_categories:
        top_leaf_topics = list(top_categories)

    def _format_entity_facet(facet_keys: Sequence[str], limit: int = 10) -> List[Dict[str, Any]]:
        merged_min: Dict[str, float] = defaultdict(float)
        merged_cnt: Dict[str, int] = defaultdict(int)
        for fk in facet_keys:
            for name, m in entity_facet_minutes.get(fk, {}).items():
                merged_min[name] += m
                merged_cnt[name] += entity_facet_watches[fk][name]
        return [
            {"name": k, "minutes": round(merged_min[k], 1), "watches": merged_cnt[k], "count": merged_cnt[k]}
            for k in sorted(merged_min.keys(), key=lambda x: (-merged_min[x], -merged_cnt[x], x))[:limit]
        ]

    top_entities = {
        "people": _format_entity_facet(["person", "creator"], limit=10),
        "places": _format_entity_facet(["place"], limit=10),
        "works": _format_entity_facet(["work", "product"], limit=10),
        "organizations": _format_entity_facet(["organization"], limit=10),
    }

    top_formats = [
        {"format": f, "minutes": round(format_minutes[f], 1), "watches": format_watches[f], "count": format_watches[f]}
        for f in sorted(format_minutes.keys(), key=lambda x: (-format_minutes[x], -format_watches[x], x))[:10]
    ]

    streaks_info = compute_streaks(list(active_dates_set), target_year)

    # Busiest day (by minutes, then watches)
    busiest_d = max(day_minutes.keys(), key=lambda d: (day_minutes[d], day_watches[d], -d.toordinal()))
    busiest_day_obj = {
        "date": busiest_d.isoformat(),
        "minutes": round(day_minutes[busiest_d], 1),
        "watches": day_watches[busiest_d],
    }

    # Busiest hour of day (in user's timezone, ranked by minutes then watches)
    busiest_hr = max(range(24), key=lambda h: (hour_minutes.get(h, 0.0), hour_watches.get(h, 0), -h))
    busiest_hour_obj = {
        "hour": busiest_hr,
        "watches": hour_watches.get(busiest_hr, 0),
        "minutes": round(hour_minutes.get(busiest_hr, 0.0), 1),
    }

    dow_dist = [
        {
            "day": WEEKDAY_NAMES[i],
            "weekday_index": i,
            "watches": dow_watches.get(i, 0),
            "minutes": round(dow_minutes.get(i, 0.0), 1),
        }
        for i in range(7)
    ]
    hourly_hist = [
        {
            "hour": h,
            "watches": hour_watches.get(h, 0),
            "minutes": round(hour_minutes.get(h, 0.0), 1),
        }
        for h in range(24)
    ]
    monthly_series = [
        {
            "month": m,
            "label": MONTH_NAMES[m - 1],
            "minutes": round(month_minutes.get(m, 0.0), 1),
            "watches": month_watches.get(m, 0),
        }
        for m in range(1, 13)
    ]

    # Most rewatched video & first video of the year
    top_vid = max(vid_watches.keys(), key=lambda v: (vid_watches[v], vid_minutes[v], v))
    most_rewatched = {
        **vid_meta[top_vid],
        "watches": vid_watches[top_vid],
        "minutes": round(vid_minutes[top_vid], 1),
    }
    first_ev = year_events[0]
    first_video = {
        "video_id": first_ev["video_id"],
        "title": first_ev.get("title") or first_ev["video_id"],
        "channel_name": first_ev.get("channel_name"),
        "watched_at": first_ev["dt_local"].isoformat(),
    }

    late_night_pct = round((late_night_watches / total_watches) * 100.0, 1) if total_watches > 0 else 0.0
    weekend_pct = round((weekend_minutes / total_minutes) * 100.0, 1) if total_minutes > 0 else 0.0
    weekday_pct = round(max(0.0, 100.0 - weekend_pct), 1) if total_minutes > 0 else 0.0
    music_pct = round((music_minutes / total_minutes) * 100.0, 1) if total_minutes > 0 else 0.0
    video_pct = round(max(0.0, 100.0 - music_pct), 1) if total_minutes > 0 else 0.0

    # Summer top topic (Jun..Aug)
    summer_top: Optional[Dict[str, Any]] = None
    if summer_topic_minutes:
        best_s_id = max(summer_topic_minutes.keys(), key=lambda k: (summer_topic_minutes[k], k))
        s_node = onto.get_node(best_s_id)
        summer_top = {
            "id": best_s_id,
            "label": s_node.label if s_node else best_s_id,
            "minutes": round(summer_topic_minutes[best_s_id], 1),
        }

    top_dom_id = top_domains[0]["id"] if top_domains else None
    top_dom_label = top_domains[0]["label"] if top_domains else None
    top_chan = top_channels_by_minutes[0] if top_channels_by_minutes else None
    top_chan_share = top_chan["share_pct"] if top_chan else 0.0

    fun_cards = build_fun_cards(
        late_night_pct=late_night_pct,
        busiest_day=busiest_day_obj,
        distinct_domains_count=len(domain_minutes),
        top_channel=top_chan,
        top_channel_share_pct=top_chan_share,
        summer_top_topic=summer_top,
        top_domain_id=top_dom_id,
        top_domain_label=top_dom_label,
    )
    personality_card = next((c for c in fun_cards if c["id"] == "personality"), None)
    archetype_label = personality_card["value"] if personality_card else "The Curious Viewer"

    topics_available = bool(tagged_distinct_vids) or has_gemini_key
    topic_coverage_pct = round((len(tagged_distinct_vids) / len(unique_video_ids)) * 100.0, 1) if unique_video_ids else 0.0
    if not tagged_distinct_vids and not has_gemini_key:
        topics_msg = topics_status_message or "Topics unavailable (GEMINI_API_KEY not set)"
    else:
        topics_msg = topics_status_message or f"Topics computed over {len(tagged_distinct_vids)}/{len(unique_video_ids)} distinct videos ({topic_coverage_pct}%)"

    return {
        "year": target_year,
        "timezone": tz_name,
        "topics_available": topics_available,
        "topics_status_message": topics_msg,
        "topic_coverage_pct": topic_coverage_pct,
        "totals": {
            "watches": total_watches,
            "unique_videos": len(unique_video_ids),
            "unique_channels": len(unique_channels_set),
            "estimated_minutes": total_minutes_rounded,
            "estimated_hours": total_hours,
            "days_active": len(active_dates_set),
            "percent_estimated": pct_estimated,
            "watch_time_is_estimated": True,
        },
        # Top-level flat keys preserved for backwards-compatibility & public share sanitization
        "total_watches": total_watches,
        "unique_videos": len(unique_video_ids),
        "unique_channels": len(unique_channels_set),
        "estimated_minutes": total_minutes_rounded,
        "total_hours": total_hours,
        "days_active": len(active_dates_set),
        "percent_estimated": pct_estimated,
        "music_watches": music_watches,
        "short_watches": shorts_count,
        "shorts_count": shorts_count,
        "top_channels": top_channels_by_minutes,
        "top_channels_by_minutes": top_channels_by_minutes,
        "top_channels_by_watches": top_channels_by_watches,
        "top_domains": top_domains,
        "top_categories": top_categories,
        "top_topics": top_leaf_topics,
        "top_entities": top_entities,
        "top_formats": top_formats,
        "streaks": streaks_info,
        "longest_streak": streaks_info["longest_streak"],
        "current_streak": streaks_info["current_streak"],
        "busiest_day": busiest_day_obj,
        "busiest_hour": busiest_hour_obj,
        "day_of_week_distribution": dow_dist,
        "weekday_counts": {d["day"]: d["watches"] for d in dow_dist},
        "hourly_histogram": hourly_hist,
        "hour_counts": {str(h["hour"]): h["watches"] for h in hourly_hist},
        "monthly_minutes_series": monthly_series,
        "monthly_counts": {m["label"]: m["watches"] for m in monthly_series},
        "most_rewatched_video": most_rewatched,
        "first_video_of_year": first_video,
        "late_night_share_pct": late_night_pct,
        "weekend_vs_weekday": {
            "weekend_pct": weekend_pct,
            "weekday_pct": weekday_pct,
            "weekend_minutes": round(weekend_minutes, 1),
            "weekday_minutes": round(weekday_minutes, 1),
        },
        "music_vs_video": {
            "music_pct": music_pct,
            "video_pct": video_pct,
            "music_minutes": round(music_minutes, 1),
            "video_minutes": round(video_minutes, 1),
        },
        "fun_cards": fun_cards,
        "archetype": archetype_label,
        "available_years": available_years,
    }

