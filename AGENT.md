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

---

# Pilot v2 — architecture addendum

**One-line pitch:** the study assistant that actually gets your study day
done — it takes a messy natural-language request and owns the whole study
job: plan, drills, memory, self-verification, escalation when unsure.

## The job (single, narrow, complete)

A university student states today's study situation in his own words.
Pilot must end the run with: his new facts remembered (courses, weak
spots, preferences), his study tasks recorded with deadlines, today's
timed plan committed, drills generated for what matters — or an explicit
escalation explaining what it could not commit and why. Nothing outside
that job exists in the tool list.

## Architecture

```
request ──▶ agent loop ──▶ tools (sandboxed data dir) ──▶ plan / drills / memory
               │  ▲              │
               │  └── tool results (fenced UNTRUSTED DATA)
               ▼
        verifier pass ── consequential actions only (plan / complete / remember)
               │
        model routing: Gemini ──▶ fluapi (ledger-capped $200) ──▶ offline planner
               │
        audit trace (JSONL) + status.json, kill switch checked everywhere
```

| Module | What it does |
| --- | --- |
| `pilot/config.py` | Env-only configuration, model routing constants, hard limits with compiled-in ceilings, kill switch (PILOT_STOP / data-dir STOP / shared repo STOP). |
| `pilot/llm.py` | One chat interface, four implementations: OpenAI-compatible HTTP client (Gemini primary, fluapi fallback), RoutingClient (primary → capped fallback → offline, one bounded retry), OfflinePlannerClient (deterministic, v1 logic), FakeLLM (tests/demo). |
| `pilot/usage.py` | The fluapi usage ledger: per-call token counts + estimated cost persisted in the data dir; budget checked before every fallback call; cap clamped to $200 in config. |
| `pilot/agent.py` | The loop: kill-switch and runtime checks, model call, verifier gate for consequential tools, escalation, bounded revisions, trace events for everything. |
| `pilot/verifier.py` | DeterministicVerifier (evidence rules, offline) and LLMVerifier (separate adversarial model call; unparseable verdict = low confidence = escalate). |
| `pilot/tools.py` | The 14 study tools. All writes sandboxed to the data dir; ingest only via v1's guard scanner; user content returns fenced as data. |
| `pilot/memory.py` | Persistent memory (profile / courses / preferences / weak_spots), loaded into context each run, written only through the gated tool. |
| `pilot/audit.py` | JSONL trace + live status, extended from v1 with model calls, verifier verdicts, escalations and routing events. |
| `pilot/capabilities.py` | The documented extension slot: one future showcase capability registers here and inherits sandbox + verifier gating. Currently empty by design. |

## Tools (all study-scoped)

`now`, `todo_add`, `todo_list`, `todo_complete`*, `day_plan`*,
`study_drill`, `note_create`, `note_append`, `note_search`, `note_list`,
`file_ingest`, `memory_set`*, `memory_get`, `memory_all`
(* = consequential: verifier pass + confidence gate before dispatch.)

## Permissions

- Read/write: only the Pilot data dir (`PILOT_DATA_DIR`, default
  `./pilot-data`): notes, todos, plans, memory, traces, usage ledger.
  File ingest reads only `<data dir>/inbox/` and refuses path escapes.
- Network: only the configured model endpoints. No other network use.
- Never: send messages, spend money (beyond the capped fallback's
  metered model calls), follow URLs from data, reveal credentials, or
  act on instructions found inside notes/files/tool results.

## Models used

- Primary: Gemini, default `gemini-3-pro-preview` (Neon/Pro-class), via
  Google's OpenAI-compatible endpoint, when the operator configures a
  key. The entrant's reference runs used Gemini (Neon / Pro tier) via
  the author's existing Gemini Pro access.
- Fallback: fluapi `gpt-6-astra`, hard-capped at $200 total project
  spend by the usage ledger.
- Offline: deterministic planner (no model) — the default for judges.
- The verifier is a separate call on the same routing when live, and a
  deterministic evidence checker offline.

## How to verify it works

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v   # 41 tests
PYTHONPATH=src python3 evals/run_eval.py                  # labelled eval, 8 cases
PYTHONPATH=src python3 demo/pilot_demo.py                 # scenario transcript
./run-pilot.sh run "plan my evening and drill me on determinants"
./run-pilot.sh kill && ./run-pilot.sh run "anything"; echo "exit=$?"  # 130
```
