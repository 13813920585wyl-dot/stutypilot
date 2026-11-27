"""Daily planner: turn tasks + deadlines into one timed study day.

Deterministic and explainable: no model call is needed to decide what to
study. Ordering is by urgency (overdue first, then nearest deadline), and
the day is packed into sessions with short breaks until the daily budget
is used up. Anything that does not fit is deferred, listed, and logged --
never silently dropped.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

BREAK_MINUTES = 10


def urgency(task: dict[str, Any], today: date) -> tuple[int, int]:
    """Sort key: (days until deadline, -minutes). Overdue sorts first."""
    from .tasks import parse_deadline

    deadline = parse_deadline(task["deadline"])
    days = (deadline - today).days if deadline else 9999
    return (days, -int(task["minutes"]))


def build_plan(
    tasks: list[dict[str, Any]], today: date, budget_minutes: int
) -> dict[str, Any]:
    """Build today's plan. Returns sessions, deferred tasks, and totals."""
    ordered = sorted(tasks, key=lambda t: urgency(t, today))
    sessions: list[dict[str, Any]] = []
    deferred: list[dict[str, Any]] = []
    used = 0
    clock = 8 * 60  # study day starts 08:00

    def fmt(minutes: int) -> str:
        return f"{minutes // 60:02d}:{minutes % 60:02d}"

    for task in ordered:
        need = int(task["minutes"])
        if used + need > budget_minutes:
            deferred.append(task)
            continue
        start = clock
        end = clock + need
        sessions.append(
            {
                "task_id": task["id"],
                "subject": task["subject"],
                "title": task["title"],
                "deadline": task["deadline"],
                "start": fmt(start),
                "end": fmt(end),
                "minutes": need,
                "status": "overdue" if urgency(task, today)[0] < 0 else "scheduled",
            }
        )
        used += need
        clock = end + BREAK_MINUTES

    return {
        "date": today.isoformat(),
        "budget_minutes": budget_minutes,
        "planned_minutes": used,
        "sessions": sessions,
        "deferred": [
            {"task_id": t["id"], "subject": t["subject"], "title": t["title"]}
            for t in deferred
        ],
        "next_deadline": min(
            (t["deadline"] for t in ordered), default=None
        ),
        "tomorrow": (today + timedelta(days=1)).isoformat(),
    }
