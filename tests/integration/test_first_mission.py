"""Integration test: a mission pauses at the approval gate, then completes.

Runs the real company graph with two injected fake departments (Research
completes autonomously, Social asks to publish), so it exercises the graph
contract without depending on the real department implementations. If the
company graph module has not been built yet, the tests skip with a reason
instead of failing.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

import pytest
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command


def _builder():
    module = pytest.importorskip(
        "companyos.graph.company_graph",
        reason="company graph module not built yet (core builder still running)",
    )
    return module.build_company_graph


def _model():
    try:
        from companyos.models.fake import FakeCompanyModel

        return FakeCompanyModel()
    except Exception:

        class _LocalFakeModel:
            def respond(self, role: str, prompt: str) -> str:
                return f"[{role}] scripted response"

        return _LocalFakeModel()


def _research_run(task, context, model):
    return {
        "status": "done",
        "result_summary": "Evidence pack compiled from sample sources.",
        "artifact_ids": [],
        "artifacts": {},
        "approval_request": None,
        "cost_usd": 0.0,
        "failures": [],
    }


def _social_run(task, context, model):
    return {
        "status": "awaiting_approval",
        "result_summary": "Launch post drafted, waiting to publish.",
        "artifact_ids": [],
        "artifacts": {},
        "approval_request": {
            "id": "appr-social-1",
            "task_id": task.get("id"),
            "department": "social",
            "action_type": "publish",
            "summary": "Publish the clinic launch post",
            "amount_usd": 0.0,
            "artifact_ids": [],
            "policy_reason": "Publishing always requires owner approval",
            "status": "pending",
            "created_at": "2026-11-29T00:00:00+00:00",
            "expires_at": "2026-12-02T00:00:00+00:00",
        },
        "cost_usd": 0.0,
        "failures": [],
    }


def _field(record, name, default=None):
    if isinstance(record, dict):
        return record.get(name, default)
    return getattr(record, name, default)


def _tasks(graph, config) -> dict:
    values = graph.get_state(config).values or {}
    return values.get("tasks") or {}


def _is_paused(graph, config, result) -> bool:
    if isinstance(result, dict) and result.get("__interrupt__"):
        return True
    values = graph.get_state(config).values or {}
    if any(
        str(_field(approval, "status", "")) == "pending"
        for approval in values.get("approvals") or []
    ):
        return True
    return any(
        str(_field(task, "status", "")) == "awaiting_approval"
        for task in _tasks(graph, config).values()
    )


TASKS = {
    "t-research": {
        "id": "t-research",
        "title": "Build the clinic evidence pack",
        "department": "research",
        "status": "queued",
        "brief": "Collect competitor offers and clinic objections.",
    },
    "t-social": {
        "id": "t-social",
        "title": "Publish the launch post",
        "department": "social",
        "status": "queued",
        "brief": "Draft and publish the launch post.",
    },
}


def test_mission_pauses_for_approval_then_completes():
    build_company_graph = _builder()
    graph = build_company_graph(
        checkpointer=InMemorySaver(),
        model=_model(),
        departments={"research": _research_run, "social": _social_run},
    )
    config = {"configurable": {"thread_id": "test-mission-1"}, "recursion_limit": 50}

    result = graph.invoke(
        {"messages": [("user", "Launch a lead follow-up service for clinics")], "tasks": TASKS},
        config,
    )
    assert _is_paused(graph, config, result), (
        "mission should pause at the publish approval gate"
    )

    graph.invoke(
        Command(resume={"decision": "approved", "note": "Approved in test."}),
        config,
    )
    tasks = _tasks(graph, config)
    assert str(_field(tasks["t-research"], "status")) == "done"
    assert str(_field(tasks["t-social"], "status")) == "done"


def test_research_only_mission_completes_without_approval():
    build_company_graph = _builder()
    graph = build_company_graph(
        checkpointer=InMemorySaver(),
        model=_model(),
        departments={"research": _research_run, "social": _social_run},
    )
    config = {"configurable": {"thread_id": "test-mission-2"}, "recursion_limit": 50}

    result = graph.invoke(
        {
            "messages": [("user", "Research the clinic market")],
            "tasks": {"t-research": TASKS["t-research"]},
        },
        config,
    )
    assert not (isinstance(result, dict) and result.get("__interrupt__"))
    tasks = _tasks(graph, config)
    assert str(_field(tasks["t-research"], "status")) == "done"
