"""Expand seed domain dicts into wrapped/ontology/ontology.json."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from wrapped.ontology.seed.group1_tech_science import DOMAINS_GROUP_1
from wrapped.ontology.seed.group2_media_arts import DOMAINS_GROUP_2
from wrapped.ontology.seed.group3_news_sports_health import DOMAINS_GROUP_3
from wrapped.ontology.seed.group4_food_travel_home_auto import DOMAINS_GROUP_4
from wrapped.ontology.seed.group5_pets_hobbies_family_vlogs import DOMAINS_GROUP_5

ONTOLOGY_VERSION = "1.0.0"

FACETS: List[Dict[str, Any]] = [
    {
        "id": "person",
        "label": "Person",
        "aliases": ["Person/", "People"],
        "description": "An individual person mentioned or featured in the video.",
    },
    {
        "id": "organization",
        "label": "Organization",
        "aliases": ["Organization/", "Company", "Company/"],
        "description": "A company, institution, team, band, or non-profit organization.",
    },
    {
        "id": "place",
        "label": "Place",
        "aliases": ["Location", "Location/", "Place/"],
        "description": "A geographic city, country, landmark, or region.",
    },
    {
        "id": "creator",
        "label": "Creator",
        "aliases": ["Channel", "Channel/", "Creator/"],
        "description": "A YouTube channel or content creator.",
    },
    {
        "id": "product",
        "label": "Product",
        "aliases": ["Product/", "Tool", "Software"],
        "description": "A hardware device, software tool, or consumer product.",
    },
    {
        "id": "event",
        "label": "Event",
        "aliases": ["Event/", "Conference", "Tournament"],
        "description": "A conference, tournament, historical event, or live gathering.",
    },
    {
        "id": "work",
        "label": "Work",
        "aliases": ["Work/", "Film", "Book", "Game", "Album"],
        "description": "A creative work such as a film, book, video game, show, or album.",
    },
]

FORMATS: List[str] = [
    "Tutorial",
    "Review",
    "Reaction",
    "Podcast",
    "Interview",
    "Documentary",
    "Music Video",
    "Live Stream",
    "News Report",
    "Vlog",
    "Short",
    "Compilation",
    "Lecture",
    "Unboxing",
]


def slugify(text: str) -> str:
    """Convert label text into a clean kebab-case slug."""
    cleaned = text.lower().replace("&", " and ")
    cleaned = re.sub(r"[^a-z0-9]+", "-", cleaned)
    return cleaned.strip("-")


def build_nodes() -> List[Dict[str, Any]]:
    """Expand all 5 seed domain groups into flat ontology node records."""
    all_groups = {}
    for grp in (
        DOMAINS_GROUP_1,
        DOMAINS_GROUP_2,
        DOMAINS_GROUP_3,
        DOMAINS_GROUP_4,
        DOMAINS_GROUP_5,
    ):
        all_groups.update(grp)

    nodes: List[Dict[str, Any]] = []

    def walk(
        label: str,
        spec: Dict[str, Any],
        level: int,
        parent_id: Optional[str],
    ) -> None:
        own_slug = spec.get("_id_slug") or slugify(label)
        node_id = f"{parent_id}/{own_slug}" if parent_id else own_slug
        aliases = list(dict.fromkeys(spec.get("_aliases", [])))
        description = spec.get("_description", f"{label} videos and topics.")

        node: Dict[str, Any] = {
            "id": node_id,
            "label": label,
            "level": level,
            "parent": parent_id,
            "aliases": aliases,
            "description": description,
            "status": spec.get("_status", "active"),
            "added_in": spec.get("_added_in", ONTOLOGY_VERSION),
        }
        nodes.append(node)

        children: Dict[str, Any] = spec.get("children", {})
        for child_label, child_spec in children.items():
            walk(child_label, child_spec or {}, level + 1, node_id)

    for domain_label, domain_spec in all_groups.items():
        walk(domain_label, domain_spec, level=1, parent_id=None)

    return nodes


def build_ontology_dict() -> Dict[str, Any]:
    """Build full ontology payload."""
    nodes = build_nodes()
    return {
        "version": ONTOLOGY_VERSION,
        "facets": FACETS,
        "formats": FORMATS,
        "nodes": nodes,
    }

def main() -> None:
    out_path = Path(__file__).resolve().parent / "ontology.json"
    data = build_ontology_dict()
    text = json.dumps(data, indent=2, ensure_ascii=False) + chr(10)
    out_path.write_text(text, encoding="utf-8")
    nodes = data["nodes"]
    d_count = sum(1 for n in nodes if n["level"] == 1)
    c_count = sum(1 for n in nodes if n["level"] == 2)
    t_count = sum(1 for n in nodes if n["level"] == 3)
    print(f"Wrote {out_path}: {d_count} domains, {c_count} categories, {t_count} topics ({len(nodes)} total nodes).")


if __name__ == "__main__":
    main()
