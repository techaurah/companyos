"""Pure routing functions for the company graph.

No side effects, no model calls: routers read state and answer. They are
unit tested directly and reused by the graph's conditional edges.
"""

from __future__ import annotations

from typing import Any

from ..state.records import Task
from ..state.schema import CompanyState

TERMINAL_STATUSES = frozenset({"done", "failed", "blocked"})
MAX_REPLANS = 2


def _as_task(value: Any) -> Task:
    if isinstance(value, Task):
        return value
    return Task.model_validate(value)


def state_tasks(state: CompanyState) -> dict[str, Task]:
    """The task registry with values coerced to Task records."""
    return {
        task_id: _as_task(raw)
        for task_id, raw in (state.get("tasks") or {}).items()
    }


def dispatch_router(state: CompanyState) -> list[str]:
    """Departments that currently hold at least one queued task.

    Order follows the task registry order, deduplicated. A queued task
    with no department yet routes to the worker pool.
    """
    departments: list[str] = []
    for task in state_tasks(state).values():
        if task.status != "queued":
            continue
        name = task.department or "worker_pool"
        if name not in departments:
            departments.append(name)
    return departments


def collect_router(state: CompanyState) -> str:
    """Where the collect step sends the mission next.

    "replan" while a failed task can still be replanned, "close" when
    every task is in a terminal state (or there is nothing to do), and
    "wait" while work is still in flight.
    """
    tasks = list(state_tasks(state).values())
    replan_count = state.get("replan_count") or 0
    if (
        any(task.status == "failed" for task in tasks)
        and replan_count < MAX_REPLANS
    ):
        return "replan"
    if all(task.status in TERMINAL_STATUSES for task in tasks):
        return "close"
    return "wait"
