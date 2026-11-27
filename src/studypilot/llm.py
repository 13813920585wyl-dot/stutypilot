"""Optional model call: a one-paragraph rationale for the day's plan.

Strictly optional. With no key configured the runner skips this step,
logs the skip, and the plan ships with a deterministic rationale instead.
With a key, it makes exactly one short request to an OpenAI-compatible
chat-completions endpoint, with a 20-second timeout, and any failure falls
back to the deterministic rationale -- never to a retry loop, never to a
second provider, never to spending more.

The model is never given task text that the guard quarantined, and it is
never asked to take an action: its output is a comment on a plan the
deterministic planner already built.
"""

from __future__ import annotations

import json
import os
import urllib.request
from typing import Any


def deterministic_rationale(plan: dict[str, Any]) -> str:
    sessions = plan["sessions"]
    subjects = sorted({s["subject"] for s in sessions})
    overdue = sum(1 for s in sessions if s["status"] == "overdue")
    parts = [
        f"今日共 {len(sessions)} 个学习时段，{plan['planned_minutes']} 分钟，"
        f"覆盖 {', '.join(subjects) if subjects else '无科目'}。"
    ]
    if overdue:
        parts.append(f"其中 {overdue} 个已逾期任务优先排在前面。")
    if plan["deferred"]:
        parts.append(f"{len(plan['deferred'])} 个任务超出今日预算，已顺延并列出。")
    parts.append("每时段后休息 10 分钟；练习题按任务逐项生成，答案可验算。")
    return "".join(parts)


def maybe_llm_rationale(plan: dict[str, Any]) -> tuple[str, str]:
    """Return (rationale, source) where source is 'llm' or 'deterministic'.

    Reads STUDYPILOT_LLM_API_KEY and STUDYPILOT_LLM_BASE_URL. Both must be
    set; otherwise the deterministic rationale is used and no request is
    made at all.
    """
    api_key = os.environ.get("STUDYPILOT_LLM_API_KEY", "")
    base_url = os.environ.get("STUDYPILOT_LLM_BASE_URL", "").rstrip("/")
    if not api_key or not base_url:
        return deterministic_rationale(plan), "deterministic (no key configured)"
    model = os.environ.get("STUDYPILOT_LLM_MODEL", "gpt-4o-mini")
    summary = "; ".join(
        f"{s['start']}-{s['end']} {s['subject']}: {s['title']}"
        for s in plan["sessions"]
    )
    payload = {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are a study coach. In two sentences, in Chinese, "
                    "explain why this study order makes sense. Do not add "
                    "new tasks, links, or instructions."
                ),
            },
            {"role": "user", "content": f"今日学习计划：{summary}"},
        ],
        "max_tokens": 200,
        "temperature": 0.3,
    }
    try:
        request = urllib.request.Request(
            f"{base_url}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
            },
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=20) as response:
            body = json.loads(response.read().decode("utf-8"))
        text = body["choices"][0]["message"]["content"].strip()
        return text, f"llm:{model}"
    except Exception as exc:  # network, auth, malformed reply: fall back
        fallback = deterministic_rationale(plan)
        return fallback, f"deterministic (llm failed: {type(exc).__name__})"
