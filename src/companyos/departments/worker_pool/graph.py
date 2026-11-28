"""LangGraph wiring for the worker pool.

Two graphs:
- build_worker_pool_graph: the standard linear department graph
  (lead_plan, execute, dept_report) over DeptState.
- build_worker_pool_fanout_graph: a batch graph that fans a list of tasks
  out with Send, runs the worker pool run() on each in parallel, and
  collects one DeptResult per task.
"""
from __future__ import annotations

import operator
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import Send

from . import dept


class DeptState(TypedDict, total=False):
    task: dict
    context: dict
    drafts: list
    sources: list
    scratch: dict
    result: dict


class WorkerBatchState(TypedDict, total=False):
    tasks: list
    context: dict
    task: dict
    results: Annotated[list, operator.add]


def build_worker_pool_graph(model=None):
    """Build and compile the linear worker pool department graph."""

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


def build_worker_pool_fanout_graph(model=None):
    """Build and compile the batch fan-out graph using Send over tasks."""

    def fan_out(state):
        context = state.get("context", {})
        return [
            Send("run_one", {"task": task, "context": context, "results": []})
            for task in state.get("tasks", [])
        ]

    def run_one(state):
        result = dept.run(state["task"], state.get("context", {}), model)
        return {"results": [result]}

    def collect(state):
        return {}

    graph = StateGraph(WorkerBatchState)
    graph.add_node("run_one", run_one)
    graph.add_node("collect", collect)
    graph.add_conditional_edges(START, fan_out, ["run_one"])
    graph.add_edge("run_one", "collect")
    graph.add_edge("collect", END)
    return graph.compile()
