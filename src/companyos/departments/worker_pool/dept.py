"""Worker pool for CompanyOS.

Runs one bounded general task at a time: summaries, lists, drafts, and
data tidying described in the brief. Every output passes a deterministic
self-check (non-empty and on brief, meaning it mentions at least one
keyword from the brief). A failed check earns exactly one retry with a
tightened prompt; a second failure returns status failed with a failure
record instead of handing back off brief work. The pool never contacts
anyone outside the business and performs no gated actions.
"""
from __future__ import annotations

import re
import uuid

from .prompts import worker_prompt, worker_retry_prompt

DEPARTMENT = "worker_pool"
STOPWORDS = {
    "the", "a", "an", "and", "or", "to", "of", "for", "into", "with",
    "please", "make", "create", "write", "produce", "that", "this",
}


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


def _keywords(brief):
    words = re.findall(r"[a-z0-9]+", str(brief).lower())
    return sorted({w for w in words if len(w) >= 4 and w not in STOPWORDS})


def _on_brief(output, keywords):
    if not output or not str(output).strip():
        return False
    if not keywords:
        return True
    low = str(output).lower()
    return any(k in low for k in keywords)


def plan(task, context, model):
    """Plan the worker task: one bounded output with a self-check."""
    steps = [
        "Produce the output described in the brief",
        "Self-check the output is non-empty and on brief (one retry allowed)",
    ]
    return {"steps": steps, "drafts": [f"Worker plan step: {s}" for s in steps]}


def execute(task, context, model, planned):
    """Do the task with the model, self-check, and retry once if off brief."""
    model = _model_or_echo(model)
    usage = {"words_in": 0, "words_out": 0}
    brief = str(task.get("brief", ""))
    keywords = _keywords(brief)

    output = _ask(model, "worker", worker_prompt(task, context), usage)
    attempts = 1
    ok = _on_brief(output, keywords)
    if not ok:
        output = _ask(model, "worker", worker_retry_prompt(task, keywords), usage)
        attempts = 2
        ok = _on_brief(output, keywords)

    return {
        "artifacts": [],
        "approval_request": None,
        "usage": usage,
        "sources": [],
        "output": output if ok else "",
        "ok": ok,
        "attempts": attempts,
        "keywords": keywords,
    }


def report(task, context, model, work):
    """Assemble the DeptResult, failing honestly when the check failed."""
    executed = work.get("execution", {})
    usage = executed.get("usage", {"words_in": 0, "words_out": 0})
    cost = _estimate_cost(usage["words_in"], usage["words_out"])
    if executed.get("ok"):
        art = _artifact(
            "doc",
            "Worker output for the task brief",
            task,
            content=executed.get("output", ""),
        )
        return _make_result(
            "done",
            f"Worker task complete after {executed.get('attempts', 1)} "
            "attempt(s); output passed the on brief self-check.",
            [art],
            None,
            cost,
            [],
        )
    failure = {
        "id": _new_id(),
        "department": DEPARTMENT,
        "task_id": str(task.get("id", "unknown")),
        "stage": "self_check",
        "message": (
            "Worker output stayed empty or off brief after one retry; "
            "no artifact was handed back."
        ),
        "retryable": True,
    }
    return _make_result(
        "failed",
        "Worker task failed: output stayed off brief after one retry.",
        [],
        None,
        cost,
        [failure],
    )


def run(task, context, model):
    """Compose plan, execute, report into one DeptResult."""
    planned = plan(task, context, model)
    executed = execute(task, context, model, planned)
    return report(task, context, model, {"plan": planned, "execution": executed})


def run_many(tasks, context, model):
    """Run a batch of bounded tasks, one DeptResult per task, in order."""
    return [run(task, context, model) for task in tasks]
