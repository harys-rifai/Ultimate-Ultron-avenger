# PostgreSQL Chat and Audit Storage

Ultron can persist chat sessions, messages, tool actions, and API request
metadata to PostgreSQL. Set `POSTGRES_CONNECTION_STRING` in
`~/.openjarvis/cloud-keys.env` and set `ULTRON_AUDIT_USER` to a local
attribution label. Install the optional driver with:

```bash
# API server:
uv sync --extra server --extra postgres-audit

# Desktop: add --extra postgres-audit to your usual uv sync extras.
```

On server startup, Ultron creates these tables if they do not exist:

- `ultron_chat_sessions`: one row per chat conversation/session, with its source
  and timestamps.
- `ultron_chat_messages`: user and assistant messages linked to a session.
  Message IDs make phone history uploads idempotent.
- `ultron_audit_events`: chat/action/API audit events.

The browser sends its conversation ID with chat requests. HUD/phone history
uses the provided session ID, or a source-specific session when none is sent.
Chat text is redacted and limited to 4,000 characters per message. Audit events
older than 90 days are removed; the chat history tables are not pruned by that
audit retention job.

Tool audit records include the tool name, success, and duration. HTTP records
contain only method, route, status, timestamp, source, and the configured user
label; request/response bodies, headers, query strings, and client IP addresses
are not stored. The user label is attribution only, not an authenticated
identity. Do not use a PostgreSQL superuser for this connection when a narrowly
privileged account will suffice.

PostgreSQL storage is opt-in: if no connection string is configured, audit and
chat messages continue to use the local history behavior where available. If
the driver is missing, the connection is unavailable, or the connection string
still contains its setup placeholder, Ultron logs a warning; PostgreSQL-backed
history is unavailable until the database can be reached.
