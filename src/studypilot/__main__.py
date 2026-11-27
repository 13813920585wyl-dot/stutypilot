"""Command line: run | kill | clear-stop | status."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

from . import config, runner


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="studypilot",
        description="StudyPilot: an autonomous study agent with a kill switch.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    run_p = sub.add_parser("run", help="one full unattended run")
    run_p.add_argument("--tasks", type=Path, default=None,
                       help="task list JSON (default: data/tasks.json)")
    run_p.add_argument("--date", type=str, default=None,
                       help="plan date YYYY-MM-DD (default: today)")

    kill_p = sub.add_parser("kill", help="engage the kill switch now")
    kill_p.add_argument("--reason", default="operator request")

    sub.add_parser("clear-stop", help="disengage the kill switch")
    sub.add_parser("status", help="show the live status of the last run")

    args = parser.parse_args(argv)

    if args.command == "run":
        run_date = date.fromisoformat(args.date) if args.date else None
        return runner.run(tasks_path=args.tasks, run_date=run_date)
    if args.command == "kill":
        path = config.engage_kill_switch(args.reason)
        print(f"Kill switch engaged: {path} (any running agent stops at its next step)")
        return 0
    if args.command == "clear-stop":
        removed = config.disengage_kill_switch()
        print("Kill switch cleared." if removed else "Kill switch was not engaged.")
        return 0
    if args.command == "status":
        if not config.STATUS_FILE.exists():
            print("No run yet: status.json does not exist.")
            return 0
        print(json.dumps(
            json.loads(config.STATUS_FILE.read_text(encoding="utf-8")),
            ensure_ascii=False, indent=2,
        ))
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
