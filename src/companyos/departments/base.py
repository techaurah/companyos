"""Shared helpers for CompanyOS departments.

Every department returns a DeptResult dict with the same shape so the
company graph can treat all departments uniformly. These helpers build
those dicts and the Artifact dicts that travel with them.
"""

from __future__ import annotations

import uuid


def make_result(status="done", result_summary="", artifact_ids=None, artifacts=None,
                approval_request=None, cost_usd=0.0, failures=None):
    """Build a DeptResult dict with the contract keys."""
    return {
        "status": status,
        "result_summary": result_summary,
        "artifact_ids": list(artifact_ids) if artifact_ids else [],
        "artifacts": dict(artifacts) if artifacts else {},
        "approval_request": approval_request,
        "cost_usd": float(cost_usd),
        "failures": list(failures) if failures else [],
    }


def artifact(kind, summary, department, created_by_task, uri=None, content=None):
    """Build an Artifact dict with a fresh uuid id.

    ``content`` carries the artifact payload (brief text, plan text,
    figures) so it survives into company state; None when the artifact
    is a pure reference.
    """
    art_id = uuid.uuid4().hex
    return {
        "id": art_id,
        "kind": kind,
        "uri": uri if uri else "artifact://" + department + "/" + art_id,
        "summary": summary,
        "department": department,
        "created_by_task": created_by_task,
        "content": content,
    }


def draft(model, role, prompt):
    """Thin wrapper over the CompanyModel protocol.

    Returns an empty string when no model is available so deterministic
    fallbacks in the departments can take over.
    """
    if model is None:
        return ""
    return model.respond(role, prompt)


def estimate_cost(prompt, response):
    """Deterministic rough cost from word counts.

    (words in + words out) / 1000 * 0.01 USD, rounded to 4 decimals.
    This is an accounting placeholder, not a provider price quote.
    """
    words_in = len((prompt or "").split())
    words_out = len((response or "").split())
    return round((words_in + words_out) / 1000 * 0.01, 4)
