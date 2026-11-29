# Departments

DeptOS ships ten company units. Eight are department subgraphs with
the same internal shape (lead plans, steps execute, an approval may be
proposed, the lead reports); the CEO lives in the company graph
itself, and the worker pool is a shared utility any department can
fan work out to.

Every department works from the same typed company state and returns
the same result contract: status, summary, artifact references, cost,
failures, and at most one approval request. Control flow, budgets,
and accounting are deterministic code; the model drafts text inside
the steps, it never decides the flow.

## CEO (company graph)

- **Owns:** direction and mission planning.
- **Does:** turns the owner's goal into a mission and a task plan,
  reviews department results at `collect`, and replans within a
  bounded counter when results demand it.
- **Gated:** nothing directly; the CEO's plan passes the budget and
  policy guards before dispatch, like everything else.

## Finance (CFO)

- **Owns:** the money: budgets, spend checks, the cost ledger, cash
  reporting.
- **Does:** budget versus actuals per department, spend advice on
  proposed actions, invoice drafts, and the weekly CFO report
  (scheduler job `weekly_cfo_report`).
- **Gated:** spend above 25 USD needs owner approval; the budget
  guard warns at 80 percent of a cap and hard-stops new dispatch at
  the cap.

## Engineering (CTO and Developer)

- **Owns:** technology decisions and all code work.
- **Does:** feasibility and security checks on proposals, sandbox
  prototypes, code prepared in branches with tests, deploy
  preparation.
- **Gated:** deploying code or changing production always needs owner
  approval. In v1 the code helpers prepare branch names and stubs;
  they execute nothing.

## Operations (Manager)

- **Owns:** the operating rhythm and follow-through.
- **Does:** decomposes goals into routed tasks, chases status,
  produces the daily standup digest (scheduler job `daily_standup`),
  and routes approvals to the owner.
- **Gated:** nothing directly; Operations moves paper, it does not
  spend or publish.

## Advertising

- **Owns:** paid campaigns.
- **Does:** campaign plans, audience proposals, copy variants, and
  budget splits across channels.
- **Gated:** campaign spend follows the finance policy (autonomous at
  or below 25 USD, owner approval above it); launching a campaign is
  publishing, so it is owner-gated as well.

## Social Media

- **Owns:** the public voice on social channels.
- **Does:** post variants, content calendars, and scheduling
  proposals.
- **Gated:** publishing always needs owner approval. In v1 the
  approved publish lands in a dry-run outbox; no external call is
  made.

## Content Creation

- **Owns:** written assets: service pages, FAQs, articles.
- **Does:** drafts against the company profile, runs editorial checks
  (claims, consistency, completeness), and prepares pieces for
  review.
- **Gated:** publishing a page or article needs owner approval;
  drafting is autonomous.

## Research

- **Owns:** evidence.
- **Does:** evidence packs, competitor reviews, and market briefs.
  A brief reports only what its sources support; unsourced claims
  are dropped, not padded.
- **Gated:** nothing. Research is read-only and autonomous. In v1 the
  web tool is an offline sample provider; a live search provider
  plugs in behind the same interface.

## Worker pool

- **Owns:** nothing; it is shared capacity.
- **Does:** generalist fan-out work any department can delegate:
  cleaning lists, assembling packs, batch drafting. The company graph
  fans tasks out with LangGraph `Send`, and results merge back
  through the state reducers.
- **Gated:** inherits the gates of whatever it was asked to do; the
  pool has no authority of its own.

## Adding a department

A department is one package under `src/deptos/departments/` with
`dept.py`, `graph.py`, and `prompts.py`, built on the shared base in
`departments/base.py`, and registered with dispatch in the company
graph. The development guide covers the contract and the tests to
write: [development.md](development.md).
