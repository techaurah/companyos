"""Reducers for CompanyState channels.

All reducers accept None on either side (a channel that has never been
written) and accept plain dicts where a record is expected, coercing them
through the pydantic models. Budget and department spent fields are
written as deltas by nodes, so the mergers sum them.
"""

from __future__ import annotations

from typing import Any

from .records import BudgetState, DepartmentState


def merge_by_id(left: dict | None, right: dict | None) -> dict:
    """Merge two id-keyed dicts. Later (right) wins per key."""
    merged = dict(left or {})
    if right:
        merged.update(right)
    return merged


def _coerce_budget(value: Any) -> BudgetState:
    if isinstance(value, BudgetState):
        return value
    if isinstance(value, dict):
        return BudgetState.model_validate(value)
    if value is None:
        return BudgetState(
            daily_cap_usd=None, monthly_cap_usd=None, per_department_caps=None
        )
    raise TypeError(f"cannot merge budget value of type {type(value).__name__}")


def merge_budget(left: Any, right: Any) -> BudgetState:
    """Sum spent and token fields; overwrite caps only when set on the right.

    A cap field of None on the incoming (right) value means the writer was
    posting a spent delta and had no cap change, so the existing cap stays.
    Per-department caps merge per key under the same rule.
    """
    old = _coerce_budget(left)
    new = _coerce_budget(right)
    per_department = dict(old.per_department_caps or {})
    if new.per_department_caps:
        per_department.update(new.per_department_caps)
    return BudgetState(
        daily_cap_usd=(
            new.daily_cap_usd if new.daily_cap_usd is not None else old.daily_cap_usd
        ),
        monthly_cap_usd=(
            new.monthly_cap_usd
            if new.monthly_cap_usd is not None
            else old.monthly_cap_usd
        ),
        per_department_caps=per_department,
        spent_today_usd=old.spent_today_usd + new.spent_today_usd,
        spent_month_usd=old.spent_month_usd + new.spent_month_usd,
        tokens_today=old.tokens_today + new.tokens_today,
        warned_today=old.warned_today or new.warned_today,
    )


def _coerce_department(value: Any) -> DepartmentState:
    if isinstance(value, DepartmentState):
        return value
    if isinstance(value, dict):
        return DepartmentState.model_validate(value)
    if value is None:
        return DepartmentState()
    raise TypeError(
        f"cannot merge department value of type {type(value).__name__}"
    )


def merge_departments(left: dict | None, right: dict | None) -> dict:
    """Merge department rollups per key.

    spent_usd is a delta and sums. Status, current task ids, and the last
    report come from the incoming value when it carries them.
    """
    merged: dict[str, DepartmentState] = {}
    for key, value in (left or {}).items():
        merged[key] = _coerce_department(value)
    for key, value in (right or {}).items():
        incoming = _coerce_department(value)
        if key not in merged:
            merged[key] = incoming
            continue
        existing = merged[key]
        merged[key] = DepartmentState(
            status=incoming.status or existing.status,
            current_task_ids=(
                incoming.current_task_ids
                if incoming.current_task_ids
                else existing.current_task_ids
            ),
            last_report=(
                incoming.last_report
                if incoming.last_report is not None
                else existing.last_report
            ),
            spent_usd=existing.spent_usd + incoming.spent_usd,
        )
    return merged
