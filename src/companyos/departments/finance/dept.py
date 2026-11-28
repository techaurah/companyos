"""Finance department (CFO) for CompanyOS.

Deterministic budget accounting over the budget and ledger supplied in the
context, an optional invoice chase draft, and gated payment preparation.
Finance never pays anything itself: a payment found in the context becomes
an approval_request, and execute_approved only prepares the payment as a
dry run with no external calls. Every number in the report is computed
from the inputs; nothing is estimated or invented.
"""
from __future__ import annotations

import uuid

from .prompts import invoice_chase_prompt

DEPARTMENT = "finance"
DEFAULT_DAILY_CAP_USD = 50.0
DEFAULT_MONTHLY_CAP_USD = 1000.0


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


def _money(value):
    return round(float(value), 2)


def plan(task, context, model):
    """Plan the finance work for this task. Pure inspection, no side effects."""
    brief = str(task.get("brief", ""))
    steps = [
        "Read the budget and ledger from the context",
        "Compute per department spend and utilisation from the ledger",
    ]
    if "invoice" in brief.lower():
        steps.append("Draft an invoice chase message for owner review")
    payment = context.get("payment")
    if isinstance(payment, dict) and payment.get("amount_usd") is not None:
        steps.append("Request owner approval for the pending payment (never pay directly)")
    return {"steps": steps, "drafts": [f"Finance plan step: {s}" for s in steps]}


def execute(task, context, model, planned):
    """Run the finance work: accounting report, optional chase draft, gating."""
    model = _model_or_echo(model)
    usage = {"words_in": 0, "words_out": 0}
    artifacts = []

    budget = context.get("budget") or {}
    daily_cap = float(budget.get("daily_cap_usd", DEFAULT_DAILY_CAP_USD))
    monthly_cap = float(budget.get("monthly_cap_usd", DEFAULT_MONTHLY_CAP_USD))
    caps = budget.get("per_department_caps") or {}
    spent_today = float(budget.get("spent_today_usd", 0.0))
    spent_month = float(budget.get("spent_month_usd", 0.0))
    ledger = context.get("ledger") or []

    totals = {}
    for entry in ledger:
        name = str(entry.get("department", "unknown"))
        totals[name] = totals.get(name, 0.0) + float(entry.get("amount_usd", 0.0))
    for name in caps:
        totals.setdefault(name, 0.0)

    per_department = {}
    for name in sorted(totals):
        spent = _money(totals[name])
        cap = caps.get(name)
        utilisation = None
        if cap:
            utilisation = round(spent / float(cap) * 100, 2)
        per_department[name] = {
            "spent_usd": spent,
            "cap_usd": float(cap) if cap is not None else None,
            "utilisation_pct": utilisation,
        }

    ledger_total = _money(sum(totals.values()))
    daily_utilisation = round(spent_today / daily_cap * 100, 2) if daily_cap else None
    monthly_utilisation = round(spent_month / monthly_cap * 100, 2) if monthly_cap else None

    cash = context.get("cash_usd")
    burn = context.get("monthly_burn_usd")
    if cash is not None and burn:
        runway = {
            "cash_usd": float(cash),
            "monthly_burn_usd": float(burn),
            "runway_months": round(float(cash) / float(burn), 2),
        }
        runway_note = (
            f"Runway: {runway['runway_months']} months at the current monthly burn."
        )
    else:
        runway = None
        runway_note = "Cash data was not provided, so runway cannot be computed."

    lines = [
        "Finance report",
        f"Daily spend {spent_today:.2f} of {daily_cap:.2f} USD cap ({daily_utilisation}%).",
        f"Month spend {spent_month:.2f} of {monthly_cap:.2f} USD cap ({monthly_utilisation}%).",
        "Per department:",
    ]
    for name, row in per_department.items():
        if row["cap_usd"] is not None:
            lines.append(
                f"- {name}: {row['spent_usd']:.2f} of {row['cap_usd']:.2f} USD "
                f"({row['utilisation_pct']}%)"
            )
        else:
            lines.append(f"- {name}: {row['spent_usd']:.2f} USD (no cap set)")
    lines.append(runway_note)

    figures = {
        "per_department": per_department,
        "ledger_total_usd": ledger_total,
        "spent_today_usd": spent_today,
        "daily_cap_usd": daily_cap,
        "daily_utilisation_pct": daily_utilisation,
        "spent_month_usd": spent_month,
        "monthly_cap_usd": monthly_cap,
        "monthly_utilisation_pct": monthly_utilisation,
        "runway": runway,
        "runway_note": runway_note,
        "text": "\n".join(lines),
    }
    report_artifact = _artifact(
        "report", "Budget versus actuals finance report", task, content=figures
    )
    artifacts.append(report_artifact)

    brief = str(task.get("brief", ""))
    if "invoice" in brief.lower():
        chase = _ask(model, "cfo", invoice_chase_prompt(task, context), usage)
        artifacts.append(
            _artifact("doc", "Invoice chase draft for owner review", task, content=chase)
        )

    approval_request = None
    payment = context.get("payment")
    if isinstance(payment, dict) and payment.get("amount_usd") is not None:
        amount = float(payment["amount_usd"])
        label = payment.get("label") or payment.get("payee") or "payment"
        approval_request = {
            "action_type": "spend",
            "summary": (
                f"Approve payment of {amount:.2f} USD for {label}. "
                "Finance has not paid anything."
            ),
            "amount_usd": amount,
            "artifact_ids": [report_artifact["id"]],
        }

    return {
        "artifacts": artifacts,
        "approval_request": approval_request,
        "usage": usage,
        "sources": [],
        "figures": figures,
    }


def report(task, context, model, work):
    """Assemble the DeptResult from the plan and execution work dicts."""
    executed = work.get("execution", {})
    usage = executed.get("usage", {"words_in": 0, "words_out": 0})
    figures = executed.get("figures", {})
    per_department = figures.get("per_department", {})
    summary = (
        f"Finance report complete. Month spend {figures.get('spent_month_usd', 0.0):.2f} "
        f"of {figures.get('monthly_cap_usd', 0.0):.2f} USD cap "
        f"({figures.get('monthly_utilisation_pct')}%). Ledger total "
        f"{figures.get('ledger_total_usd', 0.0):.2f} USD across "
        f"{len(per_department)} departments."
    )
    if executed.get("approval_request"):
        summary += " A payment is awaiting owner approval; nothing has been paid."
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
    """Prepare an approved payment as a dry run. No external payment is made."""
    payment = context.get("payment") or {}
    amount = float(approval.get("amount_usd", payment.get("amount_usd", 0.0)))
    label = payment.get("label") or payment.get("payee") or "payment"
    content = {
        "payment": {
            "amount_usd": amount,
            "label": label,
            "status": "prepared_dry_run",
        },
        "text": (
            f"Approved payment of {amount:.2f} USD for {label} has been prepared "
            "as a dry run. No external payment was made."
        ),
    }
    art = _artifact(
        "report", "Approved payment preparation (dry run)", task, content=content
    )
    return _make_result(
        "done",
        f"Approved payment of {amount:.2f} USD prepared (dry run). "
        "No external payment was made.",
        [art],
        None,
        0.0,
        [],
    )
