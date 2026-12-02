"""Unit tests for wrapped.sample."""

from __future__ import annotations

import json
from pathlib import Path

from wrapped.sample import (
    SYNTHETIC_CHANNELS,
    SYNTHETIC_VIDEO_DURATIONS,
    SYNTHETIC_VIDEOS,
    generate_synthetic_records,
    records_to_html,
    write_synthetic_takeout,
)
from wrapped.takeout import parse_takeout


def test_synthetic_generator_determinism_and_counts(tmp_path: Path) -> None:
    recs_a = generate_synthetic_records(seed=42, target_events=900)
    recs_b = generate_synthetic_records(seed=42, target_events=900)
    assert recs_a == recs_b

    assert len(SYNTHETIC_CHANNELS) == 40
    assert len(SYNTHETIC_VIDEOS) == 60
    assert len(SYNTHETIC_VIDEO_DURATIONS) == 60
    assert all(len(vid) == 11 for vid in SYNTHETIC_VIDEO_DURATIONS)

    out_json = tmp_path / "watch-history.json"
    out_html = tmp_path / "watch-history.html"
    write_synthetic_takeout(out_path=out_json, seed=42, target_events=900, html_out=out_html)

    parsed_json = parse_takeout(out_json)
    assert 850 <= parsed_json.stats.total_entries <= 950
    assert parsed_json.stats.skipped_ads == 3
    assert parsed_json.stats.skipped_removed == 3
    assert parsed_json.stats.music >= 10
    assert parsed_json.stats.shorts >= 10

    unique_videos = {ev.video_id for ev in parsed_json.events}
    unique_channels = {ev.channel_id for ev in parsed_json.events}
    assert len(unique_videos) == 60
    assert len(unique_channels) == 40

    # Verify HTML output also parses cleanly with matching kept count
    parsed_html = parse_takeout(out_html)
    assert parsed_html.stats.kept == parsed_json.stats.kept
    assert parsed_html.stats.skipped_ads == 3
    assert parsed_html.stats.skipped_removed == 3
