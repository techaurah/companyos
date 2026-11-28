# CompanyOS

An open-source, LangGraph-based business operating system: one system
that runs a whole small business through AI department agents,
coordinated like a real company.

The owner gives a goal in plain language. A CEO agent turns it into a
plan, a Manager breaks it into tasks, and department agents do the work:
Research builds evidence packs, Content drafts pages, Social prepares
posts, Advertising plans campaigns, Finance guards the money, and
Engineering builds in a sandbox. Anything that spends money, publishes
publicly, sends external messages, or deploys code stops at an approval
gate and waits for the owner. Drafts, research, and internal reports run
on their own.

CompanyOS is built for small businesses, agencies, and solo founders who
cannot hire a full team, and for the Python and LangGraph builders who
want to extend it.

## Why this exists

The agent frameworks (CrewAI, AG2, the OpenAI Agents SDK, LangGraph
itself) ship orchestration and no business departments. The "AI company"
projects that do ship roles mostly simulate a software team, or manage
external coding agents you bring yourself. CompanyOS fills a different
gap:

- **Working departments, not shells.** Advertising, Social Media,
  Content, Research, Finance, and Developer departments with real SOPs
  and tools in one repo.
- **A CFO, not a budget cap.** Budget versus actuals per department,
  spend advice, and a weekly CFO report, on top of the caps and hard
  stops that guard every dispatch.
- **One typed company state.** Goals, tasks, cash, approvals, artifacts,
  and department backlogs live in a single checkpointed state object
  every department reads and writes, so the company survives restarts
  and runs for months, not one-shot demos.
- **Approval gates typed by business risk.** Spend, publish, send,
  deploy, and pricing each carry their own policy, enforced in the
  graph, not in prompt text.
- **An operating rhythm.** Daily standup, weekly planning and CFO
  report, approval reminders and expiry, as first-class scheduled jobs.
  A business is a rhythm; the rhythm is built in.

## Architecture

Two-level hierarchy, supervisor style at both levels, built from core
LangGraph only (`StateGraph`, `Command`, `Send`). The company graph
supervises department subgraphs; each department lead supervises its own
steps. Approval gates live in the company graph: a department result may
carry an approval request, a gate node pauses the run with `interrupt()`
and a structured approval card, and the approved action executes in the
next node behind an idempotency key.

```text
Owner --goal--> intake -> ceo_plan -> guards -> dispatch
                                                  |
        +----------+----------+--------+----------+----------+
        v          v          v        v          v          v
     finance  engineering  advert.   social    content    research
        +----------+----------+--------+----------+----------+
                          |        operations, worker_pool (Send)
                          v
                       collect -> approval gate (interrupt)
                          |            | approved
                          |            v
                          |     execute_approved (idempotent)
                          v
                    daily_close -> report
```

Persistence is a LangGraph checkpointer: InMemorySaver for tests,
SqliteSaver for local runs, AsyncPostgresSaver documented for
production. Long-term knowledge (company profile, department lessons)
lives in the LangGraph Store, namespaced per company and department.
Every agent calls one `CompanyModel` protocol, so the deterministic
fake model that powers the demo and CI swaps for a real provider model
through the registry without code changes.

Full detail: [docs/architecture.md](docs/architecture.md).

## Departments

| Unit | Lead | What it does |
| --- | --- | --- |
| CEO | company graph | Sets direction from the owner's goal, plans missions, reviews results |
| CTO | engineering subgraph | Technology decisions, feasibility, security and lock-in checks |
| CFO | finance subgraph | Budget versus actuals, spend checks, invoice drafts, cash reporting |
| Manager | operations subgraph | Decomposes goals into tasks, routes approvals, chases status, standup digests |
| Worker pool | shared subgraph | Generalist fan-out work: cleaning lists, assembling packs, batch drafting |
| Advertising | ads lead | Campaign plans, copy variants, budget splits (spend gated) |
| Social Media | social lead | Post variants and content calendars (publishing gated) |
| Content Creation | content lead | Service pages, FAQs, articles, editorial checks (publishing gated) |
| Research | research lead | Evidence packs, competitor reviews, market briefs |
| Developer | engineering subgraph | Sandbox prototypes, code in branches, tests (deploy gated) |

## Quickstart

Needs Python 3.11 or newer (developed on 3.12).

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```

Run the worked example offline. It uses the fake model and dry-run
tools, so it needs no API keys and touches no network: a clinic lead
follow-up launch runs through Research, Finance, Content, and Social,
pauses at the publish approval gate, and completes after approval.

```bash
.venv/bin/python examples/first_mission.py
```

Run the tests:

```bash
pip install pytest httpx
pytest -q
```

Run the API (missions, thread state, and the approval inbox over HTTP):

```bash
uvicorn companyos.api.app:create_app --factory --port 8000
```

Then start a mission with `POST /missions`, inspect it with
`GET /threads/{thread_id}/state`, list waiting approvals with
`GET /approvals?thread_id=...`, and decide with
`POST /approvals/{approval_id}/decision`.

For production, copy `.env.example` to `.env`, point `DATABASE_URL` at
Postgres, and see `docker-compose.yml` for the self-hosted stack (API,
Postgres, optional Langfuse). `langgraph.json` also ships, so the
LangGraph Agent Server can run the identical graph code.

## Approval policy

The policy is a deterministic table in `src/companyos/approvals/`,
checked before any gated action, never left to model judgement:

| Action | Behaviour |
| --- | --- |
| Drafts, research, internal reports | Autonomous |
| Spend at or below 25 USD | Autonomous, logged |
| Spend above 25 USD | Owner approval |
| Publishing (social, pages, campaigns) | Owner approval |
| Sending external messages | Owner approval |
| Deploying code or changing production | Owner approval |
| Pricing changes | Owner approval |

Budget defaults: 50 USD daily cap, 1000 USD monthly cap, per-department
caps in state. The budget guard warns at 80 percent of a cap and
hard-stops new dispatch at the cap. Unanswered approvals are reminded
and then expired by scheduler jobs (default TTL 72 hours), so no
department waits forever.

Safety defaults in v1: web access is an offline sample provider,
publishing is a dry-run outbox file, and code helpers prepare branch
names and stubs without executing anything. Real tools plug in behind
the same interfaces, always downstream of the gates.

## Project status

v0.1.0, local build. The company graph, all departments, the approval
flow, the API, the scheduler jobs, and the worked example are in place
and covered by tests. Publishing to a public repository and live tool
integrations come after v0.1.0.

## Licence

Apache-2.0. See [LICENSE](LICENSE).
