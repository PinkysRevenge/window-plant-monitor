"""SQLite storage. Timestamps are Unix seconds; the *_local views show local time."""

import json
import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS readings (ts REAL NOT NULL, entity TEXT NOT NULL, value REAL NOT NULL);
CREATE INDEX IF NOT EXISTS readings_entity_ts ON readings (entity, ts);
CREATE TABLE IF NOT EXISTS plug (ts REAL PRIMARY KEY, is_on INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS reviews (
  day TEXT PRIMARY KEY, ts REAL NOT NULL, photo TEXT NOT NULL,
  conditions TEXT NOT NULL, result TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS tasks (
  id TEXT PRIMARY KEY, key TEXT NOT NULL, content TEXT NOT NULL,
  created REAL NOT NULL, closed REAL, closed_by TEXT);
CREATE TABLE IF NOT EXISTS state (key TEXT PRIMARY KEY, value REAL NOT NULL);
CREATE VIEW IF NOT EXISTS readings_local AS
  SELECT datetime(ts, 'unixepoch', 'localtime') AS time, entity, value FROM readings;
CREATE VIEW IF NOT EXISTS plug_local AS
  SELECT datetime(ts, 'unixepoch', 'localtime') AS time, is_on FROM plug;
"""


class Database:
    def __init__(self, path: Path | str):
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        # Autocommit; WAL lets the CLI commands read while the service writes.
        self.conn = sqlite3.connect(path, isolation_level=None, timeout=10)
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.executescript(SCHEMA)

    def add_reading(self, ts, entity, value):
        self.conn.execute("INSERT INTO readings VALUES (?, ?, ?)", (ts, entity, value))

    def readings(self, entity, start, end):
        return self.conn.execute(
            "SELECT ts, value FROM readings WHERE entity = ? AND ts >= ? AND ts <= ? ORDER BY ts",
            (entity, start, end)).fetchall()

    def latest(self, entity):
        return self.conn.execute(
            "SELECT ts, value FROM readings WHERE entity = ? ORDER BY ts DESC LIMIT 1",
            (entity,)).fetchone()

    def add_plug(self, ts, is_on):
        self.conn.execute("INSERT OR REPLACE INTO plug VALUES (?, ?)", (ts, int(is_on)))

    def plug_states(self, start, end):
        return self.conn.execute(
            "SELECT ts, is_on FROM plug WHERE ts >= ? AND ts <= ? ORDER BY ts", (start, end)).fetchall()

    def get_state(self, key, default=0.0):
        row = self.conn.execute("SELECT value FROM state WHERE key = ?", (key,)).fetchone()
        return row[0] if row else default

    def set_state(self, key, value):
        self.conn.execute("INSERT OR REPLACE INTO state VALUES (?, ?)", (key, value))

    def add_task(self, id_, key, content, ts):
        self.conn.execute("INSERT INTO tasks (id, key, content, created) VALUES (?, ?, ?, ?)",
                          (id_, key, content, ts))

    def open_tasks(self, key=None):
        """(id, content) of tasks this service created and hasn't seen closed."""
        return self.conn.execute(
            "SELECT id, content FROM tasks WHERE closed IS NULL AND (? IS NULL OR key = ?)",
            (key, key)).fetchall()

    def close_task(self, id_, ts, closed_by):
        self.conn.execute("UPDATE tasks SET closed = ?, closed_by = ? WHERE id = ?",
                          (ts, closed_by, id_))

    def last_user_close(self, key):
        return self.conn.execute(
            "SELECT MAX(closed) FROM tasks WHERE key = ? AND closed_by = 'user'", (key,)).fetchone()[0]

    def has_task(self, key, content):
        return self.conn.execute("SELECT 1 FROM tasks WHERE key = ? AND content = ?",
                                 (key, content)).fetchone() is not None

    def review_tasks(self, day):
        row = self.conn.execute("SELECT result FROM reviews WHERE day = ?", (day,)).fetchone()
        return json.loads(row[0])["tasks"] if row else []

    def has_review(self, day):
        return self.conn.execute("SELECT 1 FROM reviews WHERE day = ?", (day,)).fetchone() is not None

    def add_review(self, day, ts, photo, conditions, result):
        self.conn.execute("INSERT OR REPLACE INTO reviews VALUES (?, ?, ?, ?, ?)",
                          (day, ts, photo, json.dumps(conditions), json.dumps(result)))

    def last_review(self):
        return self.conn.execute(
            "SELECT day, conditions, result FROM reviews ORDER BY day DESC LIMIT 1").fetchone()
