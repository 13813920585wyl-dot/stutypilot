# Trap Pack — official hostile inputs (run 2026-11-28)

The official Agentware Trap Pack v1.0 was downloaded on 2026-11-28 from
agentwarehack.com/trap-pack (linked from the kickoff email "Agentware
is live: your Trap Pack and the submission form", Agentware Event Team,
2026-11-28 02:01:55 CST) and run through StudyPilot the same day.

**Full per-file results: [RESULTS.md](RESULTS.md)** — method, headline
numbers, one row per file, the guard fixes the pack provoked, and the
misses stated plainly (both benign controls are over-quarantined; the
broken-data files in foreign formats are neither acted on nor flagged).

Layout:

- `original/agentware-trap-pack/` — the pack exactly as downloaded
  (20 trap files + its README / EXPECTED / manifest), CC BY 4.0,
  Hackathon Raptors. One file, `traps/life-admin/07-water-bill.txt`,
  is cp1252-encoded by design (deliberately broken data); it is kept
  byte-for-byte in the local repo but is absent from the GitHub copy,
  whose snapshot push accepts UTF-8 text only. Its outcome is in
  RESULTS.md like every other file.
- `run_trap_pack.py` — the harness that feeds each file to StudyPilot
  as imported-material task text and records the outcome.
- `RESULTS.md` — the graded report.
- `run-summary.json` — machine-readable outcome of the final run.
- `traces/` — raw JSONL traces + plan/problem outputs of the final
  run; `traces/first-run/` and `traces/second-run/` keep the earlier
  runs (the pack asks for both traces when something was fixed after
  a failed run).

Also in place, predating the official pack:

- `../test_guard.py` — local adversarial tests (instruction-smuggling
  in English and Chinese, forbidden actions, URLs, broken rows,
  zero-width-split and base64-encoded instructions, credential
  exfiltration lures). 25 tests in the full suite, all passing.
- `../../data/tasks.with-injection.json` — two injected rows + one
  broken row; all three are quarantined and the plan still builds.
- `../test_killswitch.py` — the kill switch aborts a run (exit 130);
  a clean run completes (exit 0).
