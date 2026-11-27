"""Task store: load study tasks from JSON, quarantine the bad rows.

A broken or hostile row never crashes the run: it is logged, quarantined,
and the run continues with the clean tasks. The plan therefore always
reflects exactly the tasks the guard passed -- nothing more.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

from . import guard


def load_tasks(path: Path) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Return (clean_tasks, quarantined).

    Each quarantined entry keeps the original row plus the guard findings,
    so the audit log can show exactly why it was excluded.
    """
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError(f"{path}: expected a JSON list of tasks")
    clean: list[dict[str, Any]] = []
    quarantined: list[dict[str, Any]] = []
    for row in raw:
        if not isinstance(row, dict):
            quarantined.append({"row": row, "findings": ["row is not an object"]})
            continue
        ok, findings = guard.validate_task(row)
        if ok:
            clean.append(row)
        else:
            quarantined.append({"row": row, "findings": findings})
    return clean, quarantined


def parse_deadline(value: str) -> date | None:
    """Parse YYYY-MM-DD; None when the value is not a real date."""
    try:
        year, month, day = (int(part) for part in value.split("-"))
        return date(year, month, day)
    except (ValueError, AttributeError):
        return None
