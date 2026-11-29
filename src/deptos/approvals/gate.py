"""The approval gate node.

Gate discipline (from the architecture research): the gate node holds no
side effects and makes no model calls. It finds the first pending
approval, pauses the graph with interrupt() carrying a structured
approval card, and on resume records the decision and appends an audit
event. The approved action itself executes in the node after the gate,
never inside it, so a resume can never run an action twice.

Approvals are an append-only channel, so the effective status of an
approval is its latest record with that id. The helpers here compute
that view and are shared with the company graph routing.
"""

from __future__ import annotations

from typing import Any, Callable

from langgraph.types import interrupt

from ..state.records import ApprovalRequest, AuditEvent
from ..state.schema import CompanyState

DECISIONS = ("approved", "rejected", "edited", "responded")


def _as_approval(value: Any) -> ApprovalRequest:
    if isinstance(value, ApprovalRequest):
        return value
    return ApprovalRequest.model_validate(value)


def effective_approvals(state: CompanyState) -> dict[str, ApprovalRequest]:
    """Latest record per approval id, in first-seen order."""
    latest: dict[str, ApprovalRequest] = {}
    for raw in state.get("approvals") or []:
        approval = _as_approval(raw)
        latest[approval.id] = approval
    return latest


def pending_approvals(state: CompanyState) -> list[ApprovalRequest]:
    """Approvals whose latest status is pending and not yet consumed."""
    return [
        approval
        for approval in effective_approvals(state).values()
        if approval.status == "pending" and not approval.consumed
    ]


def make_approval_gate() -> Callable[[CompanyState], dict]:
    """Build the approval_gate node for the company graph."""

    def approval_gate(state: CompanyState) -> dict:
        pending = pending_approvals(state)
        if not pending:
            return {}
        approval = pending[0]
        card = {
            "approval_id": approval.id,
            "action_type": approval.action_type,
            "summary": approval.summary,
            "amount_usd": approval.amount_usd,
            "department": approval.department,
        }
        resume = interrupt(card)
        if isinstance(resume, dict):
            decision = str(resume.get("decision", "responded"))
            note = str(resume.get("note") or "")
            decided_by = str(resume.get("decided_by") or "owner")
        else:
            decision, note, decided_by = str(resume), "", "owner"
        if decision not in DECISIONS:
            decision = "responded"
        updated = approval.model_copy(
            update={
                "status": decision,
                "decision": decision,
                "decided_by": decided_by,
            }
        )
        event = AuditEvent(
            actor=decided_by,
            event=f"approval_{decision}",
            task_id=approval.task_id,
            detail=note or approval.summary,
        )
        return {"approvals": [updated], "audit_log": [event]}

    return approval_gate
