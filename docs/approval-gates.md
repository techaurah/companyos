# Approval gates

DeptOS's core safety idea: an AI department may draft, research, and
plan on its own, but the moment an action would spend real money,
publish something public, message an outsider, deploy code, or change
a price, a human decides. The gate is code, not a prompt instruction,
so no model output can talk its way past it.

## The policy table

Defined in `src/deptos/approvals/policies.py`, checked before any
gated action:

| Action | Behaviour |
| --- | --- |
| Drafts, research, internal reports | Autonomous |
| Spend at or below 25 USD | Autonomous, logged |
| Spend above 25 USD | Owner approval |
| Publishing (social, pages, campaigns) | Owner approval |
| Sending external messages | Owner approval |
| Deploying code or changing production | Owner approval |
| Pricing changes | Owner approval |

Budgets sit beside the policy: 50 USD daily cap and 1000 USD monthly
cap by default, per-department caps in state. The budget guard warns
at 80 percent of a cap and hard-stops new dispatch at the cap, even
for autonomous actions.

## How a gate works

1. A department finishes its work and returns a result that carries
   an `approval_request`: action type, human-readable summary,
   amount if any, the artifacts involved, and the policy reason it is
   gated.
2. The company graph routes the request to the gate node. The gate
   performs **no side effects**: it calls LangGraph `interrupt()` with
   the structured approval card and the run pauses, checkpointed, for
   as long as the owner takes.
3. The owner decides through the approval inbox (the FastAPI surface
   in [api.md](api.md), or any client that resumes the thread):
   `approved`, `rejected`, `edited`, or `respond`.
4. On approval, the action executes in the next node through the
   department's `execute_approved`, behind an idempotency key derived
   from the approval and task, so a resume, retry, or duplicate
   decision can never run it twice.
5. Every step lands in the append-only audit log: who proposed, who
   decided, when, and what executed.

## Decisions

- **approved:** the action executes once, the task completes.
- **rejected:** nothing executes. The task stays in
  `awaiting_approval` rather than failing: a rejection is a business
  decision the owner may revisit, not an error.
- **edited:** the owner adjusts the proposal (for example the post
  text or the amount) and the edited version is what executes.
- **respond:** the owner answers with information instead of a
  decision, and the department continues with it.
- **expired:** unanswered approvals are reminded and then expired by
  the scheduler's approval sweeper (default TTL 72 hours), so no
  department waits forever and no stale approval can be decided
  months later.

## Changing the policy

The thresholds are plain values in `policies.py` and the budget caps
are environment settings ([configuration.md](configuration.md)).
Lower the autonomous spend limit to zero and every spend needs a
human; raise it and small purchases flow. What you should not do is
move a gated action class to autonomous without thinking about blast
radius: publishing, external sends, deploys, and pricing are gated
because they are hard or impossible to undo.

## What the gate is not

The gate governs DeptOS's own departments acting through DeptOS
tools. It is not a sandbox for arbitrary code, and v1's tools are
deliberately safe defaults (dry-run publishing outbox, offline search
samples, code helpers that prepare but never execute). Real tool
integrations must land downstream of the same gate contract; that is
a contribution rule, not a suggestion.
