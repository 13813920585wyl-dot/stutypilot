"""Practice-problem generator: real drills with computed answers.

Every problem is generated, not retrieved: the question and its answer are
computed from the same seed, so the answer key is always correct by
construction and every problem is checkable without a model. The generator
is seeded per (date, task), so a plan is reproducible -- re-running the same
day produces the same set.

Subjects map to the user's actual courses:
- calculus   （高等数学）: derivatives, definite integrals, limits
- linear algebra （线性代数）: determinants, matrix products, 2x2 systems
- english    (CET4): vocabulary + listening-style dictation prompts
- russian    （俄语）: vocabulary with case prompts
Unknown subjects get a generic recall drill instead of failing.
"""

from __future__ import annotations

import hashlib
import random
from fractions import Fraction
from typing import Any

ENGLISH_WORDS = [
    ("diligent", "勤奋的"),
    ("deadline", "截止日期"),
    ("consequence", "结果；后果"),
    ("comprehensive", "全面的"),
    ("phenomenon", "现象"),
    ("reluctant", "不情愿的"),
    ("substantial", "大量的；实质的"),
    ("inevitable", "不可避免的"),
    ("accumulate", "积累"),
    ("perspective", "观点；视角"),
]

RUSSIAN_WORDS = [
    ("спасибо", "谢谢"),
    ("здравствуйте", "你好（正式）"),
    ("пожалуйста", "请；不客气"),
    ("сегодня", "今天"),
    ("завтра", "明天"),
    ("учиться", "学习"),
    ("книга", "书"),
    ("время", "时间"),
    ("дом", "房子；家"),
    ("друг", "朋友"),
]


def _rng(seed_text: str) -> random.Random:
    digest = hashlib.sha256(seed_text.encode("utf-8")).hexdigest()
    return random.Random(int(digest[:12], 16))


def _poly(coeffs: list[int]) -> str:
    """Render a polynomial like 3x^2 - 2x + 5 from low-to-high coefficients."""
    terms = []
    for power, c in enumerate(coeffs):
        if c == 0:
            continue
        sign = "+" if c > 0 else "-"
        mag = abs(c)
        if power == 0:
            body = f"{mag}"
        elif power == 1:
            body = f"{mag}x" if mag != 1 else "x"
        else:
            body = f"{mag}x^{power}" if mag != 1 else f"x^{power}"
        terms.append((sign, body))
    if not terms:
        return "0"
    out = terms[-1][1] if terms[-1][0] == "+" else f"-{terms[-1][1]}"
    for sign, body in reversed(terms[:-1]):
        out += f" {sign} {body}"
    return out


def calculus_problems(rng: random.Random, n: int) -> list[dict[str, Any]]:
    problems = []
    for i in range(n):
        kind = rng.choice(["derivative", "integral", "limit"])
        if kind == "derivative":
            a, b, c = (rng.randint(-5, 5) or 1, rng.randint(-5, 5), rng.randint(-9, 9))
            f = _poly([c, b, a])
            deriv = _poly([b, 2 * a])
            problems.append(
                {
                    "kind": "derivative",
                    "question": f"求导数：f(x) = {f}，求 f'(x)。",
                    "answer": f"f'(x) = {deriv}",
                    "check": "对 x 的各次幂逐项求导：(x^n)' = n·x^(n-1)。",
                }
            )
        elif kind == "integral":
            a, b = rng.randint(1, 4), rng.randint(-4, 4)
            f = _poly([b, a])
            upper = rng.randint(1, 3)
            # ∫0^u (a x + b) dx = a u²/2 + b u
            value = Fraction(a * upper * upper, 2) + b * upper
            problems.append(
                {
                    "kind": "definite-integral",
                    "question": f"计算定积分：∫₀^{upper} ({f}) dx。",
                    "answer": f"{value}（化为小数约 {float(value):.3f}）",
                    "check": f"原函数为 {a}/2·x² + {b}x，代入上下限相减。",
                }
            )
        else:
            a = rng.randint(2, 9)
            problems.append(
                {
                    "kind": "limit",
                    "question": f"求极限：lim(x→0) sin({a}x) / x。",
                    "answer": f"{a}",
                    "check": "lim(x→0) sin(kx)/x = k（重要极限）。",
                }
            )
    return problems


def linear_algebra_problems(rng: random.Random, n: int) -> list[dict[str, Any]]:
    problems = []
    for i in range(n):
        kind = rng.choice(["determinant", "product", "system"])
        if kind == "determinant":
            a, b, c, d = (rng.randint(-5, 5) for _ in range(4))
            det = a * d - b * c
            problems.append(
                {
                    "kind": "determinant",
                    "question": f"求行列式：|{a} {b}; {c} {d}|（2×2）。",
                    "answer": f"{det}",
                    "check": f"det = {a}×{d} − {b}×{c} = {det}。",
                }
            )
        elif kind == "product":
            a, b, c, d = (rng.randint(-3, 3) for _ in range(4))
            e, f_, g, h = (rng.randint(-3, 3) for _ in range(4))
            p11, p12 = a * e + b * g, a * f_ + b * h
            p21, p22 = c * e + d * g, c * f_ + d * h
            problems.append(
                {
                    "kind": "matrix-product",
                    "question": f"计算矩阵乘法：[{a} {b}; {c} {d}] × [{e} {f_}; {g} {h}]。",
                    "answer": f"[{p11} {p12}; {p21} {p22}]",
                    "check": "行乘列：C[i][j] = A 行 i 与 B 列 j 的点积。",
                }
            )
        else:
            x, y = rng.randint(-5, 5), rng.randint(-5, 5)
            a, b = rng.randint(1, 3), rng.randint(1, 3)
            c, d = rng.randint(1, 3), rng.randint(1, 3)
            if a * d == b * c:
                d += 1
            r1, r2 = a * x + b * y, c * x + d * y
            problems.append(
                {
                    "kind": "linear-system",
                    "question": f"解方程组：{a}x + {b}y = {r1}；{c}x + {d}y = {r2}。",
                    "answer": f"x = {x}，y = {y}",
                    "check": "代入验证：两式均成立；行列式不为零故解唯一。",
                }
            )
    return problems


def vocab_problems(
    rng: random.Random, n: int, words: list[tuple[str, str]], language: str
) -> list[dict[str, Any]]:
    problems = []
    picks = rng.sample(words, k=min(n, len(words)))
    for word, gloss in picks:
        problems.append(
            {
                "kind": f"{language}-vocab",
                "question": f"写出单词含义并造句（口头/默写）：{word}",
                "answer": gloss,
                "check": f"释义：{gloss}。跟读三遍，再默写一遍。",
            }
        )
    return problems


def generate_problems(
    subject: str, task_id: str, day: str, n: int
) -> list[dict[str, Any]]:
    """Generate n checkable problems for one task. Deterministic per day."""
    rng = _rng(f"{day}|{task_id}|{subject}")
    key = subject.lower()
    if "calculus" in key or "数学" in subject or "高数" in subject:
        made = calculus_problems(rng, n)
    elif "linear" in key or "线代" in subject or "线性" in subject:
        made = linear_algebra_problems(rng, n)
    elif "english" in key or "英语" in subject or "cet" in key:
        made = vocab_problems(rng, n, ENGLISH_WORDS, "english")
    elif "russian" in key or "俄语" in subject or "俄" in subject:
        made = vocab_problems(rng, n, RUSSIAN_WORDS, "russian")
    else:
        made = [
            {
                "kind": "recall",
                "question": f"不看笔记，复述「{subject}」今天要掌握的 3 个要点，并各举一例。",
                "answer": "自查：要点完整、例子准确、无概念混淆。",
                "check": "合上书复述，卡住的地方就是复习重点。",
            }
            for _ in range(n)
        ]
    for i, problem in enumerate(made, start=1):
        problem["id"] = f"{task_id}-p{i}"
        problem["subject"] = subject
    return made
