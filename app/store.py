import logging
import os
import sqlite3
import threading

from app.config import settings

logger = logging.getLogger(__name__)

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS mindmap_nodes (
    node_id TEXT NOT NULL,
    collection_name TEXT NOT NULL,
    label TEXT NOT NULL,
    label_normalized TEXT NOT NULL,
    type TEXT NOT NULL DEFAULT 'concept',
    source TEXT NOT NULL DEFAULT 'document',
    created_at TEXT NOT NULL,
    PRIMARY KEY (collection_name, node_id)
);
CREATE INDEX IF NOT EXISTS idx_mindmap_nodes_label ON mindmap_nodes(collection_name, label_normalized);

CREATE TABLE IF NOT EXISTS mindmap_edges (
    collection_name TEXT NOT NULL,
    source_node_id TEXT NOT NULL,
    target_node_id TEXT NOT NULL,
    relation TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (collection_name, source_node_id, target_node_id)
);

CREATE TABLE IF NOT EXISTS mindcastle_palace (
    collection_name TEXT PRIMARY KEY,
    rooms_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS mindcastle_rooms (
    room_id TEXT NOT NULL,
    collection_name TEXT NOT NULL,
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    PRIMARY KEY (collection_name, room_id)
);

CREATE TABLE IF NOT EXISTS mindcastle_loci (
    locus_id TEXT NOT NULL,
    collection_name TEXT NOT NULL,
    room_id TEXT NOT NULL,
    label TEXT NOT NULL,
    label_normalized TEXT NOT NULL,
    fact TEXT NOT NULL,
    image_association TEXT NOT NULL DEFAULT '',
    source TEXT NOT NULL DEFAULT 'document',
    created_at TEXT NOT NULL,
    PRIMARY KEY (collection_name, room_id, locus_id)
);
CREATE INDEX IF NOT EXISTS idx_mindcastle_loci_label ON mindcastle_loci(collection_name, room_id, label_normalized);
CREATE INDEX IF NOT EXISTS idx_mindcastle_loci_room ON mindcastle_loci(collection_name, room_id);

CREATE TABLE IF NOT EXISTS flashcards (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    collection_name TEXT NOT NULL,
    room_id TEXT NOT NULL,
    locus_id TEXT NOT NULL,
    question TEXT NOT NULL,
    answer TEXT NOT NULL,
    ease_factor REAL NOT NULL DEFAULT 2.5,
    interval_days INTEGER NOT NULL DEFAULT 0,
    repetitions INTEGER NOT NULL DEFAULT 0,
    due_date TEXT NOT NULL,
    last_reviewed_at TEXT,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_flashcards_due ON flashcards(collection_name, due_date);

CREATE TABLE IF NOT EXISTS review_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    flashcard_id INTEGER NOT NULL REFERENCES flashcards(id),
    reviewed_at TEXT NOT NULL,
    quality INTEGER NOT NULL,
    prev_interval INTEGER NOT NULL,
    new_interval INTEGER NOT NULL,
    prev_ease REAL NOT NULL,
    new_ease REAL NOT NULL
);
"""


class SqliteStore:
    """SQLite-backed store for mindmap graphs and mind-castle flashcard state."""

    def __init__(self):
        db_dir = os.path.dirname(settings.SQLITE_DB_PATH)
        if db_dir:
            os.makedirs(db_dir, exist_ok=True)
        self.conn = sqlite3.connect(settings.SQLITE_DB_PATH, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL;")
        self._lock = threading.Lock()
        with self._lock:
            self.conn.executescript(SCHEMA_SQL)
            self.conn.commit()
        logger.info(f"SqliteStore initialized at {settings.SQLITE_DB_PATH}")

    def execute(self, sql: str, params: tuple = ()) -> sqlite3.Cursor:
        """Run a write statement (INSERT/UPDATE/DELETE) and commit."""
        with self._lock:
            cur = self.conn.execute(sql, params)
            self.conn.commit()
            return cur

    def executemany(self, sql: str, seq_of_params: list) -> sqlite3.Cursor:
        with self._lock:
            cur = self.conn.executemany(sql, seq_of_params)
            self.conn.commit()
            return cur

    def query(self, sql: str, params: tuple = ()) -> list[sqlite3.Row]:
        """Run a read-only SELECT."""
        return self.conn.execute(sql, params).fetchall()

    def query_one(self, sql: str, params: tuple = ()) -> sqlite3.Row | None:
        return self.conn.execute(sql, params).fetchone()


store = SqliteStore()
