"""Prompt builders for the finance department."""


def invoice_chase_prompt(task, context):
    """Prompt for a polite invoice chase draft, written by the CFO role."""
    brief = str(task.get("brief", ""))
    return (
        "You are the CFO of a small business. Draft a short, polite invoice "
        "chase message for the situation below. Stay friendly, be clear about "
        "the amount and the due date if they are mentioned, and end with a "
        "clear ask to pay or to reply. Do not invent amounts or dates that "
        f"are not in the situation. Situation: {brief}"
    )
