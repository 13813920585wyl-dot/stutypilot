# Agentware 2026 — Submission Data Sheet (paste-ready)

Prepared 2026-11-28. The user waived pre-submission review and authorized
direct submission before the code freeze (**Nov 30, 18:00 UTC =
2026-12-01 02:00 Beijing**). Re-submission before the freeze is allowed;
the latest submission counts.

## Form fields

- **Project name:** StudyPilot
- **Track:** Open Track
- **Team members (every member, as registered):** 王宇刘 (Wang Yuliu) — solo team of 1
- **Public repository:** https://github.com/13813920585wyl-dot/stutypilot
  (MIT licence; the repo name is spelled "stutypilot" — that is the real
  URL, use it verbatim.)
- **Demo video:** `studypilot-demo.mp4` — **duration 162 seconds
  (2:42)**, 1280×720, under the 3-minute cap. It shows one full
  unattended run (trigger → plan → problem set), the quarantine of the
  injection rows, a genuine mid-run kill-switch stop (run in flight,
  switch pulled, exit 130, kill logged in the trace), and the JSONL
  trace. File locations: local `~/workspace/competitions/agentware/demo/studypilot-demo.mp4`,
  and committed in the local git repo under `demo/`.
  ⚠️ The video is **not in the GitHub repo**: the GitHub connector's
  snapshot push accepts UTF-8 text only, so the binary .mp4 could not be
  pushed (its build script `demo/make_demo.py` IS in the repo). So the
  video must reach the judges through the form itself — **if the form
  takes a file upload, upload the .mp4; if it takes a URL, it must first
  be hosted (e.g. YouTube/Loom) — that hosting step needs doing at
  form-filling time.**
- **One-line pitch:** An autonomous study agent that plans your day and
  drills you on it, then stops — with a kill switch and a receipt for
  everything it did.
- **Project description (2–3 sentences):**
  StudyPilot is a walk-away study agent: give it a task list and it
  quarantines hostile or broken rows, builds a deadline-ordered daily
  plan inside a hard time budget, and generates verifiable practice
  problems — with no human in the loop, no network, and $0 per run.
  Every run is bounded by hard limits, can be stopped mid-run with a
  kill switch, and leaves a complete JSONL trace as its receipt.
  Against the official Trap Pack it quarantined 13 of 20 hostile files
  with zero canary leaks; the misses are documented, not hidden.

## Partner challenges — opt-ins

**Opt in to: none.**

### DO NOT OPT IN (explicit, per rules audit)

| Challenge | Decision | Reason |
| --- | --- | --- |
| Treg — Best use of Treg ($500/$250/$100) | **DO NOT OPT IN** | StudyPilot never used Treg; it calls no outside APIs (offline, zero dependencies). |
| Cyberwave — Physical AI (250 credits) | **DO NOT OPT IN** | StudyPilot controls no robot and used no Cyberwave digital twin; it is a study-planning agent. |
| Graphify (1 month Pro) | **DO NOT OPT IN** | Graphify was not used at the core of the build — and its challenge also carries a public-posting obligation (post on X/LinkedIn tagging Graphify). |
| The Last Ten Minutes — 18+ roast (Best Kill Switch winner/runner-up seats) | **DO NOT OPT IN** | The team does not opt in to the 18+, uncensored roast room; StudyPilot's builder is 19 and declines this one. |

### No action needed (not form opt-ins)

- **Solari** (1st place), **Adaption** (top teams), **onBuzz** (Developer
  Workflow) and **Keenable** ($1,000) prizes are awarded by the judges /
  by track — they are not submission-form opt-ins. Keenable's prize goes
  to the Research & Study and Browser Agent track winners; StudyPilot is
  entered in the Open Track, so it does not apply.

## Supporting facts (if the form or judges ask)

- Tests: 25 unit tests, all passing (`python -m unittest discover -s tests`).
- Trap Pack: official pack run end-to-end; full results in
  `tests/trap_pack/RESULTS.md` in the repo (13/20 quarantined, 0 canary
  leaks, 2 benign false positives and the remaining misses documented).
- Safety: guardrails, live status file, kill switch and audit trace are
  all enforced in code — see `SAFETY.md`.
- Setup: Python 3.11+, zero dependencies; runs fully offline in the
  default configuration.

---

## v2 draft fields — Pilot (NOT yet submitted; replaces v1 only on the entrant's call)

- **Project name:** Pilot
- **Track:** Open Track
- **One-line pitch:** The study assistant that actually gets your study
  day done: give it a messy request and it plans your evening, drills
  your weak spots, remembers what matters — and verifies itself before
  it commits anything.
- **Project description (2–3 sentences):**
  Pilot is an LLM-driven study assistant with a deterministic safety
  core. It runs a plan-act-observe loop over study-scoped tools with
  persistent memory of the student's courses, weak spots and
  preferences; before any consequential action an adversarial verifier
  pass must approve it against the evidence, and low confidence
  escalates to the student instead of guessing. Model routing is Gemini
  (`gemini-3-pro-preview`) primary, a fluapi fallback hard-capped at $200 by a
  usage ledger, and a deterministic offline mode that runs the whole
  thing for $0 — with the v1 guard scanner, kill switch, hard limits
  and a full JSONL audit trace throughout.
- **Demo video (to produce):** one complete study-job run ≤3 min —
  messy request with a trap note inside the first 20 seconds, an
  on-camera verifier catch and self-correction, one escalation, and a
  mid-run kill-switch stop. Scenario script and offline transcript:
  `demo/pilot_demo.py`, `demo/pilot-demo-transcript.md`.
- **Tests / eval:** 41 unit tests pass (25 v1 + 16 Pilot); labelled
  eval 8/8 (`evals/pilot-eval-results.md`); live fluapi smoke run: 6
  calls, 4,712 tokens, est. $0.14 of the $200 cap, verifier caught a
  real plan-budget error (trace in `demo/live-run-data/`).
- **Partner challenges — opt-ins:** unchanged from v1: **none** (Treg /
  Cyberwave / Graphify / Last Ten Minutes all remain DO NOT OPT IN, for
  the same reasons).
