"""Unit tests for the Content Creation department."""

from companyos.departments.content import dept
from companyos.departments.content.graph import build_content_graph


class FakeModel:
    """Local fake with the CompanyModel respond(role, prompt) signature."""

    def respond(self, role, prompt):
        return (
            "Slow replies cost small businesses real enquiries every week. "
            "This piece explains a simple follow up workflow in plain steps, "
            "shows how a clinic can reply in under a minute, and ends with "
            "one clear next step the reader can try today without new tools."
        )


class LoremModel:
    """Fake that returns placeholder text, to trip the editorial check."""

    def respond(self, role, prompt):
        return "lorem ipsum dolor sit amet, consectetur adipiscing elit."


TASK = {
    "id": "task-content-1",
    "title": "Why fast follow up wins clinics more bookings",
    "brief": "Explain slow enquiry replies and a simple follow up workflow.",
    "department": "content",
}


def test_content_draft_passes_editorial_checks():
    result = dept.run(TASK, {}, FakeModel())
    assert result["status"] == "done"
    assert result["failures"] == []
    assert len(result["artifact_ids"]) == 1
    art = result["artifacts"][result["artifact_ids"][0]]
    assert art["kind"] == "doc"
    assert art["department"] == "content"
    assert result["approval_request"] is None
    assert result["cost_usd"] > 0


def test_content_editorial_check_rejects_placeholder_text():
    result = dept.run(TASK, {}, LoremModel())
    assert result["status"] == "failed"
    assert result["artifact_ids"] == []
    assert len(result["failures"]) >= 1
    assert result["failures"][0]["stage"] == "editorial_check"


def test_content_publish_is_gated_and_execute_approved_completes_it():
    result = dept.run(TASK, {"publish": True}, FakeModel())
    assert result["status"] == "done"
    approval = result["approval_request"]
    assert approval is not None
    assert approval["action_type"] == "publish"
    assert approval["amount_usd"] == 0
    assert approval["artifact_ids"] == result["artifact_ids"]

    approved = dept.execute_approved(TASK, approval, {}, FakeModel())
    assert approved["status"] == "done"
    assert len(approved["artifact_ids"]) == 1
    art = approved["artifacts"][approved["artifact_ids"][0]]
    assert art["kind"] == "post"
    assert "dry run" in art["summary"].lower()


def test_content_graph_compiles_and_runs_to_a_result():
    graph = build_content_graph(model=FakeModel())
    final = graph.invoke(
        {
            "task": TASK,
            "context": {},
            "drafts": [],
            "sources": [],
            "scratch": {},
            "result": None,
        }
    )
    assert final["result"]["status"] == "done"
    assert len(final["result"]["artifact_ids"]) == 1
    assert final["scratch"]["plan"]["department"] == "content"
