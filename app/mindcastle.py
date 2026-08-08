import json
import logging
import re
from datetime import UTC, date, datetime, timedelta

from app.chromadb import chroma_db
from app.config import settings
from app.errors import MindCastleError, NotFoundError
from app.llm import gemini_client
from app.store import store

logger = logging.getLogger(__name__)

PALACE_PROMPT = """You are building a memory palace (method of loci) from a document's content, to help
someone memorize its key facts.

Invent {rooms_count} distinct, memorable rooms. In each room, place 2-4 loci (specific spots: "by the window",
"on the bookshelf") and attach one concrete fact from the document to each locus, plus a vivid, memorable
image association that helps recall that fact.

Return ONLY valid JSON (no markdown fences, no commentary) in this exact shape:
{{"rooms": [{{"name": "room name", "description": "one sentence describing the room", \
"loci": [{{"label": "specific spot in the room", "fact": "the fact to remember", \
"image_association": "a vivid, memorable image tying the spot to the fact"}}]}}]}}

Document text:
{text}
"""

SCAN_PROMPT = """You are extending an existing memory palace (method of loci) with facts from a newly-added
document. The palace already has these rooms:

{rooms_context}

Read the new document text below and extract distinct, concrete facts worth memorizing. For EACH fact, decide
whether it clearly belongs in one of the existing rooms above (by topic/theme) or whether none of the existing
rooms fit.

Return ONLY valid JSON (no markdown fences, no commentary) in this exact shape:
{{"items": [{{"label": "specific spot for this fact", "fact": "the fact to remember", \
"image_association": "a vivid, memorable image tying the spot to the fact", \
"room_id": "id of an existing room from the list above, or null if none fit", \
"suggested_room_name": "a short new room name — only used if room_id is null", \
"suggested_room_description": "one sentence describing the suggested room — only used if room_id is null"}}]}}

Rules:
- Prefer placing a fact into an existing room whenever it plausibly fits that room's theme.
- Only set room_id to null when a fact truly doesn't fit any existing room.
- Extract at most {max_items} facts.

New document text:
{text}
"""

REPAIR_PROMPT = """The following text was supposed to be valid JSON but failed to parse with error: {error}

Text:
{text}

Return ONLY the corrected, valid JSON — no markdown fences, no commentary.
"""


def _strip_fences(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    return text.strip()


def _slugify(label: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", label.strip().lower()).strip("-")
    return slug or "item"


def _sm2_update(ease_factor: float, interval_days: int, repetitions: int, quality: int) -> tuple[float, int, int, str]:
    """Classic SM-2 algorithm. quality: 0-5 (0-2 = fail, 3-5 = pass)."""
    if quality < 3:
        repetitions = 0
        interval_days = 1
    else:
        if repetitions == 0:
            interval_days = 1
        elif repetitions == 1:
            interval_days = 6
        else:
            interval_days = round(interval_days * ease_factor)
        repetitions += 1

    ease_factor = ease_factor + (0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02))
    ease_factor = max(settings.SM2_MIN_EASE_FACTOR, ease_factor)

    due_date = (date.today() + timedelta(days=interval_days)).isoformat()
    return ease_factor, interval_days, repetitions, due_date


class MindCastleService:
    """Generates a memory-palace narrative and its derived spaced-repetition flashcards."""

    def __init__(self, collection_name: str):
        self.collection_name = collection_name

    def _extract_palace_json(self, prompt: str) -> dict:
        raw = gemini_client.generate(prompt, temperature=settings.MINDMAP_GRAPH_TEMPERATURE)
        try:
            return json.loads(_strip_fences(raw))
        except json.JSONDecodeError as e:
            logger.warning(f"Mind castle JSON parse failed, retrying with repair prompt: {e}")
            repaired = gemini_client.generate(
                REPAIR_PROMPT.format(error=str(e), text=raw), temperature=settings.MINDMAP_GRAPH_TEMPERATURE
            )
            try:
                return json.loads(_strip_fences(repaired))
            except json.JSONDecodeError as e2:
                raise MindCastleError(f"Failed to parse mind castle JSON from Gemini: {e2}") from e2

    def generate_palace(self) -> dict:
        text = chroma_db.sample_text(self.collection_name)
        if not text:
            raise MindCastleError(f"No document text found for collection '{self.collection_name}'")

        raw = self._extract_palace_json(PALACE_PROMPT.format(rooms_count=settings.MINDCASTLE_ROOMS_COUNT, text=text))
        rooms = self._normalize_rooms(raw.get("rooms", []))
        if not rooms:
            raise MindCastleError("Gemini returned no rooms for the mind castle")

        now = datetime.now(UTC).isoformat()
        store.execute("DELETE FROM mindcastle_loci WHERE collection_name = ?", (self.collection_name,))
        store.execute("DELETE FROM mindcastle_rooms WHERE collection_name = ?", (self.collection_name,))

        for room in rooms:
            store.execute(
                "INSERT INTO mindcastle_rooms (room_id, collection_name, name, description, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (room["room_id"], self.collection_name, room["name"], room["description"], now),
            )
            for locus in room["loci"]:
                store.execute(
                    "INSERT INTO mindcastle_loci (locus_id, collection_name, room_id, label, label_normalized, "
                    "fact, image_association, source, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, 'document', ?)",
                    (
                        locus["locus_id"],
                        self.collection_name,
                        room["room_id"],
                        locus["label"],
                        locus["label"].strip().lower(),
                        locus["fact"],
                        locus["image_association"],
                        now,
                    ),
                )

        self._generate_flashcards(rooms)
        return {"collection": self.collection_name, "rooms": rooms, "generated_at": now}

    def _normalize_rooms(self, raw_rooms: list[dict]) -> list[dict]:
        rooms = []
        used_room_ids = set()
        for room in raw_rooms:
            name = room.get("name", "").strip()
            if not name:
                continue
            room_id = _slugify(name)
            suffix = 1
            while room_id in used_room_ids:
                suffix += 1
                room_id = f"{_slugify(name)}-{suffix}"
            used_room_ids.add(room_id)

            loci = []
            used_locus_ids = set()
            for locus in room.get("loci", []):
                label = locus.get("label", "").strip()
                fact = locus.get("fact", "").strip()
                if not label or not fact:
                    continue
                locus_id = _slugify(label)
                lsuffix = 1
                while locus_id in used_locus_ids:
                    lsuffix += 1
                    locus_id = f"{_slugify(label)}-{lsuffix}"
                used_locus_ids.add(locus_id)

                loci.append(
                    {
                        "locus_id": locus_id,
                        "label": label,
                        "fact": fact,
                        "image_association": locus.get("image_association", "").strip(),
                    }
                )

            if loci:
                rooms.append(
                    {"room_id": room_id, "name": name, "description": room.get("description", "").strip(), "loci": loci}
                )

        return rooms

    def _generate_flashcards(self, rooms: list[dict]) -> None:
        """Deterministically derive one flashcard per locus — no extra LLM call."""
        today = date.today().isoformat()
        now = datetime.now(UTC).isoformat()

        store.execute("DELETE FROM flashcards WHERE collection_name = ?", (self.collection_name,))

        rows = []
        for room in rooms:
            for locus in room["loci"]:
                room_name = room["name"] if room["name"].lower().startswith("the ") else f"the {room['name']}"
                question = f"What do you associate with '{locus['label']}' in {room_name}?"
                rows.append(
                    (
                        self.collection_name,
                        room["room_id"],
                        locus["locus_id"],
                        question,
                        locus["fact"],
                        settings.SM2_INITIAL_EASE_FACTOR,
                        0,
                        0,
                        today,
                        None,
                        now,
                    )
                )

        if rows:
            store.executemany(
                "INSERT INTO flashcards "
                "(collection_name, room_id, locus_id, question, answer, ease_factor, interval_days, "
                "repetitions, due_date, last_reviewed_at, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                rows,
            )

    def get_palace(self) -> dict | None:
        room_rows = store.query(
            "SELECT room_id, name, description, created_at FROM mindcastle_rooms "
            "WHERE collection_name = ? ORDER BY created_at, room_id",
            (self.collection_name,),
        )
        if not room_rows:
            return None

        locus_rows = store.query(
            "SELECT room_id, locus_id, label, fact, image_association, created_at FROM mindcastle_loci "
            "WHERE collection_name = ? ORDER BY created_at, locus_id",
            (self.collection_name,),
        )
        loci_by_room: dict[str, list[dict]] = {}
        for lr in locus_rows:
            loci_by_room.setdefault(lr["room_id"], []).append(
                {
                    "locus_id": lr["locus_id"],
                    "label": lr["label"],
                    "fact": lr["fact"],
                    "image_association": lr["image_association"],
                }
            )

        rooms = [
            {
                "room_id": r["room_id"],
                "name": r["name"],
                "description": r["description"],
                "loci": loci_by_room.get(r["room_id"], []),
            }
            for r in room_rows
        ]
        generated_at = max(r["created_at"] for r in room_rows)
        return {"collection": self.collection_name, "rooms": rooms, "generated_at": generated_at}

    def _existing_rooms(self) -> dict[str, dict]:
        """room_id -> {name, description} for all persisted rooms in this collection."""
        rows = store.query(
            "SELECT room_id, name, description FROM mindcastle_rooms WHERE collection_name = ?",
            (self.collection_name,),
        )
        return {r["room_id"]: {"name": r["name"], "description": r["description"]} for r in rows}

    def _existing_loci_labels(self, room_id: str) -> set[str]:
        rows = store.query(
            "SELECT label_normalized FROM mindcastle_loci WHERE collection_name = ? AND room_id = ?",
            (self.collection_name, room_id),
        )
        return {r["label_normalized"] for r in rows}

    def _next_locus_id(self, room_id: str, label: str) -> str:
        room_locus_ids = {
            r["locus_id"]
            for r in store.query(
                "SELECT locus_id FROM mindcastle_loci WHERE collection_name = ? AND room_id = ?",
                (self.collection_name, room_id),
            )
        }
        candidate, suffix = _slugify(label), 1
        while candidate in room_locus_ids:
            suffix += 1
            candidate = f"{_slugify(label)}-{suffix}"
        return candidate

    def _insert_locus_with_flashcard(
        self, room_id: str, room_name: str, label: str, fact: str, image_association: str, source: str
    ) -> dict:
        """Insert one locus + its one flashcard, without touching any other locus/flashcard."""
        locus_id = self._next_locus_id(room_id, label)
        now = datetime.now(UTC).isoformat()
        store.execute(
            "INSERT INTO mindcastle_loci (locus_id, collection_name, room_id, label, label_normalized, fact, "
            "image_association, source, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                locus_id,
                self.collection_name,
                room_id,
                label,
                label.strip().lower(),
                fact,
                image_association,
                source,
                now,
            ),
        )

        prefixed_room_name = room_name if room_name.lower().startswith("the ") else f"the {room_name}"
        question = f"What do you associate with '{label}' in {prefixed_room_name}?"
        today = date.today().isoformat()
        store.execute(
            "INSERT INTO flashcards (collection_name, room_id, locus_id, question, answer, ease_factor, "
            "interval_days, repetitions, due_date, last_reviewed_at, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, 0, 0, ?, NULL, ?)",
            (self.collection_name, room_id, locus_id, question, fact, settings.SM2_INITIAL_EASE_FACTOR, today, now),
        )
        return {"locus_id": locus_id, "label": label, "fact": fact, "image_association": image_association}

    def scan_and_place(self, source_documents: list[str]) -> dict:
        """Scan a specific set of already-ingested source documents and place their facts into this
        collection's existing rooms. Facts that don't fit any existing room come back unplaced,
        unpersisted, for the caller to resolve via add_to_existing_room/add_to_new_room."""
        existing_rooms = self._existing_rooms()
        if not existing_rooms:
            raise MindCastleError(
                f"No mind castle exists yet for collection '{self.collection_name}' — generate one first."
            )

        text = chroma_db.sample_text_for_sources(self.collection_name, source_documents)
        if not text:
            raise MindCastleError(
                f"No document text found for sources {source_documents} in collection '{self.collection_name}'"
            )

        rooms_context = "\n".join(f"- {rid}: {r['name']} — {r['description']}" for rid, r in existing_rooms.items())
        raw = self._extract_palace_json(
            SCAN_PROMPT.format(rooms_context=rooms_context, max_items=settings.MINDCASTLE_SCAN_MAX_ITEMS, text=text)
        )
        items = raw.get("items", [])[: settings.MINDCASTLE_SCAN_MAX_ITEMS]

        placed_count = 0
        unplaced = []
        seen_labels_by_room: dict[str, set[str]] = {}

        for item in items:
            label = (item.get("label") or "").strip()
            fact = (item.get("fact") or "").strip()
            if not label or not fact:
                continue
            image_association = (item.get("image_association") or "").strip()
            room_id = item.get("room_id")

            if room_id and room_id in existing_rooms:
                if room_id not in seen_labels_by_room:
                    seen_labels_by_room[room_id] = self._existing_loci_labels(room_id)
                normalized = label.lower()
                if normalized in seen_labels_by_room[room_id]:
                    continue
                self._insert_locus_with_flashcard(
                    room_id, existing_rooms[room_id]["name"], label, fact, image_association, "scan"
                )
                seen_labels_by_room[room_id].add(normalized)
                placed_count += 1
            else:
                unplaced.append(
                    {
                        "label": label,
                        "fact": fact,
                        "image_association": image_association,
                        "suggested_room_name": (item.get("suggested_room_name") or "New Room").strip(),
                        "suggested_room_description": (item.get("suggested_room_description") or "").strip(),
                    }
                )

        palace = self.get_palace()
        return {
            "collection": self.collection_name,
            "rooms": palace["rooms"],
            "placed_count": placed_count,
            "unplaced": unplaced,
            "generated_at": palace["generated_at"],
        }

    def add_to_existing_room(self, room_id: str, label: str, fact: str, image_association: str) -> dict:
        existing_rooms = self._existing_rooms()
        if room_id not in existing_rooms:
            raise NotFoundError(f"Room '{room_id}' not found in collection '{self.collection_name}'")

        normalized = label.strip().lower()
        if normalized not in self._existing_loci_labels(room_id):
            self._insert_locus_with_flashcard(
                room_id, existing_rooms[room_id]["name"], label, fact, image_association, "scan"
            )

        room = next(r for r in self.get_palace()["rooms"] if r["room_id"] == room_id)
        locus = next(lo for lo in room["loci"] if lo["label"].strip().lower() == normalized)
        return {"collection": self.collection_name, "room": room, "locus": locus}

    def add_to_new_room(self, name: str, description: str, label: str, fact: str, image_association: str) -> dict:
        name = name.strip()
        if not name:
            raise MindCastleError("New room name is required")

        existing_room_ids = set(self._existing_rooms().keys())
        room_id, suffix = _slugify(name), 1
        while room_id in existing_room_ids:
            suffix += 1
            room_id = f"{_slugify(name)}-{suffix}"

        now = datetime.now(UTC).isoformat()
        store.execute(
            "INSERT INTO mindcastle_rooms (room_id, collection_name, name, description, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (room_id, self.collection_name, name, description.strip(), now),
        )
        self._insert_locus_with_flashcard(room_id, name, label, fact, image_association, "scan")

        room = next(r for r in self.get_palace()["rooms"] if r["room_id"] == room_id)
        locus = room["loci"][0]
        return {"collection": self.collection_name, "room": room, "locus": locus}

    def get_due_flashcards(self, limit: int = 20) -> list[dict]:
        today = date.today().isoformat()
        rows = store.query(
            "SELECT * FROM flashcards WHERE collection_name = ? AND due_date <= ? ORDER BY due_date LIMIT ?",
            (self.collection_name, today, limit),
        )
        return [dict(row) for row in rows]


def review_flashcard(flashcard_id: int, quality: int) -> dict:
    """Record a spaced-repetition review for a flashcard, keyed by id (not collection-scoped)."""
    row = store.query_one("SELECT * FROM flashcards WHERE id = ?", (flashcard_id,))
    if not row:
        raise NotFoundError(f"Flashcard {flashcard_id} not found")

    card = dict(row)
    new_ease, new_interval, new_reps, due_date = _sm2_update(
        card["ease_factor"], card["interval_days"], card["repetitions"], quality
    )
    now = datetime.now(UTC).isoformat()

    store.execute(
        "UPDATE flashcards SET ease_factor = ?, interval_days = ?, repetitions = ?, due_date = ?, "
        "last_reviewed_at = ? WHERE id = ?",
        (new_ease, new_interval, new_reps, due_date, now, flashcard_id),
    )
    store.execute(
        "INSERT INTO review_log (flashcard_id, reviewed_at, quality, prev_interval, new_interval, "
        "prev_ease, new_ease) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (flashcard_id, now, quality, card["interval_days"], new_interval, card["ease_factor"], new_ease),
    )

    card.update(
        ease_factor=new_ease,
        interval_days=new_interval,
        repetitions=new_reps,
        due_date=due_date,
        last_reviewed_at=now,
    )
    return card


def migrate_legacy_mindcastle_palace() -> None:
    """One-time backfill: copy any legacy mindcastle_palace blob rows into the row-per-room/locus
    tables. Skips any collection that already has rows there. Idempotent — safe to call on every startup."""
    rows = store.query("SELECT collection_name, rooms_json, updated_at FROM mindcastle_palace")
    for row in rows:
        collection_name = row["collection_name"]
        already = store.query_one(
            "SELECT 1 FROM mindcastle_rooms WHERE collection_name = ? LIMIT 1", (collection_name,)
        )
        if already:
            continue

        rooms = json.loads(row["rooms_json"])
        for room in rooms:
            store.execute(
                "INSERT OR IGNORE INTO mindcastle_rooms (room_id, collection_name, name, description, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (room["room_id"], collection_name, room["name"], room.get("description", ""), row["updated_at"]),
            )
            for locus in room.get("loci", []):
                store.execute(
                    "INSERT OR IGNORE INTO mindcastle_loci "
                    "(locus_id, collection_name, room_id, label, label_normalized, fact, image_association, "
                    "source, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, 'document', ?)",
                    (
                        locus["locus_id"],
                        collection_name,
                        room["room_id"],
                        locus["label"],
                        locus["label"].strip().lower(),
                        locus["fact"],
                        locus.get("image_association", ""),
                        row["updated_at"],
                    ),
                )
        logger.info(f"Migrated legacy mind castle blob for collection '{collection_name}'")
