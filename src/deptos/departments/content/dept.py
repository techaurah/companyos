"""Content Creation department: drafts content and gates publishing.

Drafting is autonomous. Publishing is a gated action: when a task or
context asks to publish, execute returns an approval request and
publishes nothing. Only execute_approved, called by the company graph
after an owner decision, marks a draft as published, and it does so as
a dry run with no external calls.
"""

from __future__ import annotations

import uuid

from ..base import artifact, draft, estimate_cost, make_result
from . import prompts

DEPARTMENT = "content"
ROLE_WRITER = "content_writer"
MIN_WORDS = 20
PLACEHOLDER_MARKERS = ("lorem", "todo", "[insert", "placeholder", "xxx")


def _publish_requested(task, context):
    context = context or {}
    task = task or {}
    return bool(context.get("publish") or task.get("publish"))


def plan(task, context):
    """Plan the content work. Returns steps and needs."""
    steps = ["outline", "draft", "editorial_check", "store_draft"]
    if _publish_requested(task, context):
        steps.append("request_publish_approval")
    steps.append("dept_report")
    return {
        "department": DEPARTMENT,
        "task_id": (task or {}).get("id"),
        "steps": steps,
        "needs": ["brief"],
        "publish_requested": _publish_requested(task, context),
    }


def compose_draft(task, context, model):
    """Draft the body text for a task. Returns (text, cost_usd)."""
    context = context or {}
    title = task.get("title", "Untitled piece")
    prompt = prompts.CONTENT_WRITER + "\n\n" + prompts.DRAFT_REQUEST.format(
        title=title,
        brief=task.get("brief", ""),
        brand_voice=context.get("brand_voice", "plain, helpful, professional"),
    )
    text = draft(model, ROLE_WRITER, prompt)
    cost = estimate_cost(prompt, text) if model is not None else 0.0
    return text, cost


def editorial_check(text, title):
    """Simple deterministic editorial checks. Returns a list of issues."""
    issues = []
    body = (text or "").strip()
    if not title or not title.strip():
        issues.append("missing title from brief")
    elif title.strip() not in body:
        issues.append("title missing from draft")
    if not body:
        issues.append("draft is empty")
        return issues
    lowered = body.lower()
    for marker in PLACEHOLDER_MARKERS:
        if marker in lowered:
            issues.append("placeholder text found: " + marker)
    if len(body.split()) < MIN_WORDS:
        issues.append(f"draft too short: {len(body.split())} words, minimum is {MIN_WORDS}")
    return issues


def execute(task, context, model):
    """Draft the content piece, check it, and store it as an artifact."""
    context = context or {}
    task_id = task.get("id", "task")
    title = task.get("title", "Untitled piece")
    body, cost = compose_draft(task, context, model)
    full_text = f"{title}\n\n{body}" if body else title
    issues = editorial_check(full_text, title)
    if issues:
        failures = [
            {
                "id": uuid.uuid4().hex,
                "task_id": task_id,
                "department": DEPARTMENT,
                "stage": "editorial_check",
                "error": issue,
                "recoverable": True,
            }
            for issue in issues
        ]
        return make_result(
            status="failed",
            result_summary=(
                f"Content draft for '{title}' failed editorial checks: "
                + "; ".join(issues)
                + "."
            ),
            cost_usd=cost,
            failures=failures,
        )

    words = len(full_text.split())
    art = artifact(
        kind="doc",
        summary=(
            f"Content draft '{title}' ({words} words) passed editorial checks "
            "and is stored for review."
        ),
        department=DEPARTMENT,
        created_by_task=task_id,
        uri=f"artifact://content/{task_id}.md",
    )
    approval_request = None
    summary = f"Drafted content piece '{title}' ({words} words); editorial checks passed."
    if _publish_requested(task, context):
        approval_request = {
            "action_type": "publish",
            "summary": f"Publish the content draft '{title}'.",
            "amount_usd": 0,
            "artifact_ids": [art["id"]],
        }
        summary += (
            " Publishing is gated: an owner approval request was raised "
            "and nothing was published."
        )
    return make_result(
        status="done",
        result_summary=summary,
        artifact_ids=[art["id"]],
        artifacts={art["id"]: art},
        approval_request=approval_request,
        cost_usd=cost,
    )


def execute_approved(task, approval, context, model):
    """Complete an approved publish as a dry run. No external calls."""
    task = task or {}
    approval = approval or {}
    task_id = task.get("id", "task")
    title = task.get("title", "Untitled piece")
    draft_ids = list(approval.get("artifact_ids") or [])
    source_note = ", ".join(draft_ids) if draft_ids else "none recorded"
    art = artifact(
        kind="post",
        summary=(
            f"Published content '{title}' after owner approval (dry run). "
            f"No external calls were made. Source draft artifact(s): {source_note}."
        ),
        department=DEPARTMENT,
        created_by_task=task_id,
        uri=f"artifact://content/{task_id}-published.md",
    )
    return make_result(
        status="done",
        result_summary=(
            f"Approved publish completed for '{title}' (dry run): the draft is "
            "marked as published and no external calls were made."
        ),
        artifact_ids=[art["id"]],
        artifacts={art["id"]: art},
        cost_usd=0.0,
    )


def report(result):
    """Add the department closing line to a result."""
    closed = dict(result)
    count = len(result.get("artifact_ids") or [])
    closed["result_summary"] = (
        (result.get("result_summary") or "")
        + f" Content department report: finished with {count} artifact(s)."
    )
    return closed


def run(task, context, model):
    """Compose plan, execute and report into one department call."""
    plan(task, context)
    result = execute(task, context, model)
    return report(result)
