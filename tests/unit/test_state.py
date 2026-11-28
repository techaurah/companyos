"""Unit tests for records, schema, and reducers."""

import pytest
from pydantic import ValidationError

from companyos.state import (
    BudgetState,
    CompanyState,
    DepartmentState,
    DeptState,
    Task,
    merge_budget,
    merge_by_id,
    merge_departments,
)


def test_merge_by_id_later_wins_per_key():
    left = {"a": 1, "b": 2}
    right = {"b": 3, "c": 4}
    assert merge_by_id(left, right) == {"a": 1, "b": 3, "c": 4}


def test_merge_by_id_handles_none():
    assert merge_by_id(None, None) == {}
    assert merge_by_id({"a": 1}, None) == {"a": 1}
    assert merge_by_id(None, {"a": 1}) == {"a": 1}


def test_merge_budget_sums_spent_and_tokens():
    left = BudgetState(spent_today_usd=10.0, spent_month_usd=20.0, tokens_today=100)
    right = BudgetState(
        daily_cap_usd=None,
        monthly_cap_usd=None,
        per_department_caps=None,
        spent_today_usd=2.5,
        spent_month_usd=2.5,
        tokens_today=40,
    )
    merged = merge_budget(left, right)
    assert merged.spent_today_usd == 12.5
    assert merged.spent_month_usd == 22.5
    assert merged.tokens_today == 140


def test_merge_budget_keeps_caps_when_incoming_is_none():
    left = BudgetState(daily_cap_usd=100.0, monthly_cap_usd=2000.0)
    right = BudgetState(
        daily_cap_usd=None, monthly_cap_usd=None, per_department_caps=None,
        spent_today_usd=1.0,
    )
    merged = merge_budget(left, right)
    assert merged.daily_cap_usd == 100.0
    assert merged.monthly_cap_usd == 2000.0


def test_merge_budget_overwrites_caps_when_incoming_is_set():
    left = BudgetState(daily_cap_usd=50.0, monthly_cap_usd=1000.0)
    right = BudgetState(daily_cap_usd=75.0, monthly_cap_usd=None)
    merged = merge_budget(left, right)
    assert merged.daily_cap_usd == 75.0
    assert merged.monthly_cap_usd == 1000.0


def test_merge_budget_merges_per_department_caps():
    left = BudgetState(per_department_caps={"social": 10.0, "research": 5.0})
    right = BudgetState(
        daily_cap_usd=None,
        monthly_cap_usd=None,
        per_department_caps={"social": 12.0},
    )
    merged = merge_budget(left, right)
    assert merged.per_department_caps == {"social": 12.0, "research": 5.0}


def test_merge_budget_accepts_dicts_and_none():
    merged = merge_budget(None, {"spent_today_usd": 3.0, "daily_cap_usd": 90.0})
    assert merged.spent_today_usd == 3.0
    assert merged.daily_cap_usd == 90.0


def test_budget_defaults_match_design():
    budget = BudgetState()
    assert budget.daily_cap_usd == 50.0
    assert budget.monthly_cap_usd == 1000.0
    assert budget.spent_today_usd == 0.0


def test_merge_departments_per_key_merge_and_spent_sums():
    left = {
        "social": DepartmentState(
            status="idle", current_task_ids=["t0"], last_report="old", spent_usd=3.0
        )
    }
    right = {
        "social": DepartmentState(
            status="active", current_task_ids=["t1"], last_report="new", spent_usd=2.0
        ),
        "research": DepartmentState(status="idle", spent_usd=1.0),
    }
    merged = merge_departments(left, right)
    assert merged["social"].status == "active"
    assert merged["social"].current_task_ids == ["t1"]
    assert merged["social"].last_report == "new"
    assert merged["social"].spent_usd == 5.0
    assert merged["research"].spent_usd == 1.0


def test_merge_departments_accepts_dicts():
    merged = merge_departments(None, {"finance": {"status": "active", "spent_usd": 4.0}})
    assert merged["finance"].status == "active"
    assert merged["finance"].spent_usd == 4.0


def test_task_status_validation():
    task = Task(title="Write the launch post", department="social")
    assert task.status == "queued"
    with pytest.raises(ValidationError):
        Task(title="Bad", status="doing")


def test_task_defaults_have_id_and_no_cost():
    task = Task(title="Anything")
    assert task.id
    assert task.cost_usd == 0.0
    assert task.artifact_ids == []


def test_schemas_expose_the_contract_fields():
    company_fields = set(CompanyState.__annotations__)
    assert {
        "schema_version",
        "company_id",
        "company_profile",
        "messages",
        "active_mission",
        "mission_history",
        "goals",
        "tasks",
        "departments",
        "approvals",
        "budget",
        "cost_ledger",
        "artifacts",
        "kpis",
        "errors",
        "audit_log",
        "replan_count",
        "next_report_at",
    } <= company_fields
    assert set(DeptState.__annotations__) == {
        "task",
        "context",
        "drafts",
        "sources",
        "scratch",
        "result",
    }
