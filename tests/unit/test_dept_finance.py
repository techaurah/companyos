"""Unit tests for the finance department (CFO)."""
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from companyos.departments.finance.dept import execute_approved, run
from companyos.departments.finance.graph import build_finance_graph


class FakeModel:
    """Tiny local fake coded against respond(role, prompt) -> str."""

    def __init__(self, responses=None):
        self.responses = responses or {}
        self.calls = []

    def respond(self, role, prompt):
        self.calls.append((role, prompt))
        if role in self.responses:
            return self.responses[role]
        return f"Draft by {role}: {str(prompt)[:40]}"


def artifact_by_kind(result, kind):
    for art in result["artifacts"].values():
        if art["kind"] == kind:
            return art
    return None


def sample_context():
    return {
        "budget": {
            "daily_cap_usd": 50.0,
            "monthly_cap_usd": 1000.0,
            "per_department_caps": {"research": 200.0, "advertising": 300.0},
            "spent_today_usd": 20.0,
            "spent_month_usd": 350.0,
        },
        "ledger": [
            {"department": "research", "amount_usd": 120.0, "label": "data"},
            {"department": "research", "amount_usd": 30.0, "label": "tools"},
            {"department": "advertising", "amount_usd": 200.0, "label": "test ads"},
        ],
    }


def test_finance_arithmetic_from_ledger():
    task = {"id": "fin-1", "brief": "Monthly budget check"}
    result = run(task, sample_context(), FakeModel())
    assert result["status"] == "done"
    report = artifact_by_kind(result, "report")
    assert report is not None
    figures = report["content"]
    per_dept = figures["per_department"]
    assert per_dept["research"]["spent_usd"] == 150.0
    assert per_dept["research"]["utilisation_pct"] == 75.0
    assert per_dept["advertising"]["spent_usd"] == 200.0
    assert per_dept["advertising"]["utilisation_pct"] == 66.67
    assert figures["ledger_total_usd"] == 350.0
    assert figures["monthly_utilisation_pct"] == 35.0
    assert figures["daily_utilisation_pct"] == 40.0


def test_finance_runway_only_with_cash_data():
    task = {"id": "fin-2", "brief": "Monthly budget check"}
    result = run(task, sample_context(), FakeModel())
    figures = artifact_by_kind(result, "report")["content"]
    assert figures["runway"] is None
    assert "not provided" in figures["runway_note"]

    ctx = sample_context()
    ctx["cash_usd"] = 12000.0
    ctx["monthly_burn_usd"] = 3000.0
    result = run(task, ctx, FakeModel())
    figures = artifact_by_kind(result, "report")["content"]
    assert figures["runway"]["runway_months"] == 4.0


def test_finance_invoice_chase_draft():
    task = {"id": "fin-3", "brief": "Chase the unpaid invoice from Bright Dental"}
    model = FakeModel({"cfo": "Hello, a friendly reminder about your invoice."})
    result = run(task, sample_context(), model)
    doc = artifact_by_kind(result, "doc")
    assert doc is not None
    assert "invoice" in doc["content"].lower()
    assert any(role == "cfo" for role, _ in model.calls)


def test_finance_payment_is_gated_not_paid():
    task = {"id": "fin-4", "brief": "Pay the hosting bill"}
    ctx = sample_context()
    ctx["payment"] = {"amount_usd": 120.0, "label": "hosting"}
    result = run(task, ctx, FakeModel())
    assert result["status"] == "done"
    approval = result["approval_request"]
    assert approval is not None
    assert approval["action_type"] == "spend"
    assert approval["amount_usd"] == 120.0
    assert "nothing has been paid" in result["result_summary"].lower()


def test_finance_execute_approved_prepares_dry_run():
    task = {"id": "fin-4", "brief": "Pay the hosting bill"}
    ctx = {"payment": {"amount_usd": 120.0, "label": "hosting"}}
    approval = {"action_type": "spend", "amount_usd": 120.0}
    result = execute_approved(task, approval, ctx, FakeModel())
    assert result["status"] == "done"
    report = artifact_by_kind(result, "report")
    assert report["content"]["payment"]["status"] == "prepared_dry_run"
    assert report["content"]["payment"]["amount_usd"] == 120.0


def test_finance_graph_compiles_and_runs():
    graph = build_finance_graph(FakeModel())
    assert graph is not None
    out = graph.invoke(
        {"task": {"id": "fin-5", "brief": "Monthly budget check"},
         "context": sample_context()}
    )
    assert out["result"]["status"] == "done"
