from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path

from .schemas import ProposalState


class SQLiteStore:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self._memory_connection: sqlite3.Connection | None = None
        if str(path) == ":memory:":
            self._memory_connection = sqlite3.connect(":memory:")
            self._memory_connection.row_factory = sqlite3.Row
        else:
            self.path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        if self._memory_connection is not None:
            return self._memory_connection
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize(self) -> None:
        with self._connection() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    session_id TEXT PRIMARY KEY,
                    state_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )

    def save(self, state: ProposalState) -> None:
        with self._connection() as connection:
            connection.execute(
                """
                INSERT INTO sessions(session_id, state_json, updated_at)
                VALUES (?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(session_id) DO UPDATE SET
                    state_json = excluded.state_json,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (state.session_id, state.model_dump_json()),
            )

    def load(self, session_id: str) -> ProposalState | None:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT state_json FROM sessions WHERE session_id = ?", (session_id,)
            ).fetchone()
        return ProposalState.model_validate_json(row["state_json"]) if row else None

    def list_sessions(self, limit: int = 20) -> list[ProposalState]:
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT state_json FROM sessions ORDER BY updated_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return [ProposalState.model_validate_json(row["state_json"]) for row in rows]

    @contextmanager
    def _connection(self):
        connection = self._connect()
        try:
            with connection:
                yield connection
        finally:
            if connection is not self._memory_connection:
                connection.close()
