"""Approval inbox routes: list pending approvals, post decisions.

A decision resumes the paused thread with a LangGraph Command whose
resume payload is {"decision": ..., "note": ...}, matching the company
graph's approval gate contract.
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from langgraph.types import Command
from pydantic import BaseModel

from companyos.api.routes_threads import pending_approvals, run_config, run_status

router = APIRouter()


class DecisionIn(BaseModel):
    thread_id: str
    decision: str
    note: str | None = None


@router.get("/approvals")
def list_approvals(request: Request, thread_id: str) -> dict:
    """List the approvals currently waiting on the owner for a thread."""
    graph = request.app.state.graph
    return {
        "thread_id": thread_id,
        "pending_approvals": pending_approvals(graph, thread_id),
    }


@router.post("/approvals/{approval_id}/decision")
def decide(approval_id: str, payload: DecisionIn, request: Request) -> dict:
    """Post the owner's decision and resume the thread.

    Decisions follow the gate contract: "approved", "rejected", "edited",
    "respond", or "expired" (from the sweeper). The graph runs on until it
    finishes or pauses on the next gate.
    """
    graph = request.app.state.graph
    config = run_config(payload.thread_id)
    resume = {"decision": payload.decision, "note": payload.note}
    graph.invoke(Command(resume=resume), config)
    pending = pending_approvals(graph, payload.thread_id)
    return {
        "thread_id": payload.thread_id,
        "approval_id": approval_id,
        "decision": payload.decision,
        "status": run_status(graph, payload.thread_id, pending),
        "pending_approvals": pending,
    }
