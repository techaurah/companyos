"""Unit tests for the Social Media department."""

from companyos.departments.social import dept
from companyos.departments.social.graph import build_social_graph


class FakeModel:
    """Local fake with the CompanyModel respond(role, prompt) signature."""

    def respond(self, role, prompt):
        if "for LinkedIn from" in prompt:
            return "LinkedIn post draft written from the brief in a plain, helpful voice."
        if "for Instagram from" in prompt:
            return "Instagram post draft written from the brief in a plain, helpful voice."
        if "for X from" in prompt:
            return "X post draft written from the brief in a plain, helpful voice."
        return "Post draft written from the brief."


TASK = {
    "id": "task-social-1",
    "title": "Launch posts for the follow up service",
    "brief": "Announce a lead follow up service for small clinics.",
    "department": "social",
}


def test_social_drafts_three_variants_without_publishing():
    variants, _cost = dept.draft_variants(TASK, {}, FakeModel())
    assert len(variants) == 3
    assert [v["platform"] for v in variants] == ["LinkedIn", "X", "Instagram"]
    assert all(v["text"] for v in variants)

    result = dept.run(TASK, {}, FakeModel())
    assert result["status"] == "done"
    assert "3 social post variants" in result["result_summary"]
    assert result["approval_request"] is None
    assert len(result["artifact_ids"]) == 1
    art = result["artifacts"][result["artifact_ids"][0]]
    assert art["kind"] == "doc"
    assert art["department"] == "social"


def test_social_calendar_has_one_entry_per_variant():
    variants, _cost = dept.draft_variants(TASK, {}, FakeModel())
    calendar = dept.build_calendar(variants)
    assert len(calendar) == 3
    assert all(entry["status"] == "draft" for entry in calendar)
    assert [entry["platform"] for entry in calendar] == ["LinkedIn", "X", "Instagram"]


def test_social_publish_is_gated_and_execute_approved_schedules_dry_run():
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
    assert "scheduled" in art["summary"].lower()
    assert "dry run" in art["summary"].lower()


def test_social_graph_compiles_and_runs_to_a_result():
    graph = build_social_graph(model=FakeModel())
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
    assert len(final["drafts"]) == 3
    assert len(final["scratch"]["calendar"]) == 3
    assert final["scratch"]["plan"]["department"] == "social"
