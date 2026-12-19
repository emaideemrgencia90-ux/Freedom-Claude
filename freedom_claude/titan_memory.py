from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path


def _database_path() -> Path:
    configured = os.getenv("TITAN_MEMORY_DB", "").strip()
    if configured:
        return Path(configured).expanduser()
    return Path(os.getenv("TITAN_DATA_DIR", "data")) / "titan_memory.sqlite3"


def _connect() -> sqlite3.Connection:
    path = _database_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=10)
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('user', 'assistant')),
            content TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_titan_messages_session ON messages(session_id, id)"
    )
    return connection


@contextmanager
def _connection():
    connection = _connect()
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def get_messages(session_id: str, limit: int = 12) -> list[dict[str, str]]:
    with _connection() as connection:
        rows = connection.execute(
            "SELECT role, content FROM messages WHERE session_id = ? ORDER BY id DESC LIMIT ?",
            (session_id, max(1, min(40, limit))),
        ).fetchall()
    return [{"role": role, "content": content} for role, content in reversed(rows)]


def add_turn(session_id: str, user_content: str, assistant_content: str) -> None:
    with _connection() as connection:
        connection.executemany(
            "INSERT INTO messages(session_id, role, content) VALUES (?, ?, ?)",
            [
                (session_id, "user", user_content[:12000]),
                (session_id, "assistant", assistant_content[:12000]),
            ],
        )
        connection.execute(
            """
            DELETE FROM messages
            WHERE session_id = ? AND id NOT IN (
                SELECT id FROM messages WHERE session_id = ? ORDER BY id DESC LIMIT 40
            )
            """,
            (session_id, session_id),
        )


def clear_messages(session_id: str) -> int:
    with _connection() as connection:
        cursor = connection.execute(
            "DELETE FROM messages WHERE session_id = ?", (session_id,)
        )
        return cursor.rowcount
