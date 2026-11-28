"""Run routes: starting missions on new threads."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Request
from pydantic import BaseModel

from companyos.api.routes_threads import pending_approvals, run_config, run_status

router = APIRouter()


class MissionIn(BaseModel):
    goal: str
    tasks: dict | None = None


@router.post("/missions")
def start_mission(payload: MissionIn, request: Request) -> dict:
    """Start a mission on a fresh thread and report where it stopped.

    The graph runs until it finishes or pauses on an approval gate. The
    response names the thread, the run status, and any approvals now
    waiting on the owner.
    """
    graph = request.app.state.graph
    thread_id = str(uuid.uuid4())
    config = run_config(thread_id)
    graph.invoke(
        {"messages": [("user", payload.goal)], "tasks": payload.tasks or {}},
        config,
    )
    pending = pending_approvals(graph, thread_id)
    return {
        "thread_id": thread_id,
        "status": run_status(graph, thread_id, pending),
        "pending_approvals": pending,
    }
