"""Unit tests for the worker pool."""
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from companyos.departments.worker_pool.dept import run, run_many
from companyos.departments.worker_pool.graph import (
    build_worker_pool_fanout_graph,
    build_worker_pool_graph,
)

BRIEF = "Summarise the clinic enquiry notes into a tidy list"


class OnBriefModel:
    """Fake that answers on brief, coded against the model protocol."""

    def respond(self, role, prompt):
        return "Clinic enquiry notes, tidied: two price questions, one booking."


class BananaModel:
    """Stub that always answers off brief, whatever it is asked."""

    def respond(self, role, prompt):
        return "Bananas are a fruit that grows in warm places."


class FlakyModel:
    """Off brief on the first call, on brief after the tightened retry."""

    def __init__(self):
        self.calls = 0

    def respond(self, role, prompt):
        self.calls += 1
        if self.calls == 1:
            return "Some unrelated words about the weather today."
        return "Clinic enquiry notes, tidied into a list."


def doc_artifact(result):
    for art in result["artifacts"].values():
        if art["kind"] == "doc":
            return art
    return None


def test_worker_pool_on_brief_success():
    result = run({"id": "w-1", "brief": BRIEF}, {}, OnBriefModel())
    assert result["status"] == "done"
    doc = doc_artifact(result)
    assert doc is not None
    assert "Clinic enquiry" in doc["content"]
    assert result["failures"] == []


def test_worker_pool_off_brief_fails_after_retry():
    result = run({"id": "w-2", "brief": BRIEF}, {}, BananaModel())
    assert result["status"] == "failed"
    assert result["artifacts"] == {}
    assert len(result["failures"]) == 1
    failure = result["failures"][0]
    assert failure["department"] == "worker_pool"
    assert failure["stage"] == "self_check"


def test_worker_pool_retry_recovers():
    model = FlakyModel()
    result = run({"id": "w-3", "brief": BRIEF}, {}, model)
    assert result["status"] == "done"
    assert model.calls == 2
    assert doc_artifact(result) is not None


def test_worker_pool_run_many():
    tasks = [
        {"id": "w-4", "brief": BRIEF},
        {"id": "w-5", "brief": "List the clinic enquiry themes from the notes"},
    ]
    results = run_many(tasks, {}, OnBriefModel())
    assert len(results) == 2
    assert all(r["status"] == "done" for r in results)


def test_worker_pool_graph_compiles():
    graph = build_worker_pool_graph(OnBriefModel())
    assert graph is not None
    out = graph.invoke({"task": {"id": "w-6", "brief": BRIEF}, "context": {}})
    assert out["result"]["status"] == "done"


def test_worker_pool_fanout_graph_compiles_and_runs():
    graph = build_worker_pool_fanout_graph(OnBriefModel())
    assert graph is not None
    out = graph.invoke(
        {
            "tasks": [
                {"id": "w-7", "brief": BRIEF},
                {"id": "w-8", "brief": "List the clinic enquiry themes"},
            ],
            "context": {},
            "results": [],
        }
    )
    assert len(out["results"]) == 2
    assert all(r["status"] == "done" for r in out["results"])
