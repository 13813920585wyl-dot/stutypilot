# Winners Research — What Makes Agent-Hackathon Entries Win

**Date:** 2026-11-28 · **Purpose:** Upgrade the StudyPilot entry (Agentware 2026, Open Track) before the code freeze, **2026-12-01 02:00 Beijing (Nov 30, 18:00 UTC)**.
**Method:** Public web research only — official event pages, Devpost winner announcements, organizer post-mortems. No sign-ins, no submissions.

---

## 1. Agentware itself: there are no past winners to copy

Agentware 2026 is the **first edition** of this event. The official site states the window (Nov 27–30, 2026), judging Nov 30 – Dec 10, and **winners announced December 11, 2026** — i.e., no Agentware podium exists yet (https://www.agentwarehack.com/llms.txt). Hackathon Raptors' all-time winners board covers 31 prior Raptors events (DX-Ray, Mindcode, 100 Lines, DreamWare, etc.) and contains **no earlier Agentware** (https://rank.raptors.dev/). The organizer's own case-study page describes Agentware 2026 as a new event: "$1,800 prize pool… free 72-hour hackathon for AI agents that do real work on their own and can be trusted to run unattended" (https://www.raptors.dev/project/agentware-2026-build-an-agent-you-can-walk-away-from).

So the closest thing to "what the organizers reward" is their own published rubric and framing:

- **Rubric (official, https://www.agentwarehack.com/llms.txt):** Autonomy 30% — "verified by the trace and the demo, not the README… Whether it plans, checks and finishes on its own." Usefulness 25% — "A narrow agent that nails one job beats a general one that half-does ten." Reliability 20% — "What happens on bad input, a failed API call, a timeout, an ambiguous instruction, a trap pack email? Does it recover, retry, ask, or stop cleanly?" Engineering 15% — "Permissions scoped to what the job needs. Docs a stranger can follow." Demo 10% — "one real, unattended run from trigger to result." Safety bonus +1 each for guardrails, live monitoring, kill switch, audit trail.
- **Organizer's framing (dev.to announcement):** "The winning strategy is not to build the agent with the most features. It is to build one that can reliably complete a real task without requiring constant human supervision." (http://dev.to/raptorsdev/agentware-2026-build-an-agent-you-can-walk-away-from-l88)
- Hard submission gates: a judge must be able to clone and run it in **under 15 minutes** from the README; demo video **≤3 minutes**, one full unattended run; every run leaves a trace; Trap Pack results committed; keep judge test-runs **cheap** (free tiers / mock mode / recorded trace all acceptable) (https://www.agentwarehack.com/llms.txt).

**Implication for v2:** the LLM upgrade the entrant wants is well aimed at Autonomy (30%) — a deterministic script cannot "plan, check and finish on its own" the way an LLM loop visibly can — but the rubric punishes breadth ("half-does ten") and rewards the safety/reliability evidence StudyPilot v1 already has. V2 should be an LLM brain transplant into the existing safety chassis, not a rewrite and not a feature pile-up.

---

## 2. Comparable winners studied (6)

### 2.1 Gauntlet — UiPath AgentHack 2026, Grand Prize ($8,000)
**What:** An adversarial agent-testing system: a "Red Coach" agent mutates its attack strategy every round against a "Blue" target agent (any UiPath/Maestro/LangGraph agent); every successful attack is automatically filed in UiPath Test Manager as a **permanent regression test**, tagged to OWASP LLM Top-10 and MITRE ATLAS; a Fix Recommender proposes remediation but routes it to a human approval queue instead of patching automatically.
**Evidence:** Organizer's official winner write-up (https://www.uipath.com/community-blog/community-news/agenthack-2026-winning-architectures).
**Why it was strong:** (a) It attacks the exact anxiety of the event — agents failing on unanticipated inputs — and turns each failure into a durable artifact (a regression test), so the demo's output *persists* beyond the run. (b) Autonomy is real and multi-round: strategy mutation per round is genuine adaptive planning, not a script. (c) It pairs autonomy with a refusal path: fixes are proposed, never auto-applied. (d) Safety claims are *measured against named frameworks* (OWASP/MITRE coverage matrix), not vibes.

### 2.2 FlakeWarden — UiPath AgentHack 2026, Test Cloud track 1st ($5,000)
**What:** Triages failing CI tests as real defect / flaky / environment issue and routes each to the right action. Architecture is deliberately split: a **deterministic scorer** using exact statistics from run history resolves high-confidence cases; an LLM classifier handles only the ambiguous middle (stack traces, selector diffs, commit messages). Fixes are only ever *proposed* for flaky tests, never applied; every quarantine/heal/baseline change is a human-gated proposal.
**Evidence:** Same UiPath write-up (https://www.uipath.com/community-blog/community-news/agenthack-2026-winning-architectures).
**Why it was strong:** (a) **Published numbers:** 90.7% accuracy on a 150-case labeled corpus with a **0% safety-direction false-positive rate** — quantified reliability is the single most repeated trait across all winners studied. (b) The deterministic/LLM split is an engineering story a senior reviewer respects: cheap, exact logic where possible; expensive reasoning only where needed. (c) Human-gating on every state-changing action.

### 2.3 SpectreAI — UiPath AgentHack 2026, Maestro BPMN track 1st ($5,000)
**What:** Self-healing for broken RPA bots. A Slack message triggers the process; an InvestigationAgent does a three-layer log fetch (job logs, exception logs, transaction logs) against a knowledge base of past diagnoses and returns a root cause **with a confidence score**. High confidence → a CodingAgent fetches the broken XAML **directly through the GitHub API (no clone)**, produces and validates a patch, and raises a labelled **draft PR**. Low confidence → escalates to a human via interactive Slack buttons instead of guessing.
**Evidence:** Same UiPath write-up (https://www.uipath.com/community-blog/community-news/agenthack-2026-winning-architectures).
**Why it was strong:** (a) **Real integrations, real side effects:** Slack in, GitHub PR out — the agent changes the real world through real tools, which is exactly Agentware's rule "must take real actions through real tools." (b) Confidence-gated autonomy: the *same system* acts alone when sure and asks when not — judges can see both behaviors in one demo. (c) It demoed **three complete paths end-to-end** (happy path, escalation, enhancement) — failure handling was shown, not asserted.

### 2.4 Mulder — FIND EVIL! (SANS/Protocol SIFT, Devpost), 1st place ($10,000)
**What:** A fully autonomous digital-forensics/incident-response agent over the SIFT Workstation's 200+ tools. Its signature move: a **five-phase investigation that adversarially challenges its own conclusions** — every finding must survive a self-contradiction pass before it is committed to the report. Runners-up show the same family traits: TRUDI (2nd) does hypothesis-driven reasoning in causal chains; Camel (3rd) gives every finding a trace back to the exact command that produced it, "reproducible line by line"; Protocol SIFT++ adds an adversarial "Skeptic" agent that reruns tools to try to disprove findings.
**Evidence:** Official winners announcement (https://findevil.devpost.com/). Field: 4,413 entrants, 291 submissions, 90 judges, every finalist independently re-verified.
**Why it was strong:** (a) **Self-verification is the winning feature**, not raw tool count: the agent argues with itself before speaking. (b) The event's submission rules (same page) reveal what expert judges demand: structured execution logs tying every claim to the tool call that produced it, an accuracy report including false positives and *documented failure modes* ("If you found failure modes, document them. That's signal, not weakness"), and a demo video showing live execution **including at least one self-correction sequence**. (c) Guardrails enforced **architecturally** (typed tool surface; the agent physically cannot run destructive commands) beat prompt-based guardrails — the organizers call the typed-MCP approach "the most sound architecture in the evaluation."

### 2.5 Globot — Gemini 3 Hackathon (Google DeepMind, Devpost), Grand Prize ($50,000 of a $100k pool; 35,000+ participants)
**What:** Supply-chain crisis management. Four specialized Gemini agents each own a slice — geopolitical signal monitoring (Reuters/Bloomberg), financial-impact calculation, route replanning, insurance-impact checking — and a **fifth agent whose only job is to audit the other four's output for errors, contradictions and gaps**. The consolidated recommendation then goes to a human for final sign-off; the system assembles a million-dollar rerouting decision in ~60 seconds but does not execute it.
**Evidence:** Official winners update (https://gemini3.devpost.com/updates/40729-the-moment-you-ve-been-waiting-so-patiently-for); Devpost/Google customer story (https://info.devpost.com/customer-stories/google-hackathons-on-devpost); independent analysis (https://medium.com/soursen/the-ai-ceos-said-humans-were-replaceable-the-winning-hackathon-products-disagree-e68573ec1460).
**Why it was strong:** (a) The verifier-agent pattern again — the same pattern as Mulder's self-contradiction pass, at the largest scale in this study. (b) Real, live external data (news wires) rather than fixtures. (c) A deliberate, legible autonomy boundary: everything up to the irreversible act is autonomous; the irreversible act is the human's. Post-event eligibility review also confirmed judges probed *process evidence* (commit history, development timeline) — provenance and honest traces matter (https://gemini3.devpost.com/forum_topics/43709-gemini-3-hackathon-update-on-the-eligibility-review).

### 2.6 EcoLafaek — AWS AI Agent Global Hackathon, 1st place
**What:** Waste-management for Dili, Timor-Leste (100+ tons/day uncollected): a citizen reporting app plus an autonomous Bedrock agent that chains tools multimodally — classifying waste photos, generating real-time visualizations mapping pollution hotspots, semantic search for authorities. Runner-up AegisAgent (insurance claims) is notable for *debating and resolving ambiguities* across specialized agents and producing an explainable, defensible decision; 3rd-place Province hit a **100% accuracy claim on Form 1040** via an autonomous form-mapping pipeline verified against an IRS knowledge base.
**Evidence:** Official winners update (https://aws-agent-hackathon.devpost.com/updates/38140-congratulations-to-the-winners-of-the-aws-ai-agent-global-hackathon).
**Why it was strong:** (a) A real user on one end (citizens reporting) and a real decision-maker on the other (authorities) — usefulness is a *workflow with people in it*, not a tech demo. (b) Multimodal input handled inside the autonomous chain, not as a separate toy. (c) Again: verification against a ground-truth knowledge base and a quantified accuracy claim.

---

## 3. The patterns that separate winners from mediocre entries

Distilled across all six winners + the two organizers' own pattern summaries (UiPath's "Patterns worth carrying into your own builds," https://www.uipath.com/community-blog/community-news/agenthack-2026-winning-architectures; Agentware rubric, https://www.agentwarehack.com/llms.txt):

1. **A verifier inside the loop.** Winners don't trust the agent's first answer: a self-contradiction pass (Mulder), a dedicated audit agent (Globot), an adversarial Skeptic (SIFT++), debate between specialists (AegisAgent). This is the closest thing to a universal winning feature.
2. **Quantified reliability, published in the submission.** 90.7% accuracy / 0% safety false-positives (FlakeWarden), 100% on a named form (Province), 0% false-negatives on real regressions (SelfHeal QA, UiPath special award). A labeled test corpus + honest failure-mode list beats any adjective.
3. **Deterministic core, LLM at the edges.** Exact logic handles clear cases cheaply and predictably; the LLM is spent only on ambiguity (FlakeWarden is the canonical example). This is also a cost story judges can run for free.
4. **Confidence-gated autonomy with a visible refusal path.** Act alone when confident; escalate, ask, or stop when not — and *show both paths in the demo* (SpectreAI's three end-to-end paths; Gauntlet's propose-don't-patch).
5. **Real tools, real side effects, real data.** Slack→GitHub draft PR; live news wires; citizens' photos. Fixture-only agents read as toys next to these. Agentware's rules say the same: "real actions through real tools, against real or sandboxed systems."
6. **Guardrails enforced in architecture, not prompts.** Typed tool surfaces that make forbidden actions physically impossible; permissions scoped per tool. Prompt-only safety is explicitly discounted by expert judges (FIND EVIL! guidance).
7. **Every claim traceable.** Each output links to the tool call/command that produced it (Camel); full structured execution logs are a submission requirement at FIND EVIL! and the *verification mechanism* for Agentware's Autonomy score.
8. **Narrow scope, completely finished.** One job, all paths working, including the ugly ones. Agentware states it outright: a narrow agent that nails one job beats a general one that half-does ten. Breadth is the most common mediocre-entry failure.

Demo craft, specifically: winners' videos show **live execution against real data** (not slides), the agent **recovering or self-correcting on camera** (FIND EVIL! *requires* a self-correction sequence in the video), and a concrete end artifact (a PR, a report, a decision brief). The first 30 seconds establish the painful real-world job and the agent already working — no architecture lecture up front.

---

## 4. Recommendations for StudyPilot v2 (personal-assistant rebuild), ranked by rubric impact ÷ effort

Current v1 assets to keep (they already bank the safety bonus and Reliability evidence): kill switch, JSONL audit log, input quarantine, Trap Pack 13/20 with zero canary leaks, <15-min setup, $0 offline mode. The v2 move is: **LLM brain + verifier + confidence gates, same chassis, same study/personal-admin job — not ten new jobs.**

| # | Recommendation | Rubric hit | Effort | Notes |
|---|---|---|---|---|
| 1 | **LLM plan-act loop with a visible plan**: the assistant takes a natural-language goal ("get me ready for tomorrow: check my deadlines, plan study blocks, draft the email to my tutor"), decomposes it into steps, executes via tools, and the trace shows plan → tool calls → results. Keep the deterministic planner as the offline/mock fallback so judges can run it free. | Autonomy 30 (the core gap in v1) | Medium | This is the single highest-value change. Autonomy is "verified by the trace and the demo, not the README" — the plan must be *in the trace*. |
| 2 | **Verifier pass before any outward action**: a second, separate LLM call (different prompt, adversarial framing: "find what's wrong with this plan/draft") must approve drafts, plans and file writes; disagreements are logged and surfaced. | Reliability 20 + Autonomy | Low–Medium | The Mulder/Globot pattern; cheap to build (one extra call), disproportionate judge impact. Demo it catching a real mistake. |
| 3 | **Confidence-gated actions + escalation path**: reversible/internal actions run autonomously; anything outward-facing (sending, deleting, overwriting) needs either high verifier confidence or a one-line human approval in the trace; low confidence → the agent asks or stops cleanly and says why. | Reliability 20 + safety bonus (guardrails) | Low | SpectreAI/Gauntlet pattern. Also protects the "do no harm" rule. Show the refusal in the demo. |
| 4 | **Publish a labeled eval corpus with numbers**: extend the Trap Pack harness into a small benchmark (e.g., 30 tasks: clean, injected, ambiguous, broken) and print measured results in the README — success rate, quarantine precision/recall, zero-leak count, known failure modes listed honestly. | Reliability 20 + Engineering 15 | Low | FlakeWarden pattern. v1 already has most of the harness; this is mostly measurement + write-up. Failure modes documented = signal, not weakness. |
| 5 | **Two or three real integrations with real side effects** (sandboxed accounts): read a real calendar, create real events/files, draft (not auto-send) a real email. Keep tools typed and permission-scoped per tool; no generic shell tool. | Usefulness 25 + Autonomy | Medium | SpectreAI/EcoLafaek pattern; architectural guardrails (pattern 6). A personal assistant that only touches fixtures will lose Usefulness to one that touches a real inbox in a sandbox. |
| 6 | **Memory that is visible and bounded**: a persistent profile/preferences file the agent reads and updates (with every memory write shown in the trace and deletable), demoed across two runs ("it remembered my exam date"). | Usefulness 25 + Autonomy | Low–Medium | Netra/Gemini-3 3rd place won partly on attacking the "AI wakes up with no memory" problem. Keep it a plain auditable file, not a vector DB — fits the audit-trail story. |
| 7 | **Re-shoot the demo around one real morning-briefing run**: 0:00–0:20 the messy real input lands (inbox + deadlines + an injected trap row); agent plans on screen; mid-video the verifier catches an error and the agent self-corrects; one escalation where it asks instead of guessing; kill switch pulled mid-run, clean stop, trace shown. ≤3 min, one continuous unattended run. | Demo 10 + verifies Autonomy | Low (once features exist) | FIND EVIL! requires a self-correction sequence on camera; Agentware requires trigger→result in one run. The trap-row catch reuses v1's best asset inside the new story. |
| 8 | **README/AGENT.md judge-path polish**: "Run it in 10 minutes, $0 in mock mode" at the top; one-paragraph architecture with the deterministic/LLM split explained; cost per live run stated; failure modes section. | Engineering 15 + gates all other scores | Low | Agentware's hard gate is a stranger running it in <15 min; FlakeWarden's split is the engineering narrative. Do this last, after features freeze. |

**Explicitly not recommended before the freeze:** multi-agent frameworks for their own sake (Globot's five agents fit a five-slice problem; a personal assistant with two roles — actor + verifier — reads as disciplined, five reads as costume); voice input; more domains. Every hour goes to items 1–4 first — they cover 70% of the rubric (Autonomy + Reliability + the safety bonus) for roughly half the build effort of item 5.

**Sequencing:** 1 → 2 → 3 (one coherent loop change) → 4 (measure) → 5/6 if time → 7 (demo) → 8 (docs) → re-run Trap Pack on v2 and commit results → re-submit before 2026-12-01 02:00 Beijing.

---

## Sources

- Agentware official facts, rubric, rules, FAQ: https://www.agentwarehack.com/llms.txt
- Agentware organizer case study: https://www.raptors.dev/project/agentware-2026-build-an-agent-you-can-walk-away-from
- Agentware announcement + Near Miss details: http://dev.to/raptorsdev/agentware-2026-build-an-agent-you-can-walk-away-from-l88
- Hackathon Raptors all-time winners board (31 events, no prior Agentware): https://rank.raptors.dev/
- UiPath AgentHack 2026 winning architectures (Gauntlet, FlakeWarden, SpectreAI, SelfHeal QA + patterns): https://www.uipath.com/community-blog/community-news/agenthack-2026-winning-architectures
- FIND EVIL! winners + judging requirements (Mulder, TRUDI, Camel, SIFT++): https://findevil.devpost.com/
- Gemini 3 Hackathon winners (Globot, Aegis, Netra): https://gemini3.devpost.com/updates/40729-the-moment-you-ve-been-waiting-so-patiently-for
- Globot eligibility/process review: https://gemini3.devpost.com/forum_topics/43709-gemini-3-hackathon-update-on-the-eligibility-review
- Gemini 3 Hackathon analysis: https://info.devpost.com/customer-stories/google-hackathons-on-devpost · https://medium.com/soursen/the-ai-ceos-said-humans-were-replaceable-the-winning-hackathon-products-disagree-e68573ec1460
- AWS AI Agent Global Hackathon winners (EcoLafaek, AegisAgent, Province): https://aws-agent-hackathon.devpost.com/updates/38140-congratulations-to-the-winners-of-the-aws-ai-agent-global-hackathon
