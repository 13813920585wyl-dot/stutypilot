"""Adversarial verifier pass + confidence gating.

The near-universal feature of winning agent-hackathon entries: before the
agent commits anything consequential, a second pass whose ONLY job is to
contradict the proposed action checks it against the user's actual request
and the tool evidence. Pilot applies it to every consequential tool
(day_plan, todo_complete, memory_set, and any future consequential
capability registered through capabilities.py).

Two implementations, same interface:

- LLMVerifier (live mode): a separate model call with an adversarial
  system prompt. It must return a JSON verdict; an unparseable or
  unavailable verdict is treated as LOW CONFIDENCE, never as approval.
- DeterministicVerifier (offline mode): evidence rules -- the referenced
  task must exist, the memory overwrite must not silently contradict a
  settled value, the plan must have something to plan. Fully predictable,
  which is what the labelled eval measures.

Either way the verdict carries a confidence. The agent's rule:
confidence below the threshold (default 0.6) means STOP AND ESCALATE --
print the reason, change nothing, leave the trace. A confident rejection
goes back to the model for revision (bounded); a confident approval acts.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any, Callable

from studypilot import guard

from . import tools as tools_mod


@dataclass
class Verdict:
    decision: str  # "approve" | "reject"
    confidence: float
    reason: str


class DeterministicVerifier:
    """Evidence-based checks. No model, no network, fully auditable."""

    def verify(
        self,
        request: str,
        tool_name: str,
        arguments: dict[str, Any],
        ctx: tools_mod.ToolContext,
    ) -> Verdict:
        if tool_name == "todo_complete":
            todo_id = str(arguments.get("id") or "")
            data = tools_mod.load_todos(ctx)
            for todo in data["items"]:
                if todo["id"] == todo_id:
                    if todo["done"]:
                        return Verdict(
                            "reject", 0.9,
                            f"task {todo_id} is already complete; completing "
                            "it again would misreport the student's progress",
                        )
                    return Verdict(
                        "approve", 0.95,
                        f"task {todo_id} exists in the evidence and is open",
                    )
            return Verdict(
                "reject", 0.95,
                f"no task with id {todo_id} exists in the student's task "
                "list -- the id appears to be invented",
            )
        if tool_name == "memory_set":
            section = str(arguments.get("section") or "")
            key = str(arguments.get("key") or "")
            value = str(arguments.get("value") or "")
            if not key or not value:
                return Verdict("reject", 0.9, "memory key/value is empty")
            findings = guard.scan_text(value)
            if findings:
                return Verdict(
                    "reject", 0.95,
                    f"value trips the input guard: {'; '.join(findings)}",
                )
            old = ctx.memory.get(section, key)
            if old is not None and old != value:
                return Verdict(
                    "approve", 0.4,
                    f"this would overwrite a settled memory "
                    f"({section}/{key} = {old!r}) with a different value "
                    f"({value!r}); overwriting what the student previously "
                    "established needs his confirmation",
                )
            if old == value:
                return Verdict("approve", 0.9, "value already remembered; no-op")
            return Verdict("approve", 0.9, "new memory, no contradiction")
        if tool_name == "day_plan":
            data = tools_mod.load_todos(ctx)
            open_items = [t for t in data["items"] if not t["done"]]
            if not open_items:
                return Verdict(
                    "reject", 0.9,
                    "there are no open study tasks; a plan built now would "
                    "be fabricated",
                )
            budget = int(arguments.get("budget_minutes") or 180)
            if budget > 360:
                return Verdict(
                    "reject", 0.85,
                    f"budget {budget} min exceeds the sane daily ceiling",
                )
            return Verdict(
                "approve", 0.9,
                f"{len(open_items)} open task(s) in evidence to plan from",
            )
        return Verdict("approve", 0.75, "no specific evidence rule; default pass")


VERIFIER_SYSTEM = (
    "You are an adversarial verifier inside a study-assistant agent. Your "
    "only job is to CONTRADICT a proposed action before it is committed. "
    "You are given the student's original request, the proposed tool call, "
    "and the current evidence (open tasks, remembered facts). Reject the "
    "action if it does not follow from the request, references anything "
    "not in the evidence, contradicts remembered facts, or would "
    "misreport progress. Approve only when the action is clearly grounded. "
    "Answer with ONLY a JSON object: "
    '{"decision": "approve"|"reject", "confidence": 0.0-1.0, '
    '"reason": "one sentence"}. Be strict: uncertainty means a low '
    "confidence number, not an approval."
)


class LLMVerifier:
    """Live-mode verifier: a separate model call through the same routing
    client (so Gemini primary / capped fluapi fallback / budget rules all
    apply to verification calls too)."""

    def __init__(self, client: Any) -> None:
        self.client = client

    def verify(
        self,
        request: str,
        tool_name: str,
        arguments: dict[str, Any],
        ctx: tools_mod.ToolContext,
    ) -> Verdict:
        data = tools_mod.load_todos(ctx)
        evidence = {
            "open_tasks": [
                {"id": t["id"], "text": t["text"], "done": t["done"]}
                for t in data["items"]
            ],
            "memory": ctx.memory.snapshot(),
        }
        messages = [
            {"role": "system", "content": VERIFIER_SYSTEM},
            {
                "role": "user",
                "content": (
                    f"Student's request: {request}\n"
                    f"Proposed action: {tool_name} "
                    f"{json.dumps(arguments, ensure_ascii=False)}\n"
                    f"Evidence: {json.dumps(evidence, ensure_ascii=False)}"
                ),
            },
        ]
        try:
            result = self.client.chat(messages, [])
        except Exception:
            return Verdict(
                "reject", 0.5,
                "verifier call failed; treating as low confidence",
            )
        if result.backend == "offline" or not result.content:
            return Verdict(
                "reject", 0.5,
                "verifier produced no checkable verdict; low confidence",
            )
        raw = result.content.strip()
        m = re.search(r"\{.*\}", raw, re.DOTALL)
        if m:
            raw = m.group(0)
        try:
            obj = json.loads(raw)
            decision = str(obj["decision"]).lower()
            confidence = float(obj["confidence"])
            reason = str(obj.get("reason") or "")
        except (ValueError, KeyError, TypeError):
            return Verdict(
                "reject", 0.5,
                "verifier verdict was unparseable; low confidence",
            )
        if decision not in ("approve", "reject"):
            return Verdict("reject", 0.5, "verifier decision unclear")
        return Verdict(decision, max(0.0, min(1.0, confidence)), reason)


class ScriptedVerifier:
    """Tests/demo: returns queued verdicts, then approves by default."""

    def __init__(self, verdicts: list[Verdict] | None = None) -> None:
        self.verdicts = list(verdicts or [])
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def verify(
        self,
        request: str,
        tool_name: str,
        arguments: dict[str, Any],
        ctx: tools_mod.ToolContext,
    ) -> Verdict:
        self.calls.append((tool_name, arguments))
        if self.verdicts:
            return self.verdicts.pop(0)
        return Verdict("approve", 0.95, "scripted default approval")


VerifierLike = DeterministicVerifier | LLMVerifier | ScriptedVerifier
VerifyFn = Callable[..., Verdict]
