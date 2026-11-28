"""Social Media department: post variants, calendar, gated publishing.

Drafting posts and preparing a calendar are autonomous. Publishing or
scheduling in public is a gated action: when a task or context asks to
publish, execute returns an approval request and publishes nothing.
Only execute_approved marks posts as scheduled, as a dry run with no
external calls.
"""

from __future__ import annotations

from ..base import artifact, draft, estimate_cost, make_result
from . import prompts

DEPARTMENT = "social"
ROLE_WRITER = "social_writer"
PLATFORMS = ("LinkedIn", "X", "Instagram")
CALENDAR_DAYS = ("Monday", "Wednesday", "Friday")


def _publish_requested(task, context):
    context = context or {}
    task = task or {}
    return bool(context.get("publish") or task.get("publish"))


def plan(task, context):
    """Plan the social work. Returns steps and needs."""
    steps = ["draft_variants", "build_calendar", "store_drafts"]
    if _publish_requested(task, context):
        steps.append("request_publish_approval")
    steps.append("dept_report")
    return {
        "department": DEPARTMENT,
        "task_id": (task or {}).get("id"),
        "steps": steps,
        "needs": ["brief"],
        "variant_count": len(PLATFORMS),
        "publish_requested": _publish_requested(task, context),
    }


def draft_variants(task, context, model):
    """Draft one post variant per platform. Returns (variants, cost_usd)."""
    context = context or {}
    variants = []
    total_cost = 0.0
    for platform in PLATFORMS:
        prompt = prompts.SOCIAL_WRITER + "\n\n" + prompts.POST_REQUEST.format(
            platform=platform,
            title=task.get("title", "Untitled post set"),
            brief=task.get("brief", ""),
            brand_voice=context.get("brand_voice", "plain, helpful, professional"),
        )
        text = draft(model, ROLE_WRITER, prompt)
        if model is not None:
            total_cost += estimate_cost(prompt, text)
        variants.append({"platform": platform, "text": text})
    return variants, round(total_cost, 4)


def build_calendar(variants):
    """Build a simple calendar entry list from drafted variants."""
    entries = []
    for index, variant in enumerate(variants):
        entries.append(
            {
                "platform": variant["platform"],
                "day": CALENDAR_DAYS[index % len(CALENDAR_DAYS)],
                "status": "draft",
                "text_preview": (variant["text"] or "")[:60],
            }
        )
    return entries


def execute(task, context, model, variants=None, variants_cost=None):
    """Draft the variants, build the calendar, and store one artifact."""
    context = context or {}
    task_id = task.get("id", "task")
    title = task.get("title", "Untitled post set")
    if variants is None:
        variants, variants_cost = draft_variants(task, context, model)
    calendar = build_calendar(variants)
    platform_names = ", ".join(v["platform"] for v in variants)
    art = artifact(
        kind="doc",
        summary=(
            f"Social drafts for '{title}': {len(variants)} platform variants "
            f"({platform_names}) with a {len(calendar)} entry content calendar. "
            "Drafts only, nothing published."
        ),
        department=DEPARTMENT,
        created_by_task=task_id,
        uri=f"artifact://social/{task_id}.md",
    )
    approval_request = None
    summary = (
        f"Drafted {len(variants)} social post variants for '{title}' "
        f"({platform_names}) and prepared a simple content calendar."
    )
    if _publish_requested(task, context):
        approval_request = {
            "action_type": "publish",
            "summary": f"Publish the social post variants for '{title}'.",
            "amount_usd": 0,
            "artifact_ids": [art["id"]],
        }
        summary += (
            " Publishing is gated: an owner approval request was raised "
            "and nothing was published or scheduled."
        )
    return make_result(
        status="done",
        result_summary=summary,
        artifact_ids=[art["id"]],
        artifacts={art["id"]: art},
        approval_request=approval_request,
        cost_usd=variants_cost or 0.0,
    )


def execute_approved(task, approval, context, model):
    """Mark approved posts as scheduled, as a dry run. No external calls."""
    task = task or {}
    approval = approval or {}
    task_id = task.get("id", "task")
    title = task.get("title", "Untitled post set")
    draft_ids = list(approval.get("artifact_ids") or [])
    source_note = ", ".join(draft_ids) if draft_ids else "none recorded"
    art = artifact(
        kind="post",
        summary=(
            f"Scheduled social posts for '{title}' after owner approval "
            f"(dry run). No external calls were made. Source draft "
            f"artifact(s): {source_note}."
        ),
        department=DEPARTMENT,
        created_by_task=task_id,
        uri=f"artifact://social/{task_id}-scheduled.md",
    )
    return make_result(
        status="done",
        result_summary=(
            f"Approved publish completed for '{title}' (dry run): the variants "
            "are marked as scheduled and no external calls were made."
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
        + f" Social department report: finished with {count} artifact(s)."
    )
    return closed


def run(task, context, model):
    """Compose plan, execute and report into one department call."""
    plan(task, context)
    result = execute(task, context, model)
    return report(result)
