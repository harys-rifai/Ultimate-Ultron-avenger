"""Tests for channel session store."""

from __future__ import annotations

import tempfile
from pathlib import Path

import pytest

from ultron.server.session_store import SessionStore


class _PostgresCursor:
    def __init__(self) -> None:
        self.executed: list[tuple[str, tuple | None]] = []
        self.batches: list[tuple[str, list[tuple]]] = []

    def execute(self, query: str, params: tuple | None = None) -> None:
        self.executed.append((query, params))

    def executemany(self, query: str, params) -> None:
        self.batches.append((query, list(params)))

    def __enter__(self):
        return self

    def __exit__(self, *_args) -> None:
        return None


class _PostgresConnection:
    def __init__(self) -> None:
        self.cursor_instance = _PostgresCursor()
        self.commits = 0
        self.closed = False

    def cursor(self):
        return self.cursor_instance

    def commit(self) -> None:
        self.commits += 1

    def close(self) -> None:
        self.closed = True


@pytest.fixture
def store():
    with tempfile.TemporaryDirectory() as tmpdir:
        s = SessionStore(db_path=str(Path(tmpdir) / "sessions.db"))
        yield s
        s.close()


def test_postgres_mode_imports_legacy_sessions_without_deleting_source(
    tmp_path, monkeypatch
):
    import sqlite3

    db_path = tmp_path / "sessions.db"
    legacy = sqlite3.connect(db_path)
    legacy.execute(
        "CREATE TABLE channel_sessions ("
        "sender_id TEXT NOT NULL, channel_type TEXT NOT NULL, "
        "conversation_history TEXT NOT NULL, "
        "preferred_notification_channel TEXT, pending_response TEXT, "
        "created_at TIMESTAMP, updated_at TIMESTAMP, "
        "PRIMARY KEY (sender_id, channel_type))"
    )
    legacy.execute(
        "INSERT INTO channel_sessions VALUES (?, ?, ?, ?, ?, ?, ?)",
        (
            "legacy-user",
            "telegram",
            '[{"role":"user","content":"hello"}]',
            "slack",
            None,
            "2026-01-01 10:00:00",
            "2026-01-01 11:00:00",
        ),
    )
    legacy.commit()
    legacy.close()
    connection = _PostgresConnection()
    monkeypatch.setenv("POSTGRES_CONNECTION_STRING", "postgresql://configured")
    monkeypatch.setattr("ultron.server.session_store.get_config_dir", lambda: tmp_path)
    monkeypatch.setattr(
        "ultron.server.session_store._connect_postgres", lambda _dsn: connection
    )

    migrated = SessionStore()

    statements = [query for query, _params in connection.cursor_instance.executed]
    migration_query, imported_rows = connection.cursor_instance.batches[0]
    assert any(
        "CREATE TABLE IF NOT EXISTS ultron_channel_sessions" in query
        for query in statements
    )
    assert "ON CONFLICT (sender_id, channel_type) DO NOTHING" in migration_query
    assert imported_rows == [
        (
            "legacy-user",
            "telegram",
            '[{"role":"user","content":"hello"}]',
            "slack",
            None,
            "2026-01-01 10:00:00",
            "2026-01-01 11:00:00",
        )
    ]
    check = sqlite3.connect(db_path)
    try:
        assert check.execute("SELECT COUNT(*) FROM channel_sessions").fetchone()[0] == 1
    finally:
        check.close()
    migrated.close()
    assert connection.closed


class TestGetOrCreate:
    def test_creates_new_session(self, store):
        session = store.get_or_create("user123", "twilio")
        assert session["sender_id"] == "user123"
        assert session["channel_type"] == "twilio"
        assert session["conversation_history"] == []
        assert session["preferred_notification_channel"] is None
        assert session["pending_response"] is None

    def test_returns_existing_session(self, store):
        store.get_or_create("user123", "twilio")
        store.append_message("user123", "twilio", "user", "hello")
        session = store.get_or_create("user123", "twilio")
        assert len(session["conversation_history"]) == 1

    def test_separate_sessions_per_channel(self, store):
        store.get_or_create("user123", "twilio")
        store.get_or_create("user123", "slack")
        store.append_message("user123", "twilio", "user", "hello via sms")
        twilio_session = store.get_or_create("user123", "twilio")
        slack_session = store.get_or_create("user123", "slack")
        assert len(twilio_session["conversation_history"]) == 1
        assert len(slack_session["conversation_history"]) == 0


class TestAppendMessage:
    def test_appends_message(self, store):
        store.get_or_create("user1", "slack")
        store.append_message("user1", "slack", "user", "hi")
        store.append_message("user1", "slack", "assistant", "hello!")
        session = store.get_or_create("user1", "slack")
        assert len(session["conversation_history"]) == 2
        assert session["conversation_history"][0] == {
            "role": "user",
            "content": "hi",
        }
        assert session["conversation_history"][1] == {
            "role": "assistant",
            "content": "hello!",
        }

    def test_concurrent_appends_from_separate_stores_keep_both_messages(
        self, tmp_path, monkeypatch
    ):
        """Concurrent read-modify-write appends must not overwrite each other."""
        import sqlite3
        import threading

        db_path = str(tmp_path / "sessions.db")
        seed = SessionStore(db_path=db_path)
        seed.get_or_create("user1", "slack")
        seed.close()

        first_read = threading.Event()
        release_first_read = threading.Event()
        original_connect = sqlite3.connect

        class ControlledConnection(sqlite3.Connection):
            def execute(self, sql, parameters=(), /):
                if "SELECT conversation_history" in sql and not first_read.is_set():
                    first_read.set()
                    assert release_first_read.wait(timeout=5)
                return super().execute(sql, parameters)

        def connect(*args, **kwargs):
            kwargs["factory"] = ControlledConnection
            return original_connect(*args, **kwargs)

        monkeypatch.setattr(sqlite3, "connect", connect)
        stores = [SessionStore(db_path=db_path), SessionStore(db_path=db_path)]
        errors = []

        def append(store, content):
            try:
                store.append_message("user1", "slack", "user", content)
            except Exception as exc:  # noqa: BLE001 - capture race symptoms
                errors.append(exc)

        first = threading.Thread(target=append, args=(stores[0], "first"))
        second = threading.Thread(target=append, args=(stores[1], "second"))
        first.start()
        assert first_read.wait(timeout=5)
        second.start()
        release_first_read.set()
        first.join(timeout=5)
        second.join(timeout=5)

        assert errors == []
        assert not first.is_alive()
        assert not second.is_alive()
        for store in stores:
            store.close()
        check = SessionStore(db_path=db_path)
        history = check.get_or_create("user1", "slack")["conversation_history"]
        check.close()
        assert {message["content"] for message in history} == {"first", "second"}

    def test_caps_history_at_max_turns(self, store):
        store.get_or_create("user1", "slack")
        for i in range(25):
            store.append_message("user1", "slack", "user", f"msg {i}")
        session = store.get_or_create("user1", "slack")
        assert len(session["conversation_history"]) == 20
        assert session["conversation_history"][0]["content"] == "msg 5"


class TestNotificationPreference:
    def test_set_and_get(self, store):
        store.get_or_create("user1", "twilio")
        store.set_notification_preference("user1", "twilio", "slack")
        session = store.get_or_create("user1", "twilio")
        assert session["preferred_notification_channel"] == "slack"


class TestPendingResponse:
    def test_set_and_get(self, store):
        store.get_or_create("user1", "twilio")
        store.set_pending_response("user1", "twilio", "full long response text here")
        session = store.get_or_create("user1", "twilio")
        assert session["pending_response"] == "full long response text here"

    def test_clear_pending(self, store):
        store.get_or_create("user1", "twilio")
        store.set_pending_response("user1", "twilio", "some text")
        store.clear_pending_response("user1", "twilio")
        session = store.get_or_create("user1", "twilio")
        assert session["pending_response"] is None


class TestExpireSessions:
    def test_expire_clears_old_history(self, store):
        store.get_or_create("user1", "twilio")
        store.append_message("user1", "twilio", "user", "old message")
        # Force the updated_at to be old
        store._db.execute(
            "UPDATE channel_sessions SET updated_at = datetime('now', '-25 hours')"
        )
        store._db.commit()
        store.expire_sessions(max_age_hours=24)
        session = store.get_or_create("user1", "twilio")
        assert session["conversation_history"] == []


class TestLastActiveChannel:
    def test_returns_most_recent(self, store):
        store.get_or_create("user1", "twilio")
        store.get_or_create("user1", "slack")
        store.append_message("user1", "slack", "user", "latest")
        result = store.get_last_active_channel("user1")
        assert result == "slack"

    def test_returns_none_for_unknown_user(self, store):
        assert store.get_last_active_channel("nobody") is None


class TestInMemoryDatabase:
    """``:memory:`` is a SQLite sentinel, not a path — it must not be created.

    ``secure_create`` treats it as a filename, which fails outright on Windows
    (``:`` is illegal there) and litters the working directory elsewhere.
    """

    def test_in_memory_store_is_usable(self):
        s = SessionStore(db_path=":memory:")
        try:
            session = s.get_or_create("user1", "twilio")
            assert session["sender_id"] == "user1"
        finally:
            s.close()

    def test_in_memory_store_creates_no_file(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        before = set(tmp_path.iterdir())
        s = SessionStore(db_path=":memory:")
        try:
            assert set(tmp_path.iterdir()) == before
            assert not (tmp_path / ":memory:").exists()
        finally:
            s.close()
