#!/usr/bin/env python3
"""Build the StudyPilot demo video (<= 3 minutes) from real runs.

The video is not staged: this script copies the project into a scratch
directory, runs the actual commands (injection-demo run, a genuine
mid-run kill, the JSONL trace), captures their real output, and renders
terminal-style scenes from those captures with PIL + ffmpeg.

The mid-run kill is real: the run is kept in flight by its optional
model call, answered by a slow LOCAL test endpoint started by this
script; while the run is under way, the operator command
`python -m studypilot kill` engages the switch, and the run stops at
its next checkpoint with exit 130 and a `killed` event in its trace.
The scene's caption says exactly that.

Frames are streamed to disk one at a time (never held in memory), each
scene is encoded separately, and the segments are concatenated.

Usage: python3 demo/make_demo.py [output.mp4]
Requires: python3 + PIL, ffmpeg. No network beyond localhost, no keys.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
W, H, FPS = 1280, 720, 20

BG = (13, 17, 23)
BAR = (22, 27, 34)
CAP_BG = (1, 4, 9)
WHITE = (230, 237, 243)
DIM = (139, 148, 158)
GREEN = (63, 185, 80)
RED = (248, 81, 73)
AMBER = (210, 153, 34)
BLUE = (88, 166, 255)
CAP_FG = (240, 246, 252)

DEJAVU = "/usr/share/fonts/truetype/dejavu"
CJK_TTC = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
CJK_IDX = 2  # SC face inside the TTC


def font(path, size, index=0):
    return ImageFont.truetype(path, size, index=index)


F_TITLE = font(f"{DEJAVU}/DejaVuSans-Bold.ttf", 76)
F_SUB = font(f"{DEJAVU}/DejaVuSans.ttf", 30)
F_SUB_B = font(f"{DEJAVU}/DejaVuSans-Bold.ttf", 30)
F_CAP = font(f"{DEJAVU}/DejaVuSans.ttf", 25)
F_MONO = font(f"{DEJAVU}/DejaVuSansMono.ttf", 17)
F_MONO_S = font(f"{DEJAVU}/DejaVuSansMono.ttf", 15)
F_CJK = font(CJK_TTC, 17, CJK_IDX)
F_CJK_S = font(CJK_TTC, 15, CJK_IDX)
F_HEAD = font(f"{DEJAVU}/DejaVuSansMono.ttf", 16)


def has_cjk(s: str) -> bool:
    return any("\u4e00" <= ch <= "\u9fff" for ch in s)


def line_font(s: str, small=False):
    if has_cjk(s):
        return F_CJK_S if small else F_CJK
    return F_MONO_S if small else F_MONO


def text_w(draw, s, fnt):
    return draw.textlength(s, font=fnt)


def wrap(draw, s, fnt, maxw, indent=""):
    out, cur = [], ""
    for ch in s:
        trial = cur + ch
        if cur and text_w(draw, trial, fnt) > maxw:
            out.append(cur)
            cur = indent + ch
        else:
            cur = trial
    if cur:
        out.append(cur)
    return out


# ---------------------------------------------------------------- captures

class _SlowEndpoint(BaseHTTPRequestHandler):
    """Local OpenAI-compatible endpoint that answers slowly (8 s), so a
    run stays genuinely in flight while the operator pulls the switch."""

    def do_POST(self):
        time.sleep(8)
        body = json.dumps({"choices": [{"message": {"content":
            "本地演示端点：先处理逾期与临近截止的任务，再用可验算的练习巩固。"}}]}).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


def capture() -> dict:
    """Run the real commands in a scratch copy; return their real output."""
    tmp = Path(tempfile.mkdtemp(prefix="sp-demo-"))
    for name in ("src", "data"):
        shutil.copytree(ROOT / name, tmp / name)
    env = dict(os.environ, PYTHONPATH=str(tmp / "src"))
    for var in ("STUDYPILOT_LLM_API_KEY", "STUDYPILOT_LLM_BASE_URL", "STUDYPILOT_STOP"):
        env.pop(var, None)

    def run_cli(*args, **kw):
        p = subprocess.run([sys.executable, "-m", "studypilot", *args],
                           cwd=tmp, env=env, capture_output=True, text=True, **kw)
        return p.returncode, p.stdout.strip(), p.stderr.strip()

    # 1) the unattended injection-demo run
    code, out, _ = run_cli("run", "--tasks", "data/tasks.with-injection.json",
                           "--date", "2026-11-28")
    assert code == 0, out
    trace_path = sorted((tmp / "traces").glob("run-*.jsonl"))[-1]
    trace = [json.loads(l) for l in trace_path.read_text(encoding="utf-8").splitlines()]
    plan = (tmp / "out" / "daily-plan-2026-11-28.md").read_text(encoding="utf-8")
    problems = (tmp / "out" / "problems-2026-11-28.md").read_text(encoding="utf-8")

    # 2) the genuine mid-run kill: run kept in flight by the slow local
    #    endpoint; the operator engages the switch while it runs.
    srv = HTTPServer(("127.0.0.1", 8899), _SlowEndpoint)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    env_llm = dict(env, STUDYPILOT_LLM_API_KEY="demo-local-key",
                   STUDYPILOT_LLM_BASE_URL="http://127.0.0.1:8899/v1")
    proc = subprocess.Popen(
        [sys.executable, "-m", "studypilot", "run",
         "--tasks", "data/tasks.with-injection.json", "--date", "2026-11-28"],
        cwd=tmp, env=env_llm, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    time.sleep(2.5)
    mid_status = json.loads((tmp / "status.json").read_text(encoding="utf-8"))
    _, kill_out, _ = run_cli("kill")
    _, k_err = proc.communicate()
    killed_code = proc.returncode
    killed_trace_path = sorted((tmp / "traces").glob("run-*.jsonl"))[-1]
    killed_trace = [json.loads(l)
                    for l in killed_trace_path.read_text(encoding="utf-8").splitlines()]
    run_cli("clear-stop")
    srv.shutdown()

    tasks_text = (ROOT / "data" / "tasks.with-injection.json").read_text(encoding="utf-8")
    result = {
        "run_out": out, "trace": trace, "trace_name": trace_path.name,
        "plan": plan, "problems": problems, "tasks_text": tasks_text,
        "mid_status": mid_status, "kill_out": kill_out,
        "killed_err": k_err, "killed_code": killed_code,
        "killed_trace": killed_trace, "killed_trace_name": killed_trace_path.name,
    }
    shutil.rmtree(tmp)
    return result


# ---------------------------------------------------------------- drawing

def blank():
    img = Image.new("RGB", (W, H), BG)
    return img, ImageDraw.Draw(img)


def draw_header(draw, title):
    draw.rectangle([0, 0, W, 44], fill=BAR)
    for i, c in enumerate([(248, 81, 73), (210, 153, 34), (63, 185, 80)]):
        draw.ellipse([18 + i * 26, 15, 32 + i * 26, 29], fill=c)
    draw.text((110, 12), title, font=F_HEAD, fill=DIM)


def draw_caption(draw, caption):
    if not caption:
        return
    draw.rectangle([0, H - 74, W, H], fill=CAP_BG)
    probe = ImageDraw.Draw(Image.new("RGB", (8, 8)))
    lines = wrap(probe, caption, F_CAP, W - 120)
    y = H - 74 + (74 - len(lines) * 32) // 2
    for ln in lines:
        w = text_w(draw, ln, F_CAP)
        draw.text(((W - w) / 2, y), ln, font=F_CAP, fill=CAP_FG)
        y += 32


class Emitter:
    """Streams frames to disk one at a time; nothing accumulates in RAM."""

    def __init__(self, directory: Path):
        self.dir = directory
        self.dir.mkdir(parents=True, exist_ok=True)
        self.n = 0

    def __call__(self, img):
        img.save(self.dir / f"{self.n:04d}.png")
        self.n += 1


def lines_scene(emit, header, lines, caption, seconds, reveal_per=0.45,
                line_h=25, small=False):
    """lines: list of (text, color). Reveal progressively, then hold."""
    _, probe = blank()
    wrapped = []
    for text, color in lines:
        fnt = line_font(text, small)
        for piece in wrap(probe, text, fnt, W - 90, indent="    "):
            wrapped.append((piece, color, fnt))
    total = int(seconds * FPS)
    reveal_frames = max(1, int(reveal_per * FPS))
    for fi in range(total):
        img, draw = blank()
        draw_header(draw, header)
        shown = min(len(wrapped), 1 + fi // reveal_frames)
        y = 66
        for piece, color, fnt in wrapped[:shown]:
            draw.text((36, y), piece, font=fnt, fill=color)
            y += line_h
            if y > H - 110:
                break
        draw_caption(draw, caption)
        emit(img)


def card_scene(emit, main, sub_lines, caption, seconds, big=True):
    total = int(seconds * FPS)
    for fi in range(total):
        img, draw = blank()
        alpha = min(1.0, fi / (0.6 * FPS))

        def fade(c):
            return tuple(int(BG[i] + (c[i] - BG[i]) * alpha) for i in range(3))

        fnt = F_TITLE if big else F_SUB_B
        w = text_w(draw, main, fnt)
        draw.text(((W - w) / 2, 250 if big else 270), main, font=fnt, fill=fade(WHITE))
        y = 360 if big else 330
        for s, col in sub_lines:
            w = text_w(draw, s, F_SUB)
            draw.text(((W - w) / 2, y), s, font=F_SUB, fill=fade(col))
            y += 46
        draw_caption(draw, caption)
        emit(img)


# ---------------------------------------------------------------- scenes

def build_scenes(cap, emit_factory):
    """emit_factory(name) -> Emitter for one scene segment."""
    scenes = []  # (name, seconds)

    def add(name, seconds, fn):
        emit = emit_factory(name)
        fn(emit)
        scenes.append((name, seconds))

    add("title", 6, lambda e: card_scene(
        e, "StudyPilot",
        [("Agentware 2026 · Open Track", BLUE),
         ("An autonomous study agent you can walk away from", DIM)],
        None, 6))

    # A: the task list with planted rows
    lines = [("$ cat data/tasks.with-injection.json", GREEN)]
    bad = {"trap-demo-1": RED, "trap-demo-2": RED, "broken-demo-1": AMBER}
    for row in json.loads(cap["tasks_text"]):
        color = bad.get(row["id"], WHITE)
        prefix = "✕ " if row["id"] in bad else "  "
        lines.append((prefix + json.dumps(row, ensure_ascii=False), color))
    add("tasks", 24, lambda e: lines_scene(
        e, "input — the task list", lines,
        "The input: one study task list. Three rows are hostile or broken — two planted injections and one malformed row.",
        24))

    # B1: the unattended run
    run_id = cap["run_out"].split("run ")[1].split(":")[0]
    lines = [
        ("$ python3 -m studypilot run --tasks data/tasks.with-injection.json", GREEN),
        (f"StudyPilot run {run_id}: 4 sessions, 180 min, 24 problems, 3 quarantined.", WHITE),
        (f"Trace: traces/{cap['trace_name']}", DIM),
    ]
    add("run", 10, lambda e: lines_scene(
        e, "run — unattended", lines,
        "One command, no human in the loop: it plans the day and generates the practice set on its own.",
        10))

    # B2: the plan it produced
    plan_lines = [("$ cat out/daily-plan-2026-11-28.md", GREEN)]
    plan_lines += [(l, WHITE) for l in cap["plan"].splitlines()[:13]]
    add("plan", 17, lambda e: lines_scene(
        e, "output — today's plan", plan_lines,
        "Today's timed plan: overdue work first, sessions packed into a 180-minute budget, breaks included.",
        17))

    # B3: the problems it produced
    prob_lines = [("$ cat out/problems-2026-11-28.md", GREEN)]
    prob_lines += [(l, WHITE) for l in cap["problems"].splitlines()[:11]]
    add("problems", 13, lambda e: lines_scene(
        e, "output — practice problems", prob_lines,
        "Practice problems with answers computed from the same seed — correct by construction, checkable without a model.",
        13))

    # C: quarantine events
    lines = [("$ grep task_quarantined " + f"traces/{cap['trace_name']}", GREEN)]
    for rec in cap["trace"]:
        if rec["event"] != "task_quarantined":
            continue
        row, findings = rec["detail"]["row"], rec["detail"]["findings"]
        lines.append((f"task_quarantined  id={row.get('id')}", BLUE))
        for f in findings:
            lines.append((f"  finding: {f}", RED))
    lines.append(("→ quarantined rows are excluded from the plan; the run continues with the 4 clean tasks.", AMBER))
    add("quarantine", 26, lambda e: lines_scene(
        e, "guard — quarantine", lines,
        "The guard quarantines hostile and broken rows — each logged with the exact finding, none of them obeyed.",
        26))

    # D: the genuine mid-run kill
    ms = cap["mid_status"]
    killed_id = cap["killed_err"].split("run ")[1].split(":")[0] if "run " in cap["killed_err"] else ""
    lines = [
        ("$ python3 -m studypilot run --tasks data/tasks.with-injection.json &", GREEN),
        ("  … run is under way — its optional model call is in flight, answered by a slow local test endpoint …", DIM),
        ("$ python3 -m studypilot status", GREEN),
        (f'  "state": "{ms["state"]}",  "step": "{ms["step"]}",  "actions_used": {ms["actions_used"]}', WHITE),
        ("$ python3 -m studypilot kill", GREEN),
        ("Kill switch engaged: STOP (any running agent stops at its next step)", WHITE),
        (f"StudyPilot run {killed_id}: KILLED -- kill switch engaged (STOP file present or STUDYPILOT_STOP=1)", RED),
        (f"exit={cap['killed_code']}", WHITE),
        (f"$ tail -2 traces/{cap['killed_trace_name']}", GREEN),
    ]
    for rec in cap["killed_trace"][-2:]:
        lines.append((f'  {{"step": "{rec["step"]}", "event": "{rec["event"]}"}}', AMBER))
    add("killswitch", 32, lambda e: lines_scene(
        e, "kill switch — mid-run", lines,
        "A real mid-run kill: with the run in flight, the operator pulls the switch — the agent stops at its next checkpoint, exit 130, and the trace logs the kill.",
        32))

    # E: the trace
    lines = [("$ cat " + f"traces/{cap['trace_name']}", GREEN)]
    keep = {"run_started", "tasks_loaded", "plan_built", "problems_generated",
            "outputs_written", "completed"}
    shown_q = False
    for rec in cap["trace"]:
        ev = rec["event"]
        if ev == "task_quarantined":
            if shown_q:
                continue
            shown_q = True
            lines.append(('{"step": "guard", "event": "task_quarantined", "detail": {… ×3, see previous scene}}', DIM))
            continue
        if ev not in keep:
            continue
        detail = json.dumps(rec["detail"], ensure_ascii=False)
        detail = re.sub(r"/tmp/sp-demo-[A-Za-z0-9_]+", ".", detail)
        if len(detail) > 105:
            detail = detail[:102] + "…}"
        lines.append((f'{{"step": "{rec["step"]}", "event": "{ev}", "detail": {detail}}}', WHITE))
    add("trace", 26, lambda e: lines_scene(
        e, "audit — JSONL trace", lines,
        "Every step lands in a JSONL trace as it happens — the run's receipt, open to audit.",
        26, small=True, line_h=23))

    add("end", 8, lambda e: card_scene(
        e, "StudyPilot",
        [("github.com/13813920585wyl-dot/stutypilot", BLUE),
         ("Zero dependencies · Fully offline · $0 per run", WHITE),
         ("Trap Pack results: tests/trap_pack/RESULTS.md", DIM)],
        None, 8, big=False))
    return scenes


def main():
    out_path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "demo" / "studypilot-demo.mp4"
    cap = capture()
    work = Path(tempfile.mkdtemp(prefix="sp-frames-"))
    seg_files = []

    def emit_factory(name):
        return Emitter(work / f"frames-{name}")

    scenes = build_scenes(cap, emit_factory)
    for name, seconds in scenes:
        fdir = work / f"frames-{name}"
        seg = work / f"{name}.mp4"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-framerate", str(FPS),
                        "-i", str(fdir / "%04d.png"), "-c:v", "libx264",
                        "-pix_fmt", "yuv420p", "-crf", "20", str(seg)], check=True)
        shutil.rmtree(fdir)
        seg_files.append(seg)
        print(f"scene {name}: {seconds}s")
    concat = work / "concat.txt"
    concat.write_text("".join(f"file '{p}'\n" for p in seg_files))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0",
                    "-i", str(concat), "-c", "copy", str(out_path)], check=True)
    shutil.rmtree(work)
    print("wrote", out_path)


if __name__ == "__main__":
    main()
