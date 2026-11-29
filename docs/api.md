# API reference

DeptOS ships a small FastAPI surface: start missions, inspect company
state, and work the approval inbox. It is the same graph the demo
runs; the API is a window on it, not a separate system.

Run it:

```bash
uvicorn deptos.api.app:create_app --factory --port 8000
```

## Endpoints

### `GET /health`

Liveness check. Returns the service status.

### `POST /missions`

Start a mission on a fresh thread. The graph runs until it finishes
or pauses on an approval gate.

Request body:

```json
{ "goal": "Launch a lead follow-up service for clinics" }
```

An optional `tasks` object can seed pre-planned tasks. Response:

```json
{
  "thread_id": "…",
  "status": "…",
  "pending_approvals": [ … ]
}
```

### `GET /threads/{thread_id}/state`

The full checkpointed company state for a thread: mission, tasks
with statuses, budget and ledger, approvals, artifacts, and the audit
log. This is the owner's window into what the company is doing.

### `GET /approvals?thread_id=…`

The approval inbox for a thread: every approval currently waiting on
the owner, each with its action type, summary, amount, artifacts, and
policy reason.

### `POST /approvals/{approval_id}/decision`

Post the owner's decision and resume the thread. Request body:

```json
{ "thread_id": "…", "decision": "approved", "note": "optional" }
```

Decisions follow the gate contract: `approved`, `rejected`,
`edited`, `respond`. (`expired` exists too; it is issued by the
scheduler's sweeper, not by owners.) The response reports the new run
status and any further approvals the resumed run produced, so a
mission with two gated actions takes two decisions, in order.

## Notes

- There is no authentication layer in v1. Run the API on a trusted
  network or behind your own auth proxy; do not expose it publicly
  as-is.
- State is only as durable as your checkpointer: the default demo
  wiring is in-memory. See [configuration.md](configuration.md) for
  Sqlite and Postgres.
- The LangGraph Agent Server path (`langgraph.json`) exposes the
  same graph through LangGraph's own API if you prefer it.
