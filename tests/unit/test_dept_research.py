"""Unit tests for the Research department."""

from companyos.departments.research import dept
from companyos.departments.research.graph import build_research_graph


class FakeModel:
    """Local fake with the CompanyModel respond(role, prompt) signature."""

    def __init__(self):
        self.calls = []

    def respond(self, role, prompt):
        self.calls.append((role, prompt))
        return (
            "Brief summary written only from the provided sources. "
            "The sources describe the topic and leave some questions open."
        )


TASK = {
    "id": "task-research-1",
    "title": "Competitor scan",
    "brief": "Summarise what competitors offer for lead follow up.",
    "department": "research",
}

SOURCES = [
    {
        "title": "Competitor A page",
        "url": "https://example.com/a",
        "snippet": "Offers instant replies to new enquiries.",
    },
    {
        "title": "Competitor B page",
        "url": "https://example.com/b",
        "snippet": "Offers calendar booking for qualified leads.",
    },
]


def test_research_with_sources_produces_brief_with_source_count():
    result = dept.run(TASK, {"sources": SOURCES}, FakeModel())
    assert result["status"] == "done"
    assert len(result["artifact_ids"]) == 1
    art = result["artifacts"][result["artifact_ids"][0]]
    assert art["kind"] == "report"
    assert art["department"] == "research"
    assert art["created_by_task"] == TASK["id"]
    assert "2 sources" in result["result_summary"]
    assert result["approval_request"] is None
    assert result["failures"] == []
    assert result["cost_usd"] > 0


def test_research_without_sources_produces_plan_and_fabricates_nothing():
    result = dept.run(TASK, {}, FakeModel())
    assert result["status"] == "done"
    assert "0 sources" in result["result_summary"]
    assert "no findings" in result["result_summary"].lower()
    assert len(result["artifact_ids"]) == 1
    art = result["artifacts"][result["artifact_ids"][0]]
    assert art["kind"] == "report"
    assert "plan" in art["summary"].lower()


def test_research_plan_marks_sources_as_a_need():
    planned = dept.plan(TASK, {})
    assert planned["needs"] == ["sources"]
    assert planned["source_count"] == 0
    planned_with = dept.plan(TASK, {"sources": SOURCES})
    assert planned_with["needs"] == []
    assert planned_with["source_count"] == 2


def test_research_graph_compiles_and_runs_to_a_result():
    graph = build_research_graph(model=FakeModel())
    final = graph.invoke(
        {
            "task": TASK,
            "context": {"sources": SOURCES},
            "drafts": [],
            "sources": [],
            "scratch": {},
            "result": None,
        }
    )
    assert final["result"]["status"] == "done"
    assert len(final["result"]["artifact_ids"]) == 1
    assert len(final["sources"]) == 2
    assert final["scratch"]["plan"]["department"] == "research"
