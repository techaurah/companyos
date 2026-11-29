"""Thread state inspection, plus the shared state helpers for all routes.

The helpers here are deliberately defensive about graph shape: a real
compiled LangGraph graph returns StateSnapshot objects, while tests and
embedders may pass fakes returning plain dicts or simple namespaces. Both
are read the same way.
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from pydantic import BaseModel

router = APIRouter()


def run_config(thread_id: str) -> dict:
    """The invoke config every route uses for a thread."""
    return {"configurable": {"thread_id": thread_id}, "recursion_limit": 50}


def serialise(value):
    """Convert state values into JSON-safe data.

    Pydantic records become dicts, containers are walked, and anything
    still not JSON-safe falls back to its string form.
    """
    if isinstance(value, BaseModel):
        return serialise(value.model_dump())
    if isinstance(value, dict):
        return {str(key): serialise(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [serialise(item) for item in value]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


def snapshot_values(snapshot) -> dict:
    """Extract the state values dict from a snapshot or a plain dict."""
    if snapshot is None:
        return {}
    if isinstance(snapshot, dict):
        return dict(snapshot)
    values = getattr(snapshot, "values", None)
    if isinstance(values, dict):
        return dict(values)
    return {}


def fetch_state(graph, thread_id: str):
    """Return (snapshot, values) for a thread, tolerating fake graphs."""
    snapshot = graph.get_state(run_config(thread_id))
    return snapshot, snapshot_values(snapshot)


def _approval_from_interrupt(value) -> dict | None:
    card = serialise(value)
    if not isinstance(card, dict):
        return None
    if "action_type" in card or "approval_id" in card or "task_id" in card:
        return card
    return None


def pending_approvals(graph, thread_id: str) -> list[dict]:
    """List pending approvals for a thread.

    Two sources are merged and deduped by id: the approvals channel in
    state (entries with status "pending"), and interrupt payloads carried
    on the snapshot's pending tasks.
    """
    snapshot, values = fetch_state(graph, thread_id)
    found: dict[str, dict] = {}
    anonymous: list[dict] = []

    def _add(card: dict) -> None:
        approval_id = card.get("id") or card.get("approval_id")
        if approval_id:
            found.setdefault(str(approval_id), card)
        else:
            anonymous.append(card)

    for entry in values.get("approvals") or []:
        card = serialise(entry)
        if isinstance(card, dict) and str(card.get("status", "pending")) == "pending":
            _add(card)
    for task in getattr(snapshot, "tasks", None) or []:
        for interrupt in getattr(task, "interrupts", None) or []:
            card = _approval_from_interrupt(getattr(interrupt, "value", interrupt))
            if card is not None:
                _add(card)
    return list(found.values()) + anonymous


def run_status(graph, thread_id: str, pending: list[dict] | None = None) -> str:
    """Summarise a thread: awaiting_approval, in_progress, or completed."""
    if pending is None:
        pending = pending_approvals(graph, thread_id)
    if pending:
        return "awaiting_approval"
    snapshot, _ = fetch_state(graph, thread_id)
    next_steps = getattr(snapshot, "next", None)
    if next_steps:
        return "in_progress"
    return "completed"


@router.get("/threads/{thread_id}/state")
def thread_state(thread_id: str, request: Request) -> dict:
    """Return the serialised state values for one thread."""
    graph = request.app.state.graph
    _, values = fetch_state(graph, thread_id)
    visible = {
        key: serialise(value)
        for key, value in values.items()
        if not str(key).startswith("__")
    }
    return {"thread_id": thread_id, "state": visible}
