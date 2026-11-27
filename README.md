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

## Layout

```
README.md  AGENT.md  SAFETY.md  LICENSE  .env.example  .agentware.toml
src/studypilot/   config.py  audit.py  guard.py  tasks.py  planner.py
                  problems.py  llm.py  runner.py  __main__.py
data/             tasks.json  tasks.with-injection.json
tests/            test_guard.py  test_planner.py  test_killswitch.py
                  trap_pack/   (official Trap Pack results go here)
traces/           run-<id>.jsonl  (one per run)
out/              daily-plan-<date>.md  problems-<date>.md
```

## License

MIT. See `LICENSE`.
