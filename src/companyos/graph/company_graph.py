"""The company graph: intake, plan, guard, dispatch, approve, collect.

Topology (DESIGN.md decision 1 and 2):

    intake -> ceo_plan -> budget_guard -> dispatch
    dispatch -> approval_gate -> execute_approved -> collect   (when a
    department result asks for approval)
    dispatch -> collect                                        (otherwise)
    collect -> report -> END

Departments are injected as a mapping of department name to either a
run callable or a dict {"run": fn, "execute_approved": fn}. A run
callable takes (task_dict, context, model) and returns a DeptResult
dict. Control flow here is deterministic; the model only drafts text.
"""

from __future__ import annotations

import importlib
import re
from typing import Any, Callable

from langchain_core.messages import AIMessage, HumanMessage
from langgraph.graph import END, START, StateGraph

from ..approvals.gate import effective_approvals, make_approval_gate, pending_approvals
from ..approvals.policies import requires_approval
from ..models.registry import CompanyModel, get_model
from ..state.records import (
    FAILURE_BUCKETS,
    ApprovalRequest,
    Artifact,
    AuditEvent,
    BudgetState,
    CostEntry,
    DepartmentState,
    FailureRecord,
    Mission,
    MissionSummary,
    Task,
)
from ..state.schema import CompanyState
from .guards import budget_guard

DEPARTMENT_NAMES = (
    "research",
    "content",
    "social",
    "finance",
    "engineering",
    "advertising",
    "operations",
    "worker_pool",
)

# Keyword routing for unassigned tasks, in priority order (DESIGN contract).
_DEPARTMENT_KEYWORDS: tuple[tuple[tuple[str, ...], str], ...] = (
    (("ads", "advertising", "campaign"), "advertising"),
    (("social", "post"), "social"),
    (("content", "blog", "article"), "content"),
    (("research", "market", "competitor"), "research"),
    (("budget", "invoice", "finance", "cash"), "finance"),
    (("code", "build", "deploy", "feature"), "engineering"),
    (("plan", "standup", "coordinate"), "operations"),
)

_RESULT_STATUS = {
    "done": "done",
    "completed": "done",
    "ok": "done",
    "success": "done",
    "failed": "failed",
    "blocked": "blocked",
}


def assign_department(text: str) -> str:
    """Route a task to a department by keyword. Falls back to worker_pool."""
    words = set(re.findall(r"[a-z]+", text.lower()))
    for keywords, department in _DEPARTMENT_KEYWORDS:
        for keyword in keywords:
            if keyword in words or f"{keyword}s" in words:
                return department
    return "worker_pool"


def _as_task(value: Any) -> Task:
    if isinstance(value, Task):
        return value
    return Task.model_validate(value)


def _as_artifact(value: Any) -> Artifact:
    if isinstance(value, Artifact):
        return value
    return Artifact.model_validate(value)


def _normalize_failure(
    value: Any, task_id: str | None = None, department: str = ""
) -> FailureRecord:
    """Coerce a department failure dict into a FailureRecord.

    Departments emit loose dicts shaped like {id, task_id, department,
    stage, message or error, retryable or recoverable}. The record wants
    {node, bucket, message, attempts, at}. A dict that already carries
    the record fields keeps them; a FailureRecord instance passes
    through unchanged. Missing `at` falls back to the record default
    (current UTC time) and missing `attempts` to 1.
    """
    if isinstance(value, FailureRecord):
        return value
    raw = value if isinstance(value, dict) else {}
    if not raw:
        return FailureRecord(
            task_id=task_id,
            department=department,
            node="execute",
            bucket="permanent",
            message=str(value),
        )
    flag = raw.get("retryable", raw.get("recoverable"))
    bucket = raw.get("bucket")
    if bucket not in FAILURE_BUCKETS:
        bucket = "permanent" if flag is False else "transient"
    data: dict[str, Any] = {
        "task_id": raw.get("task_id") or task_id,
        "department": raw.get("department") or department,
        "node": raw.get("node") or raw.get("stage") or "execute",
        "bucket": bucket,
        "message": raw.get("message") or raw.get("error") or "",
        "attempts": raw.get("attempts") or 1,
    }
    if raw.get("id"):
        data["id"] = raw["id"]
    if raw.get("at"):
        data["at"] = raw["at"]
    return FailureRecord.model_validate(data)


def _task_call(
    task: Task, base_context: dict
) -> tuple[dict, dict]:
    """Build the (task_dict, context) pair for one department call.

    The task's params are flattened into both: departments check flags
    such as task["publish"] and inputs such as context["sources"], and
    neither would ever fire if params stayed buried on the record.
    """
    task_dict = task.model_dump()
    task_dict.update(task.params)
    context = {**base_context, **task.params}
    return task_dict, context


def _dept_callables(entry: Any) -> tuple[Callable | None, Callable | None]:
    """Normalise a department registry entry to (run, execute_approved)."""
    if entry is None:
        return None, None
    if callable(entry):
        return entry, None
    if isinstance(entry, dict):
        return entry.get("run"), entry.get("execute_approved")
    return None, None


def _context(state: CompanyState) -> dict:
    mission = state.get("active_mission")
    profile = state.get("company_profile")
    return {
        "company_id": state.get("company_id", ""),
        "mission": mission.model_dump() if mission is not None else {},
        "company_profile": profile.model_dump() if profile is not None else {},
    }


def _delta_budget(spent_usd: float, tokens: int) -> BudgetState:
    return BudgetState(
        daily_cap_usd=None,
        monthly_cap_usd=None,
        per_department_caps=None,
        spent_today_usd=spent_usd,
        spent_month_usd=spent_usd,
        tokens_today=tokens,
    )


def _apply_result(
    task: Task, department: str, result: dict | None
) -> tuple[Task, dict[str, Artifact], float, list[FailureRecord], ApprovalRequest | None]:
    """Fold one DeptResult into a task update plus mergeable pieces."""
    result = result or {}
    cost = float(result.get("cost_usd") or 0.0)
    artifacts: dict[str, Artifact] = {}
    for artifact_id, raw in (result.get("artifacts") or {}).items():
        artifacts[artifact_id] = _as_artifact(raw)
    artifact_ids = list(result.get("artifact_ids") or artifacts.keys())
    failures = [
        _normalize_failure(raw, task_id=task.id, department=department)
        for raw in (result.get("failures") or [])
    ]
    status = _RESULT_STATUS.get(str(result.get("status", "done")).lower(), "done")
    approval: ApprovalRequest | None = None
    request = result.get("approval_request")
    if request:
        request = request if isinstance(request, dict) else {}
        action_type = str(request.get("action_type") or "publish")
        amount = request.get("amount_usd")
        _, reason = requires_approval(action_type, amount)
        approval = ApprovalRequest(
            task_id=task.id,
            department=department,
            action_type=action_type,
            summary=str(request.get("summary") or task.title),
            amount_usd=amount,
            artifact_ids=artifact_ids,
            policy_reason=reason,
            status="pending",
        )
        status = "awaiting_approval"
    updated = task.model_copy(
        update={
            "status": status,
            "result_summary": str(
                result.get("result_summary") or task.result_summary or ""
            ),
            "artifact_ids": sorted(set([*task.artifact_ids, *artifact_ids])),
            "cost_usd": task.cost_usd + cost,
        }
    )
    return updated, artifacts, cost, failures, approval


class _Merge:
    """Accumulates partial state updates across department results."""

    def __init__(self) -> None:
        self.tasks: dict[str, Task] = {}
        self.artifacts: dict[str, Artifact] = {}
        self.departments: dict[str, DepartmentState] = {}
        self.cost_entries: list[CostEntry] = []
        self.failures: list[FailureRecord] = []
        self.approvals: list[ApprovalRequest] = []
        self.audit_events: list[AuditEvent] = []
        self.spent_usd: float = 0.0
        self.tokens: int = 0

    def add_department_spend(
        self, department: str, task_id: str, cost: float, report: str, active: bool
    ) -> None:
        existing = self.departments.get(department)
        if existing is None:
            self.departments[department] = DepartmentState(
                status="active" if active else "idle",
                current_task_ids=[task_id],
                last_report=report,
                spent_usd=cost,
            )
        else:
            self.departments[department] = DepartmentState(
                status="active" if active else existing.status,
                current_task_ids=[*existing.current_task_ids, task_id],
                last_report=report,
                spent_usd=existing.spent_usd + cost,
            )

    def build(self) -> dict[str, Any]:
        updates: dict[str, Any] = {}
        if self.tasks:
            updates["tasks"] = self.tasks
        if self.artifacts:
            updates["artifacts"] = self.artifacts
        if self.departments:
            updates["departments"] = self.departments
        if self.cost_entries:
            updates["cost_ledger"] = self.cost_entries
        if self.failures:
            updates["errors"] = self.failures
        if self.approvals:
            updates["approvals"] = self.approvals
        if self.audit_events:
            updates["audit_log"] = self.audit_events
        if self.spent_usd or self.tokens:
            updates["budget"] = _delta_budget(self.spent_usd, self.tokens)
        return updates


def _intake(state: CompanyState) -> dict:
    if state.get("active_mission") is not None:
        return {}
    brief = ""
    for message in reversed(state.get("messages") or []):
        if isinstance(message, HumanMessage):
            content = message.content
            brief = content if isinstance(content, str) else str(content)
            break
    title = " ".join(brief.split()[:8]) or "Untitled mission"
    mission = Mission(title=title, brief=brief, status="active")
    return {
        "active_mission": mission,
        "audit_log": [
            AuditEvent(actor="intake", event="mission_started", detail=title)
        ],
    }


def _make_ceo_plan(model: CompanyModel) -> Callable[[CompanyState], dict]:
    def ceo_plan(state: CompanyState) -> dict:
        mission = state.get("active_mission")
        goal_text = mission.brief if mission is not None else ""
        plan_text = model.respond(
            "ceo",
            "Plan this company goal and route the work to departments "
            f"(advertising, social, content, research, finance, "
            f"engineering, operations, worker_pool): {goal_text}",
        )
        updates: dict[str, Any] = {"messages": [AIMessage(content=plan_text)]}
        task_updates: dict[str, Task] = {}
        for task_id, raw in (state.get("tasks") or {}).items():
            task = _as_task(raw)
            if not task.department or task.department == "unassigned":
                task_updates[task_id] = task.model_copy(
                    update={
                        "department": assign_department(
                            f"{task.title} {task.brief}"
                        )
                    }
                )
        if task_updates:
            updates["tasks"] = task_updates
        return updates

    return ceo_plan


def _make_dispatch(
    model: CompanyModel, departments: dict
) -> Callable[[CompanyState], dict]:
    def dispatch(state: CompanyState) -> dict:
        merge = _Merge()
        base_context = _context(state)
        for task_id, raw in (state.get("tasks") or {}).items():
            task = _as_task(raw)
            if task.status != "queued":
                continue
            department = task.department or "worker_pool"
            run_fn, _ = _dept_callables(departments.get(department))
            if run_fn is None:
                merge.tasks[task_id] = task.model_copy(
                    update={
                        "status": "failed",
                        "result_summary": (
                            f"Department {department} is not registered."
                        ),
                    }
                )
                merge.failures.append(
                    FailureRecord(
                        task_id=task_id,
                        department=department,
                        node="dispatch",
                        bucket="permanent",
                        message=f"Department {department} is not registered.",
                    )
                )
                continue
            task_dict, context = _task_call(task, base_context)
            tokens_before = getattr(model, "tokens_used", 0)
            result = run_fn(task_dict, context, model)
            tokens_used = max(0, getattr(model, "tokens_used", 0) - tokens_before)
            updated, artifacts, cost, failures, approval = _apply_result(
                task, department, result
            )
            merge.tasks[task_id] = updated
            merge.artifacts.update(artifacts)
            merge.failures.extend(failures)
            merge.spent_usd += cost
            merge.tokens += tokens_used
            merge.cost_entries.append(
                CostEntry(
                    node="dispatch",
                    department=department,
                    role="worker",
                    model=type(model).__name__,
                    tokens=tokens_used,
                    usd=cost,
                )
            )
            if approval is not None:
                merge.approvals.append(approval)
            merge.add_department_spend(
                department,
                task_id,
                cost,
                updated.result_summary,
                active=approval is not None,
            )
            merge.audit_events.append(
                AuditEvent(
                    actor=department,
                    event="task_dispatched",
                    task_id=task_id,
                    detail=updated.result_summary,
                )
            )
        return merge.build()

    return dispatch


def _make_execute_approved(
    model: CompanyModel, departments: dict
) -> Callable[[CompanyState], dict]:
    def execute_approved(state: CompanyState) -> dict:
        merge = _Merge()
        base_context = _context(state)
        tasks = {
            task_id: _as_task(raw)
            for task_id, raw in (state.get("tasks") or {}).items()
        }
        for approval in effective_approvals(state).values():
            if approval.status != "approved" or approval.consumed:
                continue
            task = tasks.get(approval.task_id)
            _, execute_fn = _dept_callables(departments.get(approval.department))
            if task is not None and execute_fn is not None:
                task_dict, context = _task_call(task, base_context)
                tokens_before = getattr(model, "tokens_used", 0)
                result = execute_fn(
                    task_dict, approval.model_dump(), context, model
                )
                tokens_used = max(
                    0, getattr(model, "tokens_used", 0) - tokens_before
                )
                updated, artifacts, cost, failures, _ = _apply_result(
                    task, approval.department, result
                )
                if updated.status == "awaiting_approval":
                    # One approval covers one gated action; a nested
                    # request is not re-gated inside this node.
                    updated = updated.model_copy(update={"status": "done"})
                merge.tasks[task.id] = updated
                merge.artifacts.update(artifacts)
                merge.failures.extend(failures)
                merge.spent_usd += cost
                merge.tokens += tokens_used
                merge.cost_entries.append(
                    CostEntry(
                        node="execute_approved",
                        department=approval.department,
                        role="worker",
                        model=type(model).__name__,
                        tokens=tokens_used,
                        usd=cost,
                    )
                )
            elif task is not None:
                merge.tasks[task.id] = task.model_copy(
                    update={
                        "status": "done",
                        "result_summary": (
                            task.result_summary or "Approved action completed."
                        ),
                    }
                )
            merge.approvals.append(approval.model_copy(update={"consumed": True}))
            merge.audit_events.append(
                AuditEvent(
                    actor=approval.department,
                    event="approval_executed",
                    task_id=approval.task_id,
                    detail=approval.summary,
                )
            )
        return merge.build()

    return execute_approved


def _make_collect(model: CompanyModel) -> Callable[[CompanyState], dict]:
    def collect(state: CompanyState) -> dict:
        tasks = [
            _as_task(raw) for raw in (state.get("tasks") or {}).values()
        ]
        done = sum(1 for task in tasks if task.status == "done")
        summary_text = model.respond(
            "ceo",
            f"Summarise the mission results for the owner: {done} of "
            f"{len(tasks)} tasks are done.",
        )
        updates: dict[str, Any] = {"messages": [AIMessage(content=summary_text)]}
        mission = state.get("active_mission")
        if mission is not None:
            terminal = {"done", "failed", "blocked"}
            status = (
                "done"
                if tasks and all(task.status in terminal for task in tasks)
                else mission.status
            )
            updates["active_mission"] = mission.model_copy(
                update={"status": status}
            )
        return updates

    return collect


def _report(state: CompanyState) -> dict:
    mission = state.get("active_mission")
    if mission is None:
        return {}
    tasks = [_as_task(raw) for raw in (state.get("tasks") or {}).values()]
    done = sum(1 for task in tasks if task.status == "done")
    failed = sum(1 for task in tasks if task.status == "failed")
    summary = MissionSummary(
        mission_id=mission.id,
        title=mission.title,
        status=mission.status,
        summary=(
            f"{done} done, {failed} failed, {len(tasks)} total tasks "
            "in this mission."
        ),
    )
    return {"mission_history": [summary]}


def _after_dispatch(state: CompanyState) -> str:
    return "approval_gate" if pending_approvals(state) else "collect"


def _default_departments() -> dict:
    """Lazy-import the real departments. Missing ones are simply absent;
    dispatch marks their tasks failed with a clear record."""
    registry: dict[str, Any] = {}
    for name in DEPARTMENT_NAMES:
        try:
            module = importlib.import_module(f"companyos.departments.{name}.dept")
        except Exception:
            continue
        entry: dict[str, Any] = {}
        if hasattr(module, "run"):
            entry["run"] = module.run
        if hasattr(module, "execute_approved"):
            entry["execute_approved"] = module.execute_approved
        if entry:
            registry[name] = entry
    return registry


def build_company_graph(
    checkpointer: Any = None,
    store: Any = None,
    model: CompanyModel | None = None,
    departments: dict | None = None,
) -> Any:
    """Compile the company graph.

    Pass a checkpointer (InMemorySaver for tests, SqliteSaver locally,
    AsyncPostgresSaver in production) whenever approvals may pause a
    run; the graph interrupts at the approval gate and resumes with
    Command(resume={...}) on the same thread.
    """
    resolved_model = get_model(model=model)
    resolved_departments = (
        departments if departments is not None else _default_departments()
    )
    builder = StateGraph(CompanyState)
    builder.add_node("intake", _intake)
    builder.add_node("ceo_plan", _make_ceo_plan(resolved_model))
    builder.add_node("budget_guard", budget_guard)
    builder.add_node("dispatch", _make_dispatch(resolved_model, resolved_departments))
    builder.add_node("approval_gate", make_approval_gate())
    builder.add_node(
        "execute_approved",
        _make_execute_approved(resolved_model, resolved_departments),
    )
    builder.add_node("collect", _make_collect(resolved_model))
    builder.add_node("report", _report)
    builder.add_edge(START, "intake")
    builder.add_edge("intake", "ceo_plan")
    builder.add_edge("ceo_plan", "budget_guard")
    builder.add_edge("budget_guard", "dispatch")
    builder.add_conditional_edges(
        "dispatch",
        _after_dispatch,
        {"approval_gate": "approval_gate", "collect": "collect"},
    )
    builder.add_edge("approval_gate", "execute_approved")
    builder.add_edge("execute_approved", "collect")
    builder.add_edge("collect", "report")
    builder.add_edge("report", END)
    return builder.compile(checkpointer=checkpointer, store=store)
