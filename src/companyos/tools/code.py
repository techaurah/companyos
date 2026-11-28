"""Code helpers for the Developer department.

Preparation only in v1: these helpers name branches and stub the test
runner. They never execute commands, never commit, and never push. Real
git and test execution plug in behind the same signatures later, always
behind the deploy approval gate.
"""

from __future__ import annotations

import re
from pathlib import Path

_INVALID_CHARS = re.compile(r"[^a-z0-9._-]+")


def make_branch_name(task_id: str) -> str:
    """Return the branch name for a task: "companyos/<task_id>".

    The task id is normalised to git-safe characters so any task id shape
    the company graph issues produces a valid branch name.
    """
    cleaned = _INVALID_CHARS.sub("-", str(task_id).strip().lower()).strip("-")
    return f"companyos/{cleaned or 'task'}"


def run_tests_stub(path: str | Path) -> dict:
    """Stub test runner. Performs no execution in v1.

    Returns a fixed, honestly labelled result so callers can wire the
    reporting path end to end before real execution is enabled.
    """
    return {
        "passed": True,
        "detail": "stub runner, no execution performed",
        "path": str(path),
    }
