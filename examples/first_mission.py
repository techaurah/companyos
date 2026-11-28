"""First mission: launch a lead follow-up service for clinics.

This is the worked example from the CompanyOS department blueprint, run
fully offline. The company graph runs on the deterministic FakeCompanyModel
with an in-memory checkpointer: Research builds an evidence pack, Finance
checks the budget, Content drafts the service page, and Social drafts a
launch post and stops at the approval gate. The script approves the post,
the mission completes, and a final report prints.

Run it from the repo root:

    .venv/bin/python examples/first_mission.py

If the real department package has not landed yet, the script falls back
to two clearly labelled demo departments so it always runs.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from langgraph.checkpoint.memory import InMemorySaver  # noqa: E402
from langgraph.types import Command  # noqa: E402

GOAL = "Launch a lead follow-up service for clinics"

TASKS = {
    "t-research": {
        "id": "t-research",
        "title": "Build the clinic evidence pack",
        "department": "research",
        "status": "queued",
        # Sample sources handed to the Research department through task
        # params; the department summarises only what these support.
        "params": {
            "sources": [
                {
                    "title": "Sample source: clinic enquiry handling survey",
                    "url": "https://example.invalid/clinic-enquiry-survey",
                    "snippet": (
                        "Sample data: front desks report that enquiries "
                        "arriving outside office hours often wait until the "
                        "next working day for a first reply."
                    ),
                },
                {
                    "title": "Sample source: competitor lead follow-up offer",
                    "url": "https://example.invalid/competitor-follow-up-offer",
                    "snippet": (
                        "Sample data: a competing service promises a first "
                        "response within one hour and a written follow-up "
                        "summary for the clinic owner."
                    ),
                },
            ],
        },
        "brief": (
            "Review competitor offers for clinic lead follow-up, collect common "
            "clinic enquiry problems and objections (privacy, setup effort, "
            "staff trust). No medical outcome claims."
        ),
    },
    "t-finance": {
        "id": "t-finance",
        "title": "Budget check for the launch",
        "department": "finance",
        "status": "queued",
        # Sample launch figures, carried in task params: the Finance
        # department computes its report from exactly these numbers.
        "params": {
            "budget": {
                "daily_cap_usd": 50.0,
                "monthly_cap_usd": 1000.0,
                "per_department_caps": {
                    "research": 100.0,
                    "content": 100.0,
                    "social": 100.0,
                    "advertising": 300.0,
                },
                "spent_today_usd": 20.5,
                "spent_month_usd": 20.5,
            },
            "ledger": [
                {"department": "research", "amount_usd": 12.5, "label": "evidence pack tooling"},
                {"department": "content", "amount_usd": 8.0, "label": "service page draft tooling"},
            ],
        },
        "brief": (
            "Check the launch against the budget: tools already owned first, "
            "no new subscription without CTO confirmation, no ad spend until "
            "lead handling is tested."
        ),
    },
    "t-content": {
        "id": "t-content",
        "title": "Draft the service page and FAQ",
        "department": "content",
        "status": "queued",
        "brief": (
            "Draft the service page leading with missed enquiries and slow "
            "follow-up. Approved claims only, clear enquiry form call to "
            "action, nothing that implies guaranteed bookings."
        ),
    },
    "t-social": {
        "id": "t-social",
        "title": "Publish the launch post",
        "department": "social",
        "status": "queued",
        # Marks this as a publish task, carried in task params so the
        # flag survives the trip through the company graph: the Social
        # department raises an approval request for it and publishes
        # nothing before approval.
        "params": {"publish": True},
        "brief": (
            "Draft the launch post explaining the problem in plain language "
            "and inviting clinic owners to ask questions, then publish it."
        ),
    },
}


def _load_model():
    try:
        from companyos.models.fake import FakeCompanyModel

        return FakeCompanyModel()
    except Exception:
        pass

    class _DemoModel:
        """Minimal stand-in with the CompanyModel shape."""

        def respond(self, role: str, prompt: str) -> str:
            return f"[{role}] Draft prepared for: {prompt[:80]}"

    return _DemoModel()


def _demo_departments() -> dict:
    """Clearly labelled demo departments, used only as a fallback."""

    def research(task, context, model):
        return {
            "status": "done",
            "result_summary": "DEMO research: evidence pack from offline sample sources.",
            "artifact_ids": [],
            "artifacts": {},
            "approval_request": None,
            "cost_usd": 0.0,
            "failures": [],
        }

    def finance(task, context, model):
        return {
            "status": "done",
            "result_summary": "DEMO finance: launch fits inside the existing budget caps.",
            "artifact_ids": [],
            "artifacts": {},
            "approval_request": None,
            "cost_usd": 0.0,
            "failures": [],
        }

    def content(task, context, model):
        draft = model.respond("content_lead", task.get("brief", ""))
        return {
            "status": "done",
            "result_summary": f"DEMO content: service page draft prepared. {draft}",
            "artifact_ids": [],
            "artifacts": {},
            "approval_request": None,
            "cost_usd": 0.0,
            "failures": [],
        }

    def social(task, context, model):
        return {
            "status": "awaiting_approval",
            "result_summary": "DEMO social: launch post drafted, waiting to publish.",
            "artifact_ids": [],
            "artifacts": {},
            "approval_request": {
                "id": "appr-demo-social",
                "task_id": task.get("id"),
                "department": "social",
                "action_type": "publish",
                "summary": "Publish the clinic launch post",
                "amount_usd": 0.0,
                "artifact_ids": [],
                "policy_reason": "Publishing always requires owner approval",
                "status": "pending",
            },
            "cost_usd": 0.0,
            "failures": [],
        }

    return {
        "research": research,
        "finance": finance,
        "content": content,
        "social": social,
    }


def _build_graph(model):
    from companyos.graph.company_graph import build_company_graph

    try:
        return build_company_graph(
            checkpointer=InMemorySaver(), model=model, departments=None
        )
    except Exception as exc:
        print(f"Real departments unavailable ({exc}); using demo departments.")
        return build_company_graph(
            checkpointer=InMemorySaver(),
            model=model,
            departments=_demo_departments(),
        )


def _field(record, name, default=None):
    if isinstance(record, dict):
        return record.get(name, default)
    return getattr(record, name, default)


def _paused(graph, config, result) -> bool:
    if isinstance(result, dict) and result.get("__interrupt__"):
        return True
    snapshot = graph.get_state(config)
    if getattr(snapshot, "next", None):
        return True
    values = getattr(snapshot, "values", {}) or {}
    return any(
        str(_field(task, "status", "")) == "awaiting_approval"
        for task in (values.get("tasks") or {}).values()
    )


def main() -> None:
    model = _load_model()
    graph = _build_graph(model)
    config = {"configurable": {"thread_id": "mission-first"}, "recursion_limit": 50}

    print(f"Mission: {GOAL}")
    print("Running the company graph offline (fake model, dry-run tools).\n")
    result = graph.invoke(
        {"messages": [("user", GOAL)], "tasks": TASKS}, config
    )

    if _paused(graph, config, result):
        print("Approval pause: the Social department drafted the launch post")
        print("and the publish action is waiting at the approval gate.")
        print("Owner decision: approved (demo).\n")
        graph.invoke(
            Command(resume={"decision": "approved", "note": "Approved in the demo."}),
            config,
        )

    snapshot = graph.get_state(config)
    values = getattr(snapshot, "values", {}) or {}
    print("Final report")
    print("============")
    for task in (values.get("tasks") or {}).values():
        print(
            f"- [{_field(task, 'department', '?')}] {_field(task, 'title', 'untitled')}: "
            f"{_field(task, 'status', '?')}"
        )
        summary = _field(task, "result_summary", "")
        if summary:
            print(f"    {summary}")
    approvals = values.get("approvals") or []
    if approvals:
        # The approvals channel is append-only history; show the latest
        # record per approval id.
        latest = {}
        for approval in approvals:
            latest[_field(approval, "id", id(approval))] = approval
        print("\nApprovals:")
        for approval in latest.values():
            print(
                f"- {_field(approval, 'action_type', 'action')}: "
                f"{_field(approval, 'status', '?')} "
                f"({_field(approval, 'summary', '')})"
            )
    print("\nMission complete. Nothing was published: v1 publishing is a dry-run outbox.")


if __name__ == "__main__":
    main()
