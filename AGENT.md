# AGENT.md — StudyPilot architecture

**Track:** Open Track
**One-line pitch:** an autonomous study agent that plans your day and
drills you on it, then stops — with a kill switch and a receipt for
everything it did.

## The job

A student hands the agent a list of study tasks with deadlines. The agent
runs unattended — on a schedule, or on demand — and produces three things:
today's timed plan, a set of practice problems with answers, and a trace.
It never asks the student anything mid-run, and it never does anything
outside that job.

## Architecture

```
tasks.json ──▶ guard ──▶ planner ──▶ problem generator ──▶ out/*.md
                  │           │               │                 │
                  └──── audit log (JSONL trace) + status.json ──┘
```

Perceive → plan → act → verify, one pass, no loops:

| Stage | Module | What it does |
| --- | --- | --- |
| Perceive | `tasks.py` | Loads `data/tasks.json`. A non-list file or unreadable JSON fails the run loudly (logged, exit 1). |
| Guard | `guard.py` | Scans every text field for instruction-smuggling and forbidden actions (send / pay / transfer / delete / contact), plus URL detection and schema validation. Bad rows are quarantined, never executed. |
| Plan | `planner.py` | Deterministic scheduling: overdue first, then nearest deadline, sessions with 10-minute breaks, hard daily budget. Overflow is deferred and listed. |
| Drill | `problems.py` | Seeded generators per subject. Question and answer are computed together, so the answer key is correct by construction. |
| Explain | `llm.py` | Optional, one short call to an OpenAI-compatible endpoint for a plan rationale. Skipped entirely without keys; any failure falls back to a deterministic rationale. The model never sees quarantined text and is never asked to act. |
| Run | `runner.py` | Orchestrates the five steps, checks the kill switch before each one, enforces runtime/action limits, writes outputs and the trace. |
| Audit | `audit.py` | JSONL trace (one event per line, appended as it happens) + `status.json` live view: current step, actions used, cost so far. |

## Tools

The agent has no external tools in its default configuration. It reads one
local JSON file and writes to two local directories (`out/`, `traces/`).
That is a deliberate design choice: the job does not need the network,
so the network is not in the tool list, and there is nothing for a bad
input to redirect the agent toward.

Optional tool: one HTTP POST to a chat-completions endpoint, only when
the operator configures a key. It is fenced to a 20-second timeout, one
request per run, and failure is a fallback, not a retry.

## Permissions

- Read: `data/tasks.json` (or the `--tasks` path given on the command line).
- Write: `out/` (plan + problems), `traces/` (JSONL trace), `status.json`,
  `STOP` (only via the `kill` command).
- Network: none by default; one optional LLM request (see above).
- Never: send messages, spend money, modify user files, follow URLs found
  in task text, or run anything from task data.

## Models used

- Default run: **no model.** Planning, problems and rationale are
  deterministic code.
- Optional: any OpenAI-compatible chat model, configured by the operator
  (`STUDYPILOT_LLM_MODEL`, default `gpt-4o-mini`). Used for one paragraph
  of rationale only.

## Stack

Python 3.10+, standard library only, zero dependencies. Runs anywhere
Python runs; a judge needs nothing but `python3`.

## How to verify it works

```bash
python3 -m unittest discover -s tests -v
python3 -m studypilot run
cat traces/run-*.jsonl | tail -5
python3 -m studypilot run --tasks data/tasks.with-injection.json
python3 -m studypilot kill && python3 -m studypilot run; echo "exit=$?"
python3 -m studypilot clear-stop
```
