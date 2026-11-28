"""Unit tests for the pure routers, department assignment, and guards."""

from companyos.graph import budget_guard, collect_router, dispatch_router
from companyos.graph.company_graph import assign_department
from companyos.state import BudgetState, Task


def _task(task_id, department="research", status="queued", title="Task"):
    return Task(id=task_id, title=title, department=department, status=status)


def test_dispatch_router_lists_departments_with_queued_tasks():
    state = {
        "tasks": {
            "t1": _task("t1", "research"),
            "t2": _task("t2", "social"),
            "t3": _task("t3", "research"),
            "t4": _task("t4", "finance", status="done"),
        }
    }
    assert dispatch_router(state) == ["research", "social"]


def test_dispatch_router_empty_when_nothing_queued():
    state = {"tasks": {"t1": _task("t1", status="done")}}
    assert dispatch_router(state) == []
    assert dispatch_router({}) == []


def test_dispatch_router_unassigned_goes_to_worker_pool():
    state = {"tasks": {"t1": _task("t1", department="")}}
    assert dispatch_router(state) == ["worker_pool"]


def test_collect_router_replans_failed_within_budget():
    state = {
        "tasks": {"t1": _task("t1", status="failed")},
        "replan_count": 0,
    }
    assert collect_router(state) == "replan"


def test_collect_router_closes_when_replan_budget_spent():
    state = {
        "tasks": {"t1": _task("t1", status="failed")},
        "replan_count": 2,
    }
    assert collect_router(state) == "close"


def test_collect_router_closes_when_all_terminal():
    state = {
        "tasks": {
            "t1": _task("t1", status="done"),
            "t2": _task("t2", status="blocked"),
        },
        "replan_count": 0,
    }
    assert collect_router(state) == "close"
    assert collect_router({"tasks": {}}) == "close"


def test_collect_router_waits_while_work_in_flight():
    state = {
        "tasks": {
            "t1": _task("t1", status="done"),
            "t2": _task("t2", status="awaiting_approval"),
        },
        "replan_count": 0,
    }
    assert collect_router(state) == "wait"


def test_assign_department_keyword_mapping():
    assert assign_department("Plan the launch campaign") == "advertising"
    assert assign_department("Write a social post") == "social"
    assert assign_department("Draft the blog article") == "content"
    assert assign_department("Research competitor pricing") == "research"
    assert assign_department("Check the invoice and cash position") == "finance"
    assert assign_department("Build the new feature") == "engineering"
    assert assign_department("Coordinate the weekly standup") == "operations"
    assert assign_department("Water the office plants") == "worker_pool"


def test_budget_guard_blocks_queued_tasks_at_cap():
    state = {
        "budget": BudgetState(spent_today_usd=50.0),
        "tasks": {
            "t1": _task("t1"),
            "t2": _task("t2", status="done"),
        },
    }
    updates = budget_guard(state)
    assert updates["tasks"]["t1"].status == "blocked"
    assert "t2" not in updates["tasks"]
    assert updates["errors"][0].bucket == "needs_human"
    assert updates["errors"][0].task_id == "t1"
    assert updates["audit_log"][0].event == "budget_cap_reached"


def test_budget_guard_warns_once_at_eighty_percent():
    state = {
        "budget": BudgetState(spent_today_usd=45.0),
        "tasks": {"t1": _task("t1")},
    }
    updates = budget_guard(state)
    assert updates["audit_log"][0].event == "budget_warning"
    assert updates["budget"].warned_today is True
    assert updates["budget"].daily_cap_usd is None

    already_warned = {
        "budget": BudgetState(spent_today_usd=45.0, warned_today=True),
        "tasks": {"t1": _task("t1")},
    }
    assert budget_guard(already_warned) == {}


def test_budget_guard_quiet_below_threshold():
    state = {
        "budget": BudgetState(spent_today_usd=10.0),
        "tasks": {"t1": _task("t1")},
    }
    assert budget_guard(state) == {}
