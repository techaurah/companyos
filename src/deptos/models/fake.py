"""FakeCompanyModel: a deterministic, offline CompanyModel.

Powers tests, the demo, and CI with no API keys and no network. Responses
are canned but role-aware: planning roles get a short plan that names the
departments mentioned in the prompt, drafting roles get a clean draft
paragraph, everything else gets a short professional summary. The model
records every call and a word-based token estimate so cost accounting can
be tested against it.
"""

from __future__ import annotations

DEPARTMENT_NAMES = (
    "advertising",
    "social",
    "content",
    "research",
    "finance",
    "engineering",
    "operations",
    "worker_pool",
)

PLANNING_ROLES = {"ceo", "cto", "cfo", "manager", "planner", "planning", "lead"}
DRAFTING_ROLES = {"writer", "copywriter", "content", "social", "ads", "drafting"}


class FakeCompanyModel:
    """Deterministic stand-in for a real chat model."""

    def __init__(self, tier: str = "worker") -> None:
        self.tier = tier
        self.calls: list[tuple[str, str]] = []
        self.tokens_used: int = 0

    @staticmethod
    def estimate_tokens(*texts: str) -> int:
        """Word-count token estimate, stable across runs."""
        return sum(len(text.split()) for text in texts)

    def respond(self, role: str, prompt: str) -> str:
        self.calls.append((role, prompt))
        text = self._render(role, prompt)
        self.tokens_used += self.estimate_tokens(prompt, text)
        return text

    def _render(self, role: str, prompt: str) -> str:
        lowered_role = role.lower()
        mentioned = [name for name in DEPARTMENT_NAMES if name in prompt.lower()]
        if lowered_role in PLANNING_ROLES or "plan" in lowered_role:
            targets = ", ".join(mentioned) if mentioned else "research, operations"
            return (
                "Plan for the mission: break the goal into owned tasks, route "
                f"them to {targets}, check the budget before any spend, and "
                "close with a summary of results and next steps."
            )
        if lowered_role in DRAFTING_ROLES or "draft" in lowered_role:
            topic = " ".join(prompt.split()[:6]) or "the brief"
            return (
                f"Draft: {topic}. This draft is ready for review: it states "
                "the offer plainly, gives the reader one clear next step, "
                "and stays inside the approved claims."
            )
        return (
            "Summary: the requested work is complete. The key points are "
            "recorded, open questions are listed, and the next action has "
            "an owner."
        )
