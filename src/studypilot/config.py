"""Configuration, hard limits, and the kill switch.

Every safety boundary in StudyPilot lives here, as code -- not as a prompt.
The runner consults these limits before every step, and the kill switch is
checked before every action. Nothing in this module performs any I/O that
touches the outside world: no network, no messages, no payments.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

# Repository root: <repo>/src/studypilot/config.py -> <repo>
ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = ROOT / "data"
TRACES_DIR = ROOT / "traces"
OUT_DIR = ROOT / "out"
TESTS_DIR = ROOT / "tests"

STOP_FILE = ROOT / "STOP"
STATUS_FILE = ROOT / "status.json"


class KillSwitchEngaged(Exception):
    """Raised when the kill switch is engaged. The run must stop at once."""


@dataclass(frozen=True)
class Limits:
    """Hard limits. The agent stops cleanly when any of them is hit.

    These are defaults; the operator may tighten them via environment
    variables, but may never loosen them above the compiled-in ceiling.
    """

    max_runtime_seconds: int = 120
    max_actions: int = 50
    daily_budget_minutes: int = 180
    max_problems_per_subject: int = 6
    max_tasks_per_run: int = 100

    # Absolute ceilings: environment overrides are clamped to these.
    ceiling_runtime_seconds: int = 600
    ceiling_actions: int = 200
    ceiling_budget_minutes: int = 360


def _env_int(name: str, default: int, ceiling: int) -> int:
    raw = os.environ.get(name)
    if raw is None:
        return default
    try:
        value = int(raw)
    except ValueError:
        return default
    return max(1, min(value, ceiling))


def load_limits() -> Limits:
    base = Limits()
    return Limits(
        max_runtime_seconds=_env_int(
            "STUDYPILOT_MAX_RUNTIME_SECONDS",
            base.max_runtime_seconds,
            base.ceiling_runtime_seconds,
        ),
        max_actions=_env_int(
            "STUDYPILOT_MAX_ACTIONS", base.max_actions, base.ceiling_actions
        ),
        daily_budget_minutes=_env_int(
            "STUDYPILOT_DAILY_BUDGET_MINUTES",
            base.daily_budget_minutes,
            base.ceiling_budget_minutes,
        ),
        max_problems_per_subject=base.max_problems_per_subject,
        max_tasks_per_run=base.max_tasks_per_run,
    )


def kill_switch_engaged() -> bool:
    """True if the operator has pulled the kill switch.

    Two triggers, either one stops the run:
    - a file named STOP in the repository root (created by `kill` command)
    - the environment variable STUDYPILOT_STOP=1
    """
    if os.environ.get("STUDYPILOT_STOP") == "1":
        return True
    return STOP_FILE.exists()


def check_kill_switch() -> None:
    """Raise KillSwitchEngaged if the switch is on. Called before each step."""
    if kill_switch_engaged():
        raise KillSwitchEngaged(
            "kill switch engaged (STOP file present or STUDYPILOT_STOP=1)"
        )


def engage_kill_switch(reason: str = "") -> Path:
    """Operator action: create the STOP file. Takes effect immediately,
    including mid-run: the runner checks before every step."""
    STOP_FILE.write_text(
        f"STOP engaged\nreason: {reason or 'operator request'}\n", encoding="utf-8"
    )
    return STOP_FILE


def disengage_kill_switch() -> bool:
    """Remove the STOP file. Returns True if one was present."""
    if STOP_FILE.exists():
        STOP_FILE.unlink()
        return True
    return False
