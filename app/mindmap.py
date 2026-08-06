import json
import logging
import re
from datetime import UTC, datetime

from app.chromadb import chroma_db
from app.config import settings
from app.errors import MindmapError
from app.llm import gemini_client
from app.store import store

logger = logging.getLogger(__name__)

GENERATE_PROMPT = """You are building a concept mindmap from a document's content.
Read the document text below and extract the key topics, concepts, and how they relate.

Return ONLY valid JSON (no markdown fences, no commentary) in this exact shape:
{{"nodes": [{{"label": "short concept name", "type": "topic|concept|fact"}}], \
"edges": [{{"source": "label of source node", "target": "label of target node", "relation": "short relation phrase"}}]}}

Rules:
- 8 to 20 nodes.
- Every edge's source/target must exactly match a node label.
- Keep labels short (1-5 words).

Document text:
{text}
"""

MERGE_PROMPT = """You are growing an existing concept mindmap based on a new question-and-answer exchange
about the same document. Only extract concepts that are NEW — not already in the existing node list.

Existing node labels:
{existing_labels}

New question: {query}
New answer: {answer}

Return ONLY valid JSON (no markdown fences, no commentary) in this exact shape:
{{"nodes": [{{"label": "short concept name", "type": "concept|fact"}}], \
"edges": [{{"source": "label of source node (existing or new)", "target": "label of target node (existing or new)", \
"relation": "short relation phrase"}}]}}

Rules:
- At most {max_nodes} new nodes. Return {{"nodes": [], "edges": []}} if nothing new was discussed.
- Every edge's source/target must exactly match either an existing node label or a new node label above.
"""

REPAIR_PROMPT = """The following text was supposed to be valid JSON but failed to parse with error: {error}

Text:
{text}

Return ONLY the corrected, valid JSON — no markdown fences, no commentary.
"""


def _slugify(label: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", label.strip().lower()).strip("-")
    return slug or "node"


def _strip_fences(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    return text.strip()


class MindmapService:
    """Generates and grows a per-collection concept mindmap, persisted in sqlite."""

    def __init__(self, collection_name: str):
        self.collection_name = collection_name

    def _extract_graph_json(self, prompt: str) -> dict:
        raw = gemini_client.generate(prompt, temperature=settings.MINDMAP_GRAPH_TEMPERATURE)
        try:
            return json.loads(_strip_fences(raw))
        except json.JSONDecodeError as e:
            logger.warning(f"Mindmap JSON parse failed, retrying with repair prompt: {e}")
            repaired = gemini_client.generate(
                REPAIR_PROMPT.format(error=str(e), text=raw), temperature=settings.MINDMAP_GRAPH_TEMPERATURE
            )
            try:
                return json.loads(_strip_fences(repaired))
            except json.JSONDecodeError as e2:
                raise MindmapError(f"Failed to parse mindmap JSON from Gemini: {e2}") from e2

    def _existing_nodes(self) -> dict[str, str]:
        """label_normalized -> node_id for all persisted nodes in this collection."""
        rows = store.query(
            "SELECT node_id, label_normalized FROM mindmap_nodes WHERE collection_name = ?",
            (self.collection_name,),
        )
        return {row["label_normalized"]: row["node_id"] for row in rows}

    def _persist(self, nodes: list[dict], edges: list[dict], source: str) -> tuple[list[dict], list[dict]]:
        """Insert only nodes/edges not already present (by normalized label). Returns what was actually inserted."""
        existing = self._existing_nodes()
        now = datetime.now(UTC).isoformat()

        label_to_id: dict[str, str] = dict(existing)
        inserted_nodes = []

        for node in nodes:
            label = node.get("label", "").strip()
            if not label:
                continue
            normalized = label.lower()
            if normalized in label_to_id:
                continue
            node_id = _slugify(label)
            suffix = 1
            existing_ids = set(label_to_id.values())
            while node_id in existing_ids:
                suffix += 1
                node_id = f"{_slugify(label)}-{suffix}"

            store.execute(
                "INSERT OR IGNORE INTO mindmap_nodes "
                "(node_id, collection_name, label, label_normalized, type, source, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (node_id, self.collection_name, label, normalized, node.get("type", "concept"), source, now),
            )
            label_to_id[normalized] = node_id
            node_type = node.get("type", "concept")
            inserted_nodes.append({"id": node_id, "label": label, "type": node_type, "source": source})

        inserted_edges = []
        for edge in edges:
            src_label = edge.get("source", "").strip().lower()
            tgt_label = edge.get("target", "").strip().lower()
            src_id = label_to_id.get(src_label)
            tgt_id = label_to_id.get(tgt_label)
            if not src_id or not tgt_id or src_id == tgt_id:
                continue
            store.execute(
                "INSERT OR IGNORE INTO mindmap_edges "
                "(collection_name, source_node_id, target_node_id, relation, created_at) VALUES (?, ?, ?, ?, ?)",
                (self.collection_name, src_id, tgt_id, edge.get("relation", "relates to"), now),
            )
            inserted_edges.append({"source": src_id, "target": tgt_id, "relation": edge.get("relation", "relates to")})

        return inserted_nodes, inserted_edges

    def generate_from_document(self) -> dict:
        text = chroma_db.sample_text(self.collection_name)
        if not text:
            raise MindmapError(f"No document text found for collection '{self.collection_name}'")
        graph = self._extract_graph_json(GENERATE_PROMPT.format(text=text))
        self._persist(graph.get("nodes", []), graph.get("edges", []), source="document")
        return self.get_graph()

    def merge_from_qa(self, query: str, answer: str) -> dict:
        existing = self._existing_nodes()
        existing_labels = ", ".join(sorted(set(existing) - {""})) or "(none yet)"
        graph = self._extract_graph_json(
            MERGE_PROMPT.format(
                existing_labels=existing_labels,
                query=query,
                answer=answer,
                max_nodes=settings.MINDMAP_MAX_NODES_PER_MERGE,
            )
        )
        new_nodes, new_edges = self._persist(
            graph.get("nodes", [])[: settings.MINDMAP_MAX_NODES_PER_MERGE], graph.get("edges", []), source="chat"
        )
        return {"new_nodes": new_nodes, "new_edges": new_edges}

    def get_graph(self) -> dict:
        node_rows = store.query(
            "SELECT node_id, label, type, source FROM mindmap_nodes WHERE collection_name = ?",
            (self.collection_name,),
        )
        edge_rows = store.query(
            "SELECT source_node_id, target_node_id, relation FROM mindmap_edges WHERE collection_name = ?",
            (self.collection_name,),
        )
        nodes = [
            {"id": row["node_id"], "label": row["label"], "type": row["type"], "source": row["source"]}
            for row in node_rows
        ]
        edges = [
            {"source": row["source_node_id"], "target": row["target_node_id"], "relation": row["relation"]}
            for row in edge_rows
        ]
        return {"nodes": nodes, "edges": edges}

    def has_graph(self) -> bool:
        row = store.query_one(
            "SELECT 1 FROM mindmap_nodes WHERE collection_name = ? LIMIT 1", (self.collection_name,)
        )
        return row is not None
