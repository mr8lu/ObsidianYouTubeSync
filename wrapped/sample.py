"""Synthetic Google Takeout watch-history generator (deterministic, fictional)."""

from __future__ import annotations

import argparse
import html as html_lib
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# 40 clearly fictional channels across varied domains
SYNTHETIC_CHANNELS: List[Tuple[str, str, str]] = [
    ("UCfict01NeuralForgeLab01", "Neural Forge Lab (Fictional)", "technology"),
    ("UCfict02KernelCraftHQ002", "KernelCraft Studio (Fictional)", "technology"),
    ("UCfict03SiliconBench0003", "Silicon Benchworks (Fictional)", "technology"),
    ("UCfict04CloudAtlasDev004", "Nimbus Ops Collective (Fictional)", "technology"),
    ("UCfict05PacketShield0005", "PacketShield Security (Fictional)", "technology"),
    ("UCfict06QuarkHorizon0006", "Quark Horizon Science (Fictional)", "science"),
    ("UCfict07BioHelixNotes007", "BioHelix Chronicles (Fictional)", "science"),
    ("UCfict08OrbitalVector008", "Orbital Vector Aerospace (Fictional)", "science"),
    ("UCfict09TheoremCanvas009", "Theorem Canvas Math (Fictional)", "science"),
    ("UCfict10PolyglotHarbor10", "Polyglot Harbor (Fictional)", "education-and-learning"),
    ("UCfict11FocusFoundry0011", "Focus Foundry Academy (Fictional)", "education-and-learning"),
    ("UCfict12BootstrappedHQ12", "Bootstrapped Ledger (Fictional)", "business-and-finance"),
    ("UCfict13MacroPulseDesk13", "MacroPulse Economics (Fictional)", "business-and-finance"),
    ("UCfict14IndexCompass0014", "Index Compass Finance (Fictional)", "business-and-finance"),
    ("UCfict15SynthwaveAttic15", "Synthwave Attic Records (Fictional)", "music"),
    ("UCfict16FretboardCraft16", "Fretboard Alchemy (Fictional)", "music"),
    ("UCfict17VelvetEchoBand17", "Velvet Echo Ensemble (Fictional)", "music"),
    ("UCfict18LoFiObservatory8", "LoFi Observatory Beats (Fictional)", "music"),
    ("UCfict19PixelAnvilGame19", "PixelAnvil Interactive (Fictional)", "gaming"),
    ("UCfict20SpeedrunVault020", "ChronoRun Vault (Fictional)", "gaming"),
    ("UCfict21HexGridTactics21", "HexGrid Strategy Club (Fictional)", "gaming"),
    ("UCfict22SilverFrameLab22", "SilverFrame Essayists (Fictional)", "entertainment"),
    ("UCfict23LaughFoundry0023", "LaughFoundry Sketch Co (Fictional)", "entertainment"),
    ("UCfict24NightOwlPod00024", "NightOwl Lantern Podcast (Fictional)", "entertainment"),
    ("UCfict25AtelierBrush0025", "Atelier Ochre Studio (Fictional)", "arts-and-culture"),
    ("UCfict26ChronicleScroll6", "OldWorld Scroll History (Fictional)", "arts-and-culture"),
    ("UCfict27StoicLantern0027", "Stoic Lantern Philosophy (Fictional)", "arts-and-culture"),
    ("UCfict28CivicBriefing028", "Civic Briefing Desk (Fictional)", "news-and-politics"),
    ("UCfict29TransitCommons29", "Transit Commons Urbanism (Fictional)", "news-and-politics"),
    ("UCfict30HoopsChalkboard0", "Chalkboard Hoops Lab (Fictional)", "sports"),
    ("UCfict31ApexTrackSide031", "Apex Trackside Analysis (Fictional)", "sports"),
    ("UCfict32IronTempoGym0032", "IronTempo Conditioning (Fictional)", "health-and-fitness"),
    ("UCfict33CalmBreathLab033", "CalmBreath Longevity (Fictional)", "health-and-fitness"),
    ("UCfict34RewildCanopy0034", "Rewild Canopy Project (Fictional)", "nature-and-environment"),
    ("UCfict35SourdoughHearth5", "Hearth & Crumb Kitchen (Fictional)", "food-and-drink"),
    ("UCfict36DialedInCoffee36", "Dialed-In Espresso Bar (Fictional)", "food-and-drink"),
    ("UCfict37RailPassNomad037", "RailPass Nomad Diaries (Fictional)", "travel"),
    ("UCfict38JoineryBench0038", "Dovetail & Chisel Workshop (Fictional)", "hobbies-and-crafts"),
    ("UCfict39TorqueWrenchEV39", "kilowatt Garage Builds (Fictional)", "automotive"),
    ("UCfict40CozyDeskVlogs040", "RainyWindow Desk Vlogs (Fictional)", "vlogs-and-personal"),
]

# 60 clearly fictional videos: (video_id, title, channel_idx, duration_sec, is_music, is_short)
SYNTHETIC_VIDEOS: List[Tuple[str, str, int, int, bool, bool]] = [
    ("syn26Vid001", "Building a Sparse Mixture-of-Experts Router from Scratch", 0, 1420, False, False),
    ("syn26Vid002", "Why Context Windows Still Struggle with Long Horizon Reasoning", 0, 1180, False, False),
    ("syn26Vid003", "Designing Lock-Free Ring Buffers in Rust for Low-Latency Audio", 1, 1650, False, False),
    ("syn26Vid004", "Zero-Copy IPC Patterns on Modern Linux Kernels", 1, 1340, False, False),
    ("syn26Vid005", "Inside a 2nm Gate-All-Around Transistor Wafer Inspection", 2, 980, False, False),
    ("syn26Vid006", "Home Lab 10GbE Mini-Rack Upgrade Under 45 Watts", 3, 1120, False, False),
    ("syn26Vid007", "Kubernetes Event-Driven Autoscaling Without Cold-Start Spikes", 3, 1510, False, False),
    ("syn26Vid008", "Dissecting OAuth DPoP Token Binding in Browser Workloads", 4, 890, False, False),
    ("syn26Vid009", "How Decoherence Shapes Quantum Error Correction Codes", 5, 1740, False, False),
    ("syn26Vid010", "Visualizing Neutron Star Interior Phases", 5, 1260, False, False),
    ("syn26Vid011", "Protein Folding Landscapes Explained with Toy Lattices", 6, 1040, False, False),
    ("syn26Vid012", "Closed-Cycle Staged Combustion Turbopump Tradeoffs", 7, 1590, False, False),
    ("syn26Vid013", "Spectral Graph Theory and Laplacian Eigenmaps in 20 Minutes", 8, 1210, False, False),
    ("syn26Vid014", "Pitch Accent Minimal Pairs in Conversational Japanese", 9, 760, False, False),
    ("syn26Vid015", "Zettelkasten vs Evergreen Notes After Five Years of Daily Use", 10, 940, False, False),
    ("syn26Vid016", "How Micro-SaaS Founders Price Usage-Based Tiers", 11, 1080, False, False),
    ("syn26Vid017", "Why Sovereign Bond Yields Drive Tech Valuation Multiples", 12, 1320, False, False),
    ("syn26Vid018", "Three-Fund Boglehead Portfolio Rebalancing Tax Mechanics", 13, 870, False, False),
    ("syn26Vid019", "Neon Harbour - Midnight Overpass (Fictional Official Audio)", 14, 218, True, False),
    ("syn26Vid020", "Analog Juno Pad Layering for Sci-Fi Soundtracks", 14, 1150, False, False),
    ("syn26Vid021", "Modal Interchange Voicings on Neo-Soul Guitar", 15, 840, False, False),
    ("syn26Vid022", "Velvet Echo - Glass Observatory (Live Studio Session)", 16, 264, True, False),
    ("syn26Vid023", "Velvet Echo - Amber Streetlights (Acoustic Take)", 16, 198, True, False),
    ("syn26Vid024", "Rainy Kyoto Tramway - 2 AM Study Beats", 17, 245, True, False),
    ("syn26Vid025", "Solaris Drift - Suborbital Lounge Loop", 17, 182, True, False),
    ("syn26Vid026", "Procedural Voxel Weather Systems in Our Indie RPG Devlog #14", 18, 1190, False, False),
    ("syn26Vid027", "How Starlight Citadel Speedrunners Skipped Chapter 4 in 19 Seconds", 19, 1480, False, False),
    ("syn26Vid028", "Supply Line Logistics in Grand Strategy Board Wargames", 20, 1620, False, False),
    ("syn26Vid029", "Blocking and Deep Staging in 1970s Thriller Cinema", 21, 1390, False, False),
    ("syn26Vid030", "When Smart Appliances Hold a Condo Board Meeting", 22, 310, False, False),
    ("syn26Vid031", "NightOwl Episode 88: The Architecture of Forgotten World Fairs", 23, 3420, False, False),
    ("syn26Vid032", "Gouache Color Mixing with a Limited Zorn Palette", 24, 920, False, False),
    ("syn26Vid033", "Bronze Age Tin Trade Routes Across the Mediterranean", 25, 1890, False, False),
    ("syn26Vid034", "Epictetus and the Dichotomy of Control in Modern Work", 26, 1110, False, False),
    ("syn26Vid035", "Grid Interconnection Queues and Transmission Bottlenecks", 27, 1240, False, False),
    ("syn26Vid036", "How Dutch Signalized Intersections Prioritize Tram Headways", 28, 860, False, False),
    ("syn26Vid037", "Spain Pick-and-Roll Counters Against Drop Coverage", 29, 740, False, False),
    ("syn26Vid038", "Ground Effect Underfloor Vortex Sealing Explained", 30, 990, False, False),
    ("syn26Vid039", "Periodizing Pull-Up Volume for Tendon Resilience", 31, 780, False, False),
    ("syn26Vid040", "Zone 2 Lactate Threshold Myths and Practical Pacing", 31, 1050, False, False),
    ("syn26Vid041", "Circadian Light Exposure Timing for Shift Recovery", 32, 830, False, False),
    ("syn26Vid042", "Kelp Forest Trophic Cascades on the North Pacific Coast", 33, 1360, False, False),
    ("syn26Vid043", "High-Hydration Country Sourdough Open Crumb Schedule", 34, 1140, False, False),
    ("syn26Vid044", "Crispy Chili Crisp Hand-Pulled Noodles in 15 Minutes", 34, 620, False, False),
    ("syn26Vid045", "Burr Geometry and Particle Bimodal Distribution in Espresso", 35, 950, False, False),
    ("syn26Vid046", "Overnight Sleeper Train Across the Japanese Alps in Winter", 36, 1780, False, False),
    ("syn26Vid047", "Hand-Cut Houndstooth Dovetails in Claro Walnut", 37, 1410, False, False),
    ("syn26Vid048", "Diagnosing an 800V Inverter Pre-Charge Contactor Fault", 38, 1290, False, False),
    ("syn26Vid049", "Quiet Sunday Desk Reset and Mechanical Keyboard Lubing", 39, 1020, False, False),
    ("syn26Vid050", "3-Hour Autumn Library Ambience with Distant Thunder", 39, 2700, False, False),
    ("syn26Sht051", "60-Second Git Bisect Trick You Should Know #shorts", 1, 54, False, True),
    ("syn26Sht052", "Why Espresso Channels on the Left Side #shorts", 35, 48, False, True),
    ("syn26Sht053", "One-Handed Plane Iron Honing Micro-Bevel #shorts", 37, 58, False, True),
    ("syn26Sht054", "Quick Shoulder External Rotation Warmup #shorts", 31, 42, False, True),
    ("syn26Sht055", "F1 Brake Balance Migration in Hairpins #shorts", 30, 51, False, True),
    ("syn26Sht056", "Crispy Garlic Oil Flash Sear Technique #shorts", 34, 46, False, True),
    ("syn26Mus057", "Synthwave Attic - Orbital Dusk (Extended Mix)", 14, 285, True, False),
    ("syn26Mus058", "LoFi Observatory - Paper Lantern Rain", 17, 174, True, False),
    ("syn26Vid059", "Designing Deterministic SQLite Write-Ahead Log Checkpoints", 1, 1440, False, False),
    ("syn26Vid060", "Typography Hierarchy Rules for High-Contrast Dashboards", 24, 910, False, False),
]

# Synthetic offline duration lookup table (video_id -> seconds)
SYNTHETIC_VIDEO_DURATIONS: Dict[str, int] = {
    vid: dur for vid, _title, _cidx, dur, _music, _short in SYNTHETIC_VIDEOS
}

SYNTHETIC_VIDEO_METADATA: Dict[str, Dict[str, Any]] = {
    vid: {
        "video_id": vid,
        "title": title,
        "channel_id": SYNTHETIC_CHANNELS[cidx][0],
        "channel_name": SYNTHETIC_CHANNELS[cidx][1],
        "domain_hint": SYNTHETIC_CHANNELS[cidx][2],
        "duration_seconds": dur,
        "is_music": is_music,
        "is_short": is_short,
        "synthetic": True,
    }
    for vid, title, cidx, dur, is_music, is_short in SYNTHETIC_VIDEOS
}

_HOUR_WEIGHTS: List[Tuple[int, int]] = [
    (0, 3), (1, 1), (2, 1), (6, 1), (7, 3), (8, 5), (9, 4), (10, 4),
    (11, 5), (12, 8), (13, 6), (14, 5), (15, 5), (16, 6), (17, 9),
    (18, 14), (19, 20), (20, 26), (21, 28), (22, 22), (23, 12),
]


def _pick_hour(rng: random.Random) -> int:
    hours = [h for h, _w in _HOUR_WEIGHTS]
    weights = [w for _h, w in _HOUR_WEIGHTS]
    return rng.choices(hours, weights=weights, k=1)[0]


def generate_synthetic_records(
    seed: int = 42,
    target_events: int = 900,
) -> List[Dict[str, Any]]:
    """
    Deterministically generate ~900 Google Takeout JSON records across Jan 1..Dec 1, 2026.
    Includes all 60 fictional videos across all 40 fictional channels, a 38-day summer
    streak (Jul 5..Aug 11), evening peaks, weekend binges, rewatches, a few ads, and
    a few removed video entries.
    """
    rng = random.Random(seed)
    start_day = datetime(2026, 1, 1, tzinfo=timezone.utc)
    total_days = 335  # Jan 1 to Dec 1, 2026 inclusive

    # Video selection weights (music & favorites rewatched more often)
    video_weights: List[float] = []
    for idx, (_vid, _t, _cidx, _dur, is_music, is_short) in enumerate(SYNTHETIC_VIDEOS):
        if is_music:
            video_weights.append(3.2)
        elif is_short:
            video_weights.append(1.8)
        elif idx < 15:
            video_weights.append(2.2)
        else:
            video_weights.append(1.0)

    records: List[Dict[str, Any]] = []

    def make_watch_entry(video_idx: int, dt: datetime) -> Dict[str, Any]:
        vid, title, cidx, _dur, is_music, is_short = SYNTHETIC_VIDEOS[video_idx]
        cid, cname, _dom = SYNTHETIC_CHANNELS[cidx]
        header = "YouTube Music" if is_music else "YouTube"
        if is_short:
            url = f"https://www.youtube.com/shorts/{vid}"
        elif is_music:
            url = f"https://music.youtube.com/watch?v={vid}"
        else:
            url = f"https://www.youtube.com/watch?v={vid}"
        return {
            "header": header,
            "title": f"Watched {title}",
            "titleUrl": url,
            "subtitles": [
                {
                    "name": cname,
                    "url": f"https://www.youtube.com/channel/{cid}",
                }
            ],
            "time": dt.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
            "products": ["YouTube"],
            "activityControls": ["YouTube watch history"],
        }

    # 1. Guarantee every one of the 60 videos is watched at least once
    for v_idx in range(len(SYNTHETIC_VIDEOS)):
        d_offset = (v_idx * 5) % total_days
        day_dt = start_day + timedelta(days=d_offset)
        dt = day_dt.replace(
            hour=_pick_hour(rng),
            minute=rng.randint(0, 59),
            second=rng.randint(0, 59),
        )
        records.append(make_watch_entry(v_idx, dt))

    # 2. Guarantee a continuous 38-day summer streak (Jul 5 = day 185 to Aug 11 = day 222)
    streak_start = 185
    streak_end = 223
    for d_offset in range(streak_start, streak_end):
        day_dt = start_day + timedelta(days=d_offset)
        daily_n = rng.randint(2, 4)
        for _ in range(daily_n):
            v_idx = rng.choices(range(len(SYNTHETIC_VIDEOS)), weights=video_weights, k=1)[0]
            dt = day_dt.replace(
                hour=_pick_hour(rng),
                minute=rng.randint(0, 59),
                second=rng.randint(0, 59),
            )
            records.append(make_watch_entry(v_idx, dt))

    # 3. Fill remaining regular watch events with weekend binge weighting
    day_offsets = list(range(total_days))
    day_weights = []
    for d_offset in day_offsets:
        dt_day = start_day + timedelta(days=d_offset)
        if dt_day.weekday() in (5, 6):  # Saturday / Sunday binge
            day_weights.append(2.4)
        elif d_offset % 11 == 0:  # occasional off-days outside summer streak
            day_weights.append(0.0 if not (streak_start <= d_offset < streak_end) else 1.2)
        else:
            day_weights.append(1.0)

    valid_needed = max(0, target_events - 6 - len(records))
    for _ in range(valid_needed):
        d_offset = rng.choices(day_offsets, weights=day_weights, k=1)[0]
        day_dt = start_day + timedelta(days=d_offset)
        v_idx = rng.choices(range(len(SYNTHETIC_VIDEOS)), weights=video_weights, k=1)[0]
        dt = day_dt.replace(
            hour=_pick_hour(rng),
            minute=rng.randint(0, 59),
            second=rng.randint(0, 59),
        )
        records.append(make_watch_entry(v_idx, dt))

    # 4. Add 3 synthetic Google Ads entries and 3 removed video entries
    for i in range(3):
        ad_dt = start_day + timedelta(days=30 + i * 90, hours=20, minutes=10 + i)
        records.append(
            {
                "header": "YouTube",
                "title": f"Watched Fictional Cloud Sponsor Spot #{i + 1}",
                "titleUrl": f"https://www.youtube.com/watch?v=syn26Ads00{i + 1}",
                "details": [{"name": "From Google Ads"}],
                "time": ad_dt.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                "products": ["YouTube"],
                "activityControls": ["YouTube watch history"],
            }
        )
        rem_dt = start_day + timedelta(days=45 + i * 85, hours=21, minutes=25 + i)
        records.append(
            {
                "header": "YouTube",
                "title": "Watched a video that has been removed",
                "time": rem_dt.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                "products": ["YouTube"],
                "activityControls": ["YouTube watch history"],
            }
        )

    records.sort(key=lambda r: r["time"], reverse=True)
    return records


def records_to_html(records: List[Dict[str, Any]]) -> str:
    """Render synthetic Takeout JSON records as Takeout watch-history.html."""
    cells: List[str] = []
    for item in records:
        header = html_lib.escape(item.get("header") or "YouTube")
        raw_title = item.get("title") or ""
        title_url = item.get("titleUrl")
        subtitles = item.get("subtitles") or []
        details = item.get("details") or []
        iso_time = item.get("time") or "2026-06-01T20:00:00.000Z"
        dt = datetime.fromisoformat(iso_time.replace("Z", "+00:00"))
        date_str = dt.strftime("%b %d, %Y, %I:%M:%S %p UTC")

        if title_url:
            clean_t = raw_title[8:] if raw_title.lower().startswith("watched ") else raw_title
            body_html = f'Watched <a href="{html_lib.escape(title_url)}">{html_lib.escape(clean_t)}</a><br>'
        else:
            body_html = f"{html_lib.escape(raw_title)}<br>"

        if subtitles and isinstance(subtitles[0], dict):
            cname = html_lib.escape(subtitles[0].get("name") or "")
            curl = html_lib.escape(subtitles[0].get("url") or "")
            body_html += f'<a href="{curl}">{cname}</a><br>'

        body_html += f"{date_str}"
        if any("google ads" in (d.get("name") or "").lower() for d in details if isinstance(d, dict)):
            body_html += "<br><b>Details:</b><br>From Google Ads"

        cell = (
            '<div class="outer-cell mdl-cell mdl-cell--12-col mdl-shadow--2dp">'
            '<div class="mdl-grid">'
            f'<div class="header-cell mdl-cell mdl-cell--12-col"><p class="mdl-typography--title">{header}<br></p></div>'
            f'<div class="content-cell mdl-cell mdl-cell--6-col mdl-typography--body-1">{body_html}</div>'
            "</div></div>"
        )
        cells.append(cell)

    newline = chr(10)
    return (
        "<!DOCTYPE html><html><head><meta charset=\"utf-8\"><title>Watch History</title></head>"
        f"<body><div class=\"mdl-grid\">{newline.join(cells)}</div></body></html>"
    )


def write_synthetic_takeout(
    out_path: Path,
    seed: int = 42,
    target_events: int = 900,
    html_out: Optional[Path] = None,
) -> List[Dict[str, Any]]:
    """Generate and write synthetic watch-history.json (and optional .html)."""
    records = generate_synthetic_records(seed=seed, target_events=target_events)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if out_path.suffix.lower() == ".html":
        out_path.write_text(records_to_html(records), encoding="utf-8")
    else:
        text = json.dumps(records, indent=2, ensure_ascii=False) + chr(10)
        out_path.write_text(text, encoding="utf-8")

    if html_out is not None:
        html_out.parent.mkdir(parents=True, exist_ok=True)
        html_out.write_text(records_to_html(records), encoding="utf-8")

    return records


def main(argv: Optional[List[str]] = None) -> None:
    parser = argparse.ArgumentParser(description="Generate synthetic Google Takeout YouTube watch history.")
    parser.add_argument("--out", type=Path, default=Path("sample/watch-history.json"), help="Output JSON or HTML path")
    parser.add_argument("--html-out", type=Path, default=None, help="Optional secondary HTML output path")
    parser.add_argument("--seed", type=int, default=42, help="Deterministic RNG seed")
    parser.add_argument("--count", type=int, default=900, help="Approximate total watch entries to generate")
    args = parser.parse_args(argv)

    records = write_synthetic_takeout(
        out_path=args.out,
        seed=args.seed,
        target_events=args.count,
        html_out=args.html_out,
    )
    print(f"Generated {len(records)} synthetic Takeout entries at {args.out} (seed={args.seed}).")


if __name__ == "__main__":
    main()

