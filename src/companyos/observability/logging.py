"""Structured JSON logging.

One JSON object per line on the "companyos" logger: time, level, logger,
message, plus node, department, role, thread_id, and task_id whenever the
emitting code supplies them as log extras. Always on, no infrastructure
needed, and safe to call repeatedly (setup is idempotent).
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

_EXTRA_FIELDS = ("node", "department", "role", "thread_id", "task_id", "event")


class JsonLinesFormatter(logging.Formatter):
    """Format log records as single-line JSON objects."""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "time": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for field in _EXTRA_FIELDS:
            value = getattr(record, field, None)
            if value is not None:
                payload[field] = value
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def setup_logging(level: int = logging.INFO) -> logging.Logger:
    """Configure the "companyos" logger with a JSON-lines handler.

    Idempotent: repeat calls return the existing logger without stacking
    handlers.
    """
    logger = logging.getLogger("companyos")
    logger.setLevel(level)
    for handler in logger.handlers:
        if getattr(handler, "_companyos_json", False):
            return logger
    handler = logging.StreamHandler()
    handler.setFormatter(JsonLinesFormatter())
    handler._companyos_json = True  # type: ignore[attr-defined]
    logger.addHandler(handler)
    logger.propagate = False
    return logger
