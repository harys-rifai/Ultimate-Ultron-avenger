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
- `ultron_server_config`: the non-secret web/server configuration snapshot in
  JSONB. On first startup, local `config.toml` values seed this row; thereafter
  PostgreSQL values override matching local settings in the server. Analytics
  preference changes are written to PostgreSQL as well.
- `ultron_channel_sessions`: channel conversation history, notification
  preferences, and pending responses.
- `ultron_sessions` and `ultron_session_messages`: cross-channel user sessions
  and their message history.

Values with names indicating API keys, passwords, tokens, secrets, credentials,
or private keys are excluded from the PostgreSQL configuration snapshot.
Provider keys and integration credentials remain in `cloud-keys.env` or the
credential store. Existing rows from the two session SQLite tables are copied
idempotently, and the original SQLite file is retained.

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
