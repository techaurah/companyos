"""Unit tests for the operations department (Manager)."""
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from companyos.departments.operations.dept import decompose, run, standup_digest
from companyos.departments.operations.graph import build_operations_graph


class FakeModel:
    """Operations is deterministic; the fake exists for signature parity."""

    def respond(self, role, prompt):
        return f"Draft by {role}."


def test_decompose_launch_goal_order():
    tasks = decompose("Launch a new lead follow-up service and run ads")
    departments = [t["department"] for t in tasks]
    assert departments[0] == "research"
    assert "advertising" in departments
    assert "finance" in departments
    assert departments.index("research") < departments.index("advertising")
    assert departments.index("advertising") < departments.index("finance")
    for t in tasks:
        assert t["status"] == "queued"
        assert t["brief"]


def test_decompose_content_and_social_goal():
    tasks = decompose("Write a blog article and a social post about it")
    departments = [t["department"] for t in tasks]
    assert "content" in departments
    assert "social" in departments


def test_decompose_spend_goal_gets_finance_check():
    tasks = decompose("Review the budget for the new website feature")
    departments = [t["department"] for t in tasks]
    assert "finance" in departments
    assert "engineering" in departments


def test_decompose_unknown_goal_goes_to_worker_pool():
    tasks = decompose("Tidy the office playlist")
    assert len(tasks) == 1
    assert tasks[0]["department"] == "worker_pool"


def test_operations_run_returns_generated_tasks():
    task = {"id": "ops-1", "brief": "Launch a new service and run ads"}
    result = run(task, {}, FakeModel())
    assert result["status"] == "done"
    assert result["approval_request"] is None
    generated = result["generated_tasks"]
    assert [t["department"] for t in generated][0] == "research"
    report = next(
        a for a in result["artifacts"].values() if a["kind"] == "report"
    )
    assert report["content"]["generated_tasks"] == generated


def test_standup_digest_counts_statuses():
    state = {
        "tasks": [
            {"id": "a", "department": "research", "title": "Research",
             "status": "done"},
            {"id": "b", "department": "finance", "title": "Budget check",
             "status": "active"},
            {"id": "c", "department": "social", "title": "Posts",
             "status": "done"},
        ]
    }
    digest = standup_digest(state)
    assert "done 2" in digest
    assert "active 1" in digest
    assert "Budget check" in digest


def test_operations_graph_compiles():
    graph = build_operations_graph(FakeModel())
    assert graph is not None
    out = graph.invoke(
        {"task": {"id": "ops-2", "brief": "Launch a new service"}, "context": {}}
    )
    assert out["result"]["status"] == "done"
    assert out["result"]["generated_tasks"]
