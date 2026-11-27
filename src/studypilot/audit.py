"""Audit trail and live monitoring.

Every run writes a JSONL trace (one event per line) plus a live status.json
that a human can watch while the agent works. The trace is the receipt:
what the agent saw, what it decided, which tools it called, what came back.
Nothing here is a summary written after the fact -- events are appended as
they happen, including failures, quarantines and stops.
"""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import config


def new_run_id() -> str:
    # Microseconds included: two runs in the same second must not share a trace file.
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")


class AuditLog:
    """Append-only JSONL trace for one run, plus a live status file."""

    def __init__(self, run_id: str) -> None:
        self.run_id = run_id
        self.started_at = time.monotonic()
        self.started_wall = datetime.now(timezone.utc).isoformat()
        self.actions = 0
        self.path = config.TRACES_DIR / f"run-{run_id}.jsonl"
        config.TRACES_DIR.mkdir(parents=True, exist_ok=True)
        self._events: list[dict[str, Any]] = []
        self._step = "starting"

    def _now(self) -> str:
        return datetime.now(timezone.utc).isoformat()

    def elapsed_seconds(self) -> float:
        return time.monotonic() - self.started_at

    def event(self, step: str, event: str, detail: dict[str, Any] | None = None) -> None:
        """Record one event. `actions` counts tool-like steps the agent took."""
        self._step = step
        record = {
            "ts": self._now(),
            "run_id": self.run_id,
            "elapsed_s": round(self.elapsed_seconds(), 3),
            "step": step,
            "event": event,
            "actions_so_far": self.actions,
            "detail": detail or {},
        }
        self._events.append(record)
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
        self.write_status()

    def action(self, step: str, event: str, detail: dict[str, Any] | None = None) -> None:
        """Record one action the agent performed (counts against the limit)."""
        self.actions += 1
        self.event(step, event, detail)

    def write_status(self, state: str = "running") -> None:
        """Live monitoring view: current step, actions used, cost so far.

        Cost is always 0.00 in the default offline mode: the agent spends no
        money unless an optional LLM key is configured, and even then the
        spend is reported by the LLM module.
        """
        status = {
            "run_id": self.run_id,
            "state": state,
            "step": self._step,
            "started_at": self.started_wall,
            "updated_at": self._now(),
            "elapsed_s": round(self.elapsed_seconds(), 3),
            "actions_used": self.actions,
            "cost_usd": 0.0,
            "kill_switch_armed": True,
            "kill_switch_engaged": config.kill_switch_engaged(),
        }
        config.STATUS_FILE.write_text(
            json.dumps(status, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    def finish(self, state: str, summary: dict[str, Any] | None = None) -> Path:
        self.event("finish", state, summary or {})
        self.write_status(state)
        return self.path
