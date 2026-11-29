# Getting started with DeptOS

This guide takes you from a clone to a completed mission, then shows
the same flow over HTTP. Everything here runs offline with the
bundled fake model: no API keys, no network, nothing published.

## 1. Install

Needs Python 3.11 or newer (developed on 3.12).

```bash
git clone https://github.com/techaurah/deptos.git
cd deptos
python3 -m venv .venv && source .venv/bin/activate
pip install -e .
```

For development (tests, lint tooling), install the dev extras:

```bash
pip install -e ".[dev]"
pytest -q
```

You should see 92 tests pass.

## 2. Run your first mission

```bash
python examples/first_mission.py
```

What happens, step by step:

1. The owner's goal ("Launch a lead follow-up service for clinics")
   enters the company graph at `intake`.
2. `ceo_plan` turns it into tasks. The budget and policy guards check
   the plan before anything is dispatched.
3. Research builds an evidence pack, Finance checks the budget
   (20.50 USD of the 1000 USD monthly cap in the demo), and Content
   drafts the service page and FAQ. These run autonomously.
4. Social drafts the launch post and proposes publishing it.
   Publishing is a gated action, so the run pauses at the approval
   gate with a structured approval card.
5. The demo approves the decision, the approved action executes once
   behind an idempotency key (a dry run: variants are marked
   scheduled, nothing leaves the machine), and the mission closes
   with a final report.

Try changing the decision in the example to `rejected` and run it
again: the publish never executes, the task stays in
`awaiting_approval`, and the report shows the approval as rejected.
That behaviour is deliberate: a rejection is a business decision, not
an error.

## 3. Run the API

```bash
uvicorn deptos.api.app:create_app --factory --port 8000
```

Start a mission:

```bash
curl -X POST localhost:8000/missions \
  -H "Content-Type: application/json" \
  -d '{"goal": "Launch a lead follow-up service for clinics"}'
```

The response names the `thread_id`, the run `status`, and any
`pending_approvals` now waiting on you. Inspect the company state:

```bash
curl "localhost:8000/threads/<thread_id>/state"
```

List and decide approvals:

```bash
curl "localhost:8000/approvals?thread_id=<thread_id>"
curl -X POST localhost:8000/approvals/<approval_id>/decision \
  -H "Content-Type: application/json" \
  -d '{"thread_id": "<thread_id>", "decision": "approved"}'
```

Decisions are `approved`, `rejected`, `edited`, or `respond`. A
decision resumes the paused thread exactly where the gate stopped it.
Full endpoint reference: [api.md](api.md).

## 4. Make it yours

- Set your company profile (name, offer, market) so plans and drafts
  speak about your business. The profile lives in the LangGraph Store
  under the `("company", company_id)` namespace; see
  [configuration.md](configuration.md).
- Adjust the budget caps and the approval policy table to your risk
  appetite: [approval-gates.md](approval-gates.md).
- Read what each department actually does before trusting it with
  real work: [departments.md](departments.md).

## 5. Going further

- Architecture and state schema: [architecture.md](architecture.md)
- Production deployment (Postgres, Docker Compose, LangGraph Agent
  Server): [configuration.md](configuration.md)
- Extending DeptOS with a department or a real model:
  [development.md](development.md)
