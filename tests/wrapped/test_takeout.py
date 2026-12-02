"""Unit tests for wrapped.takeout."""

from __future__ import annotations

import io
import logging
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import pytest
from wrapped.takeout import parse_takeout

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


def test_parse_json_fixture() -> None:
    res = parse_takeout(FIXTURES_DIR / "watch-history.json")
    assert res.stats.total_entries == 8
    assert res.stats.kept == 3
    assert res.stats.skipped_ads == 1
    assert res.stats.skipped_removed == 1
    assert res.stats.skipped_other == 2
    assert res.stats.music == 1
    assert res.stats.shorts == 1

    by_id = {ev.video_id: ev for ev in res.events}
    assert set(by_id.keys()) == {"dQw4w9WgXcQ", "mus12345678", "sht12345678"}

    reg = by_id["dQw4w9WgXcQ"]
    assert reg.title == "Building a Sparse Mixture-of-Experts Router"
    assert reg.channel_name == "Neural Forge Lab (Fictional)"
    assert reg.channel_id == "UCfict01NeuralForgeLab01"
    assert reg.is_music is False
    assert reg.is_short is False
    assert reg.source == "json"
    assert reg.watched_at == datetime(2026, 7, 15, 20, 15, 2, tzinfo=timezone.utc)

    mus = by_id["mus12345678"]
    assert mus.is_music is True
    assert mus.is_short is False

    sht = by_id["sht12345678"]
    assert sht.is_short is True
    assert sht.is_music is False


def test_parse_json_exclude_music() -> None:
    res = parse_takeout(FIXTURES_DIR / "watch-history.json", exclude_music=True)
    assert res.stats.kept == 2
    assert res.stats.music == 0
    assert all(not ev.is_music for ev in res.events)


def test_parse_html_fixture_and_timezone_warning(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.WARNING):
        res = parse_takeout(FIXTURES_DIR / "watch-history.html")

    assert res.stats.total_entries == 5
    assert res.stats.kept == 3
    assert res.stats.skipped_ads == 1
    assert res.stats.skipped_removed == 1
    assert res.stats.music == 1
    assert res.stats.shorts == 1
    assert any("FOOZ" in rec.message for rec in caplog.records)

    by_id = {ev.video_id: ev for ev in res.events}
    # Dec 1, 2026, 9:15:02 PM EST (-05:00) -> Dec 2, 2026, 02:15:02 UTC
    assert by_id["dQw4w9WgXcQ"].watched_at == datetime(2026, 12, 2, 2, 15, 2, tzinfo=timezone.utc)
    assert by_id["dQw4w9WgXcQ"].source == "html"
    assert by_id["dQw4w9WgXcQ"].channel_id == "UCfict01NeuralForgeLab01"


def test_parse_takeout_zip_and_zip_slip_protection() -> None:
    json_bytes = (FIXTURES_DIR / "watch-history.json").read_bytes()

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(
            "Takeout/YouTube and YouTube Music/history/watch-history.json",
            json_bytes,
        )
    res = parse_takeout(buf.getvalue())
    assert res.stats.kept == 3

    # Zip-slip malicious path rejected
    bad_buf = io.BytesIO()
    with zipfile.ZipFile(bad_buf, "w") as zf:
        zf.writestr("../../etc/watch-history.json", json_bytes)
    with pytest.raises(ValueError, match="Unsafe zip member path"):
        parse_takeout(bad_buf.getvalue())

    # Size cap exceeded rejected
    with pytest.raises(ValueError, match="exceeds"):
        parse_takeout(buf.getvalue(), max_uncompressed_bytes=100)
