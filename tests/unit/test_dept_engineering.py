"""Unit tests for the engineering department (CTO and Developer)."""
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from companyos.departments.engineering.dept import execute_approved, run
from companyos.departments.engineering.graph import build_engineering_graph


class FakeModel:
    """Tiny local fake coded against respond(role, prompt) -> str."""

    def __init__(self, responses=None):
        self.responses = responses or {}
        self.calls = []

    def respond(self, role, prompt):
        self.calls.append((role, prompt))
        if role in self.responses:
            return self.responses[role]
        return f"Note by {role}: feasible with the current stack."


def artifact_by_kind(result, kind):
    for art in result["artifacts"].values():
        if art["kind"] == kind:
            return art
    return None


def test_engineering_produces_feasibility_note_and_code():
    task = {"id": "eng-1", "brief": "Build a lead follow-up reminder tool"}
    result = run(task, {}, FakeModel())
    assert result["status"] == "done"
    note = artifact_by_kind(result, "doc")
    assert note is not None and note["content"]
    code = artifact_by_kind(result, "code_branch")
    assert code is not None
    assert code["uri"] == "branch://companyos/eng-1"


def test_engineering_code_artifact_parses_as_python():
    task = {"id": "eng-2", "brief": "Build a lead follow-up reminder tool. Send a daily digest; store each reminder"}
    result = run(task, {}, FakeModel())
    code = artifact_by_kind(result, "code_branch")
    compiled = compile(code["content"], "<code_artifact>", "exec")
    assert compiled is not None
    assert "def handle_eng_2" in code["content"]
    assert "TODO" in code["content"]


def test_engineering_no_deploy_flag_no_approval():
    task = {"id": "eng-3", "brief": "Prototype a report exporter"}
    result = run(task, {}, FakeModel())
    assert result["approval_request"] is None


def test_engineering_deploy_is_gated():
    task = {"id": "eng-4", "brief": "Ship the reminder tool"}
    result = run(task, {"deploy": True}, FakeModel())
    approval = result["approval_request"]
    assert approval is not None
    assert approval["action_type"] == "deploy"
    assert approval["amount_usd"] == 0
    code = artifact_by_kind(result, "code_branch")
    assert approval["artifact_ids"] == [code["id"]]
    assert "nothing has been deployed" in result["result_summary"].lower()


def test_engineering_execute_approved_is_dry_run():
    task = {"id": "eng-4", "brief": "Ship the reminder tool"}
    approval = {"action_type": "deploy", "amount_usd": 0}
    result = execute_approved(task, approval, {"deploy": True}, FakeModel())
    assert result["status"] == "done"
    report = artifact_by_kind(result, "report")
    assert report["content"]["status"] == "prepared_dry_run"
    assert report["content"]["branch"] == "branch://companyos/eng-4"


def test_engineering_graph_compiles():
    graph = build_engineering_graph(FakeModel())
    assert graph is not None
    out = graph.invoke({"task": {"id": "eng-5", "brief": "Prototype a tool"},
                        "context": {}})
    assert out["result"]["status"] == "done"
