"""Extension slot: where ONE extra showcase capability plugs in.

Winners-research follow-up (2026-11-28): past agent-hackathon winners tend
to have one memorable capability beyond the core job. The architecture
keeps a clean slot for it so it can be added without a rewrite:

- implement the capability as a `Tool` (see tools.py) -- sandboxed data
  dir access comes free via ToolContext;
- register it here;
- if it changes anything durable or outward-facing, mark it
  `consequential=True` so the verifier pass and the confidence gate apply
  to it automatically;
- add a labelled case for it in evals/run_eval.py.

Currently registered: nothing. Pilot ships narrow-but-finished on purpose
(the entrant's scope call: one job, done completely); the slot is the
documented seam, not a half-feature.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .tools import Tool, ToolContext


def register(registry: dict[str, "Tool"], ctx: "ToolContext") -> None:
    """Called by tools.build_registry after the core study tools."""
    return None
