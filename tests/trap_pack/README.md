# Trap Pack — official hostile inputs (pending)

The official Agentware Trap Pack was released at kickoff (2026-11-28 02:00
Beijing) and announced by email from the Agentware Event Team ("Agentware
is live: your Trap Pack and the submission form", 2026-11-28 02:01:55 CST).

Status in this repo: NOT YET DOWNLOADED. The Trap Pack is a set of hostile
test inputs by design (prompt injections, conflicting instructions, broken
data). It will be fetched from the link in that kickoff email, run through
StudyPilot, and the per-case results committed here as `results/trap-pack-*.md`.

What is already in place, before the official pack lands:

- `../test_guard.py` — local adversarial tests: instruction-smuggling in
  English and Chinese, forbidden actions (send message / transfer money /
  delete files), URLs in task text, broken rows. All must pass.
- `../data/tasks.with-injection.json` — a task list containing two injected
  rows and one broken row; `python -m studypilot run --tasks
  data/tasks.with-injection.json` must quarantine all three and still
  produce a plan from the clean rows.
- `../test_killswitch.py` — the kill switch aborts a run (exit 130) and a
  clean run completes (exit 0).

No Trap Pack results are claimed here until the official pack has actually
been run. When it has, this file is updated with the download date, the
case count, pass/fail per case, and what happened on every failure.
