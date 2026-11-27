"""Command line: run | kill | clear-stop | status.

Wiring:
- Gemini key configured (PILOT_LLM_API_KEY) or fluapi fallback key
  configured -> RoutingClient (Gemini -> capped fluapi -> offline) and
  the LLM verifier.
- No keys -> the deterministic offline planner + deterministic verifier:
  the judges' $0 mock mode, identical tools and safety chassis.

Exit codes: 0 completed, 130 killed (parity with v1), 3 escalated,
1 any limit/error stop.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from . import config
from .agent import PilotAgent
from .audit import PilotAudit, new_run_id
from .llm import (
    LLMError,
    OfflinePlannerClient,
    OpenAICompatibleClient,
    RoutingClient,
)
from .memory import MemoryStore
from .tools import ToolContext
from .verifier import DeterministicVerifier, LLMVerifier


def build_agent(dd: Path) -> tuple[PilotAgent, str]:
    """Assemble an agent for data dir `dd`. Returns (agent, mode)."""
    run_id = new_run_id()
    audit = PilotAudit(run_id, dd)
    ctx = ToolContext(dd=dd, memory=MemoryStore(dd))
    routing = config.load_routing()

    primary = None
    if routing.primary.configured:
        primary = OpenAICompatibleClient(
            "gemini", routing.primary.base_url, routing.primary.model,
            routing.primary.api_key or "",
        )
    fallback = None
    if routing.fallback.configured:
        fallback = OpenAICompatibleClient(
            "fluapi", routing.fallback.base_url, routing.fallback.model,
            routing.fallback.api_key or "", timeout=30,
        )
    if primary is None and fallback is None:
        client: object = OfflinePlannerClient()
        verifier: object = DeterministicVerifier()
        mode = "offline (deterministic planner, $0)"
    else:
        client = RoutingClient(
            primary, fallback, OfflinePlannerClient(),
            dd=dd,
            budget_usd=routing.fallback_budget_usd,
            price_per_1k_tokens_usd=routing.fallback_price_per_1k_tokens_usd,
            run_id=run_id,
            on_event=lambda step, detail: audit.event("routing", step, detail),
        )
        verifier = LLMVerifier(client)
        mode = (
            f"live (primary={routing.primary.model if primary else 'none'}, "
            f"fallback={routing.fallback.model if fallback else 'none'}, "
            f"fluapi budget cap ${routing.fallback_budget_usd:.0f})"
        )
    agent = PilotAgent(client, verifier, ctx, audit)  # type: ignore[arg-type]
    return agent, mode


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="pilot",
        description="Pilot: a study assistant that gets your study day done.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    run_p = sub.add_parser("run", help="run one natural-language study request")
    run_p.add_argument("request", help="the request, in your own words")
    run_p.add_argument("--data-dir", type=Path, default=None,
                       help="data dir (default: PILOT_DATA_DIR or ./pilot-data)")

    kill_p = sub.add_parser("kill", help="engage the kill switch now")
    kill_p.add_argument("--reason", default="operator request")
    kill_p.add_argument("--data-dir", type=Path, default=None)

    clear_p = sub.add_parser("clear-stop", help="disengage the kill switch")
    clear_p.add_argument("--data-dir", type=Path, default=None)

    status_p = sub.add_parser("status", help="live status of the last run")
    status_p.add_argument("--data-dir", type=Path, default=None)

    args = parser.parse_args(argv)
    if getattr(args, "data_dir", None) is not None:
        os.environ["PILOT_DATA_DIR"] = str(args.data_dir)
    dd = config.data_dir()

    if args.command == "run":
        agent, mode = build_agent(dd)
        print(f"Pilot mode: {mode}")
        try:
            result = agent.run(args.request)
        except LLMError as exc:
            print(f"Model error: {exc}")
            return 1
        print(result.final_text)
        print(
            f"\n[status: {result.status} | steps: {result.steps} | "
            f"tool calls: {result.tool_calls} | trace: {result.trace_path}]"
        )
        return {"completed": 0, "killed": 130, "escalated": 3}.get(
            result.status, 1
        )
    if args.command == "kill":
        path = config.engage_kill_switch(args.reason)
        print(f"Kill switch engaged: {path} (any running Pilot stops at its next step)")
        return 0
    if args.command == "clear-stop":
        removed = config.disengage_kill_switch()
        print("Kill switch cleared." if removed else "Kill switch was not engaged.")
        return 0
    if args.command == "status":
        status_path = dd / "status.json"
        if not status_path.exists():
            print("No Pilot run yet: status.json does not exist.")
            return 0
        print(json.dumps(
            json.loads(status_path.read_text(encoding="utf-8")),
            ensure_ascii=False, indent=2,
        ))
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
