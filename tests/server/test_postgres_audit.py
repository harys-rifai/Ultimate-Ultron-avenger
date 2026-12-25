from __future__ import annotations

from unittest.mock import MagicMock

from fastapi import FastAPI
from fastapi.testclient import TestClient

from ultron.core.config import UltronConfig
from ultron.core.events import Event, EventBus, EventType
from ultron.server import postgres_audit, routes, ultron_brain
from ultron.server.app import create_app


class _Cursor:
    def __init__(self) -> None:
        self.calls: list[tuple[str, tuple | None]] = []
        self.rowcount = 1

    def execute(self, query: str, params: tuple | None = None) -> None:
        self.calls.append((query, params))

    def fetchall(self):
        return []

    def fetchone(self):
        return None

    def __enter__(self):
        return self

    def __exit__(self, *_args) -> None:
        return None


class _Connection:
    def __init__(self) -> None:
        self.closed = 0
        self.cursor_instance = _Cursor()
        self.commits = 0
        self.rollbacks = 0

    def cursor(self) -> _Cursor:
        return self.cursor_instance

    def commit(self) -> None:
        self.commits += 1

    def rollback(self) -> None:
        self.rollbacks += 1

    def close(self) -> None:
        self.closed = 1


def _app():
    engine = MagicMock()
    engine.engine_id = "mock"
    engine.health.return_value = True
    engine.list_models.return_value = ["test-model"]
    engine.generate.return_value = {
        "content": "Answer from mock",
        "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
        "model": "test-model",
        "finish_reason": "stop",
    }

    async def stream(*_args, **_kwargs):
        yield "Streamed answer"

    engine.stream = stream
    config = UltronConfig()
    config.analytics.enabled = False
    config.traces.enabled = False
    config.security.enabled = False
    return create_app(engine, "test-model", config=config)


def test_app_subscribes_and_unsubscribes_agent_tool_audit(monkeypatch):
    events = []
    initialized = []
    monkeypatch.setattr(
        postgres_audit,
        "record_tool_action",
        lambda *args, **kwargs: events.append((args, kwargs)),
    )
    monkeypatch.setattr(
        postgres_audit,
        "initialize_postgres_audit_store",
        lambda: initialized.append(True) or True,
    )
    bus = EventBus()
    engine = MagicMock()
    engine.engine_id = "mock"
    engine.health.return_value = True
    engine.list_models.return_value = ["test-model"]
    config = UltronConfig()
    config.analytics.enabled = False
    config.traces.enabled = False
    config.security.enabled = False
    app = create_app(engine, "test-model", bus=bus, config=config)
    assert initialized == [True]
    callback = app.state._audit_tool_callback

    bus.publish(
        EventType.TOOL_CALL_END,
        {
            "tool": "calculator",
            "agent": "agent-1",
            "success": True,
            "latency": 0.1,
            "result": "4",
            "metadata": {"arguments": {"expression": "2+2"}},
        },
    )
    assert events[0][0][:2] == ("agent-1", "calculator")

    with TestClient(app):
        pass
    assert callback not in bus._subscribers[EventType.TOOL_CALL_END]


def test_postgres_store_redacts_chat_and_prunes_old_rows():
    connection = _Connection()
    store = postgres_audit.PostgresAuditStore("postgresql://not-used", "harys")
    store._connect = lambda: connection

    store.write(
        "chat",
        source="chat_api",
        session_id="session-1",
        role="user",
        content=(
            "My password: hunter2; "
            "postgresql://postgres:dbPass09@localhost:5006/ultron_db"
        ),
    )

    sql = [query for query, _params in connection.cursor_instance.calls]
    insert = next(
        params
        for query, params in connection.cursor_instance.calls
        if query == postgres_audit._INSERT
    )
    assert any("INTERVAL '90 days'" in query for query in sql)
    assert insert[1] == "harys"
    assert "hunter2" not in insert[8]
    assert "dbPass09" not in insert[8]
    assert insert[8].count("[hidden]") >= 2
    assert postgres_audit._INSERT.count("%s") == len(insert)
    assert connection.commits == 1


def test_postgres_store_initializes_schema_without_waiting_for_first_event():
    connection = _Connection()
    store = postgres_audit.PostgresAuditStore("postgresql://not-used", "harys")
    store._connect = lambda: connection

    store.initialize()

    queries = [query for query, _params in connection.cursor_instance.calls]
    assert postgres_audit._CREATE_TABLE in queries
    assert postgres_audit._CREATE_INDEX in queries
    assert postgres_audit._CREATE_CHAT_SESSIONS in queries
    assert postgres_audit._CREATE_CHAT_MESSAGES in queries
    assert postgres_audit._CREATE_SERVER_CONFIG in queries
    assert postgres_audit._CREATE_CHANNEL_SESSIONS in queries
    assert postgres_audit._CREATE_SESSIONS in queries
    assert postgres_audit._CREATE_SESSION_MESSAGES in queries
    assert any("INTERVAL '90 days'" in query for query in queries)
    assert postgres_audit._INSERT not in queries
    assert store._schema_ready
    assert connection.commits == 1


def test_postgres_store_persists_server_config_as_jsonb():
    connection = _Connection()
    store = postgres_audit.PostgresAuditStore("postgresql://not-used", "harys")
    store._connect = lambda: connection

    store.save_server_config({"analytics": {"enabled": False}}, only_if_absent=True)

    query, params = next(
        (query, params)
        for query, params in connection.cursor_instance.calls
        if "INSERT INTO ultron_server_config" in query
    )
    assert "ON CONFLICT (config_key) DO NOTHING" in query
    assert params[0] == "web"
    assert '"analytics": {"enabled": false}' in params[1]
    assert connection.commits == 1


def test_postgres_chat_write_persists_session_and_redacted_question():
    connection = _Connection()
    store = postgres_audit.PostgresAuditStore("postgresql://not-used", "harys")
    store._connect = lambda: connection

    inserted = store.write_chat_message(
        message_id="message-1",
        session_id="conversation-1",
        role="user",
        content="My password: hunter2",
        source="chat_api",
    )

    assert inserted
    calls = connection.cursor_instance.calls
    session = next(
        params
        for query, params in calls
        if "INSERT INTO ultron_chat_sessions" in query
    )
    message = next(
        params
        for query, params in calls
        if "INSERT INTO ultron_chat_messages" in query
    )
    assert session == ("conversation-1", "harys", "chat_api")
    assert message[:3] == ("message-1", "conversation-1", "user")
    assert "hunter2" not in message[3]
    assert "[hidden]" in message[3]
    assert connection.commits == 1


def test_record_chat_writes_message_and_audit_event(monkeypatch):
    store = MagicMock()
    store.write_chat_message.return_value = True
    monkeypatch.setattr(postgres_audit, "_get_store", lambda: store)

    assert postgres_audit.record_chat(
        "user",
        "hello",
        source="chat_api",
        session_id="conversation-1",
        message_id="message-1",
    )

    store.write_chat_message.assert_called_once_with(
        message_id="message-1",
        session_id="conversation-1",
        role="user",
        content="hello",
        source="chat_api",
        occurred_at=None,
    )
    store.write.assert_called_once_with(
        "chat",
        source="chat_api",
        session_id="conversation-1",
        role="user",
        content="hello",
    )


def test_agent_tool_events_capture_name_outcome_and_duration(monkeypatch):
    events = []
    monkeypatch.setattr(
        postgres_audit,
        "record_tool_action",
        lambda *args, **kwargs: events.append((args, kwargs)),
    )
    event = Event(
        EventType.TOOL_CALL_END,
        timestamp=123,
        data={
            "tool": "web_search",
            "agent": "agent-1",
            "success": True,
            "latency": 0.25,
            "result": "two pages",
            "metadata": {"arguments": {"query": "weather"}},
        },
    )

    postgres_audit.record_tool_call_event(event)

    assert events == [
        (
            ("agent-1", "web_search", {"query": "weather"}, "two pages"),
            {"source": "agent_tool", "success": True, "duration_ms": 250.0},
        )
    ]


def test_http_middleware_records_metadata_for_api_requests(monkeypatch):
    events = []
    monkeypatch.setattr(
        postgres_audit,
        "record_http_request",
        lambda *args, **kwargs: events.append((args, kwargs)),
    )
    client = TestClient(_app())

    response = client.get("/v1/models?token=should-not-be-logged")

    assert response.status_code == 200
    assert len(events) == 1
    args, kwargs = events[0]
    assert args[:3] == ("GET", "/v1/models", 200)
    assert kwargs["source"] == "api"
    assert kwargs["session_id"]
    assert "token=" not in args[1]


def test_chat_completion_records_user_and_assistant(monkeypatch):
    events = []
    requests = []
    monkeypatch.setattr(
        routes,
        "record_chat",
        lambda role, content, **kwargs: events.append((role, content, kwargs)),
    )
    monkeypatch.setattr(
        postgres_audit,
        "record_http_request",
        lambda *args, **kwargs: requests.append((args, kwargs)),
    )
    client = TestClient(_app())

    response = client.post(
        "/v1/chat/completions",
        json={
            "model": "test-model",
            "conversation_id": "conversation-123",
            "messages": [{"role": "user", "content": "hello"}],
        },
    )

    assert response.status_code == 200
    assert [(role, content) for role, content, _kwargs in events] == [
        ("user", "hello"),
        ("assistant", "Answer from mock"),
    ]
    assert events[0][2]["source"] == "chat_api"
    assert events[0][2]["session_id"] == "conversation-123"
    assert events[0][2]["session_id"] == events[1][2]["session_id"]
    assert requests[0][0][:3] == ("POST", "/v1/chat/completions", 200)


def test_streaming_chat_records_completed_assistant_text(monkeypatch):
    events = []
    monkeypatch.setattr(
        routes,
        "record_chat",
        lambda role, content, **kwargs: events.append((role, content, kwargs)),
    )
    client = TestClient(_app())

    response = client.post(
        "/v1/chat/completions",
        json={
            "model": "test-model",
            "messages": [{"role": "user", "content": "hello"}],
            "stream": True,
        },
    )

    assert response.status_code == 200
    assert any(
        role == "assistant" and content == "Streamed answer"
        for role, content, _kwargs in events
    )


def test_hud_history_records_redacted_chat_entries(tmp_path, monkeypatch):
    events = []
    monkeypatch.setattr(
        ultron_brain, "_history_file", lambda: tmp_path / "history.jsonl"
    )
    monkeypatch.setattr(
        postgres_audit,
        "record_chat",
        lambda role, content, **kwargs: events.append((role, content, kwargs)),
    )
    app = FastAPI()
    app.include_router(ultron_brain.ultron_router)
    client = TestClient(app)

    response = client.post(
        "/v1/ultron/history",
        headers={"origin": "http://localhost:5173", "host": "localhost"},
        json={
            "entries": [
                {"id": "u1", "role": "user", "text": "Hi", "from": "pc"},
                {"id": "a1", "role": "ultron", "text": "Hello", "from": "pc"},
            ]
        },
    )

    assert response.status_code == 200
    assert [(role, content) for role, content, _kwargs in events] == [
        ("user", "Hi"),
        ("assistant", "Hello"),
    ]
    assert all(kwargs["source"] == "pc" for _role, _content, kwargs in events)


def test_hud_history_uses_postgres_when_configured(tmp_path, monkeypatch):
    saved = []
    monkeypatch.setattr(postgres_audit, "get_chat_history", lambda *_a, **_kw: [])
    monkeypatch.setattr(
        postgres_audit,
        "save_chat_message",
        lambda *args, **kwargs: saved.append((args, kwargs)) or True,
    )
    monkeypatch.setattr(
        ultron_brain, "_history_file", lambda: tmp_path / "history.jsonl"
    )
    app = FastAPI()
    app.include_router(ultron_brain.ultron_router)
    client = TestClient(app)

    response = client.post(
        "/v1/ultron/history",
        headers={"origin": "http://localhost:5173", "host": "localhost"},
        json={
            "entries": [
                {"id": "p1", "role": "user", "text": "Question", "from": "phone"},
                {"id": "p2", "role": "ultron", "text": "Answer", "from": "phone"},
            ]
        },
    )

    assert response.status_code == 200
    assert response.json() == {"added": 2}
    assert [args[0] for args, _kwargs in saved] == ["user", "assistant"]
    assert [kwargs["message_id"] for _args, kwargs in saved] == ["p1", "p2"]
    assert all(kwargs["session_id"] == "ultron-phone" for _args, kwargs in saved)
    assert not (tmp_path / "history.jsonl").exists()
