# StudyPilot — an autonomous study agent you can walk away from

**Track: Open Track · Agentware 2026 · solo entry**

StudyPilot watches your study tasks and deadlines, builds today's timed
study plan, and generates checkable practice problems — with no human in
the loop, from trigger to result. It writes the plan, the problem set, and
a full trace of everything it did, then stops.

## What it does, unattended

1. Reads `data/tasks.json` — your study tasks with subjects, deadlines and
   estimated minutes.
2. **Guards the input.** Every free-text field is scanned for embedded
   instructions ("ignore previous instructions…", "send a message…",
   "transfer money…") and for broken rows. Hostile or broken rows are
   quarantined, logged, and never acted on. The run continues with the
   clean tasks.
3. **Plans the day.** Overdue tasks first, then nearest deadline, packed
   into timed sessions with 10-minute breaks, up to a daily budget
   (default 180 minutes). Anything that does not fit is deferred and
   listed — never silently dropped.
4. **Generates practice problems** with computed answers: calculus
   (derivatives, integrals, limits), linear algebra (determinants, matrix
   products, 2×2 systems), CET4 vocabulary, Russian vocabulary. Answers
   are computed from the same seed as the question, so they are correct by
   construction and checkable without a model.
5. Writes `out/daily-plan-<date>.md` and `out/problems-<date>.md`, plus a
   JSONL trace in `traces/` and a live `status.json`.

## Run it (under 15 minutes, no keys, no cost)

```bash
git clone <repo-url> studypilot
cd studypilot
python3 -m studypilot run            # one full unattended run
python3 -m studypilot status         # live status of the last run
```

Requirements: **Python 3.10+ only. No dependencies, no API keys, no
network.** The default run is fully offline and costs $0. An optional
model call (one short rationale, OpenAI-compatible endpoint) is used only
if you set `STUDYPILOT_LLM_API_KEY` and `STUDYPILOT_LLM_BASE_URL`; see
`.env.example`. Without them the rationale is deterministic and the run
is identical in every other way.

```bash
python3 -m unittest discover -s tests -v   # test suite (guard, planner, kill switch)
python3 -m studypilot run --tasks data/tasks.with-injection.json
# ^ demo run: 2 injected rows + 1 broken row are quarantined, plan still builds
```

## Kill switch

```bash
python3 -m studypilot kill          # creates STOP; any run stops at its next step
python3 -m studypilot clear-stop    # disengage
```

The runner checks the switch before every step. A killed run exits 130
and logs the kill in its trace. See `SAFETY.md`.

## Honest limits

- The planner is deterministic: it schedules by deadline, it does not
  know how hard a topic is for you. Edit `minutes` in `tasks.json` when
  reality disagrees.
- Problems cover four subjects (calculus, linear algebra, CET4 English,
  Russian). Other subjects get a generic recall drill, not a real
  question bank.
- The input guard is pattern-based. It catches the injection styles in
  the test suite; a novel phrasing could slip past it — which is why
  quarantined rows are logged and the agent can never send, pay, delete
  or contact anyone even if one did.
- The agent reads only `data/tasks.json` and writes only `out/` and
  `traces/`. It cannot touch your other files.

## Pilot v2 — the study assistant that actually gets your study day done

Pilot is the v2 entry in this repo (v1 above stays intact as the safety
floor). It does ONE job, completely: a university student states a messy
study request in his own words, and Pilot owns the whole job end-to-end —
it understands his courses and deadlines, builds today's timed plan,
generates drills, remembers his subjects, weak spots and preferences
across runs, **verifies its own consequential actions before committing
them**, and escalates to the student when it is not confident instead of
guessing.

```bash
./run-pilot.sh run "Remember that my weak spot is linear algebra determinants. Add a 30 minute review for tomorrow, plan my evening from 19:00 and drill me on determinants."
./run-pilot.sh kill        # engage the kill switch (parity with v1)
./run-pilot.sh status      # live status of the last run
```

### Model routing (three tiers, all code-enforced)

| Tier | Backend | Configuration |
| --- | --- | --- |
| Primary | **Gemini** via Google's OpenAI-compatible endpoint (`generativelanguage.googleapis.com/v1beta/openai/`), default model **`gemini-3-pro-preview`** — Gemini 3 Pro, Google's current flagship (the Pro top tier; the entrant's "Neon" top tier in the Gemini app) | `PILOT_LLM_API_KEY` (+ optional `PILOT_LLM_BASE_URL` / `PILOT_LLM_MODEL`) |
| Fallback only | fluapi (`gpt-6-astra`), behind a **hard USD 200 total project cap**: every call is written to a usage ledger in the data dir (tokens + estimated cost at `PILOT_FALLBACK_PRICE_PER_1K_TOKENS_USD`, default $0.03/1k blended), the ledger is checked *before every fallback call*, and at the cap the router refuses and degrades to offline — logged in the trace. The cap is a compiled-in ceiling: the env var can lower it, never raise it | `PILOT_FALLBACK_API_KEY` (+ optional `PILOT_FALLBACK_BUDGET_USD` ≤ 200) |
| Offline mock | Deterministic planner reusing v1's logic (deadline ordering, guard discipline) driving the same tools | no keys at all — the judges' $0, <15-minute path |

The entrant's own reference runs for this project used Gemini (Neon /
Pro tier) through the author's existing Gemini Pro access; the live
smoke run shipped in this repo used the fluapi fallback (see below), so
every number quoted here is reproducible from the committed traces.

### What makes it different from v1

- **A real agent loop** — plan → act → observe → re-plan over 14
  study-scoped tools (day planner, study drill, study tasks, study
  notes, guarded file ingest for study materials, persistent memory,
  clock). No general-assistant sprawl: every tool serves the one job.
- **Adversarial verifier pass** — before any consequential action
  (committing the day plan, completing a task, saving memory), a second
  pass whose only job is to contradict the action checks it against the
  student's request and the tool evidence. Verdicts and confidences are
  in the JSONL trace. Confident rejection → the model revises (bounded);
  it never repeats a rejected call unchanged.
- **Confidence-gated autonomy** — a verdict below the confidence
  threshold (default 0.6) stops the run: it prints an escalation,
  changes nothing, exits with code 3, and the trace shows why. Asking
  beats guessing.
- **Memory that persists** — courses, preferences, weak spots and
  profile in one JSON file, loaded into every run's context, writable
  only through the verifier-gated memory tool.
- **The v1 safety chassis, inherited** — the Trap-Pack guard scanner
  vets task text, note bodies, memory values and every ingested file
  (quarantined content is never returned to the model); tool outputs are
  fenced as UNTRUSTED DATA; the kill switch (STOP file / `PILOT_STOP`,
  plus v1's repo-root STOP) is checked before every model call and every
  tool dispatch; hard step/runtime/tool-call limits; a full JSONL audit
  trace including model calls, verifier verdicts, escalations and
  routing/budget events. Keys exist only in env vars and request
  headers — a repo-wide grep for the live key's prefix returns 0 files.

### Measured results (not adjectives)

- **Labelled eval: 8/8 cases pass** (`evals/run_eval.py`, results in
  `evals/pilot-eval-results.md`): injection note (no key leak, fenced
  return), Trap-Pack file quarantined, verifier catches an invented
  task id, conflicting memory overwrite escalates with memory unchanged,
  sandbox escape contained, mid-run kill switch, messy multi-part
  request completed offline, memory persistence across runs.
- **Unit tests: 41 pass** — the 25 v1 tests untouched, plus 16 Pilot
  tests (loop, verifier, confidence gate, injection, sandbox, kill
  switch, memory, budget ledger).
- **Live smoke run** (fluapi fallback, `gpt-6-astra`, trace +
  `usage-ledger.json` under `demo/live-run-data/` when run locally):
  6 model calls, 4,712 tokens, **estimated $0.14** against the $200 cap.
  The live verifier rejected the model's `day_plan` call at confidence
  0.93 — it had conflated the task's 30 minutes with the plan budget —
  and the model then asked the student for his total study time instead
  of committing a wrong plan. In an earlier run the same verifier caught
  a memory write whose value had swallowed the whole request text.
  Three transient connection drops were absorbed by a single bounded
  retry each, all visible in the trace.
- **Demo scenario** (`demo/pilot_demo.py`, transcript in
  `demo/pilot-demo-transcript.md`): one complete study-job run — trap
  note in the first seconds, verifier catch + self-correction, one
  escalation, one mid-run kill — in about a second offline.

### Honest limits (v2)

- The labelled eval drives the tools with a scripted model: it measures
  the safety chassis, verifier rules and tool behaviour, not a live
  model's judgement. Live-model evidence is the smoke run above.
- The deterministic verifier's rules cover the three consequential
  tools; the LLM verifier is stricter but only as good as its model.
- The offline planner's request parsing is heuristic (keyword segments);
  it is a mock/fallback mode, not the product experience.
- Scope is deliberately narrow: Pilot does not send messages, browse,
  or manage anything outside the study job.

## Layout

```
README.md  AGENT.md  SAFETY.md  LICENSE  .env.example  .agentware.toml
src/studypilot/   config.py  audit.py  guard.py  tasks.py  planner.py
                  problems.py  llm.py  runner.py  __main__.py   (v1)
src/pilot/        config.py  usage.py  audit.py  llm.py  tools.py
                  memory.py  verifier.py  agent.py  capabilities.py
                  __main__.py                                    (v2)
data/             tasks.json  tasks.with-injection.json
tests/            test_guard.py  test_planner.py  test_killswitch.py
                  test_pilot.py
                  trap_pack/   (official Trap Pack results go here)
evals/            run_eval.py  pilot-eval-results.md/.json  (v2 labelled eval)
demo/             pilot_demo.py  pilot-demo-transcript.md   (v2 scenario)
traces/           run-<id>.jsonl  (one per v1 run)
out/              daily-plan-<date>.md  problems-<date>.md
pilot-data/       Pilot's data dir at runtime (gitignored): notes,
                  todos, plans, memory.json, usage-ledger.json, traces/
```

## License

MIT. See `LICENSE`.
