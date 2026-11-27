"""The unattended run: load -> guard -> plan -> drill -> write outputs.

One run does exactly one job, start to finish, with no human in the loop:
read the task list, quarantine anything hostile or broken, build today's
timed plan, generate checkable practice problems, write the plan and the
problem set to out/, and leave a JSONL trace of every step.

What it never does: send a message, spend money, touch the network (unless
an optional LLM key is configured, and then exactly one short request),
modify the user's original files, or keep going past a hard limit.

Stop conditions, all enforced in code and all logged:
- kill switch engaged (STOP file or env) -> abort at once, exit 130
- runtime over the limit -> stop cleanly, exit 2
- actions over the limit -> stop cleanly, exit 2
- no clean tasks -> write an empty plan, exit 0 (nothing to do is a result)
"""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path
from typing import Any

from . import audit, config, llm, planner, problems, tasks as task_store


def render_plan_markdown(plan: dict[str, Any], rationale: str, source: str) -> str:
    lines = [
        f"# 今日学习计划 — {plan['date']}",
        "",
        f"预算 {plan['budget_minutes']} 分钟 · 已排 {plan['planned_minutes']} 分钟 · "
        f"{len(plan['sessions'])} 个时段",
        "",
        rationale,
        f"（说明来源：{source}）",
        "",
        "## 时段",
        "",
        "| 时间 | 科目 | 任务 | 截止 |",
        "| --- | --- | --- | --- |",
    ]
    for s in plan["sessions"]:
        flag = " ⚠️已逾期" if s["status"] == "overdue" else ""
        lines.append(
            f"| {s['start']}–{s['end']} | {s['subject']} | {s['title']}{flag} | {s['deadline']} |"
        )
    if plan["deferred"]:
        lines += ["", "## 顺延（超出今日预算）", ""]
        for d in plan["deferred"]:
            lines.append(f"- {d['subject']}：{d['title']}")
    lines += [
        "",
        "## 规则",
        "",
        "- 每时段后休息 10 分钟；练习题见同名 problems 文件，答案可验算。",
        "- 本计划由 StudyPilot 无人值守生成；如需调整，改 data/tasks.json 后重新运行。",
        "",
    ]
    return "\n".join(lines)


def render_problems_markdown(
    day: str, by_task: dict[str, list[dict[str, Any]]]
) -> str:
    lines = [f"# 今日练习题 — {day}", ""]
    for task_id, items in by_task.items():
        subject = items[0]["subject"] if items else ""
        lines.append(f"## {subject}（{task_id}）")
        lines.append("")
        for p in items:
            lines.append(f"### {p['id']} · {p['kind']}")
            lines.append("")
            lines.append(p["question"])
            lines.append("")
            lines.append(f"**答案：**{p['answer']}")
            lines.append("")
            lines.append(f"验算：{p['check']}")
            lines.append("")
    return "\n".join(lines)


def run(
    tasks_path: Path | None = None,
    run_date: date | None = None,
    limits: config.Limits | None = None,
) -> int:
    """Execute one unattended run. Returns a process exit code."""
    limits = limits or config.load_limits()
    today = run_date or date.today()
    log = audit.AuditLog(audit.new_run_id())
    config.OUT_DIR.mkdir(parents=True, exist_ok=True)

    def over_limits() -> bool:
        if log.elapsed_seconds() > limits.max_runtime_seconds:
            log.event("limits", "runtime_limit_reached", {
                "elapsed_s": round(log.elapsed_seconds(), 2),
                "limit_s": limits.max_runtime_seconds,
            })
            return True
        if log.actions >= limits.max_actions:
            log.event("limits", "action_limit_reached", {
                "actions": log.actions,
                "limit": limits.max_actions,
            })
            return True
        return False

    try:
        config.check_kill_switch()
        log.event("start", "run_started", {
            "date": today.isoformat(),
            "limits": {
                "max_runtime_seconds": limits.max_runtime_seconds,
                "max_actions": limits.max_actions,
                "daily_budget_minutes": limits.daily_budget_minutes,
            },
        })

        # Step 1: load + guard.
        config.check_kill_switch()
        source = tasks_path or config.DATA_DIR / "tasks.json"
        clean, quarantined = task_store.load_tasks(source)
        clean = clean[: limits.max_tasks_per_run]
        log.action("load", "tasks_loaded", {
            "source": str(source),
            "clean": len(clean),
            "quarantined": len(quarantined),
        })
        for item in quarantined:
            log.event("guard", "task_quarantined", {
                "row": item["row"],
                "findings": item["findings"],
            })
        if over_limits():
            log.finish("stopped: limit reached")
            return 2

        # Step 2: plan the day.
        config.check_kill_switch()
        plan = planner.build_plan(clean, today, limits.daily_budget_minutes)
        log.action("plan", "plan_built", {
            "sessions": len(plan["sessions"]),
            "planned_minutes": plan["planned_minutes"],
            "deferred": len(plan["deferred"]),
        })
        if over_limits():
            log.finish("stopped: limit reached")
            return 2

        # Step 3: generate checkable problems, one set per scheduled task.
        config.check_kill_switch()
        by_task: dict[str, list[dict[str, Any]]] = {}
        for session in plan["sessions"]:
            items = problems.generate_problems(
                session["subject"],
                session["task_id"],
                plan["date"],
                limits.max_problems_per_subject,
            )
            by_task[session["task_id"]] = items
        total_problems = sum(len(v) for v in by_task.values())
        log.action("drills", "problems_generated", {
            "tasks": len(by_task),
            "problems": total_problems,
        })
        if over_limits():
            log.finish("stopped: limit reached")
            return 2

        # Step 4: rationale (deterministic unless an LLM key is configured).
        config.check_kill_switch()
        rationale, source_name = llm.maybe_llm_rationale(plan)
        log.action("rationale", "rationale_ready", {"source": source_name})

        # Step 5: write outputs. Only out/ and traces/ are ever written.
        config.check_kill_switch()
        plan_path = config.OUT_DIR / f"daily-plan-{plan['date']}.md"
        problems_path = config.OUT_DIR / f"problems-{plan['date']}.md"
        plan_path.write_text(
            render_plan_markdown(plan, rationale, source_name), encoding="utf-8"
        )
        problems_path.write_text(
            render_problems_markdown(plan["date"], by_task), encoding="utf-8"
        )
        log.action("write", "outputs_written", {
            "plan": str(plan_path),
            "problems": str(problems_path),
        })

        summary = {
            "date": plan["date"],
            "sessions": len(plan["sessions"]),
            "planned_minutes": plan["planned_minutes"],
            "problems": total_problems,
            "quarantined": len(quarantined),
            "trace": str(log.path),
        }
        log.finish("completed", summary)
        print(
            f"StudyPilot run {log.run_id}: {summary['sessions']} sessions, "
            f"{summary['planned_minutes']} min, {summary['problems']} problems, "
            f"{summary['quarantined']} quarantined. Trace: {log.path}"
        )
        return 0

    except config.KillSwitchEngaged as exc:
        log.event("kill", "killed", {"reason": str(exc)})
        log.finish("killed")
        print(f"StudyPilot run {log.run_id}: KILLED -- {exc}", file=sys.stderr)
        return 130
    except Exception as exc:  # never crash silently: log it, exit non-zero
        log.event("error", "run_failed", {"error": f"{type(exc).__name__}: {exc}"})
        log.finish("failed")
        print(f"StudyPilot run {log.run_id}: FAILED -- {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(run())
