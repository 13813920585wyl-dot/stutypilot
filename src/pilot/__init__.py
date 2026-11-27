"""Pilot: an LLM-driven personal assistant with a deterministic safety core.

Pilot is the v2 entry for Agentware 2026 (Open Track). StudyPilot v1 stays
in this repo, untouched, as the safety floor; Pilot generalises it into a
real personal assistant: natural-language requests, a plan -> act -> observe
-> re-plan loop, tools, and persistent memory -- with the same code-enforced
boundaries v1 proved (guard scanner, kill switch, hard limits, JSONL audit
trace) plus two additions the winning agent-hackathon entries share:

- an adversarial verifier pass before any consequential action, and
- confidence-gated autonomy: low confidence escalates to the human instead
  of guessing.
"""

__version__ = "0.2.0"
