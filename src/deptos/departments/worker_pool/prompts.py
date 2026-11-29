"""Prompt builders for the worker pool."""


def worker_prompt(task, context):
    """Prompt for one bounded general task."""
    brief = str(task.get("brief", ""))
    return (
        "You are a general worker in a small business. Complete the bounded "
        "task below and return only the finished output: a summary, a list, "
        "a draft, or tidied data, whichever the task asks for. Stay strictly "
        f"on the task. Task: {brief}"
    )


def worker_retry_prompt(task, keywords):
    """Tightened prompt used for the single retry after an off brief output."""
    brief = str(task.get("brief", ""))
    joined = ", ".join(keywords[:6])
    return (
        "Your previous attempt missed the task. Redo it now and stay on "
        f"brief. The output must clearly be about: {joined}. Return only "
        f"the finished output for this task: {brief}"
    )
