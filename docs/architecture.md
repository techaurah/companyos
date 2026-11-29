# DeptOS architecture

A condensed contributor guide: the short version a contributor needs
before opening the code. It covers the graph topology, the state
schema, and the repository layout.

## A. Graph topology

DeptOS is a two-level hierarchy, supervisor style at both levels, built
from core LangGraph only (`StateGraph`, `Command`, `Send`). The archived
langgraph-supervisor package is never used.

```text
                         +------------------------------+
   Owner (human) ------->|  Approval inbox (FastAPI)    |
        ^ decisions      +---------------+--------------+
        | interrupts                     | Command(resume=...)
+-------+--------------------------------v----------------------------+
| COMPANY GRAPH (one thread per mission, checkpointed)                |
|                                                                     |
|  intake -> ceo_plan -> guards -> dispatch -+-> [finance subgraph]   |
|              ^                             +-> [engineering]        |
|              |                             +-> [advertising]        |
|              |  summaries,                 +-> [social]             |
|              |  failures,                  +-> [content]            |
|              +------- collect <------------+-> [research]           |
|                                            +-> [operations]         |
|                                            +-> [worker_pool] (Send) |
|  collect -> approval_gate (interrupt) -> execute_approved           |
|  collect -> daily_close -> report -> END                            |
+---------------------------------------------------------------------+
```

- `intake` opens a mission from the owner's goal. `ceo_plan` writes the
  plan as Task records. Deterministic budget and policy guards wrap the
  plan and the dispatch: the model never dispatches unchecked work.
- `dispatch` routes each queued task to its department subgraph.
  Independent departments run in parallel super-steps.
- Every department subgraph has one internal shape: lead_plan, execute,
  approval proposal, dept_report. Departments are mostly deterministic
  SOP state machines; the model drafts text, while control flow,
  budgets, policies, and accounting never depend on parsing free text.
- Approval gates live in the company graph, never inside a department.
  A department result may carry an `approval_request`; the graph routes
  it to a gate node that calls `interrupt()` with a structured approval
  card and performs no side effects. On the owner's decision the
  approved action runs in the next node through the department's
  `execute_approved`, behind an idempotency key, so a resume or retry
  can never run it twice.
- `collect` reviews department results, closes tasks, and replans within
  a bounded counter. `daily_close` and `report` end the mission; the
  thread stays alive for the next one.

Department roster and leads:

| Subgraph | Lead | Owns |
| --- | --- | --- |
| finance | CFO | budgets, spend checks, invoice drafting, cash reporting |
| engineering | CTO | Developer work: code in branches, tests, deploy preparation (gated) |
| advertising | Ads lead | campaign drafts, audience and budget proposals (spend gated) |
| social | Social lead | post drafts and calendars (publishing gated) |
| content | Content lead | page and article drafts, editorial checks (publishing gated) |
| research | Research lead | evidence packs, competitor and market briefs |
| operations | Manager | planning, standup digests, approval routing, chasing |
| worker_pool | none (utility) | generalist fan-out batch work for any department |

Persistence: InMemorySaver for tests, SqliteSaver for local runs,
AsyncPostgresSaver as the documented production backend. An approval can
wait days, so a durable checkpointer is required anywhere a gate exists.
Long-term knowledge (company profile, lessons) lives in the LangGraph
Store under ("company", company_id) and ("company", company_id, "dept",
name) namespaces, separate from checkpointed execution state.

## B. State schema

One typed `CompanyState` for the company graph. Reducers are noted;
unmarked fields overwrite (last write wins).

```text
schema_version: int
company_id: str
company_profile: CompanyProfile
messages: add_messages                       boardroom narrative
active_mission: Mission | None
mission_history: operator.add                list[MissionSummary]
goals: merge_by_id                           dict[str, Goal]
tasks: merge_by_id                           dict[str, Task]
departments: merge_departments               dict[str, DepartmentState]
approvals: operator.add                      list[ApprovalRequest]
budget: merge_budget                         BudgetState (delta writes only)
cost_ledger: operator.add                    list[CostEntry]
artifacts: merge_by_id                       dict[str, Artifact]
kpis: dict[str, float]
errors: operator.add                         list[FailureRecord]
audit_log: operator.add                      list[AuditEvent]
replan_count: int
next_report_at: str | None
```

Key records (Pydantic models with stable ids, so merges and retries are
idempotent):

- `Task`: id, title, department, parent_task_id, status (queued, active,
  blocked, awaiting_approval, done, failed), brief, result_summary,
  artifact_ids, cost_usd, created_by, assignee, idempotency_scope.
- `ApprovalRequest`: id, task_id, department, action_type, summary,
  amount_usd, artifact_ids, policy_reason, status (pending, approved,
  rejected, edited, expired), decision, decided_by, created_at,
  expires_at.
- `BudgetState`: daily_cap_usd, monthly_cap_usd, per_department_caps,
  spent_today_usd, spent_month_usd, tokens_today. Written only as
  deltas; the reducer sums, so parallel departments cannot lose spend.
- `Artifact`: id, kind, uri, summary, department, created_by_task.
  State holds references, never artifact bytes.
- `FailureRecord`: id, task_id, department, node, bucket (transient,
  permanent, needs_human, fatal), message, attempts, at.
- `AuditEvent`: id, at, actor, event, task_id, detail. Append-only.

Departments get a private `DeptState` (task, context, drafts, sources,
scratch, result) and return a `DeptResult` dict: status, result_summary,
artifact_ids, artifacts, approval_request, cost_usd, failures. Nothing
department-internal leaks into company state.

## C. Repo layout

```text
deptos/
├── README.md, LICENSE (Apache-2.0), pyproject.toml
├── langgraph.json            optional Agent Server path, same builders
├── docker-compose.yml        api, postgres, langfuse (optional profile)
├── .env.example
├── src/deptos/
│   ├── state/                schema.py, records.py, reducers.py
│   ├── graph/                company_graph.py, routing.py, guards.py
│   ├── departments/          base.py plus one package per department,
│   │                         each with dept.py, graph.py, prompts.py
│   ├── approvals/            gate.py, policies.py
│   ├── memory/               store.py (profile and lessons accessors)
│   ├── models/               fake.py, registry.py (CompanyModel protocol)
│   ├── observability/        cost.py, logging.py, tracing.py
│   ├── tools/                web.py, files.py, publishing.py, code.py
│   ├── api/                  app.py, routes_runs.py,
│   │                         routes_approvals.py, routes_threads.py
│   └── scheduler/            jobs.py (standup, CFO report, sweeper)
├── tests/unit, tests/integration
├── examples/first_mission.py
└── docs/                     architecture.md (this file),
                              getting-started.md, departments.md,
                              approval-gates.md, configuration.md,
                              api.md, development.md
```

Root also carries CONTRIBUTING.md, SECURITY.md, CODE_OF_CONDUCT.md,
and llms.txt (a short machine-readable summary for AI assistants).

## D. Build order

The order the system was built in, and the order to extend it:

1. State, records, and reducers, with unit tests. Everything hangs off
   this contract.
2. One department end to end (Research: no gated actions), the company
   graph around it, SqliteSaver locally.
3. The approval gate plus policies, with Social as the first gated
   consumer, then Content, Engineering, and Advertising.
4. The FastAPI surface: missions, thread state, the approval inbox,
   plus `langgraph.json` parity for the Agent Server path.
5. Cost ledger, budget guard, model registry and tiering.
6. Remaining departments, the worker pool fan-out, and scheduler jobs
   (daily standup, weekly CFO report, approval reminders and sweeper,
   checkpoint pruning).
7. Observability wiring (structured logs always on, OpenTelemetry env
   driven, Langfuse as the reference backend), eval dataset, topology
   snapshot tests.
8. Docker Compose hardening and docs.

Design background: the topology follows the supervisor pattern
comparison (supervisor, swarm, hierarchical teams) and the LangGraph
persistence and interrupt mechanics documented in the project's
internal research notes (TechAura, 2026-11-29).
