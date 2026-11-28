"""LangGraph subgraph for the Content Creation department.

Linear shape shared by every department: lead_plan, execute, dept_report.
The model is captured at build time and passed to the step functions.
Publishing stays gated: the graph only drafts and raises the approval
request inside the result; the company graph owns the gate.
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


def build_content_graph(model=None):
    """Compile the Content Creation department subgraph."""

    def lead_plan(state):
        planned = dept.plan(state.get("task") or {}, state.get("context") or {})
        scratch = dict(state.get("scratch") or {})
        scratch["plan"] = planned
        return {"scratch": scratch}

    def execute_node(state):
        result = dept.execute(state.get("task") or {}, state.get("context") or {}, model)
        drafts = [a["summary"] for a in result["artifacts"].values()]
        return {"result": result, "drafts": drafts}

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
