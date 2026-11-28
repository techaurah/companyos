"""Prompt builders for the advertising department."""


def audience_prompt(task, context):
    """Prompt for a plain description of the campaign audience."""
    brief = str(task.get("brief", ""))
    return (
        "You are an advertising strategist for a small business. Describe "
        "the audience for the campaign below in two or three sentences: who "
        "they are, what problem they have, and where they can be reached. "
        f"Campaign brief: {brief}"
    )


def copy_prompt(task, context):
    """Prompt for exactly three ad copy variants, clearly separated."""
    brief = str(task.get("brief", ""))
    return (
        "You are an ads copywriter for a small business. Write exactly three "
        "short ad copy variants for the brief below. Start each variant with "
        "a line of the form VARIANT 1:, VARIANT 2:, VARIANT 3: so they can "
        "be separated reliably. Each variant takes a different angle, makes "
        f"no claim the brief does not support, and ends with one next step. "
        f"Brief: {brief}"
    )
