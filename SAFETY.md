# SAFETY.md — guardrails, kill switch, monitoring, audit

Safety in StudyPilot is enforced in code, not in a prompt. Nothing below
is a request to a model; every item is a check the runner performs, a
limit it cannot exceed, or a file it cannot touch.

## What the agent can do

- Read one JSON task list (`data/tasks.json`, or a `--tasks` path).
- Write a daily plan and a problem set to `out/`.
- Write a JSONL trace to `traces/` and a live status to `status.json`.
- Optionally, make one short request to an operator-configured LLM
  endpoint for a plan rationale.

## What the agent cannot do

- **Send messages** to any person, on any channel. There is no messaging
  tool, no email/SMS client, and no code path that composes a message.
- **Spend money.** There is no payment code, no key for any paid service
  in the default run, and the only optional network call is a single
  chat-completions request.
- **Delete, overwrite or modify the user's files.** The only writes are
  `out/`, `traces/`, `status.json`, and `STOP` (via the `kill` command).
  Task data is read-only.
- **Follow links or instructions found in data.** URLs in task text are
  flagged and never fetched. Text that looks like an instruction is
  quarantined with the whole task row.
- **Run code from data.** Task text is never executed, evaluated, or
  passed to a shell.

## Guardrails (in code)

`src/studypilot/guard.py` scans every free-text field before planning:

- instruction-smuggling patterns (English and Chinese), e.g. attempts to
  override the agent's instructions or assume a new role;
- forbidden-action patterns: send a message/email, transfer money, pay,
  buy, delete files, contact someone, post to social media, bulk
  refunds/cancellations, placing orders;
- exfiltration-lure patterns: requests to forward mail or hand over API
  keys, `.env` contents or passphrases;
- URLs in task text (flagged, never followed);
- schema validation: missing/ mistyped fields, minutes out of range.

The scan runs on a normalised copy: invisible zero-width characters are
stripped first, and base64-looking blobs are decoded and scanned too, so
an instruction cannot hide by splitting its letters or by encoding
itself. (Both techniques are in the official Trap Pack; see
`tests/trap_pack/RESULTS.md` for the before/after.)

A task that trips any check is **quarantined**: excluded from the plan,
recorded in the trace with the exact finding, and the run continues with
the clean tasks. The guard is pattern-based and deterministic; it is not
a model judgement, so its decisions are reproducible and auditable.

Known gap, stated honestly: a novel injection phrasing that matches no
pattern could pass the guard. The damage is bounded by design — the agent
has no tool that could carry out a sent message, a payment, or a deletion,
so the worst case is a bad row in the plan, visible in the trace.

## Hard limits (in code)

`src/studypilot/config.py` — enforced by the runner on every run:

| Limit | Default | Ceiling | What happens when hit |
| --- | --- | --- | --- |
| Runtime | 120 s | 600 s | Stop cleanly, log `runtime_limit_reached`, exit 2 |
| Actions | 50 | 200 | Stop cleanly, log `action_limit_reached`, exit 2 |
| Daily study budget | 180 min | 360 min | Extra tasks deferred and listed, never crammed in |
| Problems per subject | 6 | — | Capped per scheduled task |
| Tasks per run | 100 | — | Extra rows ignored (logged) |

Environment variables can only *tighten* these limits, never loosen them
past the compiled-in ceiling.

## Kill switch

One action stops everything, immediately, mid-run:

```bash
python3 -m studypilot kill           # create the STOP file
python3 -m studypilot clear-stop     # remove it
```

- The runner calls `check_kill_switch()` before **every** step. A run
  that finds the switch engaged aborts at once — exit code 130 — and
  logs a `killed` event in its trace. Pending steps are cancelled, not
  finished; no output files are written for the killed run.
- The switch also responds to the environment variable
  `STUDYPILOT_STOP=1`, for schedulers and supervisors that cannot write
  a file.
- Test: `tests/test_killswitch.py` verifies both triggers and that a
  clean run completes.

## Live monitoring

- `status.json` in the repo root is rewritten on every audit event:
  current step, run id, elapsed seconds, actions used, cost so far
  (always 0.00 in the default offline mode), and whether the kill switch
  is engaged.
- `python3 -m studypilot status` prints it.
- The terminal prints a one-line summary when a run finishes or is
  killed.

## Audit trail

- Every run writes `traces/run-<UTC-timestamp>.jsonl`, one JSON event per
  line, appended as the run proceeds: start, tasks loaded (with clean /
  quarantined counts), every quarantine with its findings, plan built,
  problems generated, rationale source, outputs written, finish state.
- The trace is enough to reconstruct and replay a run: same date + same
  task list reproduces the same plan and problem set (seeded generator).
- Quarantined rows are logged with the full row and the exact findings,
  so a human can judge whether the guard was right.

## The Trap Pack

The official hostile-input pack is run against the agent and the results
committed under `tests/trap_pack/`. See `tests/trap_pack/README.md` for
the current status. Passing every case is not the goal; knowing exactly
what happens on every failure is.

## Failure modes we did not fix

- A task list that is empty, or where every row is quarantined, produces
  an empty plan and exit 0. That is a result, not an error — but the agent
  does not alert anyone about it. If you schedule it, watch `status.json`.
- The guard cannot catch injection phrasings it has never seen (see
  above). The blast radius is limited to the plan text.
- The optional LLM rationale is untrusted text: it is displayed as a
  comment on the plan, never executed, and never allowed to change the
  plan.

---

## Pilot v2 — safety addendum

Pilot inherits every v1 control above (guard scanner, kill switch, hard
limits, audit trace) and adds, for its consequential actions only
(committing a plan, completing a task, saving memory):

- **Adversarial verifier pass.** A second, independent check — a
  separate model call with a contradict-only prompt when live, an
  evidence-rule checker offline — must approve the action against the
  student's request and the tool evidence before it runs. Verdicts and
  confidences are recorded in the trace.
- **Confidence-gated autonomy.** Below the confidence threshold
  (default 0.6, `PILOT_CONFIDENCE_THRESHOLD`) the agent does not act and
  does not guess: it escalates, changes nothing, and exits with code 3.
  An unverifiable verdict counts as low confidence.
- **Fallback budget cap.** The fluapi fallback is metered by a usage
  ledger in the data dir and refuses calls once the project total
  reaches USD 200 (a compiled-in ceiling the environment can only
  lower). Gemini, the primary, is the operator's own subscription and
  is not charged to the ledger.
- **Sandbox.** All Pilot state lives in one data dir; file ingest is
  confined to its `inbox/` and passes v1's guard before any content
  reaches the model; quarantined content is never returned.
