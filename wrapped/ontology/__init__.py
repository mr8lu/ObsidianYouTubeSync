"""Ontology loader, validator, tag resolver, overlay merger, and proposal validator."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Union
from pydantic import BaseModel, Field

DEFAULT_ONTOLOGY_PATH = Path(__file__).resolve().parent / "ontology.json"


def slugify(text: str) -> str:
    """Convert raw text to a kebab-case slug."""
    cleaned = text.lower().replace("&", " and ")
    cleaned = re.sub(r"[^a-z0-9]+", "-", cleaned)
    return cleaned.strip("-")


def _norm_key(text: str) -> str:
    """Collapse string to lowercase alphanumeric characters for fuzzy matching."""
    return re.sub(r"[^a-z0-9]+", "", text.lower())


def _norm_path_key(text: str) -> str:
    """Normalize slash-separated path by collapsing each segment to lowercase alphanumeric."""
    segs = [_norm_key(s) for s in text.split("/") if _norm_key(s)]
    return "/".join(segs)


class OntologyNode(BaseModel):
    id: str
    label: str
    level: int
    parent: Optional[str] = None
    aliases: List[str] = Field(default_factory=list)
    description: str = ""
    status: str = "active"
    added_in: str = "1.0.0"


class FacetDef(BaseModel):
    id: str
    label: str
    aliases: List[str] = Field(default_factory=list)
    description: str = ""


class ProposalRecord(BaseModel):
    id: str
    label: str
    parent: str
    level: int = 3
    confidence: float
    description: str = ""
    aliases: List[str] = Field(default_factory=list)
    status: str = "pending"
    auto_accepted: bool = False


class Ontology:
    """In-memory validated universal ontology with alias resolution and overlay support."""

    def __init__(
        self,
        version: str,
        nodes: Sequence[Union[OntologyNode, Dict[str, Any]]],
        facets: Sequence[Union[FacetDef, Dict[str, Any]]] = (),
        formats: Sequence[str] = (),
    ) -> None:
        self.version = version
        self.facets: List[FacetDef] = [
            f if isinstance(f, FacetDef) else FacetDef.model_validate(f) for f in facets
        ]
        self.formats: List[str] = list(formats)
        self._nodes: Dict[str, OntologyNode] = {}
        self._children: Dict[Optional[str], List[OntologyNode]] = {None: []}
        self._lookup: Dict[str, str] = {}
        self._path_lookup: Dict[str, str] = {}

        parsed_nodes: List[OntologyNode] = [
            n if isinstance(n, OntologyNode) else OntologyNode.model_validate(n)
            for n in nodes
        ]
        self._validate_and_index(parsed_nodes)

    def _validate_and_index(self, parsed_nodes: List[OntologyNode]) -> None:
        seen_ids: Set[str] = set()
        for node in parsed_nodes:
            if not node.id or not node.label:
                raise ValueError(f"Node missing id or label: {node}")
            if node.id in seen_ids:
                raise ValueError(f"Duplicate ontology node id: {node.id}")
            if node.level not in (1, 2, 3):
                raise ValueError(f"Invalid level {node.level} for node {node.id}")
            if node.status not in ("active", "deprecated"):
                raise ValueError(f"Invalid status {node.status} for node {node.id}")
            seen_ids.add(node.id)
            self._nodes[node.id] = node
            self._children.setdefault(node.id, [])

        for node in parsed_nodes:
            if node.level == 1:
                if node.parent is not None:
                    raise ValueError(f"Level 1 domain {node.id} cannot have parent {node.parent}")
            else:
                if not node.parent or node.parent not in self._nodes:
                    raise ValueError(f"Parent '{node.parent}' for node '{node.id}' does not exist")
                parent_node = self._nodes[node.parent]
                if parent_node.level != node.level - 1:
                    raise ValueError(
                        f"Inconsistent level for {node.id} (level {node.level}) under {parent_node.id} (level {parent_node.level})"
                    )
            self._children.setdefault(node.parent, []).append(node)

        for node in parsed_nodes:
            self._index_node(node)

    def _index_node(self, node: OntologyNode) -> None:
        node_id_lower = node.id.lower()
        self._lookup[node_id_lower] = node.id
        self._path_lookup[_norm_path_key(node.id)] = node.id

        ancestors = self.path(node.id)
        label_path = "/".join(a.label for a in ancestors)
        self._path_lookup[_norm_path_key(label_path)] = node.id

        # Direct label and collapsed key (prefer higher level if collision)
        for token in (node.label, node.id.split("/")[-1]):
            k_low = token.lower()
            k_norm = _norm_key(token)
            if k_low not in self._lookup:
                self._lookup[k_low] = node.id
            if k_norm and k_norm not in self._lookup:
                self._lookup[k_norm] = node.id

        for alias in node.aliases:
            a_low = alias.lower().strip()
            if not a_low:
                continue
            self._lookup[a_low] = node.id
            if "/" in alias:
                self._path_lookup[_norm_path_key(alias)] = node.id
                leaf_norm = _norm_key(alias.split("/")[-1])
                if leaf_norm and leaf_norm not in self._lookup:
                    self._lookup[leaf_norm] = node.id
            else:
                a_norm = _norm_key(alias)
                if a_norm:
                    self._lookup[a_norm] = node.id

    @property
    def nodes(self) -> List[OntologyNode]:
        return list(self._nodes.values())

    def get_node(self, node_id: str) -> Optional[OntologyNode]:
        return self._nodes.get(node_id)

    def children(self, parent_id: Optional[str] = None) -> List[OntologyNode]:
        return list(self._children.get(parent_id, []))

    def path(self, node_id: str) -> List[OntologyNode]:
        """Return ancestors from root domain down to and including node_id."""
        node = self._nodes.get(node_id)
        if not node:
            raise KeyError(f"Unknown ontology node id: {node_id}")
        chain: List[OntologyNode] = []
        curr: Optional[OntologyNode] = node
        while curr is not None:
            chain.append(curr)
            curr = self._nodes.get(curr.parent) if curr.parent else None
        chain.reverse()
        return chain

    def resolve(self, candidate: str) -> Optional[OntologyNode]:
        """Resolve an id, label, CamelCase tag, or alias to an OntologyNode."""
        if not candidate or not candidate.strip():
            return None
        cleaned = candidate.strip().strip("#")
        if cleaned in self._nodes:
            return self._nodes[cleaned]

        low = cleaned.lower()
        if low in self._lookup:
            return self._nodes[self._lookup[low]]

        if "/" in cleaned:
            p_key = _norm_path_key(cleaned)
            if p_key in self._path_lookup:
                return self._nodes[self._path_lookup[p_key]]
            leaf = cleaned.split("/")[-1]
            leaf_norm = _norm_key(leaf)
            if leaf_norm in self._lookup:
                return self._nodes[self._lookup[leaf_norm]]

        norm = _norm_key(cleaned)
        if norm in self._lookup:
            return self._nodes[self._lookup[norm]]

        slug_cand = "/".join(slugify(seg) for seg in cleaned.split("/") if seg.strip())
        if slug_cand in self._nodes:
            return self._nodes[slug_cand]
        if slug_cand.lower() in self._lookup:
            return self._nodes[self._lookup[slug_cand.lower()]]

        return None

    def expand_with_ancestors(self, ids_or_labels: Iterable[str]) -> List[str]:
        """Resolve and expand a collection of node ids/labels/aliases with all ancestor ids."""
        expanded: Set[str] = set()
        for item in ids_or_labels:
            node = self.resolve(item)
            if node is not None:
                for anc in self.path(node.id):
                    expanded.add(anc.id)
        return sorted(expanded, key=lambda nid: (self._nodes[nid].level, nid))

    def compact_hint(self, include_topics: bool = False) -> str:
        """Return a compact string of domains and categories (and optionally topics) for prompts."""
        lines: List[str] = []
        for dom in self.children(None):
            if dom.status != "active":
                continue
            cats = [c for c in self.children(dom.id) if c.status == "active"]
            if not include_topics:
                cat_part = ", ".join(f"{c.id} ({c.label})" for c in cats)
                lines.append(f"{dom.id} ({dom.label}): {cat_part}")
            else:
                cat_chunks = []
                for c in cats:
                    tops = [t.id.split("/")[-1] for t in self.children(c.id) if t.status == "active"]
                    cat_chunks.append(f"{c.id}[{','.join(tops)}]")
                lines.append(f"{dom.id}: " + "; ".join(cat_chunks))
        return chr(10).join(lines)

    def merge_overlay(
        self, extra_rows: Sequence[Union[OntologyNode, ProposalRecord, Dict[str, Any]]]
    ) -> "Ontology":
        """Return a new Ontology instance combining base nodes with DB overlay rows."""
        combined: Dict[str, OntologyNode] = {n.id: n.model_copy(deep=True) for n in self.nodes}
        for row in extra_rows:
            if isinstance(row, OntologyNode):
                node = row.model_copy(deep=True)
            elif isinstance(row, ProposalRecord):
                node = OntologyNode(
                    id=row.id,
                    label=row.label,
                    level=row.level,
                    parent=row.parent,
                    aliases=list(row.aliases),
                    description=row.description,
                    status="active",
                    added_in=self.version,
                )
            else:
                raw_dict = dict(row)
                if raw_dict.get("status") not in ("active", "deprecated"):
                    raw_dict["status"] = "active"
                node = OntologyNode.model_validate(raw_dict)
            if node.status not in ("active", "deprecated"):
                node.status = "active"
            combined[node.id] = node
        ordered = sorted(combined.values(), key=lambda n: (n.level, n.id))
        return Ontology(
            version=self.version,
            nodes=ordered,
            facets=self.facets,
            formats=self.formats,
        )

    def validate_proposal(
        self,
        parent_id: str,
        label: str,
        confidence: float = 0.0,
        description: str = "",
        aliases: Optional[List[str]] = None,
        auto_accept_threshold: Optional[float] = None,
    ) -> ProposalRecord:
        """Validate a Gemini topic proposal under an existing level-2 category."""
        parent = self.get_node(parent_id) or self.resolve(parent_id)
        if parent is None:
            raise ValueError(f"Proposal parent '{parent_id}' does not exist in ontology")
        if parent.level != 2:
            raise ValueError(
                f"Proposal parent '{parent.id}' must be a level 2 category (got level {parent.level})"
            )

        clean_label = (label or "").strip()
        if not clean_label:
            raise ValueError("Proposal label cannot be empty")
        slug = slugify(clean_label)
        if not slug:
            raise ValueError(f"Proposal label '{label}' cannot be slugified")

        if not (0.0 <= float(confidence) <= 1.0):
            raise ValueError(f"Confidence must be between 0 and 1, got {confidence}")

        proposed_id = f"{parent.id}/{slug}"
        if self.get_node(proposed_id) is not None or self.resolve(clean_label) is not None:
            raise ValueError(f"Proposal '{clean_label}' ({proposed_id}) already exists in ontology")

        auto_accepted = (
            auto_accept_threshold is not None and float(confidence) >= float(auto_accept_threshold)
        )
        return ProposalRecord(
            id=proposed_id,
            label=clean_label,
            parent=parent.id,
            level=3,
            confidence=float(confidence),
            description=description.strip(),
            aliases=list(aliases or []),
            status="approved" if auto_accepted else "pending",
            auto_accepted=auto_accepted,
        )


def normalize_entity_value(value: str) -> str:
    """Normalize a free-text entity facet value (trim, collapse whitespace, smart title-case)."""
    cleaned = re.sub(r"\s+", " ", (value or "").strip())
    if not cleaned:
        return ""
    if cleaned.islower():
        return cleaned.title()
    return cleaned


def normalize_entities(raw_entities: Dict[str, Iterable[str]]) -> Dict[str, List[str]]:
    """Normalize and deduplicate a mapping of facet_id -> entity strings."""
    out: Dict[str, List[str]] = {}
    for facet, values in (raw_entities or {}).items():
        f_key = facet.strip().lower().rstrip("/")
        seen: Set[str] = set()
        items: List[str] = []
        for val in values:
            norm = normalize_entity_value(val)
            if not norm or norm.lower() in seen:
                continue
            seen.add(norm.lower())
            items.append(norm)
        if items:
            out[f_key] = items
    return out


_DEFAULT_CACHE: Optional[Ontology] = None


def load_ontology(
    path: Optional[Union[str, Path]] = None,
    extra_nodes: Optional[Sequence[Union[OntologyNode, Dict[str, Any]]]] = None,
    reload: bool = False,
) -> Ontology:
    """Load and validate ontology JSON from disk, optionally merging DB overlay rows."""
    global _DEFAULT_CACHE
    target = Path(path) if path is not None else DEFAULT_ONTOLOGY_PATH

    if path is None and not reload and _DEFAULT_CACHE is not None:
        base = _DEFAULT_CACHE
    else:
        raw = json.loads(target.read_text(encoding="utf-8"))
        base = Ontology(
            version=raw.get("version", "1.0.0"),
            nodes=raw.get("nodes", []),
            facets=raw.get("facets", []),
            formats=raw.get("formats", []),
        )
        if path is None:
            _DEFAULT_CACHE = base

    if extra_nodes:
        return base.merge_overlay(extra_nodes)
    return base


def get_node(node_id: str) -> Optional[OntologyNode]:
    return load_ontology().get_node(node_id)


def children(parent_id: Optional[str] = None) -> List[OntologyNode]:
    return load_ontology().children(parent_id)


def path(node_id: str) -> List[OntologyNode]:
    return load_ontology().path(node_id)


def resolve(label_or_id_or_alias: str) -> Optional[OntologyNode]:
    return load_ontology().resolve(label_or_id_or_alias)


def expand_with_ancestors(ids: Iterable[str]) -> List[str]:
    return load_ontology().expand_with_ancestors(ids)


def compact_hint(include_topics: bool = False) -> str:
    return load_ontology().compact_hint(include_topics=include_topics)


def merge_overlay(extra_rows: Sequence[Union[OntologyNode, Dict[str, Any]]]) -> Ontology:
    return load_ontology().merge_overlay(extra_rows)


def validate_proposal(
    parent_id: str,
    label: str,
    confidence: float = 0.0,
    description: str = "",
    aliases: Optional[List[str]] = None,
    auto_accept_threshold: Optional[float] = None,
) -> ProposalRecord:
    return load_ontology().validate_proposal(
        parent_id=parent_id,
        label=label,
        confidence=confidence,
        description=description,
        aliases=aliases,
        auto_accept_threshold=auto_accept_threshold,
    )
