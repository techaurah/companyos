# Configuration

DeptOS is configured through environment variables. Copy
`.env.example` to `.env` and fill in what you need; the demo and the
tests need nothing at all.

## Environment variables

| Variable | Default | What it does |
| --- | --- | --- |
| `DEPTOS_MODEL` | `fake` | Model selection. `fake` runs the deterministic offline model used by the demo and tests. A provider model name uses the registry tiers instead. |
| `OPENAI_API_KEY` | empty | Provider key, only needed for real models. |
| `ANTHROPIC_API_KEY` | empty | Provider key, only needed for real models. |
| `DEPTOS_SEARCH_PROVIDER` | `offline` | Search provider for the Research department. v1 ships `offline` only (sample sources, no network). |
| `DATABASE_URL` | local Sqlite | Production checkpointer and store database. Point at Postgres for real deployments. |
| `DEPTOS_TRACING` | `off` | `on` sends spans to any OpenTelemetry backend (Langfuse self-hosted is the documented default). Never required. |
| `DEPTOS_DAILY_BUDGET_USD` | `50` | Daily spend cap in USD. The guard warns at 80 percent and hard-stops dispatch at the cap. |
| `DEPTOS_MONTHLY_BUDGET_USD` | `1000` | Monthly spend cap in USD, same guard behaviour. |

Never commit a real `.env`. Keys live in the environment only; the
code never reads credentials from files or accepts them as tool
arguments.

## Models

Every agent calls one `CompanyModel` protocol
(`src/deptos/models/`), so providers swap without code changes:

- The **fake model** is deterministic and offline. It powers the
  demo, the test suite, and CI, which is why a fresh clone runs with
  zero keys.
- **Real providers** register in the model registry by name and tier.
  Set `DEPTOS_MODEL` to a registered provider model and provide its
  key in the environment. Tiering exists so cheap models handle
  drafting and strong models handle planning, per department, without
  touching department code.

## Persistence

LangGraph checkpointers, picked by environment:

- **InMemorySaver:** tests and the API demo. Nothing survives a
  restart.
- **SqliteSaver:** local runs. One file, durable threads, the right
  default for a single-machine company.
- **AsyncPostgresSaver:** production. Required anywhere an approval
  may wait days, because the paused thread must survive restarts.

Long-term knowledge (company profile, department lessons) lives in
the LangGraph Store, namespaced `("company", company_id)` and
`("company", company_id, "dept", name)`, separate from checkpointed
execution state.

## Deployment shapes

- **Plain self-host (default):** run the FastAPI app with `uvicorn`,
  Sqlite or Postgres behind it. `docker-compose.yml` ships the full
  stack: API, Postgres, and an optional Langfuse profile for tracing.
- **LangGraph Agent Server (optional):** `langgraph.json` points at
  the same graph builders, so the managed server path runs identical
  code. Nothing in the departments knows which host runs them.

## Scheduler jobs

The operating rhythm is a set of pure functions over company state in
`src/deptos/scheduler/jobs.py`, ready to wire to cron or any
scheduler:

| Job | Cadence | Output |
| --- | --- | --- |
| `daily_standup` | Daily | Digest of done, blocked, and waiting work per department |
| `weekly_cfo_report` | Weekly | Spend vs budget per department, ledger totals, cap warnings |
| `approval_sweeper` | Hourly to daily | Reminders for aging approvals, expiry past the TTL (default 72 hours) |
| `checkpoint_prune_note` | As needed | Guidance for pruning old checkpoints safely |
