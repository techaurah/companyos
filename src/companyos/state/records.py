"""Pydantic records stored in CompanyState.

These models are the shared contract between the company graph and every
department. Field sets follow research/langgraph-architecture.md section B.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field, field_validator

TASK_STATUSES = (
    "queued",
    "active",
    "blocked",
    "awaiting_approval",
    "done",
    "failed",
)
APPROVAL_STATUSES = (
    "pending",
    "approved",
    "rejected",
    "edited",
    "responded",
    "expired",
)
FAILURE_BUCKETS = ("transient", "permanent", "needs_human", "fatal")


def _new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:12]}"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class CompanyProfile(BaseModel):
    """Static facts about the company the system runs."""

    name: str = ""
    industry: str = ""
    description: str = ""
    goals: list[str] = Field(default_factory=list)
    brand_voice: str = ""


class Mission(BaseModel):
    """One unit of company work, from owner goal to closed report."""

    id: str = Field(default_factory=lambda: _new_id("mission"))
    title: str = ""
    brief: str = ""
    status: str = "active"
    created_at: str = Field(default_factory=_now_iso)


class MissionSummary(BaseModel):
    """Closed-mission entry appended to mission_history."""

    mission_id: str = ""
    title: str = ""
    status: str = ""
    summary: str = ""
    completed_at: str = Field(default_factory=_now_iso)


class Goal(BaseModel):
    """A standing company goal that missions serve."""

    id: str = Field(default_factory=lambda: _new_id("goal"))
    title: str = ""
    description: str = ""
    status: str = "active"


class Task(BaseModel):
    """One owned unit of work in the company task registry."""

    id: str = Field(default_factory=lambda: _new_id("task"))
    title: str = ""
    department: str = ""
    parent_task_id: str | None = None
    status: str = "queued"
    brief: str = ""
    result_summary: str = ""
    artifact_ids: list[str] = Field(default_factory=list)
    cost_usd: float = 0.0
    created_by: str = "ceo"
    assignee: str | None = None
    idempotency_scope: str | None = None
    # Free-form per-task inputs and gated-action flags (for example
    # {"publish": True}, {"sources": [...]}, {"payment": {...}}). The
    # company graph flattens these into the task dict and the context it
    # hands to the owning department, so department flag checks such as
    # task["publish"] or context["sources"] can actually fire.
    params: dict = Field(default_factory=dict)

    @field_validator("status")
    @classmethod
    def _check_status(cls, value: str) -> str:
        if value not in TASK_STATUSES:
            raise ValueError(f"unknown task status: {value}")
        return value


class DepartmentState(BaseModel):
    """Per-department rollup. Each department writes only its own key."""

    status: str = "idle"
    current_task_ids: list[str] = Field(default_factory=list)
    last_report: str | None = None
    spent_usd: float = 0.0


class ApprovalRequest(BaseModel):
    """A gated action waiting for, or carrying, a human decision."""

    id: str = Field(default_factory=lambda: _new_id("approval"))
    task_id: str = ""
    department: str = ""
    action_type: str = ""
    summary: str = ""
    amount_usd: float | None = None
    artifact_ids: list[str] = Field(default_factory=list)
    policy_reason: str = ""
    status: str = "pending"
    decision: str | None = None
    decided_by: str | None = None
    created_at: str = Field(default_factory=_now_iso)
    expires_at: str | None = None
    consumed: bool = False

    @field_validator("status")
    @classmethod
    def _check_status(cls, value: str) -> str:
        if value not in APPROVAL_STATUSES:
            raise ValueError(f"unknown approval status: {value}")
        return value


class BudgetState(BaseModel):
    """Budget caps plus spent totals.

    Written as deltas by nodes: a delta sets the spent fields to the amount
    to add and leaves cap fields as None so merge_budget keeps the caps
    already in state.
    """

    daily_cap_usd: float | None = 50.0
    monthly_cap_usd: float | None = 1000.0
    per_department_caps: dict[str, float] | None = None
    spent_today_usd: float = 0.0
    spent_month_usd: float = 0.0
    tokens_today: int = 0
    warned_today: bool = False


class Artifact(BaseModel):
    """Something a department produced: a doc, post, branch, report."""

    id: str = Field(default_factory=lambda: _new_id("artifact"))
    kind: str = "doc"
    uri: str = ""
    summary: str = ""
    department: str = ""
    created_by_task: str | None = None
    # Optional payload produced by the department (finance figures,
    # engineering code text, a campaign plan). Kept on the record so the
    # payload survives the trip into company state instead of being
    # dropped at validation time.
    content: Any = None


class FailureRecord(BaseModel):
    """A structured failure, bucketed for the retry and escalation policy."""

    id: str = Field(default_factory=lambda: _new_id("failure"))
    task_id: str | None = None
    department: str = ""
    node: str = ""
    bucket: str = "permanent"
    message: str = ""
    attempts: int = 1
    at: str = Field(default_factory=_now_iso)

    @field_validator("bucket")
    @classmethod
    def _check_bucket(cls, value: str) -> str:
        if value not in FAILURE_BUCKETS:
            raise ValueError(f"unknown failure bucket: {value}")
        return value


class AuditEvent(BaseModel):
    """Who did what, when, and on whose approval."""

    id: str = Field(default_factory=lambda: _new_id("audit"))
    at: str = Field(default_factory=_now_iso)
    actor: str = "system"
    event: str = ""
    task_id: str | None = None
    detail: str = ""


class CostEntry(BaseModel):
    """One line of the cost ledger: a run, node, model, tokens, dollars."""

    id: str = Field(default_factory=lambda: _new_id("cost"))
    at: str = Field(default_factory=_now_iso)
    node: str = ""
    department: str = ""
    role: str = ""
    model: str = ""
    tokens: int = 0
    usd: float = 0.0
