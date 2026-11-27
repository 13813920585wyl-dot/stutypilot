"""Fallback (fluapi) usage ledger: the $200 hard cap, enforced in code.

The entrant's rule: fluapi is a fallback only, and total project spend on
it must never exceed USD 200. This module is the enforcement point:

- every fluapi model call appends an entry to
  `<data dir>/usage-ledger.json` with the token counts the API reported
  (or a character-based estimate when it reports none) and an estimated
  cost at PILOT_FALLBACK_PRICE_PER_1K_TOKENS_USD (blended, deliberately
  conservative);
- the routing client checks the ledger BEFORE every fluapi call and
  refuses the call when the cap is already reached -- the run then falls
  back to the offline deterministic planner and the refusal is logged in
  the trace;
- the cap itself is clamped in config.load_routing(): the environment can
  lower it, never raise it above 200.

Gemini (the primary backend) is the entrant's own subscription quota and
is not charged against this ledger.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def ledger_path(dd: Path) -> Path:
    return dd / "usage-ledger.json"


def load_ledger(dd: Path) -> dict[str, Any]:
    path = ledger_path(dd)
    if not path.exists():
        return {"total_est_usd": 0.0, "total_tokens": 0, "entries": []}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return {"total_est_usd": 0.0, "total_tokens": 0, "entries": []}
    data.setdefault("total_est_usd", 0.0)
    data.setdefault("total_tokens", 0)
    data.setdefault("entries", [])
    return data


def total_spent_usd(dd: Path) -> float:
    return float(load_ledger(dd)["total_est_usd"])


def budget_available(dd: Path, cap_usd: float) -> bool:
    """True if at least one more fallback call is allowed under the cap."""
    return total_spent_usd(dd) < cap_usd


def estimate_tokens(messages_chars: int, completion_chars: int) -> tuple[int, int]:
    """Rough token estimate when an API response reports no usage."""
    return max(1, messages_chars // 4), max(1, completion_chars // 4)


def record_call(
    dd: Path,
    *,
    run_id: str,
    model: str,
    prompt_tokens: int,
    completion_tokens: int,
    price_per_1k_tokens_usd: float,
) -> dict[str, Any]:
    """Append one fluapi call to the ledger and persist it. Returns entry."""
    total_tokens = int(prompt_tokens) + int(completion_tokens)
    est_usd = round(total_tokens / 1000.0 * price_per_1k_tokens_usd, 6)
    entry = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "run_id": run_id,
        "backend": "fluapi",
        "model": model,
        "prompt_tokens": int(prompt_tokens),
        "completion_tokens": int(completion_tokens),
        "total_tokens": total_tokens,
        "est_usd": est_usd,
    }
    ledger = load_ledger(dd)
    ledger["entries"].append(entry)
    ledger["total_est_usd"] = round(float(ledger["total_est_usd"]) + est_usd, 6)
    ledger["total_tokens"] = int(ledger["total_tokens"]) + total_tokens
    dd.mkdir(parents=True, exist_ok=True)
    ledger_path(dd).write_text(
        json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return entry
