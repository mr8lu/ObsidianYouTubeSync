"""Google Takeout YouTube watch history parser (JSON, HTML, and ZIP)."""

from __future__ import annotations

import html as html_lib
import io
import json
import logging
import re
import zipfile
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional, Tuple, Union
from urllib.parse import parse_qs, urlparse

from pydantic import BaseModel

logger = logging.getLogger(__name__)

MAX_UNCOMPRESSED_BYTES = 200 * 1024 * 1024  # 200 MB cap

_VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
_CHANNEL_UC_RE = re.compile(r"/channel/(UC[A-Za-z0-9_-]+)")
_REMOVED_TITLE_PATTERNS = (
    "watched a video that has been removed",
    "watched a private video",
    "watched a deleted video",
    "video that has been removed",
)

# Common timezone abbreviation offsets from UTC (in hours / minutes)
_TZ_OFFSETS: Dict[str, timezone] = {
    "UTC": timezone.utc,
    "GMT": timezone.utc,
    "Z": timezone.utc,
    "EST": timezone(timedelta(hours=-5)),
    "EDT": timezone(timedelta(hours=-4)),
    "CST": timezone(timedelta(hours=-6)),
    "CDT": timezone(timedelta(hours=-5)),
    "MST": timezone(timedelta(hours=-7)),
    "MDT": timezone(timedelta(hours=-6)),
    "PST": timezone(timedelta(hours=-8)),
    "PDT": timezone(timedelta(hours=-7)),
    "AKST": timezone(timedelta(hours=-9)),
    "AKDT": timezone(timedelta(hours=-8)),
    "HST": timezone(timedelta(hours=-10)),
    "BST": timezone(timedelta(hours=1)),
    "CET": timezone(timedelta(hours=1)),
    "CEST": timezone(timedelta(hours=2)),
    "EET": timezone(timedelta(hours=2)),
    "EEST": timezone(timedelta(hours=3)),
    "IST": timezone(timedelta(hours=5, minutes=30)),
    "JST": timezone(timedelta(hours=9)),
    "KST": timezone(timedelta(hours=9)),
    "AEST": timezone(timedelta(hours=10)),
    "AEDT": timezone(timedelta(hours=11)),
}


class WatchEvent(BaseModel):
    video_id: str
    title: str
    channel_name: Optional[str] = None
    channel_url: Optional[str] = None
    channel_id: Optional[str] = None
    watched_at: datetime
    is_music: bool = False
    is_short: bool = False
    source: Literal["json", "html"]


class ParseStats(BaseModel):
    total_entries: int = 0
    kept: int = 0
    skipped_ads: int = 0
    skipped_removed: int = 0
    skipped_other: int = 0
    music: int = 0
    shorts: int = 0


class ParseResult(BaseModel):
    events: List[WatchEvent]
    stats: ParseStats


def extract_video_id_and_flags(url: Optional[str]) -> Tuple[Optional[str], bool, bool]:
    """Return (video_id, is_short, is_music_url) from a YouTube URL."""
    if not url:
        return None, False, False
    bs = chr(92)
    cleaned = (
        html_lib.unescape(url.strip())
        .replace(f"{bs}u003d", "=")
        .replace(f"{bs}u0026", "&")
    )
    try:
        parsed = urlparse(cleaned)
    except Exception:
        return None, False, False

    host = (parsed.netloc or "").lower()
    path = parsed.path or ""
    is_music_url = "music.youtube.com" in host
    is_short = "/shorts/" in path

    vid: Optional[str] = None
    if is_short:
        seg = path.split("/shorts/", 1)[1].split("/")[0].split("?")[0]
        vid = seg
    elif "youtu.be" in host:
        seg = path.lstrip("/").split("/")[0]
        vid = seg
    elif path.startswith("/watch"):
        qs = parse_qs(parsed.query)
        vals = qs.get("v")
        if vals:
            vid = vals[0]

    if vid and _VIDEO_ID_RE.match(vid):
        return vid, is_short, is_music_url
    return None, False, is_music_url


def extract_channel_id(channel_url: Optional[str]) -> Optional[str]:
    """Extract UC... channel_id if present in /channel/UC... URL."""
    if not channel_url:
        return None
    m = _CHANNEL_UC_RE.search(channel_url)
    return m.group(1) if m else None


def _is_removed_video(raw_title: str, title_url: Optional[str]) -> bool:
    low = (raw_title or "").strip().lower()
    for pat in _REMOVED_TITLE_PATTERNS:
        if pat in low:
            return True
    if not title_url and low.startswith("watched "):
        return True
    if title_url and low in ("watched " + (title_url or "").lower(), (title_url or "").lower()):
        return True
    return False


def _clean_title(raw_title: str) -> str:
    t = (raw_title or "").strip()
    if t.lower().startswith("watched "):
        t = t[8:].strip()
    return t


def parse_iso_datetime(raw_time: str) -> Optional[datetime]:
    """Parse ISO 8601 timestamp into an aware UTC datetime."""
    if not raw_time:
        return None
    s = raw_time.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


_HTML_DATE_RE = re.compile(
    r"([A-Z][a-z]{2,8}\s+\d{1,2},\s+\d{4},?\s+\d{1,2}:\d{2}:\d{2}\s*(?:AM|PM)?)"
    r"(?:\s+([A-Za-z0-9_+-]+))?",
    re.IGNORECASE,
)


def parse_html_datetime(text: str) -> Optional[datetime]:
    """Parse English Takeout HTML date string like 'Dec 1, 2026, 9:15:02 PM EST' to aware UTC."""
    cleaned = re.sub(r"[\u202f\u00a0\s]+", " ", (text or "").strip())
    iso = parse_iso_datetime(cleaned)
    if iso is not None:
        return iso

    m = _HTML_DATE_RE.search(cleaned)
    if not m:
        return None
    dt_part = m.group(1).strip().replace(" ,", ",")
    tz_part = (m.group(2) or "UTC").strip().upper()

    parsed_naive: Optional[datetime] = None
    for fmt in (
        "%b %d, %Y, %I:%M:%S %p",
        "%B %d, %Y, %I:%M:%S %p",
        "%b %d, %Y %I:%M:%S %p",
        "%b %d, %Y, %H:%M:%S",
        "%B %d, %Y, %H:%M:%S",
    ):
        try:
            parsed_naive = datetime.strptime(dt_part, fmt)
            break
        except ValueError:
            continue

    if parsed_naive is None:
        return None

    tz_info: Optional[timezone] = _TZ_OFFSETS.get(tz_part)
    if tz_info is None:
        m_off = re.match(r"^(?:UTC|GMT)?([+-])(\d{1,2})(?::?(\d{2}))?$", tz_part)
        if m_off:
            sign = 1 if m_off.group(1) == "+" else -1
            hrs = int(m_off.group(2))
            mins = int(m_off.group(3) or "0")
            tz_info = timezone(timedelta(minutes=sign * (hrs * 60 + mins)))
        else:
            logger.warning("Unknown timezone abbreviation '%s'; treating as UTC", tz_part)
            tz_info = timezone.utc

    return parsed_naive.replace(tzinfo=tz_info).astimezone(timezone.utc)


def _dedup_and_tally(
    candidates: List[WatchEvent],
    stats: ParseStats,
    exclude_music: bool = False,
) -> ParseResult:
    seen: set = set()
    kept_events: List[WatchEvent] = []
    for ev in candidates:
        if exclude_music and ev.is_music:
            stats.skipped_other += 1
            continue
        key = (ev.video_id, ev.watched_at)
        if key in seen:
            continue
        seen.add(key)
        kept_events.append(ev)
        if ev.is_music:
            stats.music += 1
        if ev.is_short:
            stats.shorts += 1

    stats.kept = len(kept_events)
    return ParseResult(events=kept_events, stats=stats)


def parse_takeout_json(
    raw_text: str,
    exclude_music: bool = False,
) -> ParseResult:
    """Parse Takeout watch-history.json string."""
    data = json.loads(raw_text)
    if not isinstance(data, list):
        raise ValueError("Expected JSON list in watch-history.json")

    stats = ParseStats(total_entries=len(data))
    candidates: List[WatchEvent] = []

    for item in data:
        if not isinstance(item, dict):
            stats.skipped_other += 1
            continue

        details = item.get("details") or []
        is_ad = any(
            isinstance(d, dict) and "google ads" in (d.get("name") or "").lower()
            for d in details
        )
        if is_ad:
            stats.skipped_ads += 1
            continue

        raw_title = (item.get("title") or "").strip()
        title_url = item.get("titleUrl")
        low_title = raw_title.lower()

        if low_title.startswith("visited ") or low_title.startswith("searched for "):
            stats.skipped_other += 1
            continue

        if _is_removed_video(raw_title, title_url):
            stats.skipped_removed += 1
            continue

        if not low_title.startswith("watched "):
            stats.skipped_other += 1
            continue

        vid, is_short, is_music_url = extract_video_id_and_flags(title_url)
        if not vid:
            stats.skipped_other += 1
            continue

        watched_at = parse_iso_datetime(item.get("time") or "")
        if watched_at is None:
            stats.skipped_other += 1
            continue

        subtitles = item.get("subtitles") or []
        channel_name: Optional[str] = None
        channel_url: Optional[str] = None
        if subtitles and isinstance(subtitles[0], dict):
            channel_name = (subtitles[0].get("name") or "").strip() or None
            channel_url = (subtitles[0].get("url") or "").strip() or None

        header = (item.get("header") or "").strip().lower()
        is_music = (header == "youtube music") or is_music_url

        candidates.append(
            WatchEvent(
                video_id=vid,
                title=_clean_title(raw_title),
                channel_name=channel_name,
                channel_url=channel_url,
                channel_id=extract_channel_id(channel_url),
                watched_at=watched_at,
                is_music=is_music,
                is_short=is_short,
                source="json",
            )
        )

    return _dedup_and_tally(candidates, stats, exclude_music=exclude_music)


class _TakeoutHTMLParser(HTMLParser):
    """Stdlib HTMLParser extracting outer-cell watch history blocks."""

    def __init__(self) -> None:
        super().__init__()
        self.cells: List[Dict[str, Any]] = []
        self._cell_depth: int = 0
        self._current: Optional[Dict[str, Any]] = None
        self._in_header: bool = False
        self._in_a: bool = False
        self._a_href: Optional[str] = None
        self._a_text: List[str] = []

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        attr_map = dict(attrs)
        cls = attr_map.get("class") or ""

        if tag == "div" and "outer-cell" in cls.split():
            self._cell_depth = 1
            self._current = {"header": "", "links": [], "segments": [], "_buf": []}
            return

        if self._current is None:
            return

        if tag == "div":
            self._cell_depth += 1
        elif tag == "p" and "header-cell" in cls:
            self._in_header = True
        elif tag == "a":
            self._flush_buf()
            self._in_a = True
            self._a_href = attr_map.get("href")
            self._a_text = []
        elif tag == "br":
            self._flush_buf()

    def handle_endtag(self, tag: str) -> None:
        if self._current is None:
            return

        if tag == "a" and self._in_a:
            text = "".join(self._a_text).strip()
            self._current["links"].append((self._a_href or "", text))
            self._current["segments"].append(text)
            self._in_a = False
            self._a_href = None
            self._a_text = []
        elif tag == "p" and self._in_header:
            self._in_header = False
        elif tag == "div":
            self._flush_buf()
            self._cell_depth -= 1
            if self._cell_depth <= 0:
                self.cells.append(self._current)
                self._current = None
                self._cell_depth = 0

    def handle_data(self, data: str) -> None:
        if self._current is None:
            return
        if self._in_header:
            self._current["header"] += data
        elif self._in_a:
            self._a_text.append(data)
        else:
            self._current["_buf"].append(data)

    def _flush_buf(self) -> None:
        if self._current is None:
            return
        text = "".join(self._current["_buf"]).strip()
        self._current["_buf"] = []
        if text:
            self._current["segments"].append(text)


def parse_takeout_html(
    raw_html: str,
    exclude_music: bool = False,
) -> ParseResult:
    """Parse Takeout watch-history.html string."""
    parser = _TakeoutHTMLParser()
    parser.feed(raw_html)

    stats = ParseStats(total_entries=len(parser.cells))
    candidates: List[WatchEvent] = []

    for cell in parser.cells:
        header = (cell["header"] or "").strip()
        segments: List[str] = [s.strip() for s in cell["segments"] if s.strip()]
        links: List[Tuple[str, str]] = cell["links"]
        full_text = " ".join(segments)
        low_full = full_text.lower()

        if "from google ads" in low_full:
            stats.skipped_ads += 1
            continue

        if any(pat in low_full for pat in _REMOVED_TITLE_PATTERNS):
            stats.skipped_removed += 1
            continue

        if not links:
            stats.skipped_other += 1
            continue

        first_seg_low = segments[0].lower() if segments else ""
        if first_seg_low.startswith("visited ") or first_seg_low.startswith("searched for "):
            stats.skipped_other += 1
            continue

        video_href, video_text = links[0]
        if _is_removed_video(video_text, video_href):
            stats.skipped_removed += 1
            continue

        vid, is_short, is_music_url = extract_video_id_and_flags(video_href)
        if not vid:
            stats.skipped_other += 1
            continue

        channel_name: Optional[str] = None
        channel_url: Optional[str] = None
        if len(links) >= 2:
            c_href, c_text = links[1]
            if "/channel/" in c_href or "/@" in c_href or "/user/" in c_href or "/c/" in c_href:
                channel_url = c_href.strip() or None
                channel_name = c_text.strip() or None

        watched_at: Optional[datetime] = None
        for seg in reversed(segments):
            dt = parse_html_datetime(seg)
            if dt is not None:
                watched_at = dt
                break

        if watched_at is None:
            stats.skipped_other += 1
            continue

        is_music = (header.lower() == "youtube music") or is_music_url
        candidates.append(
            WatchEvent(
                video_id=vid,
                title=_clean_title(video_text),
                channel_name=channel_name,
                channel_url=channel_url,
                channel_id=extract_channel_id(channel_url),
                watched_at=watched_at,
                is_music=is_music,
                is_short=is_short,
                source="html",
            )
        )

    return _dedup_and_tally(candidates, stats, exclude_music=exclude_music)


def _extract_watch_history_from_zip(
    zip_bytes: bytes,
    max_uncompressed_bytes: int = MAX_UNCOMPRESSED_BYTES,
) -> bytes:
    """Safely locate and read watch-history.json or .html in memory from a Takeout ZIP."""
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
        chosen_info: Optional[zipfile.ZipInfo] = None
        for info in zf.infolist():
            name = info.filename.replace("\\", "/")
            parts = [p for p in name.split("/") if p]
            if not parts or ".." in parts or name.startswith("/"):
                raise ValueError(f"Unsafe zip member path rejected: {info.filename}")
            if info.is_dir():
                continue
            base = parts[-1].lower()
            if base in ("watch-history.json", "watch-history.html"):
                if chosen_info is None or base.endswith(".json"):
                    chosen_info = info

        if chosen_info is None:
            raise ValueError("No watch-history.json or watch-history.html found in zip archive")

        if chosen_info.file_size > max_uncompressed_bytes:
            raise ValueError(
                f"Takeout file uncompressed size ({chosen_info.file_size} bytes) exceeds limit ({max_uncompressed_bytes} bytes)"
            )

        chunks: List[bytes] = []
        total_read = 0
        with zf.open(chosen_info, "r") as fp:
            while True:
                buf = fp.read(65536)
                if not buf:
                    break
                total_read += len(buf)
                if total_read > max_uncompressed_bytes:
                    raise ValueError(
                        f"Takeout stream exceeded {max_uncompressed_bytes} bytes limit while reading"
                    )
                chunks.append(buf)
        return b"".join(chunks)


def parse_takeout(
    source: Union[str, Path, bytes],
    exclude_music: bool = False,
    max_uncompressed_bytes: int = MAX_UNCOMPRESSED_BYTES,
) -> ParseResult:
    """
    Parse Google Takeout YouTube watch history from file path, raw bytes, or string.
    Auto-detects ZIP archive, JSON, or HTML by content.
    """
    raw_bytes: bytes
    if isinstance(source, bytes):
        raw_bytes = source
    elif isinstance(source, Path):
        if source.stat().st_size > max_uncompressed_bytes:
            raise ValueError(f"File size exceeds {max_uncompressed_bytes} bytes limit")
        raw_bytes = source.read_bytes()
    elif isinstance(source, str):
        stripped = source.lstrip()
        if stripped.startswith("[") or stripped.startswith("<"):
            raw_bytes = source.encode("utf-8")
        else:
            p = Path(source)
            if p.exists():
                if p.stat().st_size > max_uncompressed_bytes:
                    raise ValueError(f"File size exceeds {max_uncompressed_bytes} bytes limit")
                raw_bytes = p.read_bytes()
            else:
                raw_bytes = source.encode("utf-8")
    else:
        raise TypeError(f"Unsupported source type: {type(source)}")

    if len(raw_bytes) > max_uncompressed_bytes:
        raise ValueError(f"Input size ({len(raw_bytes)} bytes) exceeds {max_uncompressed_bytes} bytes limit")

    if raw_bytes[:4] == b"PK\x03\x04":
        raw_bytes = _extract_watch_history_from_zip(
            raw_bytes, max_uncompressed_bytes=max_uncompressed_bytes
        )

    text = raw_bytes.decode("utf-8-sig", errors="replace").lstrip()
    if text.startswith("[") or text.startswith("{"):
        return parse_takeout_json(text, exclude_music=exclude_music)
    if text.startswith("<"):
        return parse_takeout_html(text, exclude_music=exclude_music)
    raise ValueError("Could not detect JSON or HTML watch history format from content")

