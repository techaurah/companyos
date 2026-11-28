"""Advertising department for CompanyOS.

Builds a campaign plan artifact: the objective from the brief, an audience
description, three ad copy variants drafted by the model, and a budget
split across the variants as percentages that sum to exactly 100. Spend is
gated: any proposed spend above zero becomes an approval request, and
execute_approved only marks the campaign approved and scheduled as a dry
run. No ad platform is ever contacted.
"""
from __future__ import annotations

import re
import uuid

from .prompts import audience_prompt, copy_prompt

DEPARTMENT = "advertising"
BUDGET_SPLIT_PCT = [50, 30, 20]


class _EchoModel:
    """Fallback used only when no model is injected."""

    def respond(self, role, prompt):
        return f"[{role}] {str(prompt).strip()[:200]}"


def _model_or_echo(model):
    return model if model is not None else _EchoModel()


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


def _ask(model, role, prompt, usage):
    usage["words_in"] += len(str(prompt).split())
    text = model.respond(role, prompt)
    usage["words_out"] += len(str(text).split())
    return text


def _parse_variants(text, brief):
    """Split model copy into exactly three variants.

    Prefers explicit VARIANT n: markers, then plain lines, then falls back
    to deterministic variants built from the brief so the plan always has
    three testable variants.
    """
    parts = re.split(r"VARIANT\s*\d+\s*[:\-]", text or "")
    variants = [p.strip() for p in parts if p.strip()]
    if len(variants) < 3:
        lines = [ln.strip(" -\t") for ln in (text or "").splitlines() if ln.strip()]
        if len(lines) >= 3:
            variants = lines[:3]
    while len(variants) < 3:
        variants.append(f"{brief} (variant {len(variants) + 1})")
    return variants[:3]


def plan(task, context, model):
    """Plan the advertising work for this task."""
    steps = [
        "Describe the campaign audience",
        "Draft three ad copy variants",
        "Split the proposed budget across the variants",
    ]
    proposed = float(context.get("proposed_spend_usd", 0) or 0)
    if proposed > 0:
        steps.append("Request owner approval for the proposed spend")
    return {"steps": steps, "drafts": [f"Advertising plan step: {s}" for s in steps]}


def execute(task, context, model, planned):
    """Run the advertising work: campaign plan artifact and spend gating."""
    model = _model_or_echo(model)
    usage = {"words_in": 0, "words_out": 0}
    brief = str(task.get("brief", ""))
    total = float(context.get("proposed_spend_usd", 0) or 0)

    audience = _ask(model, "ads_strategist", audience_prompt(task, context), usage)
    copy_text = _ask(model, "ads_copywriter", copy_prompt(task, context), usage)
    variants = _parse_variants(copy_text, brief)

    variant_rows = []
    for index, copy in enumerate(variants):
        pct = BUDGET_SPLIT_PCT[index]
        variant_rows.append(
            {
                "variant": index + 1,
                "copy": copy,
                "budget_pct": pct,
                "budget_usd": round(total * pct / 100, 2),
            }
        )

    content = {
        "objective": brief,
        "audience": audience,
        "variants": variant_rows,
        "budget_split_pct": list(BUDGET_SPLIT_PCT),
        "total_proposed_spend_usd": total,
        "status": "planned",
    }
    plan_artifact = _artifact(
        "campaign", "Campaign plan with three copy variants", task, content=content
    )

    approval_request = None
    if total > 0:
        approval_request = {
            "action_type": "spend",
            "summary": (
                f"Approve advertising spend of {total:.2f} USD for this "
                "campaign plan. Nothing has been spent or launched."
            ),
            "amount_usd": total,
            "artifact_ids": [plan_artifact["id"]],
        }

    return {
        "artifacts": [plan_artifact],
        "approval_request": approval_request,
        "usage": usage,
        "sources": [],
        "campaign": content,
    }


def report(task, context, model, work):
    """Assemble the DeptResult from the plan and execution work dicts."""
    executed = work.get("execution", {})
    usage = executed.get("usage", {"words_in": 0, "words_out": 0})
    campaign = executed.get("campaign", {})
    summary = (
        "Campaign plan complete: "
        f"{len(campaign.get('variants', []))} copy variants with a budget "
        f"split of {campaign.get('budget_split_pct', [])} percent and a "
        f"proposed spend of {campaign.get('total_proposed_spend_usd', 0.0):.2f} USD."
    )
    if executed.get("approval_request"):
        summary += " The spend is awaiting owner approval; nothing has been spent."
    return _make_result(
        "done",
        summary,
        executed.get("artifacts", []),
        executed.get("approval_request"),
        _estimate_cost(usage["words_in"], usage["words_out"]),
        [],
    )


def run(task, context, model):
    """Compose plan, execute, report into one DeptResult."""
    planned = plan(task, context, model)
    executed = execute(task, context, model, planned)
    return report(task, context, model, {"plan": planned, "execution": executed})


def execute_approved(task, approval, context, model):
    """Mark the campaign approved and scheduled as a dry run. No launch."""
    total = float(
        approval.get("amount_usd", context.get("proposed_spend_usd", 0) or 0)
    )
    content = {
        "objective": str(task.get("brief", "")),
        "total_proposed_spend_usd": total,
        "status": "approved_scheduled_dry_run",
        "text": (
            f"Campaign approved with a spend of {total:.2f} USD and marked "
            "as scheduled in this dry run plan. No ad platform was contacted "
            "and no campaign was launched."
        ),
    }
    art = _artifact(
        "campaign", "Approved campaign, scheduled (dry run)", task, content=content
    )
    return _make_result(
        "done",
        f"Campaign approved and scheduled (dry run) with {total:.2f} USD "
        "proposed spend. Nothing was launched.",
        [art],
        None,
        0.0,
        [],
    )
