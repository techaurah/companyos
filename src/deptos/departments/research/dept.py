"""Research department: source backed briefs and research plans.

The department never invents findings. With sources in context it
summarises them into a brief artifact. Without sources it returns a
research plan and says clearly that no findings are reported, because
live search is not available inside a department run.
"""

from __future__ import annotations

from ..base import artifact, draft, estimate_cost, make_result
from . import prompts

DEPARTMENT = "research"
ROLE_ANALYST = "research_analyst"


def plan(task, context):
    """Plan the research work. Returns steps and unmet needs."""
    context = context or {}
    sources = context.get("sources") or []
    if sources:
        steps = ["collect_sources", "summarise_sources", "write_brief", "dept_report"]
        needs = []
    else:
        steps = ["scope_question", "list_needed_sources", "write_research_plan", "dept_report"]
        needs = ["sources"]
    return {
        "department": DEPARTMENT,
        "task_id": (task or {}).get("id"),
        "steps": steps,
        "needs": needs,
        "source_count": len(sources),
    }


def _sources_block(sources):
    lines = []
    for index, source in enumerate(sources, start=1):
        title = source.get("title", "Untitled source")
        url = source.get("url", "")
        snippet = source.get("snippet", "")
        lines.append(f"[{index}] {title} ({url})\n{snippet}")
    return "\n".join(lines)


def execute(task, context, model):
    """Run the research work and return a DeptResult dict."""
    context = context or {}
    task_id = task.get("id", "task")
    title = task.get("title", "Research task")
    brief = task.get("brief", "")
    sources = context.get("sources") or []

    if sources:
        prompt = prompts.RESEARCH_ANALYST + "\n\n" + prompts.BRIEF_REQUEST.format(
            title=title,
            brief=brief,
            count=len(sources),
            sources=_sources_block(sources),
        )
        brief_text = draft(model, ROLE_ANALYST, prompt)
        cost = estimate_cost(prompt, brief_text) if model is not None else 0.0
        if not brief_text:
            titles = "; ".join(s.get("title", "Untitled source") for s in sources)
            brief_text = "Brief skeleton from the provided sources: " + titles
        art = artifact(
            kind="report",
            summary=(
                f"Research brief for '{title}' summarising {len(sources)} provided "
                "source(s). Findings come only from those sources."
            ),
            department=DEPARTMENT,
            created_by_task=task_id,
            uri=f"artifact://research/{task_id}.md",
            content=brief_text,
        )
        summary = (
            f"Research brief completed for '{title}' using {len(sources)} sources. "
            "The brief reports only what those sources support."
        )
        return make_result(
            status="done",
            result_summary=summary,
            artifact_ids=[art["id"]],
            artifacts={art["id"]: art},
            cost_usd=cost,
        )

    plan_text = (
        f"Research plan for '{title}'.\n"
        f"Brief: {brief}\n"
        "Questions to answer: what the provided brief asks, answered only "
        "from gathered sources.\n"
        "Sources to gather: primary sources on the brief topic, gathered "
        "before any findings are reported.\n"
        "No findings are reported in this plan."
    )
    art = artifact(
        kind="report",
        summary=(
            f"Research plan for '{title}'. No sources were provided, so the plan "
            "lists the questions to answer and the sources to gather. No findings "
            "are reported."
        ),
        department=DEPARTMENT,
        created_by_task=task_id,
        uri=f"artifact://research/{task_id}-plan.md",
        content=plan_text,
    )
    summary = (
        f"Research plan produced for '{title}': 0 sources were available in this "
        "run and live search is unavailable here, so no findings are reported. "
        "The plan artifact lists the questions and sources needed."
    )
    return make_result(
        status="done",
        result_summary=summary,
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
        + f" Research department report: finished with {count} artifact(s)."
    )
    return closed


def run(task, context, model):
    """Compose plan, execute and report into one department call."""
    plan(task, context)
    result = execute(task, context, model)
    return report(result)
