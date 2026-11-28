"""Integration test: a mission through the REAL department registry.

Unlike test_first_mission.py (injected fakes), this builds the company
graph with the default department registry, so Research, Finance and
Social run their real implementations. Per-task inputs and gated-action
flags travel in Task.params: Research receives its sources, Finance its
budget and ledger, and Social its publish flag. The Social publish must
pause the run at the approval gate; resuming with an approval completes
the mission.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

import pytest
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

graph_module = pytest.importorskip(
    "companyos.graph.company_graph",
    reason="company graph module not built yet",
)
fake_module = pytest.importorskip(
    "companyos.models.fake",
    reason="fake model module not built yet",
)

GOAL = "Launch a lead follow-up service for clinics"

SOURCES = [
    {
        "title": "Sample source: clinic enquiry handling survey",
        "url": "https://example.invalid/clinic-enquiry-survey",
        "snippet": (
            "Sample data: enquiries arriving outside office hours often "
            "wait until the next working day for a first reply."
        ),
    },
    {
        "title": "Sample source: competitor lead follow-up offer",
        "url": "https://example.invalid/competitor-follow-up-offer",
        "snippet": (
            "Sample data: a competing service promises a first response "
            "within one hour and a written follow-up summary."
        ),
    },
]

BUDGET = {
    "daily_cap_usd": 50.0,
    "monthly_cap_usd": 1000.0,
    "per_department_caps": {"research": 20.0, "social": 10.0},
    "spent_today_usd": 0.0,
    "spent_month_usd": 0.0,
}

LEDGER = [
    {"department": "research", "amount_usd": 4.50, "label": "Source data pull"},
    {"department": "social", "amount_usd": 2.00, "label": "Post design tool"},
]

TASKS = {
    "t-research": {
        "id": "t-research",
        "title": "Build the clinic evidence pack",
        "department": "research",
        "status": "queued",
        "brief": "Summarise the provided sources on clinic lead follow-up.",
        "params": {"sources": SOURCES},
    },
    "t-finance": {
        "id": "t-finance",
        "title": "Budget check for the launch",
        "department": "finance",
        "status": "queued",
        "brief": "Check the launch spend against the budget caps.",
        "params": {"budget": BUDGET, "ledger": LEDGER},
    },
    "t-social": {
        "id": "t-social",
        "title": "Publish the launch post",
        "department": "social",
        "status": "queued",
        "brief": "Draft the launch post, then publish it.",
        "params": {"publish": True},
    },
}


def _field(record, name, default=None):
    if isinstance(record, dict):
        return record.get(name, default)
    return getattr(record, name, default)


def _latest_approvals(values):
    latest = {}
    for approval in values.get("approvals") or []:
        latest[_field(approval, "id")] = approval
    return latest


def test_real_departments_mission_pauses_and_completes():
    graph = graph_module.build_company_graph(
        checkpointer=InMemorySaver(),
        model=fake_module.FakeCompanyModel(),
        departments=None,
    )
    config = {
        "configurable": {"thread_id": "test-real-departments"},
        "recursion_limit": 50,
    }

    result = graph.invoke(
        {"messages": [("user", GOAL)], "tasks": TASKS}, config
    )

    # The run pauses at the approval gate on the Social publish.
    snapshot = graph.get_state(config)
    values = snapshot.values or {}
    paused = bool(snapshot.next) or (
        isinstance(result, dict) and bool(result.get("__interrupt__"))
    )
    assert paused, "mission should pause at the approval gate"
    pending = [
        approval
        for approval in _latest_approvals(values).values()
        if _field(approval, "status") == "pending"
    ]
    assert len(pending) == 1
    assert _field(pending[0], "department") == "social"
    assert _field(pending[0], "action_type") == "publish"
    social_task = (values.get("tasks") or {})["t-social"]
    assert _field(social_task, "status") == "awaiting_approval"

    # The owner approves; the mission runs to completion.
    graph.invoke(
        Command(
            resume={
                "decision": "approved",
                "note": "Approved in the integration test.",
            }
        ),
        config,
    )

    values = graph.get_state(config).values or {}
    tasks = values.get("tasks") or {}
    assert tasks, "mission tasks missing from final state"
    for task_id, task in tasks.items():
        assert _field(task, "status") == "done", (
            f"task {task_id} ended as {_field(task, 'status')}"
        )

    artifacts = list((values.get("artifacts") or {}).values())
    research_reports = [
        artifact
        for artifact in artifacts
        if _field(artifact, "department") == "research"
        and _field(artifact, "kind") == "report"
    ]
    assert research_reports, "research report artifact missing"
    # The research brief text rides the Artifact content channel too.
    brief_payload = _field(research_reports[0], "content")
    assert isinstance(brief_payload, str) and brief_payload.strip(), (
        "research report content payload missing"
    )
    finance_reports = [
        artifact
        for artifact in artifacts
        if _field(artifact, "department") == "finance"
        and _field(artifact, "kind") == "report"
    ]
    assert finance_reports, "finance report artifact missing"
    # Finance emits a figures payload; it must survive into state on the
    # Artifact record's content field, with the ledger total computed
    # from the two entries handed over in the task params.
    figures = _field(finance_reports[0], "content")
    assert isinstance(figures, dict), "finance report content payload missing"
    assert figures["ledger_total_usd"] == pytest.approx(6.50)

    assert values.get("cost_ledger"), "cost ledger should not be empty"

    audit_events = [
        _field(event, "event") for event in values.get("audit_log") or []
    ]
    assert "approval_approved" in audit_events
