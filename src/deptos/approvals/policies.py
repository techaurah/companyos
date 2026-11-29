"""The approval policy table.

Deterministic and total: every action type gets a decision. Actions that
touch the outside world or commit the company always stop for the owner.
Small spends are automatic up to a fixed limit. Unknown action types
default to approval, never to silent permission.
"""

from __future__ import annotations

ALWAYS_APPROVAL = frozenset({"publish", "send_external", "deploy", "pricing"})
AUTONOMOUS = frozenset({"draft", "research", "internal_report"})
SPEND_AUTO_LIMIT_USD = 25.0


def requires_approval(
    action_type: str, amount_usd: float | None = None
) -> tuple[bool, str]:
    """Return (needs_owner_approval, reason) for an action."""
    action = (action_type or "").strip().lower()
    if action in ALWAYS_APPROVAL:
        return True, f"{action} always needs owner approval"
    if action == "spend":
        if amount_usd is None:
            return True, "spend with an unknown amount needs owner approval"
        if amount_usd > SPEND_AUTO_LIMIT_USD:
            return (
                True,
                f"spend of {amount_usd:.2f} USD is above the "
                f"{SPEND_AUTO_LIMIT_USD:.0f} USD automatic limit",
            )
        return (
            False,
            f"spend of {amount_usd:.2f} USD is at or below the "
            f"{SPEND_AUTO_LIMIT_USD:.0f} USD automatic limit",
        )
    if action in AUTONOMOUS:
        return False, f"{action} is autonomous and needs no approval"
    return True, f"unknown action type {action!r} defaults to owner approval"
