"""Dry-run publishing.

This is the only publishing path in CompanyOS v1. Approved actions land
here after the approval gate, and instead of touching any network they are
appended as JSON lines to an outbox file. A human (or a future live
publisher behind the same interface) drains the outbox.

Idempotency: every publish carries an idempotency key derived upstream
from the task and action. A repeated key returns the original receipt and
writes no second line, so a graph resume or retry can never double-post.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path


class DryRunPublisher:
    """Records approved publishes to a JSONL outbox, exactly once per key."""

    def __init__(self, outbox_path: str | Path):
        self.outbox_path = Path(outbox_path).expanduser()
        self.outbox_path.parent.mkdir(parents=True, exist_ok=True)
        self._receipts: dict[str, dict] = {}
        if self.outbox_path.exists():
            for line in self.outbox_path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                record = json.loads(line)
                receipt = {k: v for k, v in record.items() if k != "content"}
                self._receipts[record["idempotency_key"]] = receipt

    def publish(self, channel: str, content: str, idempotency_key: str) -> dict:
        """Record a publish and return its receipt.

        A repeated idempotency key returns the original receipt unchanged
        and appends nothing.
        """
        if idempotency_key in self._receipts:
            return dict(self._receipts[idempotency_key])
        receipt = {
            "idempotency_key": idempotency_key,
            "channel": channel,
            "status": "dry_run_recorded",
            "recorded_at": datetime.now(timezone.utc).isoformat(),
            "outbox": str(self.outbox_path),
            "content_preview": content[:120],
        }
        with self.outbox_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps({**receipt, "content": content}) + "\n")
        self._receipts[idempotency_key] = receipt
        return dict(receipt)
