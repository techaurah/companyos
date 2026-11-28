"""LangGraph wiring for the engineering department.

Linear graph: lead_plan, execute, dept_report over DeptState. The nodes are
thin adapters over the step functions in dept.py so the graph and the plain
run() callable can never drift apart.
"""
from __future__ import annotations

from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from . import dept


class DeptState(TypedDict, total=False):
    task: dict
    context: dict
    drafts: list
    sources: list
    scratch: dict
    result: dict


def build_engineering_graph(model=None):
    """Build and compile the engineering department graph."""

    def lead_plan(state):
        info = dept.plan(state["task"], state.get("context", {}), model)
        scratch = dict(state.get("scratch", {}))
        scratch["plan"] = info
        return {"drafts": info.get("drafts", []), "scratch": scratch}

    def execute_node(state):
        scratch = dict(state.get("scratch", {}))
        out = dept.execute(
            state["task"], state.get("context", {}), model, scratch.get("plan", {})
        )
        scratch["execution"] = out
        return {"scratch": scratch, "sources": out.get("sources", [])}

    def dept_report(state):
        result = dept.report(
            state["task"], state.get("context", {}), model, state.get("scratch", {})
        )
        return {"result": result}

    graph = StateGraph(DeptState)
    graph.add_node("lead_plan", lead_plan)
    graph.add_node("execute", execute_node)
    graph.add_node("dept_report", dept_report)
    graph.add_edge(START, "lead_plan")
    graph.add_edge("lead_plan", "execute")
    graph.add_edge("execute", "dept_report")
    graph.add_edge("dept_report", END)
    return graph.compile()
