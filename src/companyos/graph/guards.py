"""Deterministic guard nodes. Guards never call a model: they enforce
budget and policy with plain arithmetic so a runaway mission cannot
spend past its caps.
"""

from __future__ import annotations

from typing import Any

from ..state.records import AuditEvent, BudgetState, FailureRecord, Task
from ..state.schema import CompanyState

WARN_FRACTION = 0.8


def _as_task(value: Any) -> Task:
    if isinstance(value, Task):
        return value
    return Task.model_validate(value)


def _budget_of(state: CompanyState) -> BudgetState:
    raw = state.get("budget")
    if raw is None:
        return BudgetState()
    if isinstance(raw, BudgetState):
        return raw
    return BudgetState.model_validate(raw)


def _delta_budget(**fields: Any) -> BudgetState:
    """A spent-delta BudgetState: caps None so merge_budget keeps them."""
    return BudgetState(
        daily_cap_usd=None, monthly_cap_usd=None, per_department_caps=None, **fields
    )


def budget_guard(state: CompanyState) -> dict:
    """Block dispatch when the daily cap is reached; warn at 80 percent.

    At or over the cap, every queued task is blocked with a needs_human
    failure record so a person decides what happens next. Between 80
    percent and the cap, one warning audit event is written per day.
    Returns partial state updates only.
    """
    budget = _budget_of(state)
    cap = budget.daily_cap_usd
    if cap is None or cap <= 0:
        return {}
    spent = budget.spent_today_usd
    if spent >= cap:
        blocked: dict[str, Task] = {}
        failures: list[FailureRecord] = []
        for task_id, raw in (state.get("tasks") or {}).items():
            task = _as_task(raw)
            if task.status != "queued":
                continue
            blocked[task_id] = task.model_copy(update={"status": "blocked"})
            failures.append(
                FailureRecord(
                    task_id=task_id,
                    department=task.department,
                    node="budget_guard",
                    bucket="needs_human",
                    message=(
                        f"Daily budget cap of {cap:.2f} USD reached with "
                        f"{spent:.2f} USD spent; task blocked before dispatch."
                    ),
                )
            )
        updates: dict[str, Any] = {
            "audit_log": [
                AuditEvent(
                    actor="budget_guard",
                    event="budget_cap_reached",
                    detail=(
                        f"Spent {spent:.2f} of {cap:.2f} USD daily cap; "
                        f"{len(blocked)} queued task(s) blocked."
                    ),
                )
            ]
        }
        if blocked:
            updates["tasks"] = blocked
            updates["errors"] = failures
        return updates
    if spent >= WARN_FRACTION * cap and not budget.warned_today:
        return {
            "budget": _delta_budget(warned_today=True),
            "audit_log": [
                AuditEvent(
                    actor="budget_guard",
                    event="budget_warning",
                    detail=(
                        f"Spent {spent:.2f} of {cap:.2f} USD daily cap "
                        "(80 percent warning threshold)."
                    ),
                )
            ],
        }
    return {}
