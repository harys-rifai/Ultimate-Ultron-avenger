"""SQLite-backed session store for channel conversations."""

from __future__ import annotations

import json
import logging
import os
import sqlite3
import threading
from functools import wraps
from pathlib import Path
from typing import Any, Dict, List, Optional

from ultron.core.paths import get_config_dir

logger = logging.getLogger(__name__)

_MAX_HISTORY_TURNS = 20


def _connect_postgres(dsn: str):
    import psycopg2
    from psycopg2.extras import RealDictCursor

    return psycopg2.connect(
        dsn, connect_timeout=2, cursor_factory=RealDictCursor
    )


def _db_locked(func):
    """Serialize access to a session-store connection shared by worker threads."""

    @wraps(func)
    def wrapped(self, *args, **kwargs):
        with self._db_lock:
            return func(self, *args, **kwargs)

    return wrapped


class SessionStore:
    """Manages per-sender, per-channel conversation sessions.

    Each session tracks conversation history, notification preferences,
    and pending long responses for the ``/more`` command.
    """

    def __init__(self, db_path: str = "") -> None:
        requested_path = db_path
        if not db_path:
            db_path = str(get_config_dir() / "sessions.db")
        self._db_lock = threading.RLock()
        self._pg = None

        dsn = os.environ.get("POSTGRES_CONNECTION_STRING", "").strip()
        if not requested_path and dsn:
            self._open_postgres(dsn, Path(db_path))
            return

        # Ensure the parent directory exists (skip for :memory:)
        if db_path != ":memory:":
            from ultron.security.file_utils import secure_create

            secure_create(Path(db_path))
        self._db = sqlite3.connect(db_path, check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._create_tables()

    def _open_postgres(self, dsn: str, legacy_path: Path) -> None:
        from ultron.server.postgres_audit import (
            _CREATE_CHANNEL_SESSIONS,
            _CREATE_CHANNEL_SESSIONS_INDEX,
        )

        self._pg = _connect_postgres(dsn)
        with self._pg.cursor() as cursor:
            cursor.execute(_CREATE_CHANNEL_SESSIONS)
            cursor.execute(_CREATE_CHANNEL_SESSIONS_INDEX)
        self._pg.commit()
        self._migrate_sqlite_sessions(legacy_path)

    def _migrate_sqlite_sessions(self, path: Path) -> None:
        if not path.is_file():
            return
        legacy = sqlite3.connect(str(path))
        legacy.row_factory = sqlite3.Row
        try:
            rows = legacy.execute(
                "SELECT sender_id, channel_type, conversation_history, "
                "preferred_notification_channel, pending_response, "
                "created_at, updated_at FROM channel_sessions"
            ).fetchall()
        except sqlite3.OperationalError as exc:
            if "no such table" in str(exc).lower():
                return
            raise
        finally:
            legacy.close()
        if not rows:
            return
        with self._pg.cursor() as cursor:
            cursor.executemany(
                """
                INSERT INTO ultron_channel_sessions (
                    sender_id, channel_type, conversation_history,
                    preferred_notification_channel, pending_response,
                    created_at, updated_at
                ) VALUES (
                    %s, %s, %s, %s, %s,
                    COALESCE(NULLIF(%s, '')::timestamptz, CURRENT_TIMESTAMP),
                    COALESCE(NULLIF(%s, '')::timestamptz, CURRENT_TIMESTAMP)
                )
                ON CONFLICT (sender_id, channel_type) DO NOTHING
                """,
                [
                    (
                        row["sender_id"],
                        row["channel_type"],
                        row["conversation_history"],
                        row["preferred_notification_channel"],
                        row["pending_response"],
                        row["created_at"],
                        row["updated_at"],
                    )
                    for row in rows
                ],
            )
        self._pg.commit()

    # ------------------------------------------------------------------
    # Schema
    # ------------------------------------------------------------------

    @_db_locked
    def _create_tables(self) -> None:
        self._db.executescript(
            """\
            CREATE TABLE IF NOT EXISTS channel_sessions (
                sender_id                    TEXT    NOT NULL,
                channel_type                 TEXT    NOT NULL,
                conversation_history         TEXT    NOT NULL DEFAULT '[]',
                preferred_notification_channel TEXT,
                pending_response             TEXT,
                created_at                   TIMESTAMP DEFAULT (datetime('now')),
                updated_at                   TIMESTAMP DEFAULT (datetime('now')),
                PRIMARY KEY (sender_id, channel_type)
            );
            CREATE INDEX IF NOT EXISTS idx_sessions_updated_at
                ON channel_sessions (updated_at);
            """
        )
        self._db.commit()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    @_db_locked
    def get_or_create(self, sender_id: str, channel_type: str) -> Dict[str, Any]:
        if self._pg is not None:
            with self._pg.cursor() as cursor:
                cursor.execute(
                    "INSERT INTO ultron_channel_sessions "
                    "(sender_id, channel_type) VALUES (%s, %s) "
                    "ON CONFLICT (sender_id, channel_type) DO NOTHING",
                    (sender_id, channel_type),
                )
                cursor.execute(
                    "SELECT * FROM ultron_channel_sessions "
                    "WHERE sender_id = %s AND channel_type = %s",
                    (sender_id, channel_type),
                )
                row = cursor.fetchone()
            self._pg.commit()
            if row is None:
                raise RuntimeError("PostgreSQL session row could not be loaded.")
            return {
                "sender_id": row["sender_id"],
                "channel_type": row["channel_type"],
                "conversation_history": json.loads(row["conversation_history"]),
                "preferred_notification_channel": row[
                    "preferred_notification_channel"
                ],
                "pending_response": row["pending_response"],
            }
        row = self._db.execute(
            "SELECT * FROM channel_sessions WHERE sender_id = ? AND channel_type = ?",
            (sender_id, channel_type),
        ).fetchone()
        if row is None:
            self._db.execute(
                "INSERT INTO channel_sessions (sender_id, channel_type) VALUES (?, ?)",
                (sender_id, channel_type),
            )
            self._db.commit()
            return {
                "sender_id": sender_id,
                "channel_type": channel_type,
                "conversation_history": [],
                "preferred_notification_channel": None,
                "pending_response": None,
            }
        return {
            "sender_id": row["sender_id"],
            "channel_type": row["channel_type"],
            "conversation_history": json.loads(row["conversation_history"]),
            "preferred_notification_channel": row["preferred_notification_channel"],
            "pending_response": row["pending_response"],
        }

    @_db_locked
    def append_message(
        self,
        sender_id: str,
        channel_type: str,
        role: str,
        content: str,
    ) -> None:
        if self._pg is not None:
            try:
                with self._pg.cursor() as cursor:
                    cursor.execute(
                        "SELECT conversation_history FROM ultron_channel_sessions "
                        "WHERE sender_id = %s AND channel_type = %s FOR UPDATE",
                        (sender_id, channel_type),
                    )
                    row = cursor.fetchone()
                    if row is None:
                        self._pg.rollback()
                        return
                    history: List[Dict[str, str]] = json.loads(
                        row["conversation_history"]
                    )
                    history.append({"role": role, "content": content})
                    if len(history) > _MAX_HISTORY_TURNS:
                        history = history[-_MAX_HISTORY_TURNS:]
                    cursor.execute(
                        "UPDATE ultron_channel_sessions "
                        "SET conversation_history = %s, "
                        "updated_at = CURRENT_TIMESTAMP "
                        "WHERE sender_id = %s AND channel_type = %s",
                        (json.dumps(history), sender_id, channel_type),
                    )
                self._pg.commit()
            except Exception:
                self._pg.rollback()
                raise
            return
        self._db.execute("BEGIN IMMEDIATE")
        try:
            row = self._db.execute(
                "SELECT conversation_history FROM channel_sessions "
                "WHERE sender_id = ? AND channel_type = ?",
                (sender_id, channel_type),
            ).fetchone()
            if row is None:
                self._db.rollback()
                return
            history: List[Dict[str, str]] = json.loads(row["conversation_history"])
            history.append({"role": role, "content": content})
            if len(history) > _MAX_HISTORY_TURNS:
                history = history[-_MAX_HISTORY_TURNS:]
            self._db.execute(
                "UPDATE channel_sessions "
                "SET conversation_history = ?, "
                "updated_at = datetime('now') "
                "WHERE sender_id = ? AND channel_type = ?",
                (json.dumps(history), sender_id, channel_type),
            )
            self._db.commit()
        except Exception:
            self._db.rollback()
            raise

    @_db_locked
    def set_notification_preference(
        self,
        sender_id: str,
        channel_type: str,
        preferred: str,
    ) -> None:
        if self._pg is not None:
            with self._pg.cursor() as cursor:
                cursor.execute(
                    "UPDATE ultron_channel_sessions "
                    "SET preferred_notification_channel = %s, "
                    "updated_at = CURRENT_TIMESTAMP "
                    "WHERE sender_id = %s AND channel_type = %s",
                    (preferred, sender_id, channel_type),
                )
            self._pg.commit()
            return
        self._db.execute(
            "UPDATE channel_sessions "
            "SET preferred_notification_channel = ?, "
            "updated_at = datetime('now') "
            "WHERE sender_id = ? AND channel_type = ?",
            (preferred, sender_id, channel_type),
        )
        self._db.commit()

    @_db_locked
    def set_pending_response(
        self,
        sender_id: str,
        channel_type: str,
        response: str,
    ) -> None:
        if self._pg is not None:
            with self._pg.cursor() as cursor:
                cursor.execute(
                    "UPDATE ultron_channel_sessions SET pending_response = %s, "
                    "updated_at = CURRENT_TIMESTAMP "
                    "WHERE sender_id = %s AND channel_type = %s",
                    (response, sender_id, channel_type),
                )
            self._pg.commit()
            return
        self._db.execute(
            "UPDATE channel_sessions "
            "SET pending_response = ?, "
            "updated_at = datetime('now') "
            "WHERE sender_id = ? AND channel_type = ?",
            (response, sender_id, channel_type),
        )
        self._db.commit()

    @_db_locked
    def clear_pending_response(self, sender_id: str, channel_type: str) -> None:
        self.set_pending_response(sender_id, channel_type, None)

    @_db_locked
    def expire_sessions(self, max_age_hours: int = 24) -> int:
        if self._pg is not None:
            with self._pg.cursor() as cursor:
                cursor.execute(
                    "UPDATE ultron_channel_sessions "
                    "SET conversation_history = '[]', pending_response = NULL "
                    "WHERE updated_at < CURRENT_TIMESTAMP - "
                    "(%s * INTERVAL '1 hour')",
                    (max_age_hours,),
                )
                expired = cursor.rowcount
            self._pg.commit()
            return expired
        cur = self._db.execute(
            "UPDATE channel_sessions "
            "SET conversation_history = '[]', "
            "pending_response = NULL "
            "WHERE updated_at < datetime('now', ? || ' hours')",
            (f"-{max_age_hours}",),
        )
        self._db.commit()
        return cur.rowcount

    @_db_locked
    def get_last_active_channel(self, sender_id: str) -> Optional[str]:
        if self._pg is not None:
            with self._pg.cursor() as cursor:
                cursor.execute(
                    "SELECT channel_type FROM ultron_channel_sessions "
                    "WHERE sender_id = %s "
                    "ORDER BY updated_at DESC LIMIT 1",
                    (sender_id,),
                )
                row = cursor.fetchone()
            return row["channel_type"] if row else None
        row = self._db.execute(
            "SELECT channel_type FROM channel_sessions "
            "WHERE sender_id = ? "
            "ORDER BY updated_at DESC LIMIT 1",
            (sender_id,),
        ).fetchone()
        return row["channel_type"] if row else None

    @_db_locked
    def get_notification_targets(self) -> List[Dict[str, str]]:
        """Return all senders with a notification channel."""
        if self._pg is not None:
            with self._pg.cursor() as cursor:
                cursor.execute(
                    "SELECT sender_id, channel_type, "
                    "preferred_notification_channel "
                    "FROM ultron_channel_sessions "
                    "WHERE preferred_notification_channel IS NOT NULL"
                )
                return [dict(row) for row in cursor.fetchall()]
        rows = self._db.execute(
            "SELECT sender_id, channel_type, "
            "preferred_notification_channel "
            "FROM channel_sessions "
            "WHERE preferred_notification_channel IS NOT NULL"
        ).fetchall()
        return [dict(r) for r in rows]

    @_db_locked
    def close(self) -> None:
        if self._pg is not None:
            self._pg.close()
        else:
            self._db.close()
