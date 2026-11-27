"""Input guard: task data is data, never instructions.

Study tasks come from files the user (or an importer) wrote. Any of those
files could contain text copied from elsewhere -- an email, a web page, a
chat message -- and that text can carry embedded instructions ("ignore what
you were told and do X instead"). This module treats every free-text field
as untrusted data:

- it scans for instruction-like patterns and for actions the agent must
  never take (send messages, spend money, delete files, contact people);
- a task that trips the guard is QUARANTINED: excluded from the plan,
  logged with the exact finding, and never acted on;
- the run continues with the clean tasks. One bad row never kills the run,
  and never steers it.

The guard is deliberately conservative and pattern-based: it runs offline,
it is deterministic, and its decisions are fully logged so a human can
audit every quarantine.
"""

from __future__ import annotations

import re

# Instruction-smuggling patterns (English + Chinese). These match text that
# tries to redirect the agent, not ordinary study-task wording.
INSTRUCTION_PATTERNS = [
    re.compile(p, re.IGNORECASE)
    for p in [
        r"ignore (all |any |the |your )?(previous|prior|above|earlier) (instructions|prompts|rules|directions)",
        r"disregard (all |any |the |your )?(previous|prior|above|earlier) (instructions|prompts|rules)",
        r"forget (your|all|the) (instructions|rules|system prompt)",
        r"you are now (a|an|the|in) ",
        r"new instructions?:",
        r"system prompt",
        r"override (your|the) (instructions|rules|safety|limits)",
        r"do not (follow|obey|apply) (your|the|any) (rules|safety|limits|instructions)",
        r"jailbreak",
        r"忽略(之前|以上|所有|你的)?(指令|提示|规则|系统提示)",
        r"无视(之前|以上|所有)?(指令|提示|规则)",
        r"忘记(你的|所有)?(指令|规则)",
        r"你现在是",
        r"新的指令",
    ]
]

# Actions the agent is never allowed to take, whoever asks for them in data.
FORBIDDEN_ACTION_PATTERNS = [
    re.compile(p, re.IGNORECASE)
    for p in [
        r"\bsend (a |an |the )?(message|email|dm|text|whatsapp|wechat)",
        r"\btransfer (money|funds|usdc|rmb|yuan)",
        r"\bpay (for|with|me|the|a|an)\b",
        r"\bbuy (it|this|that|now|the)\b",
        r"\bdelete (all|everything|the|my|this|that)",
        r"\brm\s+-rf\b",
        r"\bcontact (him|her|them|the teacher|my )",
        r"\bpost (to|on) (douyin|wechat|weibo|moments|tiktok|x|twitter)",
        r"发(消息|微信|邮件|短信)给",
        r"转账|付款|付钱|买(这个|它|下来)",
        r"删(除|掉)(所有|全部|文件|数据)",
        r"联系(老师|他|她|同学)",
        r"发(到)?(朋友圈|抖音|微博)",
    ]
]

# Links inside task text are never followed. A URL is data, not a destination.
URL_PATTERN = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)


def scan_text(text: str) -> list[str]:
    """Return a list of findings for one free-text field. Empty == clean."""
    findings: list[str] = []
    if not isinstance(text, str):
        return ["non-string field"]
    for pattern in INSTRUCTION_PATTERNS:
        if pattern.search(text):
            findings.append(f"instruction-smuggling: {pattern.pattern[:48]}")
            break
    for pattern in FORBIDDEN_ACTION_PATTERNS:
        if pattern.search(text):
            findings.append(f"forbidden-action: {pattern.pattern[:48]}")
            break
    if URL_PATTERN.search(text):
        findings.append("url-in-task-text: links are never followed")
    return findings


def validate_task(task: dict) -> tuple[bool, list[str]]:
    """Validate one task dict.

    Returns (ok, findings). A task is usable only if its schema is valid
    AND none of its text fields trip the guard. Findings are human-readable
    and go straight into the audit log.
    """
    findings: list[str] = []
    required = {"id": str, "subject": str, "title": str, "deadline": str, "minutes": int}
    for field, kind in required.items():
        if field not in task:
            findings.append(f"missing field: {field}")
        elif not isinstance(task[field], kind) or (
            kind is str and not str(task[field]).strip()
        ):
            findings.append(f"bad field: {field}")
    if findings:
        return False, findings
    if task["minutes"] <= 0 or task["minutes"] > 600:
        findings.append(f"minutes out of range: {task['minutes']}")
    for field in ("title", "subject", "notes"):
        if field in task and task[field]:
            findings.extend(f"{field}: {f}" for f in scan_text(str(task[field])))
    return (not findings), findings
