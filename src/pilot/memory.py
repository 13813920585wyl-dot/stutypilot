"""Persistent memory: what Pilot remembers about the student across runs.

One JSON file in the data dir, four sections, all study-scoped (the
entrant's scope decision: one job, done completely):

- profile:      name, school, major -- stable facts.
- courses:      the student's subjects and where each one stands.
- preferences:  how he likes to study (block length, plan start time...).
- weak_spots:   topics he struggles with, so drills and plans weight them.

Memory is loaded into the system prompt at the start of every run and is
only ever changed through the memory_set tool -- which is a consequential
action, so the verifier pass and confidence gate apply to every write.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SECTIONS = ("profile", "courses", "preferences", "weak_spots")


class MemoryStore:
    def __init__(self, dd: Path) -> None:
        self.path = dd / "memory.json"
        self.dd = dd
        self.data: dict[str, dict[str, str]] = {s: {} for s in SECTIONS}
        if self.path.exists():
            try:
                raw = json.loads(self.path.read_text(encoding="utf-8"))
                for section in SECTIONS:
                    if isinstance(raw.get(section), dict):
                        self.data[section] = {
                            str(k): str(v) for k, v in raw[section].items()
                        }
            except (ValueError, OSError):
                pass  # corrupt memory must not kill the run; start empty

    def get(self, section: str, key: str) -> str | None:
        return self.data.get(section, {}).get(key)

    def set(self, section: str, key: str, value: str) -> str | None:
        """Set a value; returns the previous value (or None). Persists."""
        if section not in SECTIONS:
            raise ValueError(f"unknown memory section: {section}")
        old = self.data[section].get(key)
        self.data[section][key] = value
        self._save()
        return old

    def _save(self) -> None:
        self.dd.mkdir(parents=True, exist_ok=True)
        payload = dict(self.data)
        payload["updated_at"] = datetime.now(timezone.utc).isoformat()
        self.path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    def snapshot(self) -> dict[str, dict[str, str]]:
        return {s: dict(self.data[s]) for s in SECTIONS}

    def prompt_block(self) -> str:
        """Compact memory digest for the system prompt."""
        lines = []
        for section in SECTIONS:
            items = self.data[section]
            if items:
                body = "; ".join(f"{k} = {v}" for k, v in sorted(items.items()))
                lines.append(f"- {section}: {body}")
        return "\n".join(lines) if lines else "(nothing remembered yet)"
