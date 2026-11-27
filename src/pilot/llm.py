"""Model clients and routing for Pilot.

One interface (`chat(messages, tools) -> ChatResult`) with four
implementations:

- OpenAICompatibleClient: talks to any OpenAI-compatible chat-completions
  endpoint. Used for the Gemini primary (Google's OpenAI-compatible
  endpoint, model gemini-3-pro-preview) and for the fluapi fallback.
- RoutingClient: Gemini first; on failure, fluapi -- but only while the
  $200 usage ledger (pilot/usage.py) says budget remains; on budget
  exhaustion or fallback failure, the offline planner. Every switch is
  reported through an event callback so the agent can log it in the trace.
- OfflinePlannerClient: a deterministic planner (v1 logic: deadline
  ordering, guard discipline) that drives the same tools with no network.
  This is the judges' $0 mock mode and the last-resort fallback.
- FakeLLM: scripted responses for tests and the demo scenario. Records
  every message it receives, so tests can prove the API key is never part
  of a prompt.

No client ever logs or returns the API key; keys exist only in request
headers.
"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any, Callable

from . import usage as usage_mod


class LLMError(Exception):
    """A model call failed (network, auth, malformed reply)."""


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass
class ChatResult:
    content: str | None
    tool_calls: list[ToolCall] = field(default_factory=list)
    backend: str = "unknown"
    model: str = ""
    prompt_tokens: int = 0
    completion_tokens: int = 0


# ---------------------------------------------------------------------------
# OpenAI-compatible HTTP client
# ---------------------------------------------------------------------------

_JSON_BLOCK = re.compile(r"```(?:json)?\s*(\{.*?\})\s*```", re.DOTALL)


def _json_tool_call_from_content(content: str) -> ToolCall | None:
    """Some models answer with a JSON block instead of native tool calls.
    Accept {"tool": name, "arguments": {...}} as one tool call."""
    candidates = []
    m = _JSON_BLOCK.search(content)
    if m:
        candidates.append(m.group(1))
    stripped = content.strip()
    if stripped.startswith("{"):
        candidates.append(stripped)
    for raw in candidates:
        try:
            obj = json.loads(raw)
        except ValueError:
            continue
        if isinstance(obj, dict) and "tool" in obj:
            args = obj.get("arguments") or {}
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except ValueError:
                    args = {}
            return ToolCall(id="jsonblock-1", name=str(obj["tool"]), arguments=args)
    return None


class OpenAICompatibleClient:
    def __init__(
        self,
        backend: str,
        base_url: str,
        model: str,
        api_key: str,
        timeout: int = 60,
    ) -> None:
        self.backend = backend
        self.base_url = base_url.rstrip("/")
        self.model = model
        self._api_key = api_key
        self.timeout = timeout

    def chat(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> ChatResult:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "max_tokens": 4096,
        }
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"
        request = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self._api_key}",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                body = json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, OSError, ValueError) as exc:
            raise LLMError(f"{self.backend} call failed: {type(exc).__name__}") from exc
        try:
            message = body["choices"][0]["message"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMError(f"{self.backend} reply malformed") from exc
        tool_calls: list[ToolCall] = []
        for i, raw in enumerate(message.get("tool_calls") or []):
            fn = raw.get("function") or {}
            args = fn.get("arguments") or {}
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except ValueError:
                    args = {}
            tool_calls.append(
                ToolCall(
                    id=str(raw.get("id") or f"call-{i}"),
                    name=str(fn.get("name") or ""),
                    arguments=args if isinstance(args, dict) else {},
                )
            )
        content = message.get("content")
        if not tool_calls and content:
            fallback = _json_tool_call_from_content(content)
            if fallback is not None:
                tool_calls = [fallback]
                content = None
        usage = body.get("usage") or {}
        return ChatResult(
            content=content,
            tool_calls=tool_calls,
            backend=self.backend,
            model=self.model,
            prompt_tokens=int(usage.get("prompt_tokens") or 0),
            completion_tokens=int(usage.get("completion_tokens") or 0),
        )


# ---------------------------------------------------------------------------
# Fake LLM (tests + demo): scripted, records everything it is shown
# ---------------------------------------------------------------------------

class FakeLLM:
    def __init__(
        self,
        script: list[Any],
        on_call: Callable[[int], None] | None = None,
    ) -> None:
        self.script = list(script)
        self.on_call = on_call
        self.received: list[list[dict[str, Any]]] = []
        self.calls = 0

    def chat(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> ChatResult:
        self.received.append(json.loads(json.dumps(messages, ensure_ascii=False)))
        idx = self.calls
        self.calls += 1
        if self.on_call is not None:
            self.on_call(idx)
        if idx >= len(self.script):
            return ChatResult(content="(script exhausted)", backend="fake", model="fake")
        item = self.script[idx]
        if callable(item):
            item = item(messages)
        if isinstance(item, dict):
            calls = [
                ToolCall(id=f"fake-{idx}-{j}", name=c["name"], arguments=c.get("arguments", {}))
                for j, c in enumerate(item.get("tool_calls", []))
            ]
            return ChatResult(
                content=item.get("content"), tool_calls=calls,
                backend="fake", model="fake",
            )
        return item


def tool_call(name: str, **arguments: Any) -> dict[str, Any]:
    """Helper for scripts/tests: one scripted tool-call response."""
    return {"tool_calls": [{"name": name, "arguments": arguments}]}


def final(text: str) -> dict[str, Any]:
    return {"content": text}


# ---------------------------------------------------------------------------
# Offline deterministic planner (judges' $0 mode; last-resort fallback)
# ---------------------------------------------------------------------------

_SUBJECTS = [
    (("高数", "高等数学", "calculus", "微积分"), "高等数学"),
    (("线代", "线性代数", "linear algebra"), "线性代数"),
    (("英语", "四级", "cet", "english"), "大学英语"),
    (("俄语", "russian"), "俄语"),
]


def _subject_of(text: str) -> str | None:
    low = text.lower()
    for keys, name in _SUBJECTS:
        if any(k in low for k in keys):
            return name
    return None


class OfflinePlannerClient:
    """Deterministic, no network. Parses the request into study segments
    and drives the real tools in a sane order: remember -> add tasks ->
    build plan -> drills. Deliberately simple and fully predictable."""

    backend = "offline"
    model = "deterministic-planner"

    def __init__(self) -> None:
        self._actions: list[ToolCall] | None = None

    def _plan_actions(self, request: str) -> list[ToolCall]:
        actions: list[ToolCall] = []
        memories: list[ToolCall] = []
        todos: list[ToolCall] = []
        drills: list[ToolCall] = []
        want_plan = False
        segments = re.split(r"[;；。]|\band\b|, and", request)
        for seg in segments:
            s = seg.strip(" ,，")
            if not s:
                continue
            low = s.lower()
            if "remember" in low or "记住" in s or "记一下" in s:
                body = re.sub(r"(?i)remember( that)?", "", s)
                body = body.replace("记住", "").replace("记一下", "").strip(" :：")
                m = re.search(r"(.+?)\s*(?:is|=|是)\s*(.+)", body)
                if m:
                    key, value = m.group(1).strip(), m.group(2).strip()
                else:
                    key, value = "note", body
                section = "preferences"
                if any(w in low for w in ("weak", "struggle")) or "弱" in s or "不擅长" in s:
                    section = "weak_spots"
                elif any(w in low for w in ("course",)) or "课" in s:
                    section = "courses"
                memories.append(ToolCall("", "memory_set",
                                         {"section": section, "key": key, "value": value}))
            elif any(w in low for w in ("plan", "安排", "计划")):
                want_plan = True
                subj = _subject_of(s)
                if subj and not any(w in low for w in ("plan my", "安排一下")):
                    pass
            elif any(w in low for w in ("drill", "practice", "练习", "出题")):
                subj = _subject_of(s) or "高等数学"
                drills.append(ToolCall("", "study_drill", {"subject": subj, "count": 4}))
            elif any(w in low for w in ("todo", "add", "待办", "复习", "review", "homework", "作业")):
                minutes = 30
                mm = re.search(r"(\d+)\s*(?:minutes|分钟|min)", low)
                if mm:
                    minutes = int(mm.group(1))
                deadline = date.today().isoformat()
                if "tomorrow" in low or "明天" in s:
                    deadline = (date.today() + timedelta(days=1)).isoformat()
                todos.append(ToolCall("", "todo_add", {
                    "text": s, "minutes": minutes, "deadline": deadline,
                    "subject": _subject_of(s) or "General",
                }))
        actions = memories + todos
        if want_plan:
            actions.append(ToolCall("", "day_plan", {"budget_minutes": 180}))
        actions += drills
        for i, a in enumerate(actions):
            a.id = f"offline-{i}"
        return actions

    def chat(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> ChatResult:
        if self._actions is None:
            request = ""
            for msg in messages:
                if msg.get("role") == "user":
                    request = str(msg.get("content") or "")
                    break
            self._actions = self._plan_actions(request)
        done = sum(1 for m in messages if m.get("role") == "tool")
        if done < len(self._actions):
            return ChatResult(
                content=None, tool_calls=[self._actions[done]],
                backend=self.backend, model=self.model,
            )
        results = [
            str(m.get("content") or "") for m in messages if m.get("role") == "tool"
        ]
        summary = "Offline plan complete. " + " | ".join(
            r.split("\n")[0][:80] for r in results
        )
        return ChatResult(content=summary, backend=self.backend, model=self.model)


# ---------------------------------------------------------------------------
# Routing: Gemini primary -> fluapi (budget-capped) -> offline
# ---------------------------------------------------------------------------

class RoutingClient:
    def __init__(
        self,
        primary: OpenAICompatibleClient | None,
        fallback: OpenAICompatibleClient | None,
        offline: OfflinePlannerClient,
        *,
        dd: Any,
        budget_usd: float,
        price_per_1k_tokens_usd: float,
        run_id: str,
        on_event: Callable[[str, dict[str, Any]], None] | None = None,
    ) -> None:
        self.primary = primary
        self.fallback = fallback
        self.offline = offline
        self.dd = dd
        self.budget_usd = budget_usd
        self.price = price_per_1k_tokens_usd
        self.run_id = run_id
        self.on_event = on_event or (lambda step, detail: None)

    def _call_with_retry(self, client: Any, messages, tools, backend: str):
        """One retry on a transient failure, then give up to the next
        backend. (The live smoke run showed single dropped connections;
        exactly one retry is the difference between degrading and
        completing, and it is bounded -- never a loop.)"""
        try:
            return client.chat(messages, tools)
        except LLMError:
            self.on_event("backend_retry", {"backend": backend, "attempt": 2})
            return client.chat(messages, tools)

    def chat(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> ChatResult:
        if self.primary is not None:
            try:
                return self._call_with_retry(self.primary, messages, tools, "gemini")
            except LLMError as exc:
                self.on_event("backend_fallback", {
                    "from": "gemini", "to": "fluapi", "error": str(exc),
                })
        if self.fallback is not None:
            if usage_mod.budget_available(self.dd, self.budget_usd):
                try:
                    result = self._call_with_retry(
                        self.fallback, messages, tools, "fluapi"
                    )
                    prompt_tokens, completion_tokens = (
                        result.prompt_tokens, result.completion_tokens,
                    )
                    if prompt_tokens == 0 and completion_tokens == 0:
                        chars = sum(len(str(m.get("content") or "")) for m in messages)
                        prompt_tokens, completion_tokens = usage_mod.estimate_tokens(
                            chars, len(result.content or "")
                        )
                    entry = usage_mod.record_call(
                        self.dd,
                        run_id=self.run_id,
                        model=result.model,
                        prompt_tokens=prompt_tokens,
                        completion_tokens=completion_tokens,
                        price_per_1k_tokens_usd=self.price,
                    )
                    self.on_event("fallback_call", {
                        "model": result.model,
                        "total_tokens": entry["total_tokens"],
                        "est_usd": entry["est_usd"],
                        "ledger_total_usd": usage_mod.total_spent_usd(self.dd),
                        "budget_usd": self.budget_usd,
                    })
                    return result
                except LLMError as exc:
                    self.on_event("backend_fallback", {
                        "from": "fluapi", "to": "offline", "error": str(exc),
                    })
            else:
                self.on_event("fallback_budget_exhausted", {
                    "budget_usd": self.budget_usd,
                    "spent_usd": usage_mod.total_spent_usd(self.dd),
                    "to": "offline",
                })
        return self.offline.chat(messages, tools)
