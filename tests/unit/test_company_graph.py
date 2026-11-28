"""Integration-style unit tests for the company graph.

Runs a full mission offline with fake departments and the fake model:
one plain department, one gated department whose result asks for
approval. The run must interrupt at the gate, resume on the owner's
decision, execute the approved action, and close with accounting.
"""

from langchain_core.messages import HumanMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from companyos.graph import build_company_graph
from companyos.models import FakeCompanyModel
from companyos.state import BudgetState, CompanyProfile, Task


def _research_run(task, context, model):
    text = model.respond("research", f"Research for task: {task['title']}")
    return {
        "status": "done",
        "result_summary": text,
        "artifact_ids": [],
        "artifacts": {},
        "approval_request": None,
        "cost_usd": 1.50,
        "failures": [],
    }


def _social_run(task, context, model):
    draft = model.respond("writer", f"Draft a post about: {task['title']}")
    return {
        "status": "done",
        "result_summary": draft,
        "artifact_ids": [],
        "artifacts": {},
        "approval_request": {
            "action_type": "publish",
            "summary": "Publish the launch post",
            "amount_usd": 0.0,
        },
        "cost_usd": 0.50,
        "failures": [],
    }


def _social_execute_approved(task, approval, context, model):
    return {
        "status": "done",
        "result_summary": "Published the launch post.",
        "artifact_ids": [],
        "artifacts": {},
        "approval_request": None,
        "cost_usd": 0.25,
        "failures": [],
    }


def _departments():
    return {
        "research": _research_run,
        "social": {"run": _social_run, "execute_approved": _social_execute_approved},
    }


def _mission_input():
    return {
        "company_id": "test-co",
        "company_profile": CompanyProfile(name="Test Co", industry="clinics"),
        "messages": [HumanMessage(content="Launch the new follow-up service")],
        "tasks": {
            "t-research": Task(
                id="t-research",
                title="Research competitor pricing",
                department="research",
            ),
            "t-social": Task(
                id="t-social",
                title="Publish the launch post",
                department="social",
            ),
        },
        "budget": BudgetState(),
    }


def test_mission_without_gated_actions_completes():
    graph = build_company_graph(
        checkpointer=InMemorySaver(),
        model=FakeCompanyModel(),
        departments={"research": _research_run},
    )
    config = {"configurable": {"thread_id": "plain-1"}, "recursion_limit": 50}
    inputs = _mission_input()
    inputs["tasks"] = {"t-research": inputs["tasks"]["t-research"]}
    result = graph.invoke(inputs, config)
    assert "__interrupt__" not in result
    state = graph.get_state(config).values
    assert state["tasks"]["t-research"].status == "done"
    assert state["cost_ledger"], "cost ledger should record the run"
    assert state["budget"].spent_today_usd == 1.50
    assert len(state["mission_history"]) == 1
    assert state["active_mission"].status == "done"


def test_mission_interrupts_for_approval_and_resumes_to_done():
    graph = build_company_graph(
        checkpointer=InMemorySaver(),
        model=FakeCompanyModel(),
        departments=_departments(),
    )
    config = {"configurable": {"thread_id": "gated-1"}, "recursion_limit": 50}
    result = graph.invoke(_mission_input(), config)

    assert "__interrupt__" in result, "run should pause at the approval gate"
    card = result["__interrupt__"][0].value
    assert card["action_type"] == "publish"
    assert card["department"] == "social"
    assert card["summary"] == "Publish the launch post"

    paused = graph.get_state(config).values
    assert paused["tasks"]["t-social"].status == "awaiting_approval"
    assert paused["tasks"]["t-research"].status == "done"

    resumed = graph.invoke(
        Command(resume={"decision": "approved", "decided_by": "owner"}), config
    )
    assert "__interrupt__" not in resumed

    state = graph.get_state(config).values
    assert state["tasks"]["t-social"].status == "done"
    assert state["tasks"]["t-social"].result_summary == "Published the launch post."
    assert state["tasks"]["t-research"].status == "done"

    events = [event.event for event in state["audit_log"]]
    assert "approval_approved" in events
    assert "approval_executed" in events

    assert state["cost_ledger"], "cost ledger should record department runs"
    # 1.50 research + 0.50 social draft + 0.25 approved publish.
    assert state["budget"].spent_today_usd == 2.25
    assert state["budget"].tokens_today > 0
    assert len(state["mission_history"]) == 1


def test_rejected_approval_leaves_task_not_done():
    graph = build_company_graph(
        checkpointer=InMemorySaver(),
        model=FakeCompanyModel(),
        departments=_departments(),
    )
    config = {"configurable": {"thread_id": "gated-2"}, "recursion_limit": 50}
    graph.invoke(_mission_input(), config)
    graph.invoke(
        Command(resume={"decision": "rejected", "decided_by": "owner"}), config
    )
    state = graph.get_state(config).values
    assert state["tasks"]["t-social"].status == "awaiting_approval"
    events = [event.event for event in state["audit_log"]]
    assert "approval_rejected" in events
    assert "approval_executed" not in events


def test_unassigned_tasks_are_routed_by_ceo_plan():
    graph = build_company_graph(
        checkpointer=InMemorySaver(),
        model=FakeCompanyModel(),
        departments={"research": _research_run},
    )
    config = {"configurable": {"thread_id": "routing-1"}, "recursion_limit": 50}
    inputs = _mission_input()
    inputs["tasks"] = {
        "t-auto": Task(id="t-auto", title="Research the market size", department="")
    }
    graph.invoke(inputs, config)
    state = graph.get_state(config).values
    assert state["tasks"]["t-auto"].department == "research"
    assert state["tasks"]["t-auto"].status == "done"
