"""Scheduled company rhythm jobs.

LangGraph does not wake itself up. An external scheduler (system cron,
APScheduler, a queue beat) calls these pure functions over company state:
the daily standup digest, the weekly CFO report, the approval sweeper,
and the checkpoint pruning policy note.
"""

from companyos.scheduler.jobs import (
    JOBS,
    approval_sweeper,
    checkpoint_prune_note,
    daily_standup,
    weekly_cfo_report,
)

__all__ = [
    "JOBS",
    "approval_sweeper",
    "checkpoint_prune_note",
    "daily_standup",
    "weekly_cfo_report",
]
