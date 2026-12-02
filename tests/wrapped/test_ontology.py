"""Unit tests for wrapped.ontology."""

from __future__ import annotations

import pytest
from taxonomy import TAXONOMY_FLAT
import wrapped.ontology as ont


def test_ontology_loads_and_counts() -> None:
    o = ont.load_ontology(reload=True)
    assert o.version == "1.0.0"

    domains = [n for n in o.nodes if n.level == 1]
    categories = [n for n in o.nodes if n.level == 2]
    topics = [n for n in o.nodes if n.level == 3]

    assert len(domains) >= 20
    assert len(categories) >= 120
    assert len(topics) >= 300

    facet_ids = {f.id for f in o.facets}
    assert {"person", "organization", "place", "creator", "product", "event", "work"} <= facet_ids
    assert "Tutorial" in o.formats
    assert "Short" in o.formats
    assert "Unboxing" in o.formats


def test_all_old_taxonomy_tags_resolve() -> None:
    o = ont.load_ontology()
    missing = [tag for tag in TAXONOMY_FLAT if o.resolve(tag) is None]
    assert missing == [], f"Unmapped taxonomy.py tags: {missing}"


def test_resolve_path_and_expansion() -> None:
    o = ont.load_ontology()
    ml = o.resolve("Technology/ArtificialIntelligence/MachineLearning")
    assert ml is not None
    assert ml.id == "technology/ai/machine-learning"
    assert ml.level == 3

    anc = o.path(ml.id)
    assert [a.id for a in anc] == [
        "technology",
        "technology/ai",
        "technology/ai/machine-learning",
    ]

    expanded = o.expand_with_ancestors(["Machine Learning", "Arts/Music/MusicTheory"])
    assert "technology" in expanded
    assert "technology/ai" in expanded
    assert "technology/ai/machine-learning" in expanded
    assert "music" in expanded
    assert "music/music-theory" in expanded


def test_overlay_merge_and_proposal_validation() -> None:
    o = ont.load_ontology()
    prop = o.validate_proposal(
        parent_id="technology/ai",
        label="Mechanistic Interpretability",
        confidence=0.92,
        description="Understanding internal circuits of neural networks.",
    )
    assert prop.id == "technology/ai/mechanistic-interpretability"
    assert prop.level == 3
    assert prop.parent == "technology/ai"
    assert prop.status == "pending"
    assert prop.auto_accepted is False

    # With auto_accept_threshold
    auto_prop = o.validate_proposal(
        parent_id="technology/ai",
        label="Sparse Autoencoders",
        confidence=0.95,
        auto_accept_threshold=0.9,
    )
    assert auto_prop.auto_accepted is True
    assert auto_prop.status == "approved"

    # Merge overlay node and resolve it
    merged = o.merge_overlay([prop.model_dump()])
    resolved = merged.resolve("Mechanistic Interpretability")
    assert resolved is not None
    assert resolved.id == "technology/ai/mechanistic-interpretability"
    assert [a.id for a in merged.path(resolved.id)] == [
        "technology",
        "technology/ai",
        "technology/ai/mechanistic-interpretability",
    ]


def test_proposal_validation_rejects_bad_parent_and_duplicates() -> None:
    o = ont.load_ontology()

    # Non-existent parent
    with pytest.raises(ValueError, match="does not exist"):
        o.validate_proposal(parent_id="technology/non-existent-cat", label="Quantum Compilers", confidence=0.8)

    # Level-1 domain instead of level-2 category
    with pytest.raises(ValueError, match="level 2 category"):
        o.validate_proposal(parent_id="technology", label="Quantum Compilers", confidence=0.8)

    # Level-3 topic instead of level-2 category
    with pytest.raises(ValueError, match="level 2 category"):
        o.validate_proposal(
            parent_id="technology/ai/machine-learning",
            label="Sub ML Topic",
            confidence=0.8,
        )

    # Duplicate of existing label / alias
    with pytest.raises(ValueError, match="already exists"):
        o.validate_proposal(
            parent_id="technology/ai",
            label="Machine Learning",
            confidence=0.9,
        )

    with pytest.raises(ValueError, match="already exists"):
        o.validate_proposal(
            parent_id="technology/ai",
            label="GenAI",
            confidence=0.9,
        )


def test_ontology_validation_errors() -> None:
    # Duplicate ID
    with pytest.raises(ValueError, match="Duplicate"):
        ont.Ontology(
            version="1.0.0",
            nodes=[
                {"id": "tech", "label": "Tech", "level": 1, "parent": None},
                {"id": "tech", "label": "Tech Dup", "level": 1, "parent": None},
            ],
        )

    # Missing parent
    with pytest.raises(ValueError, match="does not exist"):
        ont.Ontology(
            version="1.0.0",
            nodes=[
                {"id": "tech/ai", "label": "AI", "level": 2, "parent": "tech"},
            ],
        )

    # Level inconsistency
    with pytest.raises(ValueError, match="Inconsistent level"):
        ont.Ontology(
            version="1.0.0",
            nodes=[
                {"id": "tech", "label": "Tech", "level": 1, "parent": None},
                {"id": "tech/ai", "label": "AI", "level": 3, "parent": "tech"},
            ],
        )


def test_entity_normalization_and_compact_hint() -> None:
    entities = ont.normalize_entities(
        {
            "Person/": ["  ada lovelace ", "Ada Lovelace", "ALAN TURING"],
            "Organization": ["openai", "OpenAI"],
        }
    )
    assert entities["person"] == ["Ada Lovelace", "ALAN TURING"]
    assert entities["organization"] == ["Openai"]

    hint = ont.compact_hint()
    assert "technology (Technology)" in hint
    assert "technology/ai" in hint
