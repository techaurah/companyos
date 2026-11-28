"""Operations department (Manager) for CompanyOS.

The plan is the product. Operations turns a goal into an ordered list of
department tasks with deterministic keyword rules, and produces standup
digests of task status. It performs no gated actions: it never spends,
publishes, sends, or deploys; it only routes work to the departments that
own those actions and their approval gates.
"""
from __future__ import annotations

import re
import uuid

DEPARTMENT = "operations"

# Canonical scan order. Research first, then the customer facing
# departments, then finance, then engineering.
RULES = [
    ("research", ("research", "market", "competitor"), "Research the market and competitors"),
    ("advertising", ("campaign", "ads", "advertising", "advertise"), "Plan the advertising campaign"),
    ("social", ("post", "social"), "Prepare the social media posts"),
    ("content", ("blog", "article", "content"), "Create the content pieces"),
    ("finance", ("budget", "invoice", "cash"), "Check the budget and cash impact"),
    ("engineering", ("app", "feature", "code", "website"), "Build the technical pieces"),
]
SPEND_WORDS = ("budget", "invoice", "cash", "spend", "cost", "price", "money")


def _new_id():
    return uuid.uuid4().hex[:12]


def _artifact(kind, summary, task, content=None, uri=None):
    aid = _new_id()
    art = {
        "id": aid,
        "kind": kind,
        "uri": uri or f"artifact://{DEPARTMENT}/{aid}",
        "summary": summary,
        "department": DEPARTMENT,
        "created_by_task": str(task.get("id", "unknown")),
    }
    if content is not None:
        art["content"] = content
    return art


def _estimate_cost(words_in, words_out):
    return round((words_in + words_out) / 1000 * 0.01, 4)


def _make_result(status, summary, artifacts, approval_request, cost_usd, failures):
    return {
        "status": status,
        "result_summary": summary,
        "artifact_ids": [a["id"] for a in artifacts],
        "artifacts": {a["id"]: a for a in artifacts},
        "approval_request": approval_request,
        "cost_usd": float(cost_usd),
        "failures": failures,
    }


def _has(text, word):
    return re.search(r"\b" + re.escape(word) + r"\b", text) is not None


def decompose(goal_text):
    """Map a goal string to an ordered list of department task dicts.

    Rules: keyword matches route work to departments in canonical order; a
    launch goal always starts with a research task; a goal that involves
    spending (or launching, or advertising) always includes a finance
    budget check; a goal with no keyword match goes to the worker pool.
    """
    goal = str(goal_text or "")
    text = goal.lower()
    tasks = []

    def add(department, title):
        if any(t["department"] == department for t in tasks):
            return
        tasks.append(
            {
                "id": f"op-task-{len(tasks) + 1}",
                "title": title,
                "department": department,
                "brief": f"{title} for goal: {goal}",
                "status": "queued",
            }
        )

    if _has(text, "launch"):
        add("research", "Research the market and competitors")
    for department, words, title in RULES:
        if any(_has(text, w) for w in words):
            add(department, title)
    involves_spend = (
        _has(text, "launch")
        or any(_has(text, w) for w in SPEND_WORDS)
        or any(t["department"] == "advertising" for t in tasks)
    )
    if involves_spend:
        add("finance", "Check the budget and cash impact")
    if not tasks:
        add("worker_pool", "Handle the goal as a general task")
    return tasks


def standup_digest(state_like):
    """Produce a plain text digest of task statuses from a state-like dict."""
    raw = (state_like or {}).get("tasks", [])
    if isinstance(raw, dict):
        raw = list(raw.values())
    counts = {}
    for item in raw:
        status = str(item.get("status", "unknown"))
        counts[status] = counts.get(status, 0) + 1
    lines = ["Standup digest"]
    if counts:
        lines.append(
            "Counts: " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items()))
        )
    else:
        lines.append("Counts: no tasks")
    for item in raw:
        label = item.get("title") or item.get("brief") or item.get("id", "task")
        lines.append(
            f"- [{item.get('status', 'unknown')}] "
            f"{item.get('department', '?')}: {label}"
        )
    return "\n".join(lines)


def plan(task, context, model):
    """Plan the operations work: decompose the goal in the task brief."""
    goal = str(task.get("brief", ""))
    steps = [f"Decompose the goal into department tasks: {goal}"]
    return {"steps": steps, "drafts": [f"Operations plan step: {s}" for s in steps]}


def execute(task, context, model, planned):
    """Run the decomposition and package the task list as a report artifact."""
    goal = str(task.get("brief", ""))
    generated = decompose(goal)
    lines = [f"Goal decomposition for: {goal}"]
    for item in generated:
        lines.append(f"- {item['department']}: {item['title']}")
    content = {"generated_tasks": generated, "text": "\n".join(lines)}
    artifact = _artifact(
        "report", "Goal decomposition into department tasks", task, content=content
    )
    return {
        "artifacts": [artifact],
        "approval_request": None,
        "usage": {"words_in": 0, "words_out": 0},
        "sources": [],
        "generated_tasks": generated,
    }


def report(task, context, model, work):
    """Assemble the DeptResult, carrying generated_tasks as an extra key."""
    executed = work.get("execution", {})
    usage = executed.get("usage", {"words_in": 0, "words_out": 0})
    generated = executed.get("generated_tasks", [])
    departments = ", ".join(t["department"] for t in generated)
    result = _make_result(
        "done",
        f"Goal decomposed into {len(generated)} tasks: {departments}.",
        executed.get("artifacts", []),
        None,
        _estimate_cost(usage["words_in"], usage["words_out"]),
        [],
    )
    result["generated_tasks"] = generated
    return result


def run(task, context, model):
    """Compose plan, execute, report into one DeptResult."""
    planned = plan(task, context, model)
    executed = execute(task, context, model, planned)
    return report(task, context, model, {"plan": planned, "execution": executed})
