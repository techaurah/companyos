"""Typed state schemas: CompanyState for the company graph, DeptState for
department subgraphs. Field set follows
research/langgraph-architecture.md section B exactly.
"""

from __future__ import annotations

import operator
from typing import Annotated, TypedDict

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages

from .records import (
    ApprovalRequest,
    Artifact,
    AuditEvent,
    BudgetState,
    CompanyProfile,
    CostEntry,
    DepartmentState,
    FailureRecord,
    Goal,
    Mission,
    MissionSummary,
    Task,
)
from .reducers import merge_budget, merge_by_id, merge_departments


class CompanyState(TypedDict):
    schema_version: int
    company_id: str
    company_profile: CompanyProfile  # name, industry, goals, brand voice ref
    messages: Annotated[list[BaseMessage], add_messages]  # boardroom narrative
    active_mission: Mission | None  # current mission brief and status
    mission_history: Annotated[list[MissionSummary], operator.add]
    goals: Annotated[dict[str, Goal], merge_by_id]
    tasks: Annotated[dict[str, Task], merge_by_id]  # the company task registry
    departments: Annotated[dict[str, DepartmentState], merge_departments]
    approvals: Annotated[list[ApprovalRequest], operator.add]  # pending and decided
    budget: Annotated[BudgetState, merge_budget]  # caps plus spent deltas summed
    cost_ledger: Annotated[list[CostEntry], operator.add]  # per run, node, model, tokens, usd
    artifacts: Annotated[dict[str, Artifact], merge_by_id]  # id to {kind, uri, summary, dept}
    kpis: dict[str, float]  # latest KPI snapshot, overwritten by reporters
    errors: Annotated[list[FailureRecord], operator.add]
    audit_log: Annotated[list[AuditEvent], operator.add]  # who did what, when, on whose approval
    replan_count: int  # bounded by router checks
    next_report_at: str | None  # scheduler bookkeeping (ISO timestamp)


class DeptState(TypedDict):
    """Private department subgraph state. Nothing here leaks into
    CompanyState; a department reports back through a DeptResult dict."""

    task: dict
    context: dict
    drafts: list
    sources: list
    scratch: dict
    result: dict | None
