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
        rooms_json = json.dumps(rooms)
        store.execute(
            "INSERT INTO mindcastle_palace (collection_name, rooms_json, created_at, updated_at) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(collection_name) DO UPDATE SET "
            "rooms_json = excluded.rooms_json, updated_at = excluded.updated_at",
            (self.collection_name, rooms_json, now, now),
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
        row = store.query_one(
            "SELECT rooms_json, created_at, updated_at FROM mindcastle_palace WHERE collection_name = ?",
            (self.collection_name,),
        )
        if not row:
            return None
        return {
            "collection": self.collection_name,
            "rooms": json.loads(row["rooms_json"]),
            "generated_at": row["updated_at"],
        }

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
