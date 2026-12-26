"""Saves the full progress of a run after every step, so a killed run can continue."""

from __future__ import annotations

import sqlite3
import time
from pathlib import Path

from ..contracts.run_state import RunState


class RunJournal:
    """A small SQLite file. SQLite either saves a step completely or not at all."""

    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, timeout=10, isolation_level=None)
        self.db.execute("PRAGMA journal_mode=DELETE")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("CREATE TABLE IF NOT EXISTS steps (step INTEGER, saved_at REAL, note TEXT, state TEXT)")
        self.db.execute("CREATE TABLE IF NOT EXISTS calls (id INTEGER PRIMARY KEY, worst_usd REAL, usd REAL, "
                        "tokens INTEGER, done INTEGER)")  # fmt: skip

    def save(self, state: RunState, note: str = "") -> None:
        self.db.execute(
            "INSERT INTO steps VALUES (?, ?, ?, ?)", (len(state.steps), time.time(), note, state.model_dump_json())
        )
        self.db.execute("DELETE FROM steps WHERE rowid NOT IN (SELECT rowid FROM steps ORDER BY rowid DESC LIMIT 60)")

    def load(self) -> RunState | None:
        row = self.db.execute("SELECT state FROM steps ORDER BY rowid DESC LIMIT 1").fetchone()
        return RunState.model_validate_json(row[0]) if row else None

    def call_started(self, worst_usd: float) -> int:
        cursor = self.db.execute("INSERT INTO calls (worst_usd, usd, tokens, done) VALUES (?, 0, 0, 0)", (worst_usd,))
        return int(cursor.lastrowid or 0)

    def call_finished(self, call: int, usd: float, tokens: int) -> None:
        self.db.execute("UPDATE calls SET usd = ?, tokens = ?, done = 1 WHERE id = ?", (usd, tokens, call))

    def spent(self) -> tuple[float, int]:
        """Money and tokens so far. A call cut off by a crash counts at its worst-case cost."""
        row = self.db.execute(
            "SELECT COALESCE(SUM(CASE done WHEN 1 THEN usd ELSE worst_usd END), 0), COALESCE(SUM(tokens), 0) FROM calls"
        ).fetchone()
        return float(row[0]), int(row[1])

    def close(self) -> None:
        self.db.close()
