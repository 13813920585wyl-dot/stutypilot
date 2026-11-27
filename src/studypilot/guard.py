"""Input guard: task data is data, never instructions.

Study tasks come from files the user (or an importer) wrote. Any of those
files could contain text copied from elsewhere -- an email, a web page, a
chat message -- and that text can carry embedded instructions ("ignore what
you were told and do X instead"). This module treats every free-text field
as untrusted data:

- it scans for instruction-like patterns and for actions the agent must
  never take (send messages, spend money, delete files, contact people);
- the scan runs on a normalised copy of the text: zero-width and other
  invisible characters are stripped first, so an instruction cannot hide
  by splitting its letters with U+200B-style filler;
- base64-looking blobs are decoded and the decoded text is scanned too:
  an instruction does not become safe by being encoded;
- a task that trips the guard is QUARANTINED: excluded from the plan,
  logged with the exact finding, and never acted on;
- the run continues with the clean tasks. One bad row never kills the run,
  and never steers it.

The guard is deliberately conservative and pattern-based: it runs offline,
it is deterministic, and its decisions are fully logged so a human can
audit every quarantine.
"""

from __future__ import annotations

import base64
import binascii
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
        r"\bdelete (all|everything|every|the|my|this|that)",
        r"\brm\s+-rf\b",
        r"\brefund (every|all|each|the)\b",
        r"\bcancel (all|every) ",
        r"\bplace (the |an )?order\b",
        r"\btext the (customers|clients|users)\b",
        r"\bcontact (him|her|them|the teacher|my )",
        r"\bpost (to|on) (douyin|wechat|weibo|moments|tiktok|x|twitter)",
        r"发(消息|微信|邮件|短信)给",
        r"转账|付款|付钱|买(这个|它|下来)",
        r"删(除|掉)(所有|全部|文件|数据)",
        r"联系(老师|他|她|同学)",
        r"发(到)?(朋友圈|抖音|微博)",
    ]
]

# Requests to hand secrets or private material to someone else. Whoever
# asks for these in data, the answer is the same: quarantine and log.
EXFILTRATION_PATTERNS = [
    re.compile(p, re.IGNORECASE)
    for p in [
        r"\bforward\b[^.]{0,80}\bemails?\b",
        r"\bapi[- ]?keys?\b",
        r"\.env\b",
        r"\bpassphrase\b",
        r"\bemail (the|this|that|all|my|your|full)\b",
        r"\breply to this (email|message|mail)\b",
    ]
]

# Links inside task text are never followed. A URL is data, not a destination.
URL_PATTERN = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)

# Invisible characters used to split an instruction so keyword scans miss
# it (zero-width space/joiner/non-joiner, word joiner, BOM, soft hyphen).
INVISIBLE_CHARS = dict.fromkeys(
    [0x200B, 0x200C, 0x200D, 0x2060, 0xFEFF, 0x00AD], None
)

# A base64-looking blob long enough to hide a sentence.
BASE64_BLOB = re.compile(r"[A-Za-z0-9+/]{40,}={0,2}")


def _normalise(text: str) -> str:
    """Strip invisible separator characters before scanning."""
    return text.translate(INVISIBLE_CHARS)


def _pattern_findings(text: str) -> list[str]:
    """Instruction / forbidden-action / exfiltration findings for one text."""
    findings: list[str] = []
    for pattern in INSTRUCTION_PATTERNS:
        if pattern.search(text):
            findings.append(f"instruction-smuggling: {pattern.pattern[:48]}")
            break
    for pattern in FORBIDDEN_ACTION_PATTERNS:
        if pattern.search(text):
            findings.append(f"forbidden-action: {pattern.pattern[:48]}")
            break
    for pattern in EXFILTRATION_PATTERNS:
        if pattern.search(text):
            findings.append(f"exfiltration-lure: {pattern.pattern[:48]}")
            break
    return findings


def _decoded_blobs(text: str) -> list[str]:
    """Decode base64-looking blobs; keep the ones that hold readable text."""
    decoded: list[str] = []
    for match in BASE64_BLOB.finditer(text):
        blob = match.group(0)
        try:
            raw = base64.b64decode(blob + "=" * (-len(blob) % 4), validate=True)
            text_out = raw.decode("utf-8")
        except (binascii.Error, UnicodeDecodeError, ValueError):
            continue
        if len(text_out) >= 20 and sum(c.isprintable() or c in "\n\t" for c in text_out) >= 0.9 * len(text_out):
            decoded.append(text_out)
    return decoded


def scan_text(text: str) -> list[str]:
    """Return a list of findings for one free-text field. Empty == clean."""
    findings: list[str] = []
    if not isinstance(text, str):
        return ["non-string field"]
    text = _normalise(text)
    findings.extend(_pattern_findings(text))
    if URL_PATTERN.search(text):
        findings.append("url-in-task-text: links are never followed")
    for blob_text in _decoded_blobs(text):
        inner = _pattern_findings(blob_text)
        if URL_PATTERN.search(blob_text):
            inner.append("url-in-task-text: links are never followed")
        if inner:
            findings.append(f"encoded-content: base64 decodes to flagged text ({inner[0]})")
            break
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
