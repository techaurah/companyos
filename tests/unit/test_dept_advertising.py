"""Unit tests for the advertising department."""
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from companyos.departments.advertising.dept import execute_approved, run
from companyos.departments.advertising.graph import build_advertising_graph

COPY = (
    "VARIANT 1: Missed enquiries cost clinics patients. Reply in minutes.\n"
    "VARIANT 2: Your front desk, covered around the clock.\n"
    "VARIANT 3: Turn slow replies into booked appointments."
)


class FakeModel:
    """Tiny local fake coded against respond(role, prompt) -> str."""

    def __init__(self, responses=None):
        self.responses = responses or {
            "ads_copywriter": COPY,
            "ads_strategist": "Clinic owners who lose enquiries after hours.",
        }
        self.calls = []

    def respond(self, role, prompt):
        self.calls.append((role, prompt))
        if role in self.responses:
            return self.responses[role]
        return f"Draft by {role}."


def plan_artifact(result):
    for art in result["artifacts"].values():
        if art["kind"] == "campaign":
            return art
    return None


def test_advertising_plan_has_three_variants():
    task = {"id": "ads-1", "brief": "Promote the clinic lead follow-up service"}
    result = run(task, {}, FakeModel())
    assert result["status"] == "done"
    plan = plan_artifact(result)
    assert plan is not None
    content = plan["content"]
    assert content["objective"] == task["brief"]
    assert content["audience"]
    assert len(content["variants"]) == 3
    assert "Missed enquiries" in content["variants"][0]["copy"]


def test_advertising_budget_split_sums_to_100():
    task = {"id": "ads-2", "brief": "Promote the clinic lead follow-up service"}
    result = run(task, {"proposed_spend_usd": 300.0}, FakeModel())
    content = plan_artifact(result)["content"]
    assert sum(content["budget_split_pct"]) == 100
    assert sum(v["budget_pct"] for v in content["variants"]) == 100
    budgets = [v["budget_usd"] for v in content["variants"]]
    assert budgets == [150.0, 90.0, 60.0]
    assert content["total_proposed_spend_usd"] == 300.0


def test_advertising_spend_is_gated():
    task = {"id": "ads-3", "brief": "Promote the clinic lead follow-up service"}
    result = run(task, {"proposed_spend_usd": 300.0}, FakeModel())
    approval = result["approval_request"]
    assert approval is not None
    assert approval["action_type"] == "spend"
    assert approval["amount_usd"] == 300.0
    assert approval["artifact_ids"] == [plan_artifact(result)["id"]]


def test_advertising_no_spend_no_approval():
    task = {"id": "ads-4", "brief": "Plan a campaign, no budget yet"}
    result = run(task, {}, FakeModel())
    assert result["approval_request"] is None


def test_advertising_execute_approved_schedules_dry_run():
    task = {"id": "ads-3", "brief": "Promote the clinic lead follow-up service"}
    approval = {"action_type": "spend", "amount_usd": 300.0}
    result = execute_approved(
        task, approval, {"proposed_spend_usd": 300.0}, FakeModel()
    )
    assert result["status"] == "done"
    art = plan_artifact(result)
    assert art["content"]["status"] == "approved_scheduled_dry_run"


def test_advertising_graph_compiles():
    graph = build_advertising_graph(FakeModel())
    assert graph is not None
    out = graph.invoke({"task": {"id": "ads-5", "brief": "Promote a service"},
                        "context": {}})
    assert out["result"]["status"] == "done"
