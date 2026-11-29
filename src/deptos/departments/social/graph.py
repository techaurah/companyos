"""LangGraph subgraph for the Social Media department.

Linear shape shared by every department: lead_plan, execute, dept_report.
The execute node drafts the variants once, passes them to the step
function, keeps the variant texts in drafts, and stores the content
calendar in scratch. Publishing stays gated at the company graph.
"""

from __future__ import annotations

from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from . import dept


class DeptState(TypedDict):
    task: dict
    context: dict
    drafts: list
    sources: list
    scratch: dict
    result: dict | None


def build_social_graph(model=None):
    """Compile the Social Media department subgraph."""

    def lead_plan(state):
        planned = dept.plan(state.get("task") or {}, state.get("context") or {})
        scratch = dict(state.get("scratch") or {})
        scratch["plan"] = planned
        return {"scratch": scratch}

    def execute_node(state):
        task = state.get("task") or {}
        context = state.get("context") or {}
        variants, cost = dept.draft_variants(task, context, model)
        result = dept.execute(task, context, model, variants=variants, variants_cost=cost)
        scratch = dict(state.get("scratch") or {})
        scratch["calendar"] = dept.build_calendar(variants)
        return {
            "result": result,
            "drafts": [v["text"] for v in variants],
            "scratch": scratch,
        }

    def dept_report(state):
        return {"result": dept.report(state.get("result") or {})}

    graph = StateGraph(DeptState)
    graph.add_node("lead_plan", lead_plan)
    graph.add_node("execute", execute_node)
    graph.add_node("dept_report", dept_report)
    graph.add_edge(START, "lead_plan")
    graph.add_edge("lead_plan", "execute")
    graph.add_edge("execute", "dept_report")
    graph.add_edge("dept_report", END)
    return graph.compile()
