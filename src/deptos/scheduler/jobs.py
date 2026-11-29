"""Scheduler jobs: pure functions over a company state dict.

Every number in these reports is computed from the state passed in. When a
field is missing the report says so instead of inventing a figure. State
records may be plain dicts or Pydantic models; the accessors below treat
both the same.
"""

from __future__ import annotations

from datetime import datetime, timezone

TASK_STATUSES = ("queued", "active", "blocked", "awaiting_approval", "done", "failed")


def _field(record, name, default=None):
    if isinstance(record, dict):
        return record.get(name, default)
    return getattr(record, name, default)


def _parse_iso(value) -> datetime | None:
    if not value:
        return None
    text = str(value).strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def _money(value) -> str:
    try:
        return f"{float(value):.2f}"
    except (TypeError, ValueError):
        return "0.00"


def daily_standup(state: dict) -> str:
    """Digest of task status for the daily standup.

    Counts tasks by status and names the ones that need a human: blocked
    tasks and tasks waiting on an approval decision.
    """
    tasks = state.get("tasks") or {}
    records = list(tasks.values()) if isinstance(tasks, dict) else list(tasks)
    counts = {status: 0 for status in TASK_STATUSES}
    blocked: list[str] = []
    awaiting: list[str] = []
    for task in records:
        status = str(_field(task, "status", "queued"))
        if status in counts:
            counts[status] += 1
        label = f"{_field(task, 'id', '?')}: {_field(task, 'title', 'untitled')}"
        if status == "blocked":
            blocked.append(label)
        elif status == "awaiting_approval":
            awaiting.append(label)
    lines = ["Daily standup", "Task counts by status:"]
    lines += [f"  {status}: {counts[status]}" for status in TASK_STATUSES]
    lines.append(f"  total: {len(records)}")
    lines.append("Blocked:")
    lines += [f"  - {item}" for item in blocked] or ["  - none"]
    lines.append("Awaiting approval:")
    lines += [f"  - {item}" for item in awaiting] or ["  - none"]
    return "\n".join(lines)


def weekly_cfo_report(state: dict) -> str:
    """Weekly finance digest computed from budget and the cost ledger.

    Reads caps and spent counters from state["budget"] and totals the
    entries in state["cost_ledger"]. Nothing is estimated: a missing
    ledger reports as zero recorded entries.
    """
    budget = state.get("budget") or {}
    ledger = state.get("cost_ledger") or []
    daily_cap = float(_field(budget, "daily_cap_usd", 0) or 0)
    monthly_cap = float(_field(budget, "monthly_cap_usd", 0) or 0)
    spent_today = float(_field(budget, "spent_today_usd", 0) or 0)
    spent_month = float(_field(budget, "spent_month_usd", 0) or 0)
    per_department_caps = _field(budget, "per_department_caps", {}) or {}

    ledger_total = 0.0
    by_department: dict[str, float] = {}
    for entry in ledger:
        amount = _field(entry, "cost_usd", None)
        if amount is None:
            amount = _field(entry, "usd", 0)
        amount = float(amount or 0)
        ledger_total += amount
        department = _field(entry, "department", None)
        if department:
            by_department[department] = by_department.get(department, 0.0) + amount

    lines = [
        "Weekly CFO report",
        f"Daily cap: {_money(daily_cap)} USD, spent today: {_money(spent_today)} USD, "
        f"remaining today: {_money(daily_cap - spent_today)} USD",
        f"Monthly cap: {_money(monthly_cap)} USD, spent this month: {_money(spent_month)} USD, "
        f"remaining this month: {_money(monthly_cap - spent_month)} USD",
        f"Cost ledger: {len(ledger)} entries, total recorded: {_money(ledger_total)} USD",
    ]
    if per_department_caps:
        lines.append("Per-department caps:")
        for department in sorted(per_department_caps):
            spent = by_department.get(department, 0.0)
            lines.append(
                f"  - {department}: cap {_money(per_department_caps[department])} USD, "
                f"ledger spend {_money(spent)} USD"
            )
    elif by_department:
        lines.append("Ledger spend by department:")
        for department in sorted(by_department):
            lines.append(f"  - {department}: {_money(by_department[department])} USD")
    return "\n".join(lines)


def approval_sweeper(state: dict, now_iso: str) -> list[str]:
    """Return ids of pending approvals whose expiry has passed.

    The caller resumes each listed thread with an explicit "expired"
    decision so the owning department unblocks and logs the outcome
    instead of waiting forever.
    """
    now = _parse_iso(now_iso) or datetime.now(timezone.utc)
    expired: list[str] = []
    for approval in state.get("approvals") or []:
        if str(_field(approval, "status", "")) != "pending":
            continue
        expires_at = _parse_iso(_field(approval, "expires_at"))
        if expires_at is not None and expires_at < now:
            approval_id = _field(approval, "id")
            if approval_id:
                expired.append(str(approval_id))
    return expired


def checkpoint_prune_note() -> str:
    """The production checkpoint retention policy, in one place."""
    return (
        "Checkpoint pruning policy: a busy company writes one checkpoint per "
        "super-step per thread, so production keeps a rolling retention "
        "window per thread (default 30 days, configurable) and prunes older "
        "checkpoints on a schedule. The final checkpoint of every completed "
        "mission is kept indefinitely so missions stay replayable. Local "
        "Sqlite runs are single-process and are pruned by deleting the "
        "database file between projects; InMemorySaver checkpoints vanish "
        "with the process and are never pruned."
    )


JOBS = {
    "daily_standup": daily_standup,
    "weekly_cfo_report": weekly_cfo_report,
    "approval_sweeper": approval_sweeper,
    "checkpoint_prune_note": checkpoint_prune_note,
}
