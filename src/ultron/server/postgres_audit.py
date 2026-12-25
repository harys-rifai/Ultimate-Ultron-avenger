"""PostgreSQL storage for server config, sessions, chat, actions, and API requests."""

from __future__ import annotations

import json
import logging
import os
import re
import threading
import time
import uuid
from typing import Any

from starlette.concurrency import run_in_threadpool
from starlette.middleware.base import BaseHTTPMiddleware

from ultron.server.ultron_safety import redact

logger = logging.getLogger(__name__)

RETENTION_DAYS = 90
_PRUNE_INTERVAL_S = 24 * 60 * 60
_RETRY_DELAY_S = 10
_WARNING_INTERVAL_S = 60
_URL_CREDENTIALS = re.compile(
    r"(?i)\b((?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis)://)"
    r"[^/@\s]+:[^/@\s]+@"
)

_INSERT = """
INSERT INTO ultron_audit_events (
    event_type, actor, source, session_id, method, path, status_code,
    role, content, action_name, action_args, action_result, action_success,
    duration_ms
) VALUES (
    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
)
"""
_CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS ultron_audit_events (
    event_id BIGSERIAL PRIMARY KEY,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    event_type TEXT NOT NULL,
    actor TEXT NOT NULL,
    source TEXT NOT NULL,
    session_id TEXT,
    method TEXT,
    path TEXT,
    status_code INTEGER,
    role TEXT,
    content TEXT,
    action_name TEXT,
    action_args TEXT,
    action_result TEXT,
    action_success BOOLEAN,
    duration_ms DOUBLE PRECISION
)
"""
_CREATE_INDEX = """
CREATE INDEX IF NOT EXISTS ultron_audit_events_occurred_at_idx
ON ultron_audit_events (occurred_at)
"""
_CREATE_CHAT_SESSIONS = """
CREATE TABLE IF NOT EXISTS ultron_chat_sessions (
    session_id TEXT PRIMARY KEY,
    actor TEXT NOT NULL,
    source TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
)
"""
_CREATE_CHAT_MESSAGES = """
CREATE TABLE IF NOT EXISTS ultron_chat_messages (
    message_id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL REFERENCES ultron_chat_sessions(session_id)
        ON DELETE CASCADE,
    role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
    content TEXT NOT NULL,
    source TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
)
"""
_CREATE_CHAT_SESSION_INDEX = """
CREATE INDEX IF NOT EXISTS ultron_chat_sessions_updated_at_idx
ON ultron_chat_sessions (updated_at DESC)
"""
_CREATE_CHAT_MESSAGE_INDEX = """
CREATE INDEX IF NOT EXISTS ultron_chat_messages_session_time_idx
ON ultron_chat_messages (session_id, created_at, message_id)
"""
_CREATE_CHAT_MESSAGE_SOURCE_INDEX = """
CREATE INDEX IF NOT EXISTS ultron_chat_messages_source_time_idx
ON ultron_chat_messages (source, created_at DESC)
"""
_CREATE_SERVER_CONFIG = """
CREATE TABLE IF NOT EXISTS ultron_server_config (
    config_key TEXT PRIMARY KEY,
    config_value JSONB NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
)
"""
_CREATE_CHANNEL_SESSIONS = """
CREATE TABLE IF NOT EXISTS ultron_channel_sessions (
    sender_id TEXT NOT NULL,
    channel_type TEXT NOT NULL,
    conversation_history TEXT NOT NULL DEFAULT '[]',
    preferred_notification_channel TEXT,
    pending_response TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (sender_id, channel_type)
)
"""
_CREATE_CHANNEL_SESSIONS_INDEX = """
CREATE INDEX IF NOT EXISTS ultron_channel_sessions_updated_at_idx
ON ultron_channel_sessions (updated_at)
"""
_CREATE_SESSIONS = """
CREATE TABLE IF NOT EXISTS ultron_sessions (
    session_id TEXT PRIMARY KEY,
    user_id TEXT,
    display_name TEXT NOT NULL DEFAULT '',
    channel_ids TEXT NOT NULL DEFAULT '{}',
    created_at DOUBLE PRECISION NOT NULL,
    last_activity DOUBLE PRECISION NOT NULL,
    metadata TEXT NOT NULL DEFAULT '{}'
)
"""
_CREATE_SESSION_MESSAGES = """
CREATE TABLE IF NOT EXISTS ultron_session_messages (
    message_id BIGSERIAL PRIMARY KEY,
    legacy_message_id BIGINT UNIQUE,
    session_id TEXT NOT NULL REFERENCES ultron_sessions(session_id)
        ON DELETE CASCADE,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    channel TEXT NOT NULL DEFAULT '',
    timestamp DOUBLE PRECISION NOT NULL,
    metadata TEXT NOT NULL DEFAULT '{}'
)
"""
_CREATE_SESSION_MESSAGE_INDEX = """
CREATE INDEX IF NOT EXISTS ultron_session_messages_session_idx
ON ultron_session_messages (session_id, timestamp, message_id)
"""
_CREATE_SESSIONS_USER_INDEX = """
CREATE INDEX IF NOT EXISTS ultron_sessions_user_idx
ON ultron_sessions (user_id)
"""
_CREATE_SCHEMA = (
    _CREATE_TABLE,
    _CREATE_INDEX,
    _CREATE_CHAT_SESSIONS,
    _CREATE_CHAT_MESSAGES,
    _CREATE_CHAT_SESSION_INDEX,
    _CREATE_CHAT_MESSAGE_INDEX,
    _CREATE_CHAT_MESSAGE_SOURCE_INDEX,
    _CREATE_SERVER_CONFIG,
    _CREATE_CHANNEL_SESSIONS,
    _CREATE_CHANNEL_SESSIONS_INDEX,
    _CREATE_SESSIONS,
    _CREATE_SESSION_MESSAGES,
    _CREATE_SESSION_MESSAGE_INDEX,
    _CREATE_SESSIONS_USER_INDEX,
)
_PRUNE = (
    "DELETE FROM ultron_audit_events "
    f"WHERE occurred_at < CURRENT_TIMESTAMP - INTERVAL '{RETENTION_DAYS} days'"
)


def _safe_text(value: Any, limit: int) -> str | None:
    if value is None:
        return None
    text = redact(str(value))
    text = _URL_CREDENTIALS.sub(r"\1[hidden]@", text)
    return text[:limit]


class PostgresAuditStore:
    """Serialize writes through one connection and retain events for 90 days."""

    def __init__(self, dsn: str, actor: str) -> None:
        self._dsn = dsn
        self._actor = _safe_text(actor.strip() or "local-user", 100) or "local-user"
        self._connection = None
        self._lock = threading.Lock()
        self._schema_ready = False
        self._next_prune = 0.0
        self._retry_after = 0.0

    def _connect(self):
        if self._connection is not None and not self._connection.closed:
            return self._connection
        import psycopg2

        self._connection = psycopg2.connect(self._dsn, connect_timeout=2)
        return self._connection

    @staticmethod
    def _create_schema(cursor, *, prune: bool) -> None:
        for statement in _CREATE_SCHEMA:
            cursor.execute(statement)
        if prune:
            cursor.execute(_PRUNE)

    def initialize(self) -> None:
        """Create the audit and chat schemas before requests arrive."""
        with self._lock:
            if self._schema_ready:
                return
            connection = None
            try:
                connection = self._connect()
                now = time.monotonic()
                with connection.cursor() as cursor:
                    self._create_schema(cursor, prune=True)
                connection.commit()
                self._schema_ready = True
                self._next_prune = now + _PRUNE_INTERVAL_S
                self._retry_after = 0.0
            except Exception:
                if connection is not None:
                    try:
                        connection.rollback()
                    except Exception as cleanup_error:
                        logger.warning(
                            "PostgreSQL audit rollback failed (%s).",
                            type(cleanup_error).__name__,
                        )
                    try:
                        self.close()
                    except Exception as cleanup_error:
                        logger.warning(
                            "PostgreSQL audit connection cleanup failed (%s).",
                            type(cleanup_error).__name__,
                        )
                self._retry_after = time.monotonic() + _RETRY_DELAY_S
                raise

    def write(
        self,
        event_type: str,
        *,
        source: str,
        session_id: str | None = None,
        method: str | None = None,
        path: str | None = None,
        status_code: int | None = None,
        role: str | None = None,
        content: str | None = None,
        action_name: str | None = None,
        action_args: str | None = None,
        action_result: str | None = None,
        action_success: bool | None = None,
        duration_ms: float | None = None,
    ) -> None:
        if event_type not in {"chat", "tool_action", "http_request"}:
            raise ValueError(f"Unsupported audit event type: {event_type}")

        with self._lock:
            if time.monotonic() < self._retry_after:
                raise RuntimeError("PostgreSQL audit retry is cooling down.")

            connection = None
            try:
                connection = self._connect()
                now = time.monotonic()
                with connection.cursor() as cursor:
                    if not self._schema_ready:
                        self._create_schema(cursor, prune=True)
                    elif now >= self._next_prune:
                        cursor.execute(_PRUNE)

                    cursor.execute(
                        _INSERT,
                        (
                            event_type,
                            self._actor,
                            _safe_text(source, 80),
                            _safe_text(session_id, 160),
                            _safe_text(method, 12),
                            _safe_text(path, 512),
                            status_code,
                            _safe_text(role, 32),
                            _safe_text(content, 4000),
                            _safe_text(action_name, 160),
                            _safe_text(action_args, 500),
                            _safe_text(action_result, 500),
                            action_success,
                            duration_ms,
                        ),
                    )
                connection.commit()
                self._schema_ready = True
                if now >= self._next_prune:
                    self._next_prune = now + _PRUNE_INTERVAL_S
                self._retry_after = 0.0
            except Exception:
                if connection is not None:
                    try:
                        connection.rollback()
                    except Exception as cleanup_error:
                        logger.warning(
                            "PostgreSQL audit rollback failed (%s).",
                            type(cleanup_error).__name__,
                        )
                    try:
                        self.close()
                    except Exception as cleanup_error:
                        logger.warning(
                            "PostgreSQL audit connection cleanup failed (%s).",
                            type(cleanup_error).__name__,
                        )
                self._retry_after = time.monotonic() + _RETRY_DELAY_S
                raise

    def write_chat_message(
        self,
        *,
        message_id: str,
        session_id: str,
        role: str,
        content: str,
        source: str,
        occurred_at: float | None = None,
    ) -> bool:
        """Insert one redacted chat message, idempotent by client message ID."""
        if role not in {"user", "assistant"}:
            raise ValueError(f"Unsupported chat role: {role}")

        with self._lock:
            if time.monotonic() < self._retry_after:
                raise RuntimeError("PostgreSQL chat retry is cooling down.")

            connection = None
            try:
                connection = self._connect()
                now = time.monotonic()
                with connection.cursor() as cursor:
                    if not self._schema_ready:
                        self._create_schema(cursor, prune=True)
                    cursor.execute(
                        """
                        INSERT INTO ultron_chat_sessions
                            (session_id, actor, source)
                        VALUES (%s, %s, %s)
                        ON CONFLICT (session_id) DO UPDATE
                        SET updated_at = CURRENT_TIMESTAMP
                        """,
                        (
                            _safe_text(session_id, 160),
                            self._actor,
                            _safe_text(source, 80),
                        ),
                    )
                    cursor.execute(
                        """
                        INSERT INTO ultron_chat_messages
                            (message_id, session_id, role, content, source, created_at)
                        VALUES (
                            %s, %s, %s, %s, %s,
                            COALESCE(to_timestamp(%s), CURRENT_TIMESTAMP)
                        )
                        ON CONFLICT (message_id) DO NOTHING
                        """,
                        (
                            _safe_text(message_id, 160),
                            _safe_text(session_id, 160),
                            role,
                            _safe_text(content, 4000),
                            _safe_text(source, 80),
                            occurred_at,
                        ),
                    )
                    inserted = cursor.rowcount > 0
                connection.commit()
                self._schema_ready = True
                if now >= self._next_prune:
                    self._next_prune = now + _PRUNE_INTERVAL_S
                self._retry_after = 0.0
                return inserted
            except Exception:
                if connection is not None:
                    try:
                        connection.rollback()
                    except Exception as cleanup_error:
                        logger.warning(
                            "PostgreSQL chat rollback failed (%s).",
                            type(cleanup_error).__name__,
                        )
                    try:
                        self.close()
                    except Exception as cleanup_error:
                        logger.warning(
                            "PostgreSQL chat connection cleanup failed (%s).",
                            type(cleanup_error).__name__,
                        )
                self._retry_after = time.monotonic() + _RETRY_DELAY_S
                raise

    def list_chat_messages(
        self,
        limit: int,
        *,
        sources: tuple[str, ...] | None = None,
    ) -> list[dict[str, Any]]:
        """Return persisted chat entries in chronological order."""
        safe_limit = max(1, min(int(limit), 500))
        with self._lock:
            connection = self._connect()
            with connection.cursor() as cursor:
                if not self._schema_ready:
                    self._create_schema(cursor, prune=False)
                    connection.commit()
                    self._schema_ready = True
                if sources:
                    cursor.execute(
                        """
                        SELECT message_id, session_id,
                               EXTRACT(EPOCH FROM created_at), role, content, source
                        FROM ultron_chat_messages
                        WHERE source = ANY(%s)
                        ORDER BY created_at DESC, message_id DESC
                        LIMIT %s
                        """,
                        (list(sources), safe_limit),
                    )
                else:
                    cursor.execute(
                        """
                        SELECT message_id, session_id,
                               EXTRACT(EPOCH FROM created_at), role, content, source
                        FROM ultron_chat_messages
                        ORDER BY created_at DESC, message_id DESC
                        LIMIT %s
                        """,
                        (safe_limit,),
                    )
                rows = cursor.fetchall()
            return [
                {
                    "id": row[0],
                    "session_id": row[1],
                    "ts": float(row[2]),
                    "role": "ultron" if row[3] == "assistant" else "user",
                    "text": row[4],
                    "from": row[5],
                }
                for row in reversed(rows)
            ]

    def load_server_config(self) -> dict[str, Any] | None:
        """Return the persisted non-secret server configuration, if present."""
        with self._lock:
            connection = self._connect()
            with connection.cursor() as cursor:
                if not self._schema_ready:
                    self._create_schema(cursor, prune=False)
                    connection.commit()
                    self._schema_ready = True
                cursor.execute(
                    """
                    SELECT config_value
                    FROM ultron_server_config
                    WHERE config_key = %s
                    """,
                    ("web",),
                )
                row = cursor.fetchone()
            connection.commit()
            return row[0] if row else None

    def save_server_config(
        self, config: dict[str, Any], *, only_if_absent: bool = False
    ) -> None:
        """Persist a sanitized server configuration snapshot as JSONB."""
        conflict = (
            "ON CONFLICT (config_key) DO NOTHING"
            if only_if_absent
            else "ON CONFLICT (config_key) DO UPDATE "
            "SET config_value = EXCLUDED.config_value, "
            "updated_at = CURRENT_TIMESTAMP"
        )
        with self._lock:
            connection = None
            try:
                connection = self._connect()
                with connection.cursor() as cursor:
                    if not self._schema_ready:
                        self._create_schema(cursor, prune=False)
                    cursor.execute(
                        f"""
                        INSERT INTO ultron_server_config
                            (config_key, config_value)
                        VALUES (%s, %s::jsonb)
                        {conflict}
                        """,
                        ("web", json.dumps(config, ensure_ascii=False, default=str)),
                    )
                connection.commit()
                self._schema_ready = True
            except Exception:
                if connection is not None:
                    try:
                        connection.rollback()
                    except Exception as cleanup_error:
                        logger.warning(
                            "PostgreSQL config rollback failed (%s).",
                            type(cleanup_error).__name__,
                        )
                raise

    def close(self) -> None:
        connection, self._connection = self._connection, None
        if connection is not None and not connection.closed:
            connection.close()


_store_lock = threading.Lock()
_store: PostgresAuditStore | None = None
_store_signature: tuple[str, str] | None = None
_warning_times: dict[str, float] = {}


def _warn_limited(key: str, message: str, *args: Any) -> None:
    now = time.monotonic()
    with _store_lock:
        last = _warning_times.get(key, 0.0)
        if now - last < _WARNING_INTERVAL_S:
            return
        _warning_times[key] = now
    logger.warning(message, *args)


def _get_store() -> PostgresAuditStore | None:
    global _store, _store_signature

    dsn = os.environ.get("POSTGRES_CONNECTION_STRING", "").strip()
    if not dsn:
        return None
    if "REPLACE_WITH_NEW_PASSWORD" in dsn:
        _warn_limited(
            "postgres-placeholder",
            "PostgreSQL audit logging is disabled until "
            "POSTGRES_CONNECTION_STRING has a real password.",
        )
        return None

    actor = os.environ.get("ULTRON_AUDIT_USER", "").strip() or "local-user"
    signature = (dsn, actor)
    with _store_lock:
        if _store_signature != signature:
            if _store is not None:
                _store.close()
            _store = PostgresAuditStore(dsn, actor)
            _store_signature = signature
        return _store


def initialize_postgres_audit_store() -> bool:
    """Create the PostgreSQL audit table at server startup when configured."""
    try:
        store = _get_store()
        if store is None:
            return False
        store.initialize()
    except Exception as exc:
        detail = (
            "PostgreSQL audit driver is unavailable; install the postgres-audit extra."
            if isinstance(exc, ModuleNotFoundError)
            else "PostgreSQL audit initialization failed (%s); events may be missing."
        )
        if "%s" in detail:
            _warn_limited(
                f"postgres-init-{type(exc).__name__}", detail, type(exc).__name__
            )
        else:
            _warn_limited("postgres-driver", detail)
        return False
    return True


def _record(event_type: str, **fields: Any) -> bool:
    try:
        store = _get_store()
        if store is None:
            return False
        store.write(event_type, **fields)
    except Exception as exc:
        detail = (
            "PostgreSQL audit driver is unavailable; install the postgres-audit extra."
            if isinstance(exc, ModuleNotFoundError)
            else "PostgreSQL audit write failed (%s); events may be missing."
        )
        if "%s" in detail:
            _warn_limited(
                f"postgres-write-{type(exc).__name__}", detail, type(exc).__name__
            )
        else:
            _warn_limited("postgres-driver", detail)
        return False
    return True


def save_chat_message(
    role: str,
    content: str,
    *,
    source: str,
    session_id: str | None = None,
    message_id: str | None = None,
    occurred_at: float | None = None,
) -> bool | None:
    """Persist one chat message and its parent session.

    Returns ``None`` when PostgreSQL is not configured, otherwise whether this
    message ID was newly inserted.
    """
    if (
        role not in {"user", "assistant"}
        or not isinstance(content, str)
        or not content.strip()
    ):
        return False
    store = _get_store()
    if store is None:
        return None
    session_id = _safe_text(session_id or uuid.uuid4().hex, 160) or uuid.uuid4().hex
    message_id = _safe_text(message_id or uuid.uuid4().hex, 160) or uuid.uuid4().hex
    inserted = store.write_chat_message(
        message_id=message_id,
        session_id=session_id,
        role=role,
        content=content,
        source=source,
        occurred_at=occurred_at,
    )
    if inserted:
        store.write(
            "chat",
            source=source,
            session_id=session_id,
            role=role,
            content=content,
        )
    return inserted


def record_chat(
    role: str,
    content: str,
    *,
    source: str,
    session_id: str | None = None,
    message_id: str | None = None,
) -> bool:
    if (
        role not in {"user", "assistant"}
        or not isinstance(content, str)
        or not content.strip()
    ):
        return False
    try:
        return bool(
            save_chat_message(
                role,
                content,
                source=source,
                session_id=session_id,
                message_id=message_id,
            )
        )
    except Exception as exc:
        detail = (
            "PostgreSQL audit driver is unavailable; install the postgres-audit extra."
            if isinstance(exc, ModuleNotFoundError)
            else "PostgreSQL chat write failed (%s); messages may be missing."
        )
        if "%s" in detail:
            _warn_limited(
                f"postgres-chat-{type(exc).__name__}", detail, type(exc).__name__
            )
        else:
            _warn_limited("postgres-driver", detail)
        return False


def get_chat_history(
    limit: int,
    *,
    sources: tuple[str, ...] | None = None,
) -> list[dict[str, Any]] | None:
    """Load chat history, or return ``None`` when PostgreSQL isn't configured."""
    store = _get_store()
    if store is None:
        return None
    return store.list_chat_messages(limit, sources=sources)


def record_tool_action(
    session_id: str,
    tool: str,
    args: Any,
    result: str,
    *,
    source: str = "ultron",
    success: bool | None = None,
    duration_ms: float | None = None,
) -> bool:
    return _record(
        "tool_action",
        source=source,
        session_id=session_id,
        action_name=tool,
        action_args=json.dumps(args, ensure_ascii=False, default=str),
        action_result=result,
        action_success=success,
        duration_ms=duration_ms,
    )


def record_tool_call_event(event: Any) -> None:
    data = getattr(event, "data", None)
    if not isinstance(data, dict):
        return
    tool = data.get("tool")
    if not isinstance(tool, str) or not tool:
        return
    metadata = data.get("metadata")
    metadata = metadata if isinstance(metadata, dict) else {}
    latency = data.get("latency")
    duration_ms = latency * 1000 if isinstance(latency, (int, float)) else None
    record_tool_action(
        str(data.get("agent") or ""),
        tool,
        metadata.get("arguments", {}),
        str(data.get("result") or ""),
        source="agent_tool",
        success=data.get("success") if isinstance(data.get("success"), bool) else None,
        duration_ms=duration_ms,
    )


def record_http_request(
    method: str,
    path: str,
    status_code: int,
    *,
    source: str,
    session_id: str,
) -> bool:
    return _record(
        "http_request",
        source=source,
        session_id=session_id,
        method=method,
        path=path,
        status_code=status_code,
    )


def source_for_request(request: Any) -> str:
    path = request.url.path
    if "x-ultron-phone" in request.headers:
        return "phone"
    if path.startswith("/v1/ultron/reply"):
        return "voice_hud"
    if path == "/v1/ultron/history":
        return "chat_history"
    if path == "/v1/chat/completions":
        return "chat_api"
    return "api"


class PostgresAuditMiddleware(BaseHTTPMiddleware):
    """Record API request metadata without reading headers, query, or bodies."""

    async def dispatch(self, request, call_next):
        if request.method not in {"GET", "POST"} or not request.url.path.startswith(
            "/v1/"
        ):
            return await call_next(request)

        session_id = uuid.uuid4().hex
        status_code = 500
        try:
            response = await call_next(request)
            status_code = response.status_code
            return response
        finally:
            route = request.scope.get("route")
            path = getattr(route, "path", None) or "[unmatched-route]"
            await run_in_threadpool(
                record_http_request,
                request.method,
                path,
                status_code,
                source=source_for_request(request),
                session_id=session_id,
            )


def close_postgres_audit_store() -> None:
    global _store, _store_signature
    with _store_lock:
        if _store is not None:
            _store.close()
        _store = None
        _store_signature = None
