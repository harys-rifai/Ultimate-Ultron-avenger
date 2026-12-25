# PostgreSQL Audit Trail

Ultron can persist chat messages, tool actions, and API request metadata to
PostgreSQL. Set `POSTGRES_CONNECTION_STRING` in
`~/.openjarvis/cloud-keys.env` and set `ULTRON_AUDIT_USER` to a local
attribution label. Install the optional driver with:

```bash
# API server:
uv sync --extra server --extra postgres-audit

# Desktop: add --extra postgres-audit to your usual uv sync extras.
```

The server creates the `ultron_audit_events` table on the first write and
removes records older than 90 days. Chat text and tool arguments/results are
redacted and length-limited. Tool records include the tool name, success, and
duration. HTTP records contain only method, route, status, timestamp, source,
and the configured user label; request/response bodies, headers, query strings,
and client IP addresses are not stored. The user label is attribution only,
not an authenticated identity. Do not use a PostgreSQL superuser for this
connection when a narrowly privileged account will suffice.

The audit writer is opt-in: if no connection string is configured, it does not
write to PostgreSQL. If the driver is missing, the connection is unavailable,
or the connection string still contains its setup placeholder, Ultron logs a
warning and continues serving requests; events may be missing until the
database is reachable.
