"""Unit tests for the approval policy table, gate helpers, and fake model."""

import pytest

from companyos.approvals import pending_approvals, requires_approval
from companyos.models import FakeCompanyModel, get_model
from companyos.state import ApprovalRequest


@pytest.mark.parametrize(
    "action", ["publish", "send_external", "deploy", "pricing"]
)
def test_always_approval_actions(action):
    needs, reason = requires_approval(action, 0.0)
    assert needs is True
    assert reason


@pytest.mark.parametrize("action", ["draft", "research", "internal_report"])
def test_autonomous_actions(action):
    needs, _ = requires_approval(action, None)
    assert needs is False


def test_spend_threshold():
    assert requires_approval("spend", 10.0)[0] is False
    assert requires_approval("spend", 25.0)[0] is False
    assert requires_approval("spend", 25.01)[0] is True
    assert requires_approval("spend", 500.0)[0] is True
    assert requires_approval("spend", None)[0] is True


def test_unknown_action_defaults_to_approval():
    needs, reason = requires_approval("teleport", 0.0)
    assert needs is True
    assert "defaults" in reason


def test_pending_approvals_uses_latest_record_per_id():
    pending = ApprovalRequest(
        id="a1", task_id="t1", department="social", action_type="publish",
        summary="Post it", status="pending",
    )
    decided = pending.model_copy(update={"status": "approved"})
    other = ApprovalRequest(
        id="a2", task_id="t2", department="social", action_type="publish",
        summary="Post that", status="pending",
    )
    state = {"approvals": [pending, decided, other]}
    result = pending_approvals(state)
    assert [a.id for a in result] == ["a2"]


def test_pending_approvals_empty_state():
    assert pending_approvals({}) == []
    assert pending_approvals({"approvals": []}) == []


def test_fake_model_is_deterministic():
    model = FakeCompanyModel()
    first = model.respond("ceo", "Grow the research and social reach")
    second = model.respond("ceo", "Grow the research and social reach")
    assert first == second
    assert "research" in first
    assert "social" in first


def test_fake_model_drafting_role_returns_draft():
    model = FakeCompanyModel()
    text = model.respond("writer", "Write the launch announcement post")
    assert text.startswith("Draft:")


def test_fake_model_tracks_calls_and_tokens():
    model = FakeCompanyModel()
    model.respond("research", "Check the market")
    model.respond("research", "Check the market")
    assert model.calls == [
        ("research", "Check the market"),
        ("research", "Check the market"),
    ]
    assert model.tokens_used > 0
    single = FakeCompanyModel()
    single.respond("research", "Check the market")
    assert model.tokens_used == 2 * single.tokens_used


def test_get_model_defaults_to_fake(monkeypatch):
    monkeypatch.delenv("COMPANYOS_MODEL", raising=False)
    model = get_model(tier="executive")
    assert isinstance(model, FakeCompanyModel)
    assert model.tier == "executive"


def test_get_model_returns_passed_model():
    fake = FakeCompanyModel(tier="lead")
    assert get_model(model=fake) is fake


def test_get_model_unknown_provider_is_a_clear_error(monkeypatch):
    monkeypatch.setenv("COMPANYOS_MODEL", "skynet")
    with pytest.raises(RuntimeError, match="Unknown COMPANYOS_MODEL"):
        get_model()
