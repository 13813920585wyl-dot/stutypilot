"""Pilot configuration, hard limits, model routing, and the kill switch.

Same philosophy as StudyPilot v1, enforced in code rather than prompts:
limits can be tightened via environment variables but never loosened past
the compiled-in ceilings, and the kill switch is checked before every tool
call.

Model routing (entrant's decision, 2026-11-28):

- PRIMARY: Gemini, via Google's OpenAI-compatible endpoint.
      PILOT_LLM_BASE_URL   default https://generativelanguage.googleapis.com/v1beta/openai/
      PILOT_LLM_MODEL      default gemini-3-pro-preview (the Neon/Pro-class top
                           tier; model ID per Google Cloud's Gemini 4 Neon
                           documentation, checked 2026-11-28)
      PILOT_LLM_API_KEY    supplied via env only; never written anywhere
- FALLBACK ONLY: fluapi (OpenAI-compatible), hard-capped by a usage ledger.
      PILOT_FALLBACK_BASE_URL        default https://new.fluapi.com/v1
      PILOT_FALLBACK_MODEL           default gpt-6-astra
      PILOT_FALLBACK_API_KEY         env only
      PILOT_FALLBACK_BUDGET_USD      default 200, HARD ceiling 200 -- the
                                     env var can lower it, never raise it
      PILOT_FALLBACK_PRICE_PER_1K_TOKENS_USD
                                     default 0.03 (deliberately conservative
                                     blended estimate; see pilot/usage.py)
- OFFLINE: with no keys at all, a deterministic planner (reusing v1 logic)
  drives the same tools, so judges can run everything for $0.

No API key is ever written to disk, to the trace, or to any log by this
codebase: keys live in the process environment and in the Authorization
header of model requests, nowhere else.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from studypilot.config import KillSwitchEngaged  # one exception type, both agents

# Repository root: <repo>/src/pilot/config.py -> <repo>
ROOT = Path(__file__).resolve().parents[2]

GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
GEMINI_MODEL = "gemini-3-pro-preview"
FLUAPI_BASE_URL = "https://new.fluapi.com/v1"
FLUAPI_MODEL = "gpt-6-astra"

FALLBACK_BUDGET_CEILING_USD = 200.0  # hard project cap, cannot be raised


def data_dir() -> Path:
    """Per-user data dir: notes, todos, plans, memory, traces, ledger.

    Everything Pilot writes is sandboxed under this directory. Override
    with PILOT_DATA_DIR (tests and demos use a scratch dir).
    """
    raw = os.environ.get("PILOT_DATA_DIR", "")
    path = Path(raw).expanduser() if raw else ROOT / "pilot-data"
    return path.resolve()


@dataclass(frozen=True)
class BackendConfig:
    base_url: str
    model: str
    api_key: str | None

    @property
    def configured(self) -> bool:
        return bool(self.api_key)


@dataclass(frozen=True)
class ModelRouting:
    primary: BackendConfig  # Gemini
    fallback: BackendConfig  # fluapi, budget-capped
    fallback_budget_usd: float
    fallback_price_per_1k_tokens_usd: float


def _env_float(name: str, default: float) -> float:
    raw = os.environ.get(name)
    if raw is None:
        return default
    try:
        return float(raw)
    except ValueError:
        return default


def load_routing() -> ModelRouting:
    budget = _env_float("PILOT_FALLBACK_BUDGET_USD", FALLBACK_BUDGET_CEILING_USD)
    # The cap is a ceiling, not a default: env may tighten, never loosen.
    budget = max(0.0, min(budget, FALLBACK_BUDGET_CEILING_USD))
    price = max(0.0, _env_float("PILOT_FALLBACK_PRICE_PER_1K_TOKENS_USD", 0.03))
    return ModelRouting(
        primary=BackendConfig(
            base_url=os.environ.get("PILOT_LLM_BASE_URL", GEMINI_BASE_URL).rstrip("/"),
            model=os.environ.get("PILOT_LLM_MODEL", GEMINI_MODEL),
            api_key=os.environ.get("PILOT_LLM_API_KEY") or None,
        ),
        fallback=BackendConfig(
            base_url=os.environ.get(
                "PILOT_FALLBACK_BASE_URL", FLUAPI_BASE_URL
            ).rstrip("/"),
            model=os.environ.get("PILOT_FALLBACK_MODEL", FLUAPI_MODEL),
            api_key=os.environ.get("PILOT_FALLBACK_API_KEY") or None,
        ),
        fallback_budget_usd=budget,
        fallback_price_per_1k_tokens_usd=price,
    )


@dataclass(frozen=True)
class PilotLimits:
    """Hard limits. Hitting any of them stops the run cleanly."""

    max_steps: int = 25  # model turns per run
    max_runtime_seconds: int = 300
    max_tool_calls: int = 60
    max_verifier_revisions: int = 2  # per action signature, then escalate
    confidence_threshold: float = 0.6  # below this, escalate instead of acting

    ceiling_steps: int = 100
    ceiling_runtime_seconds: int = 900
    ceiling_tool_calls: int = 200


def _env_int(name: str, default: int, ceiling: int) -> int:
    raw = os.environ.get(name)
    if raw is None:
        return default
    try:
        value = int(raw)
    except ValueError:
        return default
    return max(1, min(value, ceiling))


def load_limits() -> PilotLimits:
    base = PilotLimits()
    threshold = base.confidence_threshold
    raw = os.environ.get("PILOT_CONFIDENCE_THRESHOLD")
    if raw is not None:
        try:
            threshold = min(0.99, max(0.0, float(raw)))
        except ValueError:
            pass
    return PilotLimits(
        max_steps=_env_int("PILOT_MAX_STEPS", base.max_steps, base.ceiling_steps),
        max_runtime_seconds=_env_int(
            "PILOT_MAX_RUNTIME_SECONDS",
            base.max_runtime_seconds,
            base.ceiling_runtime_seconds,
        ),
        max_tool_calls=_env_int(
            "PILOT_MAX_TOOL_CALLS", base.max_tool_calls, base.ceiling_tool_calls
        ),
        max_verifier_revisions=base.max_verifier_revisions,
        confidence_threshold=threshold,
    )


# --------------------------------------------------------------------------
# Kill switch. Three triggers, any one stops the run before the next step:
#   - PILOT_STOP=1 in the environment
#   - a STOP file in the Pilot data dir (created by `pilot kill`)
#   - the repo-root STOP file shared with StudyPilot v1 (one switch stops
#     every agent in this repo)
# --------------------------------------------------------------------------

def stop_file() -> Path:
    return data_dir() / "STOP"


def kill_switch_engaged() -> bool:
    if os.environ.get("PILOT_STOP") == "1":
        return True
    if stop_file().exists():
        return True
    from studypilot import config as v1_config

    return v1_config.kill_switch_engaged()


def check_kill_switch() -> None:
    """Raise KillSwitchEngaged if the switch is on. Called before every
    model call and before every single tool dispatch."""
    if kill_switch_engaged():
        raise KillSwitchEngaged(
            "kill switch engaged (PILOT_STOP=1, data-dir STOP, or repo STOP)"
        )


def engage_kill_switch(reason: str = "") -> Path:
    path = stop_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"STOP engaged\nreason: {reason or 'operator request'}\n", encoding="utf-8"
    )
    return path


def disengage_kill_switch() -> bool:
    if stop_file().exists():
        stop_file().unlink()
        return True
    return False
