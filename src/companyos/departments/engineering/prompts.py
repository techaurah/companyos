"""Prompt builders for the engineering department."""


def feasibility_prompt(task, context):
    """Prompt for the CTO feasibility and approach note."""
    brief = str(task.get("brief", ""))
    return (
        "You are the CTO of a small business. Write a short feasibility and "
        "approach note for the engineering task below: whether it can be "
        "built with the current stack, the simplest sound approach, the main "
        "risks, and what a first working version includes. Keep it brief and "
        f"concrete. Task: {brief}"
    )
