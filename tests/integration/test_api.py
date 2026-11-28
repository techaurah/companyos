"""Integration test for the FastAPI surface.

The app is built with an injected fake graph exposing invoke and
get_state, so this test never depends on the real company graph. The fake
pauses every mission on one publish approval, then completes the task
when the decision resumes it.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from fastapi.testclient import TestClient
from langgraph.types import Command

from companyos.api.app import create_app


class _Interrupt:
    def __init__(self, value):
        self.value = value


class _SnapshotTask:
    def __init__(self, interrupts):
        self.interrupts = interrupts


class _Snapshot:
    def __init__(self, values, next_steps, tasks):
        self.values = values
        self.next = next_steps
        self.tasks = tasks


class FakeGraph:
    """Minimal graph double honouring the invoke and get_state contract."""

    def __init__(self):
        self.values = {"tasks": {}, "approvals": [], "messages": []}
        self.pending = None

    def invoke(self, payload, config=None):
        if isinstance(payload, Command):
            resume = payload.resume or {}
            if self.pending is not None:
                decision = str(resume.get("decision", "approved"))
                self.pending["status"] = (
                    "approved" if decision == "approved" else decision
                )
                task = self.values["tasks"].get(self.pending["task_id"])
                if task is not None:
                    task["status"] = "done"
                    task["result_summary"] = "Published after owner approval."
                self.pending = None
            return dict(self.values)
        for task_id, task in (payload.get("tasks") or {}).items():
            record = dict(task)
            record.setdefault("id", task_id)
            record.setdefault("status", "queued")
            self.values["tasks"][task_id] = record
        first = next(iter(payload.get("tasks") or {}), None)
        if first is not None:
            approval = {
                "id": "appr-1",
                "task_id": first,
                "department": self.values["tasks"][first].get("department", "social"),
                "action_type": "publish",
                "summary": "Publish the launch post",
                "amount_usd": 0.0,
                "policy_reason": "Publishing requires owner approval",
                "status": "pending",
            }
            self.pending = approval
            self.values["approvals"] = [approval]
            self.values["tasks"][first]["status"] = "awaiting_approval"
        return dict(self.values)

    def get_state(self, config=None):
        tasks = []
        if self.pending is not None:
            tasks = [_SnapshotTask([_Interrupt(self.pending)])]
        next_steps = ("approval_gate",) if self.pending is not None else ()
        return _Snapshot(self.values, next_steps, tasks)


def _client() -> TestClient:
    return TestClient(create_app(graph=FakeGraph()))


def test_mission_approval_flow_over_http():
    client = _client()
    assert client.get("/health").json()["status"] == "ok"

    started = client.post(
        "/missions",
        json={
            "goal": "Launch a lead follow-up service for clinics",
            "tasks": {
                "t-social": {
                    "id": "t-social",
                    "title": "Publish the launch post",
                    "department": "social",
                    "status": "queued",
                    "brief": "Draft and publish the launch post.",
                }
            },
        },
    )
    assert started.status_code == 200
    body = started.json()
    thread_id = body["thread_id"]
    assert body["status"] == "awaiting_approval"
    assert [a["id"] for a in body["pending_approvals"]] == ["appr-1"]

    inbox = client.get("/approvals", params={"thread_id": thread_id})
    assert inbox.status_code == 200
    assert [a["id"] for a in inbox.json()["pending_approvals"]] == ["appr-1"]

    state = client.get(f"/threads/{thread_id}/state")
    assert state.status_code == 200
    assert state.json()["state"]["tasks"]["t-social"]["status"] == "awaiting_approval"

    decided = client.post(
        "/approvals/appr-1/decision",
        json={"thread_id": thread_id, "decision": "approved", "note": "Go ahead."},
    )
    assert decided.status_code == 200
    assert decided.json()["status"] == "completed"
    assert decided.json()["pending_approvals"] == []

    inbox_after = client.get("/approvals", params={"thread_id": thread_id})
    assert inbox_after.json()["pending_approvals"] == []

    final_state = client.get(f"/threads/{thread_id}/state")
    assert final_state.json()["state"]["tasks"]["t-social"]["status"] == "done"
