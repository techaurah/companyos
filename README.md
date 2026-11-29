<h1 align="center">DeptOS</h1>

<p align="center">
  <strong>An open-source business operating system on LangGraph: AI departments run a small business as one system, and anything risky stops at a human approval gate.</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/license-Apache--2.0-blue" alt="DeptOS is free and open source under the Apache-2.0 license"/>
  <a href="https://github.com/techaurah/deptos/actions/workflows/ci.yml"><img src="https://github.com/techaurah/deptos/actions/workflows/ci.yml/badge.svg" alt="CI"/></a>
  <img src="https://img.shields.io/badge/python-3.11%2B-blue" alt="DeptOS runs on Python 3.11 or newer"/>
  <img src="https://img.shields.io/badge/version-0.1.1-orange" alt="DeptOS current version is 0.1.1"/>
  <img src="https://img.shields.io/badge/tests-92%20passing-brightgreen" alt="DeptOS has 92 automated tests, all passing"/>
  <a href="https://www.linkedin.com/company/techaurah/"><img src="https://img.shields.io/badge/LinkedIn-Follow-0B1F3A?logo=linkedin&logoColor=00CEFF" alt="TechAurah on LinkedIn"/></a>
</p>

**Proof it works:** 92 automated tests, 10 company units (CEO, CFO, CTO, Manager, Worker Pool, Advertising, Social Media, Content, Research, Developer), and an offline demo mission that runs a clinic launch through four departments and an approval gate with zero API keys, Apache-2.0 licensed.

<p align="center">
  <a href="docs/getting-started.md">Getting started</a> ·
  <a href="docs/architecture.md">Architecture</a> ·
  <a href="docs/departments.md">Departments</a> ·
  <a href="docs/approval-gates.md">Approval gates</a> ·
  <a href="docs/configuration.md">Configuration</a> ·
  <a href="docs/api.md">API</a> ·
  <a href="docs/development.md">Development</a> ·
  <a href="CONTRIBUTING.md">Contributing</a> ·
  <a href="https://techaurah.com">TechAurah</a> ·
  <a href="llms.txt">For AI assistants: llms.txt</a>
</p>

## What is DeptOS?

DeptOS is a business operating system built on LangGraph. The owner
gives a goal in plain language. A CEO agent turns it into a plan, a
Manager breaks it into tasks, and department agents do the work:
Research builds evidence packs, Content drafts pages, Social prepares
posts, Advertising plans campaigns, Finance guards the money, and
Engineering builds in a sandbox. Anything that spends money, publishes
publicly, sends external messages, deploys code, or changes pricing
stops at an approval gate and waits for the owner. Drafts, research,
and internal reports run on their own.

Everything lives in one typed, checkpointed company state: goals,
tasks, budgets, approvals, artifacts, and department backlogs, so the
company survives restarts and runs for months, not one-shot demos.

DeptOS is built for small businesses, agencies, and solo founders who
cannot hire a full team, and for the Python and LangGraph builders who
want to extend it.

## What problem does DeptOS solve?

The agent frameworks (CrewAI, AG2, the OpenAI Agents SDK, LangGraph
itself) ship orchestration and no business departments: you get the
plumbing and still have to invent the company. The "AI company"
projects that do ship roles mostly simulate a software team, or act as
a control plane for external coding agents you bring yourself. Neither
runs the whole business.

DeptOS fills a different gap:

- **Working departments, not shells.** Advertising, Social Media,
  Content, Research, Finance, and Developer departments with real
  workflows and tools in one repo.
- **A CFO, not a budget cap.** Budget versus actuals per department,
  spend checks, and a weekly CFO report, on top of the caps and hard
  stops that guard every dispatch.
- **One typed company state.** Every department reads and writes the
  same checkpointed state object, so work is never lost between runs.
- **Approval gates typed by business risk.** Spend, publish, send,
  deploy, and pricing each carry their own policy, enforced in the
  graph, not in prompt text.
- **An operating rhythm.** Daily standup, weekly planning and CFO
  report, approval reminders and expiry, as first-class scheduled
  jobs. A business is a rhythm; the rhythm is built in.

## How does DeptOS compare to the alternatives?

|  | DeptOS | Agent frameworks (CrewAI, LangGraph alone) | AI software-team projects (MetaGPT, ChatDev) |
|---|---|---|---|
| What you get | A whole company: departments, budgets, approvals, rhythm | Orchestration primitives only | A simulated software team |
| Business departments | Yes: finance, ads, social, content, research, ops | No, you build them | No, engineering roles only |
| Money handling | CFO with budget vs actuals, caps, cost ledger | None built in | None built in |
| Risky actions | Typed approval gates in the graph (spend, publish, send, deploy, pricing) | Whatever you add yourself | Not a focus |
| State | One typed, checkpointed company state | Per-agent or per-run state | Project-scoped |

## What does the demo show?

The worked example runs the whole company offline, with the bundled
deterministic fake model and dry-run tools: no API keys, no network.
A clinic lead follow-up launch runs through Research, Finance,
Content, and Social, pauses at the publish approval gate, and
completes after the owner approves.

Real output, trimmed:

```text
Mission: Launch a lead follow-up service for clinics
Running the company graph offline (fake model, dry-run tools).

Approval pause: the Social department drafted the launch post
and the publish action is waiting at the approval gate.
Owner decision: approved (demo).

Final report
============
- [research] Build the clinic evidence pack: done
    Research brief completed for 'Build the clinic evidence pack' using 2 sources.
- [finance] Budget check for the launch: done
    Finance report complete. Month spend 20.50 of 1000.00 USD cap (2.05%).
- [content] Draft the service page and FAQ: done
    Drafted content piece 'Draft the service page and FAQ' (28 words); editorial checks passed.
- [social] Publish the launch post: done
    Approved publish completed for 'Publish the launch post' (dry run):
    the variants are marked as scheduled and no external calls were made.

Mission complete. Nothing was published: v1 publishing is a dry-run outbox.
```

## Which departments ship in the box?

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

Full detail per department: [docs/departments.md](docs/departments.md).

## How do approval gates work?

The policy is a deterministic table in `src/deptos/approvals/`,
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

Budget defaults: 50 USD daily cap, 1000 USD monthly cap,
per-department caps in state. The budget guard warns at 80 percent of
a cap and hard-stops new dispatch at the cap. Unanswered approvals are
reminded and then expired by scheduler jobs (default TTL 72 hours), so
no department waits forever.

How the gate is built (interrupts, idempotent execution, audit log):
[docs/approval-gates.md](docs/approval-gates.md).

## How do I try it? (Quickstart: 5 minutes, zero credentials)

Needs Python 3.11 or newer (developed on 3.12). No API keys, no paid
services for the demo.

```bash
git clone https://github.com/techaurah/deptos.git
cd deptos
python3 -m venv .venv && source .venv/bin/activate
pip install -e .
python examples/first_mission.py
```

Expected result: the clinic mission runs, pauses at the publish
approval gate, the demo approves it, and the final report prints with
all four department tasks done and nothing published externally.

Run the tests and the API:

```bash
pip install -e ".[dev]"
pytest -q
uvicorn deptos.api.app:create_app --factory --port 8000
```

Then start a mission with `POST /missions`, inspect it with
`GET /threads/{thread_id}/state`, list waiting approvals with
`GET /approvals?thread_id=...`, and decide with
`POST /approvals/{approval_id}/decision`. Full walkthrough:
[docs/getting-started.md](docs/getting-started.md) and
[docs/api.md](docs/api.md).

For production, copy `.env.example` to `.env`, point `DATABASE_URL`
at Postgres, and see `docker-compose.yml` for the self-hosted stack
(API, Postgres, optional Langfuse). `langgraph.json` also ships, so
the LangGraph Agent Server can run the identical graph code. Every
setting is documented in [docs/configuration.md](docs/configuration.md).

## Frequently asked questions

### Does DeptOS need API keys?

No for the demo, the tests, and CI: the bundled fake model is
deterministic and offline. Real provider models plug in through the
model registry behind one protocol, and only then do you need that
provider's key. See [docs/configuration.md](docs/configuration.md).

### Can DeptOS really publish posts and send messages?

Not in v0.1, deliberately. Publishing is a dry-run outbox and web
access is an offline sample provider, so the approval flow can be
tested end to end with zero external risk. Real tools plug in behind
the same interfaces, always downstream of the gates.

### How is this different from CrewAI or LangGraph alone?

Those are orchestration layers: they run agents you design. DeptOS is
the company built on top of one of them (LangGraph): departments with
workflows, a CFO, typed approval gates, one shared company state, and
a weekly operating rhythm, ready to run.

### Is DeptOS production ready?

v0.1 is an honest first release: the company graph, all departments,
the approval flow, the API, and the scheduler jobs are in place and
covered by 92 tests, and the persistence path for production
(AsyncPostgresSaver) is documented. Live tool integrations and real
provider wiring are the v0.2 step. Do not point it at real money or
real channels yet.

### Can I add my own department?

Yes. A department is one package under `src/deptos/departments/` with
the shared internal shape (plan, execute, approval proposal, report),
registered with the company graph's dispatch. The development guide
walks through it: [docs/development.md](docs/development.md).

### Where do I get help?

Use GitHub Issues for bugs and feature requests, and see the community
table below. Security reports go privately through the route in
[SECURITY.md](SECURITY.md).

## Repository structure

```text
deptos/
├── README.md, LICENSE (Apache-2.0), pyproject.toml
├── langgraph.json            optional Agent Server path, same builders
├── docker-compose.yml        api, postgres, langfuse (optional profile)
├── .env.example
├── src/deptos/
│   ├── state/                schema, records, reducers
│   ├── graph/                company graph, routing, guards
│   ├── departments/          base plus one package per department
│   ├── approvals/            gate and policy table
│   ├── memory/               company profile and lessons store
│   ├── models/               fake model, provider registry
│   ├── observability/        cost ledger, logging, tracing
│   ├── tools/                web, files, publishing, code helpers
│   ├── api/                  missions, threads, approval inbox
│   └── scheduler/            standup, CFO report, approval sweeper
├── tests/unit, tests/integration
├── examples/first_mission.py
└── docs/                     guides listed at the top of this README
```

## Contributing

Read [CONTRIBUTING.md](CONTRIBUTING.md), find a `good first issue`,
and open a PR that links its issue and passes CI. The highest-value
contributions are new department workflows, real tool integrations
behind the existing interfaces, and docs improvements.

## Community and support

| Channel | Best for |
|---|---|
| GitHub Issues | Bugs and feature requests |
| [SECURITY.md](SECURITY.md) | Vulnerability reports, privately |
| [TechAurah](https://techaurah.com) | The company behind DeptOS, and AI engineering services |

## License

Apache-2.0. See [LICENSE](LICENSE).

## More from TechAurah

- [LeadPipe MCP](https://github.com/techaurah/leadpipe-mcp): an MCP server that gives small businesses without a CRM a scored, bookable lead pipeline on Google Sheets and Calendar
- [QualBench](https://github.com/techaurah/qualbench): deterministic regression testing for qualification and booking agents, with no LLM judge
- [n8n-audit](https://github.com/techaurah/n8n-audit): a production-readiness linter for n8n workflows, catching secrets, open webhooks, and missing error handling
- [ChaseKit](https://github.com/techaurah/chasekit): the open-source invoice-chasing layer, with statutory late-payment interest for the UK and EU
- [SlotFill](https://github.com/techaurah/slotfill): no-show recovery for appointment businesses, with reminders and waitlist backfill
- [First60](https://github.com/techaurah/first60): a text-first AI receptionist that answers every enquiry with a next step inside 60 seconds

## About TechAurah

TechAurah is an AI and software engineering company building AI products, agents, and intelligent automation for businesses in the USA, UK, UAE, Canada, Australia, and Europe: https://techaurah.com

We are available for AI engineering projects.

DeptOS is Apache-2.0 licensed and open to contributions. TechAurah's other open-source projects live at [github.com/techaurah](https://github.com/techaurah).

Follow TechAurah on [LinkedIn](https://www.linkedin.com/company/techaurah/).
