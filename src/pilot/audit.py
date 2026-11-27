"""Audit trail and live monitoring for Pilot.

Same receipt philosophy as StudyPilot v1: a JSONL trace appended as events
happen (never a summary written after the fact) plus a live status.json.
Pilot's trace additionally records every model call (backend + model +
token usage, never the API key), every verifier verdict with its
confidence, every escalation with its reason, and every fallback/budget
event -- the evidence a judge needs to check the safety claims.
"""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import config


def new_run_id() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")


class PilotAudit:
    """Append-only JSONL trace for one Pilot run, plus a live status file."""

    def __init__(self, run_id: str, dd: Path) -> None:
        self.run_id = run_id
        self.dd = dd
        self.started_at = time.monotonic()
        self.started_wall = datetime.now(timezone.utc).isoformat()
        self.actions = 0
        self.traces_dir = dd / "traces"
        self.traces_dir.mkdir(parents=True, exist_ok=True)
        self.path = self.traces_dir / f"pilot-{run_id}.jsonl"
        self.status_path = dd / "status.json"
        self._step = "starting"

    def _now(self) -> str:
        return datetime.now(timezone.utc).isoformat()

    def elapsed_seconds(self) -> float:
        return time.monotonic() - self.started_at

    def event(self, step: str, event: str, detail: dict[str, Any] | None = None) -> None:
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
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
        self.write_status()

    def action(self, step: str, event: str, detail: dict[str, Any] | None = None) -> None:
        self.actions += 1
        self.event(step, event, detail)

    def write_status(self, state: str = "running") -> None:
        status = {
            "run_id": self.run_id,
            "agent": "pilot",
            "state": state,
            "step": self._step,
            "started_at": self.started_wall,
            "updated_at": self._now(),
            "elapsed_s": round(self.elapsed_seconds(), 3),
            "actions_used": self.actions,
            "kill_switch_armed": True,
            "kill_switch_engaged": config.kill_switch_engaged(),
        }
        self.status_path.write_text(
            json.dumps(status, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    def finish(self, state: str, summary: dict[str, Any] | None = None) -> Path:
        self.event("finish", state, summary or {})
        self.write_status(state)
        return self.path
