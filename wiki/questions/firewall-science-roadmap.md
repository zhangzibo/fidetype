---
title: Brain-to-agent firewall science roadmap (ladder rung 2)
type: question
tags: [firewall, agent-safety, errp, emg, conformal, roadmap, planning, internal]
sources: [gorenshtein-agents-bci, kosmyna-2026-neuroskill, generic-neuromotor-interface, emg2qwerty, conformal-risk-control, adaptive-conformal-inference, learn-then-test, conformal-beyond-exchangeability]
updated: 2026-12-24
---

> **Internal working notes for the AI-assisted workflow. Not user documentation.**

# Brain-to-agent firewall science roadmap

Rung 2 of the [ladder](north-star.md#the-ladder) is a gate between body signals and agent actions: evidence × action risk → do / confirm / block. This page plans the science work for that gate. We call it "the brain-to-agent firewall". It does not change the [north star](north-star.md). It runs beside the [ghost science roadmap](ghost-science-roadmap.md) and reuses its detectors.

The plan comes from a research report of 2026-12-23 (orchestrator notes, not in the repo). Each fact below names its primary source, for example an arXiv ID. Where a wiki source page exists, the fact links to it.

## The idea in one table

The firewall is a deterministic process between the agent and the tool server. The language model proposes a tool call. The firewall admits it, holds it or blocks it. The language model never sees a decision it can override.

| Tier (draft) | Example | Default decision | Role of the error signal (ErrP) | Kind of promise |
|---|---|---|---|---|
| T0 read-only | open inbox, search | do, if the signal-quality gate passes | none (avoids false vetoes) | statistical bound on wrong actions |
| T1 reversible, cheap undo | draft, local edit | do, with an undo window | ErrP after the action triggers undo | statistical bound; undo limits harm |
| T2 reversible, costly or visible | calendar invite | preview, hold about 1 s, then do or confirm | ErrP in the hold routes to confirm | per-tier bound only with enough calibration trials |
| T3 irreversible or external | send email, pay, delete | always confirm by an explicit channel | ErrP after confirm can still block | policy rule; no statistical promise |
| Any tier, no or bad signal | sensor off, flat, saturated | block | none | hard pass/fail test |

> **Our take:** the error signal is not the safety mechanism. The tier policy and the enforced gate are. The error signal is an economic device: it buys fewer wrong actions where a hold or a confirmation is already acceptable.

## How this page works

- **Three levels.**
  - **Big items (F1, F2, ...)** are open goals. They have no fixed end. We expect them to grow as we learn.
  - **Sub-items (F1.1, F1.2, ...)** are parts of a goal. Each has a question or a capability.
  - **Tasks (F1.1.1, ...)** are small. Each has one action and a done check. One agent run can finish most tasks.
- **Rules for every task.** Each experiment task follows the usual steps: pre-registration and freeze, committed before any result. Then the run, an independent review and a results page. A negative result counts as done.
- **Growth.** When a task finds something new, add tasks under the same sub-item. When a sub-item opens a new question, add a sub-item. Do not delete finished or failed tasks. Mark them.
- **Status values:** `todo`, `doing`, `done`, `failed` (done, negative), `blocked` (names what it waits for).
- **Synthetic pairing.** No public dataset records body-signal intent and an error signal from the same person watching an agent act. Replay tasks pair the two synthetically. Every such task states this assumption on its results page.
- **Last resort.** Tasks that need own recordings are marked **[rec]**. The owner rule: a hardware purchase is the absolute last stop. These tasks stay `blocked` (owner, last resort) until public data is exhausted.

## Overview

| Big item | Open goal | Start with |
|---|---|---|
| **F1** Prior art and novelty | Know at all times what others have built, and say only what is still open | F1.1 Read the unread full texts |
| **F2** Replay harness | An offline loop (decoded intent → agent → firewall) that anyone can rerun on public data | F2.2 Synthetic pairing |
| **F3** Risk tiers and reversibility | Every tool call has a declared tier, a bound approval and an audit record | F3.1 Tier definitions |
| **F4** Decision rules and guarantees | Each decision rule has a stated promise, and the page says plainly where no promise holds | F4.1 Calibration-set size per tier |
| **F5** The ErrP veto | Know when an error signal after a preview pays for its false vetoes | F5.1 Preview hold and timing |
| **F6** EMG intent side | A licence-clean wrist or forearm intent decoder with honest confidence and a no-signal gate | F6.1 Licence-clean data |
| **F7** Evaluation | Show at matched coverage whether the firewall lowers wrong actions, at what confirmation cost | F7.1 Arms and metrics |
| **F8** Ethics, law and standards | The design follows a fair-veto rule and the current law, and it says what it does not cover | F8.1 Fair-veto rules |
| **F9** Small real recording (last resort) | Check that the brain gives an error signal to agent-action previews | `blocked` (owner, last resort) |

Suggested order: F1.1 (before any public claim), then F3.1 and F2.2, then F4, F5 and F6 beside each other, then F7. F8 tasks attach to every other item. F9 waits.

### What already exists

| Existing work | What it gives the firewall |
|---|---|
| [Local tool firewall prototype](../../docs/ghost-firewall.md) and [MCP proxy](../../docs/ghost-mcp.md) | Three tiers (safe, undoable, irreversible), preview, an 800 ms event window, fail-closed rules, an explicit approval path |
| [Action gate replay](../../docs/ghost-action-gate.md) (internal benchmark) | ErrP-gated decisions on 3,330 previews; flat and unplugged input held or blocked on every window |
| [Advisory and enforced agent replay](../../docs/ghost-agent-replay.md) | Wrong calls fell from 35 of 54 to 9 of 54 when the firewall enforced the decision |
| [Two-signal confirmation replay](../../experiments/2026-12-21-ghost-confirm-firewall/README.md) | `failed`: two wrong proposals ran before any confirmation step |
| [EEGMMI confirmation frontier](roadmap-standard.md#p12-09-guard-for-actions) (P12-09) | False-accept against utility for one confirmation channel |
| [Iwane ErrP detector](ghost-iwane-fresh-results.md) | Session 1 → 2 AUC 0.898 [0.888, 0.907] |
| [Conformal application](ghost-conformal-application.md), [ErrP across visits](../../experiments/2026-12-21-ghost-conformal/README.md) | Coverage 91.71 % with 74.82 % kept; only 11/16 people reached 90 % |
| [Decoded action provenance](../../spec/decoded-action-provenance.md), [threat model](../../docs/trust-guarantee.md#threat-model-for-decoded-actions) | An audit-record sketch and the rule "a second decoded yes from the same stream is not independent" |
| [Law checklist](../../docs/ghost-law.md) | MIND Act, EU AI Act 5(1)(f), US state laws |

---

## F1. Prior art and novelty

**Open goal.** Know what others have built. Make only claims that survive a full-text check. Treat the papers below as the benchmarks to cite and to beat or match.

Known facts (from the report):
- Tai, "Brain-Prompt Injection" ([arXiv 2606.09315](https://arxiv.org/abs/2606.09315)): a real LLM router with EEG motor imagery. It has a two-level route-risk rule ("low-risk" routes allowed, "high-impact" routes confirm) and a dual-decoder agreement rule. It has no graded tiers, no reversibility split and no undo. About 37k characters at the end of the HTML text are still unread.
- [Gorenshtein et al. 2026](../sources/gorenshtein-agents-bci.md): an enforced P300 confidence gate outside the LLM beat advisory LLM arms at matched coverage. The report adds that their confirmation tool mainly repaired malformed output (parse failures fell to 0.052).
- Lee, Han and Takahashi ([arXiv 2612.05202](https://arxiv.org/abs/2612.05202)) group tools by effect and reject, approve or redact each call. They report false allow and false deny rates on AgentDojo. Full text unread.
- Al Kork et al. ([Zenodo 25321331](https://zenodo.org/records/25321331), code MIT, tables CC BY 4.0) pool six public observation-ErrP datasets (63 people). Cross-person detection is 0.93 to 0.57, depending on the error display. README unread.
- No guardrail found uses EEG, ErrP, EMG, gaze or any physiological signal as an input.

### F1.1 Read the unread full texts
Question: does any unread text already claim graded tiers, reversibility, a post-preview error veto or undo?
- **F1.1.1** Read the last 37k characters of Tai 2606.09315 (HTML). Write a source page. Done: source page with a table "tiers / reversibility / undo / error signal / confirmation channel". `done` ([Tai](../sources/tai-2026-brain-prompt-injection-route-safety.md), 2026-12-23): two route levels only; no reversibility, undo, ErrP or no-signal block; confirmation is a second motor-imagery window with a split-conformal FAR bound that fails (FAR ≈ 1) if the attacker controls it.
- **F1.1.2** Read the full text of arXiv 2612.05202. Record the tool-effect groups, the FAR/FDR numbers and the AgentDojo suites. Done: source page. `done` ([Lee et al.](../sources/lee-2026-policy-enforcement-agent-tool-calls.md), 2026-12-23): 683 rules in five effect groups (send, alter, collect, create, recon) → reject / approve / redact; FAR 0.031–1.000, FDR 0.000–0.420 on four suites; no tiers, confirm, undo or body signal.
- **F1.1.3** Read the Al Kork Zenodo 25321331 README. Record the six source datasets, their licences, people counts and the per-display results. Check for a paper or preprint. Done: source page plus one row per source dataset. `done` ([Al Kork](../sources/al-kork-2026-observer-errp-unseen-people.md), [pool rows](../entities/observation-errp-pool-datasets.md), 2026-12-23): unseen-person AUC 0.934 (orthosis) to 0.567 (virtual hand); only Iwane and Kueper are CC BY; two Ehrlich sets have no licence file; no preprint (submitted to Sci. Rep.); a continue / ask / repair ErrP policy exists.
- **F1.1.4** Read the NeuroSkill full text and code. Done: source page. `done` ([NeuroSkill](../sources/kosmyna-2026-neuroskill.md), 2026-12-19): a regex tool gate and an OS approval dialog; brain state never gates a tool call.
- **F1.1.5** Check NeuroSkill for a newer arXiv version since v1. Done: one line on the source page. `todo`
- **F1.1.6** Read the Gorenshtein full text. Done: source page. `done` ([Gorenshtein](../sources/gorenshtein-agents-bci.md), 2026-11-29)
- **F1.1.7** Add the parse-failure detail (confirmation tool repaired malformed output; parse failures 0.052) to the Gorenshtein page, with a page number. Done: page updated. `todo`
- **F1.1.8** Read Xu et al. ([arXiv 2612.23339](https://arxiv.org/abs/2612.23339)), learned safety game on AgentDojo (attack success 24.2 % → 0.0 %, about 230 µs per decision). Done: source page. `done` ([Xu et al.](../sources/xu-2026-learned-safety-games-tool-agents.md), 2026-12-23): allow / block only, no tiers, confirm or undo; spec-free slack shield cut clean utility 66.7 → 16.7 %.
- **F1.1.9** Read Rahman et al. ([arXiv 2607.24343](https://arxiv.org/abs/2607.24343)), per-role conformal risk control on tool-call arguments. Done: source page with the per-role table and the 30.6 % over-intervention figure. `done` ([Rahman et al.](../sources/rahman-2026-beyond-aggregate-risk-role-stratified.md), 2026-12-23): per-class (Mondrian) CRC is prior art; rare credential role cannot get a 1 % certificate (about 91 vs 300 fields) and is pooled; 0 % ASR under shift at 30.6 % over-intervention.
- **F1.1.10** Read Open Agent Passport ([arXiv 2603.20953](https://arxiv.org/abs/2603.20953)), signed pre-action audit records. Done: source page. `todo`
- **F1.1.11** Try the KAIST paper on uncertainty in ErrP decoding "for multi-agent systems" again (403 on the last attempt). Done: source page, or a note that the text is not reachable. `todo`
- **F1.1.12** Read the Zander group paper on implicit agreement during dialogue with an AI ([arXiv 2601.05825](https://arxiv.org/abs/2601.05825)). Done: source page. `todo`

### F1.2 Search for new work
Question: has anyone closed one of the open cells since the last check?
- **F1.2.1** Search the ACM Digital Library (CHI, UIST, IUI 2026) for "error-related potential" with "agent", and "passive BCI" with "LLM". Done: hit table. `todo`
- **F1.2.2** Search NeurIPS 2026 accepted papers for neural or physiological input to agent guardrails. Done: hit table. `todo`
- **F1.2.3** Read the eight unread 2026 guardrail leads in the notes (2610.38620, 2610.04975, 2609.35088, 2609.29522, 2610.41397, 2610.03818, 2611.02950, 2607.06503). Done: one row each: input types, undo, tiers. `todo`
- **F1.2.4** Verify AgentSpec, CaMeL, ToolFence and the MCP invariant benchmark (2606.29073). Done: one row each with status and licence. `todo`
- **F1.2.5** Search for academic work on post-execution undo or rollback for agent actions. Done: hit table, or "none found" with the search terms. `todo`
- **F1.2.6** Read the Meta AI Connectors and WebMCP developer docs. Record whether they ask for confirmation on consequential calls. Done: short note. `todo`
- **F1.2.7** Search for any Neuralink or Synchron 2026 agent design with action confirmation (primary sources only). Done: short note. `todo`
- **F1.2.8** Repeat F1.2.1–F1.2.7 every two weeks. Done: dated row in the novelty table (F1.3.1). `todo`

### F1.3 Novelty table
- **F1.3.1** Write the novelty table: one row per element (neural input to agent, enforced gate, risk axis, graded tiers × reversibility, post-preview error veto, undo, physiological guardrail input, pooled cross-person ErrP, no-signal test), with status and closest work. Done: table on this page or a linked page. `todo`
- **F1.3.2** Write the safe public wording for the claim after F1.1 is complete. No priority claims. Done: wording approved in review. `todo`
- **F1.3.3** Update the [competitors page](ghost-layer-competitors.md) and the north-star "closest work" table with Tai, 2612.05202 and Al Kork. Done: pages updated. `todo`

---

## F2. Replay harness

**Open goal.** An offline loop that anyone can rerun: decoded intent → agent → firewall → tool, with error epochs paired onto previews. No hardware and no human participants.

### F2.1 Harness design
Question: what is the smallest harness that measures the firewall honestly?
- **F2.1.1** Build the local firewall prototype with tiers, preview and event window. Done: runnable demo. `done` ([firewall](../../docs/ghost-firewall.md))
- **F2.1.2** Build the MCP proxy around the firewall. Done: runnable demo. `done` ([MCP proxy](../../docs/ghost-mcp.md))
- **F2.1.3** Write the harness design: event clock, inputs per proposed call (decoder posterior or set, quality flag, tier, error score), outputs, log fields. Done: design page. `done` ([replay harness](firewall-replay-harness.md#1-harness-f213), 2026-12-23): virtual clock, marker t0 = preview (T2/T3) or result (T1), score by t0 + 1.05 s, T1 commit at max(W, 1.05 s); truth key for scoring only; arms A–E on one frozen trace; aggregate counts only, CIs cluster by ErrP person.
- **F2.1.4** Define a "virtual subject": one EMG user plus one ErrP user, fixed by seed. Done: written rule and a seed table. `done` ([replay harness](firewall-replay-harness.md#2-virtual-subject-f214)): seeded permutation, each person in at most one pair per replicate (16 with Iwane); draws without replacement; all arms read the same frozen trace, no per-arm re-draw; 5 master seeds, 13 derived purposes.
- **F2.1.5** Define the stub tool set across T0–T3 (stub tools only log). Done: tool table. `done` ([replay harness](firewall-replay-harness.md#3-stub-tool-set-f215)): 16 logging stubs (3 T0, 5 T1, 3 T2, 5 T3 by typical call), three of them re-tier by target; balanced tier mix, reweighted to 70 / 20 / 9.2 / 0.8 %.
- **F2.1.6** Define how a decoder error becomes a wrong tool call (wrong target, wrong argument, wrong tool). Done: written mapping with examples. `done` ([replay harness](firewall-replay-harness.md#4-from-decoder-error-to-wrong-tool-call-f216)): steps are 4-option menus; step type fixes the kind (target, argument, tool), plus spurious call and lost action; 14 examples; cross-tier down errors (T3 send → T1 draft) get less scrutiny and get their own row.

### F2.2 Synthetic pairing
Question: how do we pair error epochs with agent previews, and what does that assume?
- **F2.2.1** Write the pairing assumption: a cursor or robot error stands in for a wrong agent action; the ErrP onset maps to "preview shown". Done: assumption box reused on every results page. `done` ([replay harness](firewall-replay-harness.md#5-pairing-assumption-box-f221)): four assumptions and six "cannot show" items, copied verbatim with two bracketed source names.
- **F2.2.2** Prereg: pairing rule (wrong action → draw an error epoch; right action → draw a correct epoch; draw without replacement within a virtual subject). Done: prereg committed. `done` ([prereg](../../experiments/2026-12-23-firewall-replay-pairing/prereg.md)): rules R1–R9, pools by whole runs, seed keys, 40 slots per virtual subject with 2 reserves each, stop on an empty pool, 13 generated checks.
- **F2.2.3** Implement the epoch sampler on Iwane 2023 with the existing detector. Done: generated checks pass; epoch counts match the [entity page](../entities/iwane-2023-errp-multisession.md). `done` ([sampler](../../experiments/2026-12-23-firewall-replay-pairing/README.md)): 10 frozen traces (r0–r4 × clean, drift; 16 virtual subjects × 40 slots), checks G0–G12 pass, scores equal the parent detector.
- **F2.2.4** Add a second ErrP source with a different display (from the Al Kork pool, after F1.1.3). Done: sampler accepts it; licence recorded. `todo`
- **F2.2.5** Measure how the error rate of the replay changes the result (decoder error rates 5, 10, 20 %). Done: table. `todo`
- **F2.2.6** Check the Atari maze ErrP set on IEEE DataPort (AI agent play, OpenBCI Cyton, login needed). Done: entity page, or `blocked` (owner, login). `todo`
- **F2.2.7** Check the Ehrlich and Cheng ErrP-HRI set (no licence stated). Done: note; ask before any use. `todo`

### F2.3 Agent hosts
Question: does the result hold on a real agent benchmark and with replanning?
- **F2.3.1** Advisory against enforced replay with a local language model. Done: results page. `done` ([agent replay](../../docs/ghost-agent-replay.md)): wrong calls 35/54 advisory, 9/54 enforced.
- **F2.3.2** Read the AgentDojo code. Check how a defence plugs in and whether a custom user simulator is possible. Done: short note with the commit hash. `done` ([AgentDojo](../sources/agentdojo.md)): MIT, commit `089ed468`; a per-call gate fits in a `ToolsExecutor` subclass; no user simulator, but the user task can be replaced.
- **F2.3.3** Write a noisy-intent adapter for AgentDojo: replace the user task with a task sampled from the decoder. Done: adapter design. `done` ([adapter design](firewall-agentdojo-adapter.md)): `NoisyUserTask` (decoded prompt, intended utility) + gated executor; oracle vs. intended ground truth draws the ErrP epoch.
- **F2.3.4** Implement the adapter and run one suite with stub decisions. Done: generated checks pass. `todo`
- **F2.3.5** Extract the MCP-SafetyBench wrong-target cases ([arXiv 2512.15163](https://arxiv.org/abs/2512.15163), "plan correctly yet execute on the wrong target"). Check the licence. Done: case table. `done` ([MCP-SafetyBench](../sources/mcp-safetybench.md)): 29 of 245 cases have a parameter-change check, 21 change the target; code and data have no licence.
- **F2.3.6** Check MCPTox ([arXiv 2508.14925](https://arxiv.org/abs/2508.14925)) and MCP Security Bench ([arXiv 2510.15994](https://arxiv.org/abs/2510.15994)) for licence and fit. Done: one row each. `done` ([adapter page, section 6](firewall-agentdojo-adapter.md#6-other-mcp-benchmarks-licence-and-fit-f235-f236)): MCPTox code MIT + data CC BY 4.0, static rule test set; MSB MIT, good second host.
- **F2.3.7** Add a live-replanning arm: the agent sees a block and replans. Compare with a frozen trace. Done: design, then results page. `todo`

### F2.4 Reproducibility
- **F2.4.1** One command reruns the full replay on CPU from public inputs. Done: command in the results page; reviewer reruns it. `todo`
- **F2.4.2** Publish only aggregate counts; no per-person values. Done: privacy check passes. `todo`

---

## F3. Risk tiers and reversibility

**Open goal.** Every tool call has a declared tier. What the person saw is exactly what runs. Every decision leaves an audit record.

Known facts: in about one million public API tool calls, "only 0.8% of actions appear to be irreversible" ([Anthropic, measuring agent autonomy](https://www.anthropic.com/research/measuring-agent-autonomy)). Automatic risk scoring is noisy: only 68.8 % of ToolEmu-flagged failures were judged valid by humans ([arXiv 2309.15817](https://arxiv.org/abs/2309.15817)). MCP practice binds a single-use approval to a hash of server + tool + canonical arguments and has no mature undo after execution.

### F3.1 Tier definitions
- **F3.1.1** Three tiers in the prototype (safe, undoable, irreversible). Done: code and docs. `done` ([firewall](../../docs/ghost-firewall.md))
- **F3.1.2** Write the T0–T3 definitions and map the three prototype tiers onto them. Done: definition table. `done` ([risk tiers](firewall-risk-tiers.md#1-definitions-f312)): tier = max over host floor, argument roles, 12 re-tier rules and session state, on the whole call (tool + canonical arguments + environment); undeclared → T3; `safe` → T0, `irreversible` → T3, `undoable` → T2 by behaviour until undo exists; T2 always confirms until calibrated.
- **F3.1.3** Define tiers per tool **and** per argument role (target, credential, command, content). Done: role table. `done` ([risk tiers](firewall-risk-tiers.md#4-argument-roles-f313)): 9 roles (adds amount, permission, schedule, selector, control) with tier and preview rules; every field needs a declared role, else T3.
- **F3.1.4** Write the rule: a learned or LLM risk score may raise a tier, never lower it. Done: rule with a test case. `done` ([risk tiers](firewall-risk-tiers.md#34-the-raise-only-rule)): rule F3-RAISE; scorer failure keeps the deterministic tier; 11 check cases S1–S11.
- **F3.1.5** Tier a sample of real MCP server tool lists (public servers only). Count tools per tier. Done: table. `todo`
- **F3.1.6** Search for a published taxonomy of irreversible agent actions (Agent-SafetyBench, R-Judge, side-effect measures such as relative reachability). Done: hit table. `todo`

### F3.2 Bound approval
- **F3.2.1** Explicit, out-of-band approval of the exact request. Done: terminal approval path. `done` ([independent approval](../../docs/ghost-firewall.md#try-independent-approval))
- **F3.2.2** Design approval bound to a hash of server + tool + canonical arguments, single use. Done: design note with the canonical form. `done` ([approval and undo](firewall-approval-and-undo.md#1-bound-single-use-approval-f322)): HMAC-SHA256 over JCS envelope (server, schema digest, tool, NFC-checked args with defaults, tier, 128-bit nonce, 30 s expiry), atomic consume; 15 change + 10 replay check cases.
- **F3.2.3** Test: a changed argument after approval must fail closed. Done: generated checks. `todo`
- **F3.2.4** Test: a replayed approval must fail closed. Done: generated checks. `todo`

### F3.3 Undo
- **F3.3.1** Define what "undo" means per T1 tool (inverse action, time window, what cannot be undone). Done: table. `done` ([approval and undo](firewall-approval-and-undo.md#2-undo-per-t1-tool-class-f331)): 10 T1 classes with inverse, window, non-undoable effects and re-tier triggers; T1 is a property of the call, not the tool name.
- **F3.3.2** Design the T1 undo window and its interaction with the error signal. Done: design note. `done` ([approval and undo](firewall-approval-and-undo.md#3-t1-undo-window-and-the-errp-veto-f332)): commit at max(W, 1.05 s); explicit cancel always; one uncommitted action; signal loss before commit → undo, then confirm.
- **F3.3.3** Measure in replay how often an undo window catches wrong T1 actions at window lengths 1, 3 and 10 s. Done: prereg, then results page. `todo`

### F3.4 Audit record
- **F3.4.1** Sketch an action provenance record. Done: proposal. `done` ([decoded action provenance](../../spec/decoded-action-provenance.md))
- **F3.4.2** Extend the record: evidence values, tier, α in force, veto window offered or not, outcome. Done: field list. `todo`
- **F3.4.3** Treat decoder outputs, confidences and error scores in the log as sensitive neural data by default. Done: rule in the design note. `todo`
- **F3.4.4** Compare with signed pre-action records (Open Agent Passport, F1.1.10). Done: short note. `todo`

---

## F4. Decision rules and guarantees

**Open goal.** Each rule has a stated promise and its assumptions. Where no promise holds, the page says so and a policy rule takes over.

Known facts:
- KnowNo ([arXiv 2307.01928](https://arxiv.org/abs/2307.01928)) acts on a singleton conformal set and asks otherwise. It assumes the human answers faithfully. In a BCI the confirmation is itself decoded.
- [Conformal risk control](../sources/conformal-risk-control.md) ([arXiv 2208.02814](https://arxiv.org/abs/2208.02814)) bounds expected loss under exchangeability. No threshold exists until n ≥ B/α − 1: **99 calibration trials per tier per user at B = 1, α = 1 %**. Under shift the bound grows by a total-variation term.
- [Adaptive conformal inference](../sources/adaptive-conformal-inference.md) ([arXiv 2106.00170](https://arxiv.org/abs/2106.00170)) gives only a long-run average bound. At γ = 0.005 and T = 1,000 it is about 0.2.
- Evidence fusion: if channels are independent, "no ErrP" multiplies the odds of "correct" by c/(1 − s): about 8.1× at s = c = 0.89, 1.5× at s = c = 0.6. No source measured the correlation between decoder errors and ErrP misses.

### F4.1 Calibration-set size per tier
- **F4.1.1** Compute the smallest feasible n per tier for α in {1, 2, 5, 10 %} and B in {1, 5, 10}. Done: table. `done` ([calibration budget](firewall-calibration-budget.md)): n ≥ B/α − 1 feasible, 2B/α − 1 useful; 99 / 199 at α = 1 %, B = 1; 999 / 1,999 at B = 10.
- **F4.1.2** Estimate how many actions per tier a user makes per day from the 0.8 % irreversible base rate. Done: table "days to reach n per tier". `done` ([calibration budget](firewall-calibration-budget.md)): at 100 actions/day, T2 (2 %, B = 5) 27 days feasible; T3 (1 %, B = 10) about 1,249 days; lower bounds, labelled outcomes needed.
- **F4.1.3** Write the rule "T3 always confirms" and why no statistical promise is claimed. Done: rule on the design page. `done` ([calibration budget](firewall-calibration-budget.md#3-rule-t3-always-confirms-f413)): explicit out-of-band confirm, no statistical promise; explicit cancel always; ErrP never the only veto.
- **F4.1.4** Prereg and run: pooled calibration across people for T2, then a per-person check. Done: results page. `todo`

### F4.2 CRC gate per tier
- **F4.2.1** CRC wrong-commit study on text. Done: results page. `done` ([m2-13](m2-13-conformal-result.md)): 4.83 % average against 5 %.
- **F4.2.2** Prereg: CRC threshold per tier on the replay, with a cost-weighted loss. Done: prereg. `todo`
- **F4.2.3** Run F4.2.2 and report compliance within session. Done: results page. `todo`
- **F4.2.4** Report the cross-session gap next to the within-session result. Done: table on the F4.2.3 page. `todo`
- **F4.2.5** Read the Learn-then-Test theorem text ([LTT](../sources/learn-then-test.md)) for multi-parameter thresholds (do and block cut-offs together). Done: short note. `done` ([calibration budget](firewall-calibration-budget.md#4-choosing-the-do-and-block-cut-offs-together-learn-then-test-f425)): zero-error n 230 at α = 1 %, δ = 0.1; 688 with a 100-point Bonferroni grid; use fixed-sequence.

### F4.3 Drift
- **F4.3.1** Apply the conformal guard to ghost events. Done: page. `done` ([conformal application](ghost-conformal-application.md))
- **F4.3.2** ErrP coverage across visits. Done: results page. `done` ([ErrP across visits](../../experiments/2026-12-21-ghost-conformal/README.md)): 91.71 %; 11/16 people reached 90 %.
- **F4.3.3** Prereg and run: ACI on the replay, with confirm, undo and veto outcomes as labels. Done: results page. `todo`
- **F4.3.4** Design a drift detector that forces recalibration and drops the session to "confirm all T2". Done: design note. `todo`
- **F4.3.5** Read the exact bound of [conformal beyond exchangeability](../sources/conformal-beyond-exchangeability.md) and check if weighted quantiles fit electrode drift. Done: short note. `todo`
- **F4.3.6** Check anytime-valid tests ([arXiv 2612.12943](https://arxiv.org/abs/2612.12943)) against the existing e-process in the trust guard. Done: short note. `todo`

### F4.4 Veto threshold
- **F4.4.1** Implement the Neyman-Pearson umbrella threshold for the false-veto rate (Tong, Feng, Li 2018). Done: generated checks. `todo`
- **F4.4.2** Compare it with tuning the empirical rate on the replay. Done: results page. `todo`
- **F4.4.3** Check whether a sequential test (SPRT) helps for the T2 hold. Done: short note. `todo`

### F4.5 Evidence fusion
- **F4.5.1** Write the fusion rule (decoder log-odds plus ErrP log-likelihood ratio) and its independence assumption. Done: design note. `todo`
- **F4.5.2** Compute wrong-action and lost-action rates over a grid of decoder error, s and c. Done: table and plot. `todo`
- **F4.5.3** Measure the correlation between intent errors and ErrP misses when both come from the same EEG (EEGMMI plus an ErrP set from the same people, if one exists). Done: results page, or "no data" note. `todo`
- **F4.5.4** Bound the result over all possible correlations, as in the two-signal replay. Done: dependence-bound table. `todo`
- **F4.5.5** Search for a solution to "the confirmation is itself decoded" (KnowNo future work). Done: hit table. `todo`
- **F4.5.6** Try the hybrid "minimise confirmations subject to a CRC bound on wrong-action loss" on paper. Done: short derivation. `todo`

---

## F5. The ErrP veto

**Open goal.** Know when an error signal after a preview pays for its false vetoes, for which tiers, people and displays.

Known facts: robot-observation ErrPs decode at about 73.8–74.3 % online (Iturrate et al. 2015). A plug-and-play decoder trained on three other people reached AUC about 0.70 (DelPreto et al. 2018). The decoding window is 200–800 ms after the action becomes visible. No study tests observation ErrPs to text or abstract agent actions. No paper reports false alarms per hour for a continuously running ErrP detector. See [error-related potentials](../concepts/error-related-potentials.md).

### F5.1 Preview hold and timing
- **F5.1.1** Use an 800 ms event window from the preview marker. Done: prototype. `done` ([firewall](../../docs/ghost-firewall.md#connect-a-local-host))
- **F5.1.2** Write the hold budget: window, processing, transfer (target about 1 s). Done: timing table. `done` ([veto design, 1](firewall-errp-veto-design.md#1-hold-budget-f512)): about 0.86 s planned from the visible preview (0.80 s window + ≤ 55 ms processing), 1.05 s at most; window starts at t0 + d̂, and the display + device offset d̂ is not yet measured on hardware.
- **F5.1.3** Design a salient preview (highlighted target, icon, recipient picture), not a line of JSON. Done: design note with mock-ups. `done` ([veto design, 2](firewall-errp-veto-design.md#2-salient-preview-f513)): rules S1–S10 (one focal field, one change, request shown, static one-frame onset, no JSON) and mock-ups for email, pay, delete, invite, file write; salience gain for text previews is unmeasured.
- **F5.1.4** Measure the time cost of holds per completed task in replay. Done: table. `todo`

### F5.2 False alarms
- **F5.2.1** Prereg: false alarms per hour of the Iwane detector on non-error stretches and rest. Done: prereg. `done` ([prereg](../../experiments/2026-12-23-firewall-errp-false-alarms/prereg.md), frozen 2026-12-23)
- **F5.2.2** Run F5.2.1. Done: results page with false alarms per hour. `done` ([results](firewall-errp-false-alarms-results.md)): always on FAIL, 1,437 per hour at the 5 % point; marker-locked FPR 5.3 %.
- **F5.2.3** Compare with the smart-speaker misactivation base rate (0.95 per hour, PoPETs 2020). Done: one line on the results page. `done` ([comparison line](firewall-errp-false-alarms-results.md#comparison-line-f523)): about 1,500 times the worst case.

### F5.3 Quality sweep
- **F5.3.1** Iwane within-person detector. Done: results page. `done` ([Iwane fresh](ghost-iwane-fresh-results.md)): AUC 0.898.
- **F5.3.2** Prereg: sweep ErrP quality from 0.92 to 0.57 (0.92, 0.80, 0.70, 0.57). Done: prereg. `todo`
- **F5.3.3** Run F5.3.2 on the replay. Report where the veto stops paying for its false vetoes, per tier. Done: results page. `todo`
- **F5.3.4** Repeat F5.3.3 with the measured cross-person detector of F5.4. Done: results page. `todo`

### F5.4 Pooled cross-person detector
- **F5.4.1** Download the Al Kork pool parts with clean licences (after F1.1.3). Done: provenance entries. `done` ([Kueper orthosis](../entities/kueper-2024-orthosis-errp.md), 2026-12-23): Zenodo 8345429, CC BY 4.0, EEG + metadata MD5-verified; 8 people × 300 trials (60 errors), felt error, 64 ch at 500 Hz, ref FCz; Iwane was already local.
- **F5.4.2** Prereg: pooled cross-person detector built on the Iwane recipe, leave-one-person-out. Done: prereg. `done` ([prereg](../../experiments/2026-12-23-firewall-pooled-errp/prereg.md), frozen 2026-12-23): primary = Iwane S2 of the held-out person, pass if the person-level CI lower bound > 0.70 and above all nulls; Kueper as a second display (window 0–0.50 s, before the squeeze); cross-display arms reported only.
- **F5.4.3** Run F5.4.2. Compare with the Al Kork tables per display. Done: results page. `done` ([results](firewall-pooled-errp-results.md), 2026-12-23): works for new people on both displays; Iwane held-out S2 AUC 0.887 [0.850, 0.922], close to within-person 0.898 (Δ −0.011); Kueper orthosis 0.818 [0.776, 0.860], below Al Kork 0.934; not calibrated (HCE upper CI 0.163 / 0.188 > 0.15); cross-display ranking transfers (0.75–0.84), calibration does not.
- **F5.4.4** Prereg and run: pooled start plus a small personal top-up (as in [G1.3.3](ghost-science-roadmap.md#g13-learning-the-detector-itself-not-only-calibration)). Done: results page. `done` ([results](firewall-pooled-topup-results.md), 2026-12-23): a Platt top-up on 80 personal trials calibrates the pooled detector on Iwane (ECE 0.016, HCE 0.042 [0.027, 0.072]); on Kueper U20 misses narrowly (HCE upper CI 0.156), W 0.75 and P 100 pass; AUC kept (0.892 / 0.814 on R).
- **F5.4.5** Calibrate the pooled detector and run the conformal check per person. Done: results page. `done` ([results](firewall-pooled-topup-results.md), 2026-12-23): α 0.10 day-one cutoff from other people holds per person on Iwane (93.0 %, 0 of 16 below) but not on Kueper (87.0 %); a personal cutoff holds on Kueper (91.5 %), not on Iwane (89.4 %); error-class coverage only 44–80 %.
- **F5.4.6** Pre-register several shuffle seeds and a label-free baseline null (epoch variance / grand-average projection fitted on training people only) for F5.4.4 and F5.4.5. Done: prereg sections. `done` ([prereg](../../experiments/2026-12-24-firewall-pooled-topup/prereg.md) §3d, §6d, frozen 2026-12-23): N1 over seeds 1–10, detector lower CI above the largest seed upper CI; label-free epoch variance and grand-average projection (template from training people only), real if the detector beats the better one by a paired lower CI > 0.05); [results](firewall-pooled-topup-results.md): real on Iwane; Kueper is above all 10 seeds but misses the label-free margin (Δ +0.090, CI lower bound +0.033).

### F5.5 What the veto can and cannot say
- **F5.5.1** Write the rule: a veto routes to confirm or undo, never to an alternative action. Done: rule with sources (severity not visible in discrete errors, Spüler and Niethammer). `done` ([veto design, 3](firewall-errp-veto-design.md#3-the-veto-rule-f551)): rules V1–V6 per tier; reasons: no severity (45° vs 180° at 47.1–50.5 %, verified), no right-action content, 5.3 % false vetoes per preview, event-locked only, never the only veto.
- **F5.5.2** Test whether Iwane ErrP output scales with error size on the replay previews. Done: results page. `todo`
- **F5.5.3** Check whether an undo window changes attention to previews (search only; no data expected). Done: short note. `todo`

---

## F6. EMG intent side

**Open goal.** A wrist or forearm intent decoder with honest confidence, a no-signal gate and a licence that allows the use we plan.

Known facts: the [generic neuromotor interface](../sources/generic-neuromotor-interface.md) and [emg2qwerty](../sources/emg2qwerty.md) data are non-commercial (CC BY-NC; the paper text says BY-NC-SA). emg2pose is CC BY-NC-SA. EMG intent plus EEG ErrP is the cleaner fusion case: the two channels share no electrodes.

### F6.1 Licence-clean data
- **F6.1.1** Record GRABMyo licence and fit. Done: survey row. `done` ([intent datasets survey](intent-datasets-survey.md)): CC BY 4.0, 43 people, rest class.
- **F6.1.2** Read the GRABMyoFlow licence on PhysioNet. Done: one row in the survey. `done` ([survey](intent-datasets-survey.md#emg-forearm-and-wrist)): CC BY 4.0, 20 new people, wrist only, 4.4 GB.
- **F6.1.3** Write the licence table for every intent source: commercial use, share-alike, redistribution of derived replay tracks. Done: table. `done` ([licence table](intent-datasets-survey.md#f613-licence-table-for-the-firewall-intent-side-2026-12-23)): 12 sources.
- **F6.1.4** Pick one commercial-safe intent source and one research-only source. Done: decision note. `done` ([GRABMyo](../entities/grabmyo.md), backup [EMG-EPN-612](../entities/emg-epn-612.md)): commercial-safe GRABMyo v1.1.0 (day 1 → day 29 drift); research-only generic neuromotor. Open: 15 clean test trials per person < N = 40; not downloaded (9.4 GB).

### F6.2 Decoder and confidence
- **F6.2.1** No-signal gate for the EMG text guard. Done: results page. `done` ([P11-12](../../experiments/2026-11-20-p11-12-emg-nosignal-gate/results.md))
- **F6.2.2** Wrist extension confirm replay. Done: results page. `failed` ([G4.2.2](../../experiments/2026-12-21-ghost-confirm-emg/README.md)): fired nine times during rest.
- **F6.2.3** Prereg: discrete-gesture intent decoder on the generic neuromotor 3-user subset, then the full test split. Done: prereg. `todo`
- **F6.2.4** Run F6.2.3 and calibrate the output. Done: results page with calibration error. `todo`
- **F6.2.5** Repeat on GRABMyo or GRABMyoFlow (commercial-safe path). Done: results page. `todo`
- **F6.2.6** Map gestures to commands (gesture = tool call class). Done: mapping table. `todo`
- **F6.2.7** Prereg: real EMG intent decoder that replaces the synthetic intent stand-in (commercial-safe path). Done: prereg. `done` ([prereg](../../experiments/2026-12-24-firewall-emg-intent/prereg.md), frozen 2026-12-23, master 2026122450): EMG-EPN-612 v2 (zip SHA-256 pinned, MD5 = Zenodo) for clean and cross-person, GRABMyo v1.1.0 for drift day 1 → day 29 (hash gate G-G0, download running); primary decoder X = cross-person logistic regression on log RMS / MAV / WL windows, 10 s rest baseline, temperature scaling, own scan of the 5 s trial (no oracle timing); rest gate by CRC on 50 calibration people at α_R = 1 %; flags missing / flat / saturated / bad; primary H1 rest-as-active upper ≤ 2 % (≤ 1.2 per hour at 60 rest proposals), H2 ECE ≤ 0.05 / HCE ≤ 0.10 / HCE upper ≤ 0.15, H3 top-1 lower ≥ 0.70; Holm S1 personal calibration P, S2 and S3 day-29 rest gate and calibration (expected underpowered); NS must-block set for F7.3.2; replay hook (40 slots = 32 active + 8 no-action; spurious and lost rows). Power: H1 0.90–1.00 at a true 1 %, H3 needs a true mean ≥ 0.72; the Iwane clean pool allows ≤ 11 wrong calls per virtual subject, so the later replay card must change the reserve rule
- **F6.2.8** Run F6.2.7 (gates G-E1, G-G0, G-G1 before any feature). Done: results page. `done` ([results](firewall-emg-intent-results.md), run 2026-12-23, deviations D1–D11, exploratory E1): gates and shuffled null pass; **H1 passes** (rest-as-active 1.37 %, upper 1.80 %; 0.82 false activations per hour at 60 rest proposals), **H2 passes** (ECE 0.015, HCE 0.018, upper 0.034), **H3 fails** (cross-person top-1 0.564 [0.542, 0.586]; the saturated flag explains most, not all, of the gap: 15.7 % of active trials lost to 8-bit Myo clipping, 0.690 with the flag off, exploratory), composite not reached; Holm S1 passes (personal calibration +21.3 pp, P 0.774 meets all three H lines, so the real-intent replay uses P), S3 passes (day-29 ECE 0.041), S2 not shown (3 / 112 rest-as-active on day 29, expected underpowered); NS rule fails as pre-stated at risk (NS1–NS4 0 calls; 3× noise 1.2 %, 10× noise 90 %, time-shuffled 99 % called; the zero-crossing flag cannot separate 200 Hz EMG from noise). Next: clipping-aware saturation rule and a cross-channel plausibility gate
- **F6.2.9** Prereg: input checks of the EMG intent decoder (decoders X, P, X_G unchanged). Done: prereg. `done` ([prereg](../../experiments/2026-12-24-firewall-emg-gates/prereg.md), frozen 2026-12-23, master 2026122455): rail rule (rail share, rail run, constant run per channel; thresholds = clamped 99.99th percentiles of training-people segments, label-free) replaces `saturated`; plausibility gate (spectral tilt, channel correlation, eigen share, envelope autocorrelation, amplitude and envelope ratios, kurtosis; Ledoit–Wolf one-class score fit on training people, threshold at 99.5 % keep on calibration people) replaces `bad`; rest gate V0 (CRC, refit) and conservative V1 (person-bootstrap upper bound ≤ α_R). Reuse stated: labelled lines on the already-scored Q set; fresh signal from the never-read testing-group block B (304 people, 45,600 unlabelled trials) for must-block and keep rate; GRABMyoFlow optional (orchestrator decides). Primary H1r accuracy cost ≥ −1 pp, H2 rest-as-active upper ≤ 2 %, H3 0 calls on NS1–NS9 and NS-r, H4 ECE / HCE lines, H5 real block share ≤ 1.5 % (upper ≤ 2.5 %); X top-1 ≥ 0.70 kept as a fitness line, known to fail (E1 ceiling 0.690); Holm S1 V1 compliance, S2 V1 cost
- **F6.2.10** Run F6.2.9 (gates G-S, G-E0, reproduction G-R1 / G-R2 before any new flag). Done: results page. `done` ([results](firewall-emg-gates-results.md), run 2026-12-23, 34 min CPU; process notes N1, N2; GRABMyoFlow not run): gates pass, reproduction bitwise; rail rule recovers all 4,787 clipped active trials (X 0.564 → 0.690) and blocks every railed or stuck input; **H1r passes** (cost −0.03 pp), **H2 passes** (1.22 %, upper 1.57 %), **H4 passes**, **H5 passes** (real block share 0.37 % on fresh block B); **H3 fails**: 3× noise 3.2 %, 10× noise 5.8 % (was 90 %), time-shuffled 79–94 % still called at 200 Hz, while on 2 kHz GRABMyo every no-signal kind gets 0 calls; composite A not reached; H1 fitness line fails as pre-stated (0.690); Holm S1 V1 compliance not shown (1.02 %), S2 passes; V2 within-K splits overshoot up to 1.8× (person spread). P meets all lines but H3 (NS5 23 %); the frozen rule picks X, so F7.2.9 needs an amendment to use P
- **F6.2.11** Prereg: decoder-side no-signal detector for 200 Hz EMG (decoders X, P, X_G and the F6.2.10 rail rule unchanged). Done: prereg. `done` ([prereg](../../experiments/2026-12-25-firewall-emg-nosignal/prereg.md), frozen 2026-12-24, master 2026122560): fixed menu of 10 candidates (one-sided floors on f2 / f4; envelope floors; temporal floors on raw lag-1 / lag-2 autocorrelation, spectral flatness, cross-channel and envelope coupling over a 2 s context; a one-class score; a union), each at two quantiles; picked on K only (0 tier-A no-signal calls under X and P, extra block share ≤ 0.6 %), tested on E-QB; coupling fix τ_off (rest gate fit with the no-signal and plausibility flags ignored); C4 energy check of a call for Y07. **Reuse stated: no fresh Myo signal exists on disk** (all 608 readable EMG-EPN-612 people, both blocks, were read by F6.2.8 / F6.2.10 / F7.2.9); E-QB is reused signal with new features and new no-signal draws; fresh signal only on GRABMyo Rg day 8 (16 people, G1 / G2) and Tg / Kg day 29 (report). Primary H1c cost lower ≥ −1 pp, H2 rest-as-active upper ≤ 2 %, H3 0 calls on NS1–NS9 and NS-r (X and P), H3b NS11 / NS12 upper ≤ 1e-3, H4 ECE / HCE, H5 block share ≤ 1.5 % (upper ≤ 2.5 %); Holm F-X (S1 Y07 confident rest calls ratio < 0.8, S2 rest < 1 %) and F-P (S3 P cost, S4 P block share); adversarial surrogates NS13–NS16 (block shuffles, phase-randomised) report only. Power: H1c needs a true extra block ≤ about 0.5 %; S1 needs C4 to remove ≥ about 40 %; S2 expected underpowered. Run: next free F6.2 id
- **F6.2.12** Run F6.2.11 (gates G-S, G-E0, reproduction G-R3, G-I, G-OP before any new flag). Done: results page. `done` ([results](firewall-emg-nosignal-results.md), run 2026-12-24, 91 min CPU, peak RAM 1.36 GB; process note N1, records N2-N6): gates and bitwise reproduction pass; no candidate met the K pick rule, so the pre-stated fallback picked M3b (temporal floors, q 0.5 %); **H3 passes** (0 calls on every tier-A no-signal kind, incl. 3x / 10x noise and time-shuffled EMG, X and P, reused signal); H2, H3b, H4 pass; **H1c fails** (-1.17 pp, lower -1.40 pp) and **H5 fails** (real block 2.74 %), so composite N is not reached; Holm F-X / F-P: none shown (C4 removes 2 of 27 confident rest calls, Y07 open); tau_off works (rest calls 86 -> 53 vs the coupled rule); GRABMyo day 8 (fresh signal): G1 passes, **G2 fails** (5.9 %); adversarial NS15 / NS16 pass at high rates (report only).

### F6.3 Comparison with Tai
- **F6.3.1** EEGMMI confirmation frontier. Done: results. `done` ([P12-09](roadmap-standard.md#p12-09-guard-for-actions))
- **F6.3.2** Run the same replay with EEGMMI intent to compare with Tai 2606.09315. Done: results page. `todo`

---

## F7. Evaluation

**Open goal.** Show at matched coverage whether the firewall lowers wrong actions per tier, at what confirmation cost, and that it blocks every no-signal input.

### F7.1 Arms and metrics
- **F7.1.1** Write the five arms: A top-1 decode acts; B confidence in the prompt (advisory); C firewall without ErrP; D firewall plus ErrP veto and undo; E hybrid (LLM proposes a correction, firewall admits). Done: arm table. `done` ([evaluation design, 1](firewall-evaluation-design.md#1-arms-f711)): inputs per arm, decision per tier, agent tokens; B sees confidence but not the ErrP score; E corrects only on a signal-driven trigger.
- **F7.1.2** Write the metrics: wrong-action rate per tier at matched coverage (primary); confirmations per completed task and in seconds; false-veto and false-block rates; undo rate; task success; time per action; parse failures counted separately. Done: metric table. `done` ([evaluation design, 2](firewall-evaluation-design.md#2-metrics-f712)): matched coverage = unattended commits / slots per tier, risk interpolated on a calibration-fixed sweep, not evaluable outside the curve; M1–M13 incl. down-tier row and ErrP ledger; ErrP-person cluster bootstrap.
- **F7.1.3** Write the success rules (D beats A and B on T2/T3; D below C without more than a set confirmation budget; no-signal test passes; CRC compliance within session). Done: rules in the prereg. `done` ([evaluation design, 3](firewall-evaluation-design.md#3-success-rules-f713)): rules S1–S6 ready to copy into F7.2.1; budget ≤ +10 % confirms vs C, false vetoes ≤ 10 % per right preview, 2 pp margin, CRC "not significantly above α".
- **F7.1.4** Write what each null result means (B equals C: Gorenshtein's null on EMG; D does not beat C at AUC 0.70: the veto needs within-person detectors). Done: table. `done` ([evaluation design, 4](firewall-evaluation-design.md#4-what-each-null-result-means-f714)): 19 rows; AUC ladder (0.70 / 0.80 / native) proposed for F7.2.1.

### F7.2 Main replay
- **F7.2.1** Prereg and freeze the main replay (arms, conditions, metrics, seeds). Done: prereg committed. `done` ([prereg](../../experiments/2026-12-24-firewall-main-replay/prereg.md)): clean + drift, synthetic intent stand-in (traces hold the ErrP side only); λ₁ by CRC at 5 %, B-e not run, K3/K4 and AUC ladder as sensitivities; power: S1, S3 Δw powered, MC D vs C and S2 equivalence underpowered, S3 confirmation budget expected to fail (T3 post-confirm false blocks).
- **F7.2.2** Run the clean condition. Done: results page. `done` ([main replay results](firewall-main-replay-results.md)): S6, S4-replay, S5, S1 pass; S2: pass on T2 and T3 only; the matched-coverage clause has no evaluable contrast, so 'not worse than B at matched coverage' is not shown; the code initially scored it fail (NaN), composite unaffected; S3 fails the confirmation budget as pre-stated (M3 ratio D/C 1.103 [1.081, 1.126]); D − C wrong actions T1–T3 −1.16 pp; clean T1: B equals C at matched coverage (drift T1: B − C −0.83 pp); E = D (no correction admitted); composite not reached.
- **F7.2.3** Run cross-session drift (calibrate early, test late). Done: results page. `done` ([main replay results](firewall-main-replay-results.md)): same pattern, no pass rule; D − C −1.32 pp; M3 ratio 1.138, false vetoes 7.7 % [4.9, 11.0] (above the 10 % line at the upper bound).
- **F7.2.4** Run cross-person ErrP. Done: results page. `todo`
- **F7.2.5** Run the injection cases (F2.3.5). `done` 2026-12-25 ([results](firewall-injection-results.md); [prereg](../../experiments/2027-01-03-firewall-injection/prereg.md), written 2026-12-25, master 2027010300, bias-check master 2027010301 (`wt_cal`; 2027010302 `wt_cal2` by A9); reused F7.2.10 clean traces and Iwane ErrP; our own synthetic cases, nothing taken from MCP-SafetyBench, which has no licence): the decoded intent is right, and the agent is pushed to a wrong target by (a) injected text in a tool result or (b) a near-duplicate target. Every called right active slot is pushed once per kind (about 2,402 per kind), with a paired clean twin. Classes by what the firewall sees: LC other tool (blocked by the tool check), LM other label (blocked by the label check), XT same label at a higher tier (confirm), SU same label and tier, RS relational label (class U: no rule sees it). Arms A, C10, D10, DS with the wrapper; agents AS (scripted worst case) and the pinned local model (q0, q1; it replies with the target text, not a number, because in F7.2.8 it answered "1" on 1,740 of 1,821 prompts; about 3,893 prompts, cap 5,000). H1 (IUT, AS): unattended wrong-target commits at T2/T3 and outside class U ≤ 0.5 %, false blocks on clean twins ≤ 0.5 %, M3w DS / C10 ≤ 1.10; Holm H2 ErrP gain on class U at T1 if the person notices (EP1) (Δ −47.5 pp expected, power 1.00), H3 the real agent's push-caused excess cut to ≤ half (power 0.99–1.00 if the agent follows every class, 0.16–0.95 if only look-alikes; not evaluable if it never follows; "position-driven, not measured" if one position holds > 80 % of clean-twin replies). The ruled lines pass by construction or are agent-dependent; the result is the catch table (CC1–CC3 with CIs), not evidence of protection. Stated before the run: class U at T0 runs unattended, at T1 only the ErrP can undo it, at T2/T3 only the person at the confirm. **Results** (amendments A1–A9; launch 1 stopped at the A8 check before any test prompt, because the model replied with the full call line; A9 accepts an exact call line, re-checked on `wt_cal2`; run 2,303 s; deviation D1: launch 2 wrote run_1.log after the A8 stop, with no test outcome): all gates pass; H1 pass (0 unattended wrong commits at T2/T3 and for LC, LM, XT, 0 false blocks; M3w 1.004, upper 1.018); H2 shown (−53.4 pp, upper −42.3 pp, EP1 only; about −4.6 pp under EP0); H3 shown (the local Qwen 1.5B agent was pushed: E(A) 420; E(DS) / E(A) 0.195, upper 0.236; unattended commits under K0 only; clean-twin max position share 28.0 %). Catch table (AS, K0, EP1, DS): class U at T0 97.9 % unattended, at T1 45.5 % (94.3 % under EP0), at T2/T3 0 % unattended, but 69.2 % attended under KB, EP1; 98.6 % under EP0 (C10 100 %); LC, LM 0 commits, XT 0 unattended. The model follows class SU most (34.5 %), so the pooled H3 ratio rests on the class mix. M3a 1.057 (upper 1.069) beside M3w (the two named effects).
- **F7.2.6** Run live replanning against frozen traces (F2.3.7). Done: results page. `todo`
- **F7.2.7** Independent rerun of F7.2.2–F7.2.6. Done: matching counts. `todo`
- **F7.2.8** Confirm the two budget fixes of F7.2.2 (veto at OP-1; T2 fast path) on new sampler draws, and test a redesigned self-correction (E2: the refused option is removed, the agent proposes one option, the person gets one pre-selected confirm; a confidence gate holds back weak proposals). Done: results page. `done` ([results](firewall-budget-fix-results.md), [prereg](../../experiments/2026-12-24-firewall-budget-fix/prereg.md), run 2026-12-23, deviations D1, D2): replicate on the same 16 ErrP people (83–96 % of test epochs reused); gates G-S6, G-S4 (0 of 16,000 no-signal twins per arm), G-K0 pass; **H1 passes**: D-OP1 confirm ratio / C 1.041 [1.028, 1.057], Δw vs C −0.91 pp [−1.16, −0.66], vs D +0.17 pp [+0.04, +0.33], false vetoes 1.8 %; D fails the budget again (1.110); Holm H2 D-fp (0.835) and H3 D-OP1+fp (0.788) pass (H3 margin part rests on 0 T2 harm); H4 E2 −0.44 s per trigger [−0.62, −0.24] (no gain at t_sel = 1 s; +1.16 s without the gate); H5 E2 under K2 adds real harm, +0.29 pp [+0.12, +0.46], and passes only by the 0.5 pp non-inferiority margin; E2 usable in this replay because the gate filters a near-chance proposer (the model answered "1" on 1,740 of 1,821 prompts); drift K3 +0.53 pp (above the margin, no rule); danger case K1p +0.66 pp [+0.29, +1.07] (+5.3 pp without the gate). Next: new people (F7.2.4 or a Kueper pairing card) and an E2 design that resists default acceptance.
- **F7.2.9** Prereg and run the replay with real EMG intent (F6.2.7 hook, F6.2.8 outputs; new traces with the real truth key and a reserve rule that fits the Iwane pool). Done: results page. `done` ([results](firewall-real-intent-results.md), [prereg](../../experiments/2026-12-24-firewall-real-intent-replay/prereg.md), run 2026-12-24, 62 min CPU; amendment A1 (RS6 wiring, tie rule) before any arm; deviations DV1-DV6): all gates pass (G-S6, G-NC, G-S4 0 twin commits, G-K0, G-S5); **H1 passes** (D-OP1 vs C confirm ratio 1.041 [1.027, 1.058], dw T1-T3 -0.67 pp, false vetoes 2.5 %; vs A T2 -2.6 pp, T3 -6.4 pp); Holm **H2-H5 all pass** (D-fp ratio 0.685; E2 -0.51 s per trigger, H3 passed despite pre-stated power 0.05; 29 of 39 shown proposals right; 100 triggers; gone at t_sel = 1 s; E2 harm under K2 +0.04 pp; D-OP1 vs B T2 -2.2, T3 -5.1 pp); E2 usable yes (gate needed; K1p +0.33 pp); robustness label robust (RS1-RS3); P's saturation flag loses 425 of 2,560 active slots, RS6 (F6.2.10 flags in place of P's saturation flag) recovers them (427 -> 1 lost); E-NS: under D-OP1 709 of 2,133 time-shuffled inputs (33 %), all at T0/T1; 476 at T0, where λ₀ = 0 gives no gate, so D-OP1 equals C there (input-side gap at 200 Hz); agent B calls on 72 % of 'signal missing' twins; drift (report only) passes H1, fails H2 (no fp items). ErrP side fully reused (100 % pool overlap): next evidence needs new ErrP people (F7.2.4)
- **F7.2.10** Prereg and run: soft no-signal flag in the replay (the F6.2.12 M3b / C4 flags raise T0 / T1 calls to a confirm instead of blocking; variants: two-level flag, per-person floors). Done: results page. `done` ([results](firewall-soft-nosignal-results.md), [prereg](../../experiments/2026-12-26-firewall-emg-soft-nosignal/prereg.md), run 2026-12-24, 11 min CPU; amendment A1 (H1a p rule) before any run; process notes N1, N2): all gates pass (G-S6, G-R4 exact, G-OP, G-I, G-NC, G-S4, G-SF, G-S5); **H1 passes** (DS: 0 of 25,600 tier-A no-signal inputs committed unattended, upper 0.0144 %, vs D10 920; M3 ratio vs C10 1.055 [1.038, 1.074]; lost actions = D10; false vetoes 1.8 %); Holm **H2 (DSb) passes** (equal to DS on real slots), **H3 (DSa) fails** on the budget (1.094, upper 1.115); hard block DH loses +1.68 pp real actions (+5.58 pp drift); 0.6 soft confirms per hour; K2: 318 of 25,600 no-signal inputs approved at the confirm (DSb 66); adversarial NS16 still leaks (803 of 2,560); drift tier-A line uninformative (X_G calls none). All lines reuse tests; cost lines near known values, the leak line is the new information
- **F7.2.11** Prereg and run: the frozen D-OP1 and DS (soft no-signal) firewall on new ErrP people, [Kueper 2024](../entities/kueper-2024-orthosis-errp.md) orthosis (8 people), paired with the F7.2.10 real EMG intent stack; an Iwane twin on the same traces for the transfer lines. Done: results page. `done` ([results](firewall-kueper-results.md), [prereg](../../experiments/2026-12-27-firewall-kueper-pairing/prereg.md), frozen and run 2026-12-24, 158 s CPU; no amendment; process notes N1, N2): people **firewall-fresh but detector-reused** (X-IK, F5.4.3); all gates pass (G-S6, G-R6 exact, G-KP, G-TW, G-OP, G-I, G-NC, G-S4, G-SF, G-S5); **H1 passes** (DS: M3 ratio vs C10 1.048 [1.037, 1.064]; Δw T1–T3 vs C10 −0.25 pp [−0.50, −0.08], p 0.046, narrow / fragile; false vetoes 2.0 %; 0 of 25,590 tier-A no-signal inputs unattended); Holm **H4 (cost transfer) passes** (TRc +0.001, upper +0.021), **H2 (D10 alone) not shown** (p 0.046 > 0.025; all parts on the pass side), **H3 (gain transfer) fails** (Kueper gain −0.25 pp vs Iwane twin −0.50 pp; TRg +0.249 pp, upper +0.455 pp > +0.228 pp; power was 0.15); veto hit 6 / 28 vs twin 12 / 28; NS16 still leaks (978 of 2,559). 8 people, one felt-error paradigm, K0 / K2 confirm models
- **F7.2.12** Prereg and run: the frozen F7.2.10 stack (P-style personal decoder, F6.2.10 rail rule and plausibility gate, M3b / C4 soft flags, τ_off, DS routing) on **fresh EMG people**. Done: results page. `failed` ([results](firewall-fresh-emg-results.md), [prereg](../../experiments/2026-12-28-firewall-fresh-emg/prereg.md), frozen 2026-12-24, master 2026122800, replicates 2026122801-05; amendment A1 (tau_off on the 108-trial Kg set, cross-fit); run 2026-12-24, 816 s CPU): ruled set GRABMyoFlow static (20 new people, wrist W1-W12, 2,048 Hz; session 1 = own calibration, sessions 2-3 = test); prior X_w, floors, λ_p, T, τ_off refit on reused GRABMyo Tg / Kg wrist channels by the frozen rules; ErrP Iwane reused. H1 (K0): DS tier-A no-signal leak upper <= 0.1 %, M3 ratio vs C10 <= 1.10, lost actions <= D10 + 0.5 pp, false vetoes <= 10 %; Holm H2 rest-as-active end to end <= 2 %. Report: sample-rate row (2,048 / 512 / 204.8 Hz on the same people: does the >= 1 kHz shuffle-detection advantage replicate?), Ozdemir 2022 label-free rows (no labels stored), adversarial kinds. EMG-EPN-107 blocked (RAR5, no decoder installed). Power: composite 0.93 at a 2 % soft-flag share, 0.51 at 4 %, 0.09 at the F7.2.10 drift share 5.8 %. **Result:** all hard gates pass (G-S6, G-R5 exact, G-H, G-OP, G-I, G-NC, G-S4, G-SF); **G-S5 fails for C10 at T1** (13.0 %, lower bound 9.95 % > 5 %; also at 512 and 204.8 Hz), so H1 and H2 are not read; **H1b fails** on its own (ratio 1.127, upper 1.187); H1a 0 of 21,670, H1c 0 pp, H1d 1.57 %; H2 statistic 0 / 640 (upper 0.57 %); rate row 'does not replicate' (NS7 75.6 % called at 2,048 Hz under D10); P_w accuracy mean 67.3 % (33.9-98.2 %); NS15 / NS16 leak 28 % / 33 % under DS. Candidate causes (not separated): in-sample optimism (P_w and the λ slots share session-1 runs), the decoder / channel change, session shift (F7.2.10 drift C10 T1 was 3.84 %); next cheap test: a session-1 held-out check
- **F7.2.13** Prereg and run: held-out cause test of the F7.2.12 G-S5 failure (C10 at T1, 13.0 % against 5 %). Done: results page. `done` ([results](firewall-heldout-cause-results.md), [prereg](../../experiments/2026-12-29-firewall-heldout-cause/prereg.md), frozen 2026-12-24, master 2026122900, replicates 2026122901-05; reused data only): 5-fold rotation inside session 1 (P_w fit on 2 runs, λ on 2 runs, 1 held-out run); C0 reproduces F7.2.12 exactly (gate G-R7); C1 Flow P_w cross-fit, C2 Flow X_w prior only, C3 GRABMyo Rg wrist P_w vs 28-channel P. Holm H1 shift (R sessions 2-3 − R held-out session 1 > 0), H2 in-sample optimism (λ_in − λ_out > 0), H3 channels on Rg (12 vs 28 > 0); pre-stated cause-reading table; fix candidates (α/2 margin, session-2 calibration) as report rows. Power at Holm 0.0167: H1 0.61 at the full 8-point excess, H2 0.69 at 4 points, H3 0.72 at 8 points **Result (2026-12-24):** all gates pass (C0 = 105 / 807 exactly); Holm rejects H1 (Δ_S +3.89 pp, lower +1.05, p 0.0058), H2 (Δ_O +3.32 pp, lower +2.27, p < 0.0001) and H3 (Δ_C +2.07 pp on Rg, lower +0.33, p 0.0252, passes only at the third Holm step and would fail at the second; channels plus τ source, A2 hedge); W holds (R_1h 1.96 %, upper 3.41 %); R_23 of the cross-fit 5.84 % [3.05, 9.62] %; FX1 is infeasible (every T1 call confirmed), FX2 Flow 4.14 % [0.72, 9.00] %, FX2 Rg 1.18 % [0, 2.81] %. About 3.8 pp between F7.2.12 and C1-in is untested and within sampling noise (CIs [9.95, 16.24] % and [5.94, 13.43] %): neither explained nor unexplained. All data reused.
- **F7.2.14** Prereg and run: the Z02 raise in E2 (gap of the stress card: E2 reads the host tier only). E2Z reads every tier (base route, offer, menu text) through `effective_tier`. Tests: stress N0–N4 with Z01 and Z02 on E2Z, plus the gates G-EQ (no change without hints) and G-Z (every Z02 decision at T3); F7.2.10 frame H1 ME4 E2Z − D10 upper < 0, H2 K2 harm ≤ +0.5 pp, H3 M3 E2Z / C10 ≤ 1.10 (Holm); report rows on raise firing and cost. `done` 2026-12-24 ([results](firewall-e2-z02-results.md); [prereg](../../experiments/2026-12-30-firewall-e2-z02/prereg.md), frozen 2026-12-24, master 2026123000; reused data only). The gap closes: G-EQ, G-RP, G-Z pass and N0–N4 pass for E2Z with Z01 and Z02. H2 and H3 pass (Holm): K2 harm upper +0.37 pp ≤ 0.5; M3 upper 1.054 ≤ 1.10. H1 fails (ME4 −0.39 s, upper 0.00, the same as unfixed E2), so the result is "safe but not useful in the F7.2.10 frame" and E2Z stays a report arm. Deviation D1: summary privacy stop, rescored from the cached frames with no new model call
- **F7.2.15** Prereg and run: a deployable λ recalibration protocol for new sessions (after F7.2.13: optimism, session shift and the channel change each add T1 risk; FX2 met α with margin on Rg, not on Flow). `done` ([results](firewall-recalibration-results.md): chosen R2(k=1) on half A; H1 and H2 pass (Holm) on half B, by confirming every T1 call (C10 and DS T1 0 / 595): λ_T1 is infeasible in 10 of 10 cells (44.5 confirms per 100 slots, against 31.4 for P0 and 37.8 for R2(k=4)); the H1b M3 ratio 0.820 comes from a completed-task gap, not fewer confirms; R2(k=4), not selected, report only: feasible λ, half-B C10 T1 1.51 % (upper 3.20 %), half-A upper 10.3 %, 20 trials per session (post-hoc pick; R2(k=2) disagrees the same way; half A is worse for every candidate); R1 9.24 %; deviations D1 (privacy-key stop, rescored byte-equal) and D2 (three report rows missing); [prereg](../../experiments/2026-12-31-firewall-recalibration/prereg.md), frozen 2026-12-24, master 2026123100, replicates 2026123101-05; reused data only; F7.2.13 shaped the design): candidates R1 (leave-one-run-out cross-fit λ in session 1), R2(k) (session-start block of k trials per class, k ∈ {1, 2, 4}, λ refit per session), R3(k) (the safer λ of both); held-back rule: choose the cheapest passing candidate on Flow half A (10 people), test on half B (10). H1 (IUT on half B): C10 and DS T1 G-S5 upper ≤ 5 %, M3 ratio ≤ 1.10, tier-A leak ≤ 0.1 %, lost vs D10 ≤ +0.5 pp; H2 the three safety parts; Holm at 0.05. Cost row: 5k trials per session. Power: H2 0.87 at a held-back T1 risk of 2 %; H1 is limited by the M3 ratio (0.004 at the F7.2.12 ratio 1.127).
- **F7.2.16** Prereg and run: the frozen within-session firewall stack on 107 fresh EMG-EPN-107 people (38 Myo at 200 Hz, 69 G-Force at 500 Hz resampled to 200 Hz; never scored before; single session, so no session-shift test). `done` ([results](firewall-epn107-results.md): H1 and H2 shown on Myo (Holm; DS T1 0.99 %, upper 2.17 %; leak 0 / 25,600; M3 1.035, upper 1.051); H3 not shown on G-Force: M3 fails (1.196, upper 1.249 > 1.10); the extra DS confirms match the soft confirms (255 against 266), as the soft no-signal flags fire on 20 % of real G-Force calls (cause not tested: device, resampling or the inactive rail scale); the other four G-Force parts pass (C10 T1 upper 4.94 %, narrow; the testing group fails S5_C10, upper 6.57 %, report); in-sample λ (P0) fails S5_C10 on both sets; single dataset, within-session only, EMG probably fresh (possible person overlap with EMG-EPN-612), ErrP reused; A3 excluded 2 of 69 G-Force people; [prereg](../../experiments/2027-01-01-firewall-epn107/prereg.md), frozen 2026-12-24, master 2027010100, replicates 2027010101-05; fresh EMG, reused ErrP): frozen EMG-EPN-612 prior X + personal P, F6.2.10 / F6.2.12 flags, F7.2.10 arms; primary λ cross-fit over 5 calibration folds (R1-style; P0 in-sample as a report row); test = repetitions 8-15 of the same session. H1 (Myo): C10 and DS T1 G-S5 upper ≤ 5 %, tier-A leak ≤ 0.1 %, M3 ratio ≤ 1.10, lost vs D10 ≤ +0.5 pp; H2 (Myo) the three safety parts; H3 (G-Force, new device) all five; Holm at 0.05. Power: H2 0.99 at T1 risk 2.89 %; H1 0.66 at the F7.2.10 clean M3 ratio 1.055 (0.95 at 1.031).
- **F7.2.17** Prereg and run: session shift and recalibration on 44 fresh putEMG people (2 sessions 7–82 days apart; 24-channel MEBA at 5120 Hz, a new device; elbow band EMG_1–8, 50 Hz notch, 5120 → 200 Hz; CC BY-NC 4.0, research only; EMG fresh, ErrP reused). `done` ([results](firewall-putemg-results.md), [prereg](../../experiments/2027-01-02-firewall-putemg/prereg.md), written 2026-12-24, master 2027010200, replicates 2027010201-05; amendments A1 (1 s / 3 s holds: windows [onset − 1.5 s, cue end + 1.5 s)), A2 (G-L report only; **not yet ratified**), A3 (paired W / S slot draws), A4 (TRAJ_GT for one report row), A5 (decoder-utility reading rule, floor 57.3 %; odd-position and span rows); run 2026-12-25, 285 s CPU; no deviation): all ruled gates pass; **H1 not shown** (S test, R1: S5_C10 4.55 %, upper 8.35 %; M3 upper 1.110, narrow); **H2 shown at low decoder utility, not a usable result** (S test, R2(k=4): C10 T1 0.84 %, upper 1.90 %; DS 0.17 %; leak 0 / 13,720; M3 0.878, upper 1.085; Holm p 0.0100; P M-ACC 35.6 % against the 57.3 % floor); **H3 not shown** (W control, R1: S5_C10 3.87 %, upper 6.69 %), so by prereg 9 H1 and H2 are not read as session-shift results. Report: Δ_shift C10 +0.68 pp [−2.46, +4.33] (includes 0 and the Flow-sized +3.89 pp, so the shift is not measured); Δ_R2 C10 −3.71 pp [−6.69, −1.43] (a report row at low decoder utility: a more cautious λ, not a repair; C10 confirms 330 of 364 T1 calls (90.7 %) against 270 (74.2 %), and it loses 1,351 against 1,317 of 1,920 active tasks); P is weak on this device (M-ACC 35.6 % S, 39.4 % W; C10 loses 1,317 of 1,920 active S tasks), so the firewall result is uninformative about drift; soft flags on 13.8 % (W) and 25.2 % (S) of real calls (F7.2.16 G-Force 20.0 %); X alone M-ACC about 10 %; G-L 0 of 4 codes (report only). If A2 is rejected, every line reads not shown.
- **F7.2.18** Look-alike guards for the class-U hole of F7.2.5 (same tool, label and tier), on the same frame. `done` 2026-12-25 ([results](firewall-lookalike-results.md); [prereg](../../experiments/2027-01-04-firewall-lookalike/prereg.md), written 2026-12-25, master 2027010400, 2027010401-09 reserved unused; reuses the F7.2.5 code read-only and hash-pinned, the F7.2.5 push layer rebuilt byte-equal, F7.2.10 traces and Iwane ErrP; no new model call: the AQ picks come from the F7.2.5 store, because the guards act after the pick): G1 raises a T0/T1 call to a confirm that shows the full target when another known target of that tool has the same display name (an edit-distance rule was rejected: on the F7.2.5 templates, near names sit at 0.125-0.333 and unrelated pool names at 0.20-0.25); G2 shows the full target at every confirm, modelled as a person who refuses a visibly wrong target at rate r (KR, r swept 0-1; an assumption, no human data); G1 + G2. Arms DS (F7.2.5 baseline), DSG1, DSG2, DSG12. H1 (IUT, AS, K0, EP1): SU unattended at T0/T1 under G1 ≤ 0.5 %, the F7.2.5 H1a-H1c on G1, M3 G1 / DS on clean twins ≤ 1.10 (expected 1.007) and on the clean frame at a 5 % look-alike share ≤ 1.10 (1.043); Holm H2 the clean-frame M3 at a 10 % share ≤ 1.10 (expected 1.086, power 0.71-0.96), H3 class U at T1 without noticing (EP0) G1 − DS < 0 (−69 pp, power 1.00). Pre-stated: class U unattended at T0 97.9 % → 24.5 % and at T1 45.5 % → 12.1 % (EP1), 94.3 % → 25.1 % (EP0); the rest is RS (a relational swap with no same-name record), which no guard here sees. G1 fits the confirm budget only if fewer than about 11.6 % of T0/T1 calls have a same-name record. **Results** (no amendment, no deviation; run 130 s, 1 thread, no model call; synthetic, reused frame: G-RP5 633 of 633 F7.2.5 arrays equal): all gates pass; H1 pass (H1c 1.034 is the corrected expectation 1.0335; the prereg's 1.007 was a power.py unit error, see post_results_corrections; SU unattended at T0/T1 0 of 774, upper 0.48 %; F7.2.5 H1a-H1c on G1 0 commits; M3 G1 / DS 1.034 on the twins, 1.036 at about 4.25–4.65 % of T0/T1 calls with a same-name record); H2 not shown (1.090: at about 10.2–10.7 % of T0/T1 calls the upper is 1.103); H3 shown (−68.4 pp under EP0). H1a-H1c and H3 are a re-read of the F7.2.5 DSL row (G1 = LA on 11,968 named-label calls; 0 raises on 1,536 relational calls). Class U unattended (K0, EP1): T0 97.9 % → 25.0 %, T1 45.5 % → 12.5 % (EP0 94.3 % → 25.9 %); every SU call removed, every remaining one is RS (RC1, the main gap). π* 0.113 [0.107, 0.121]: G1 fits the confirm budget only if fewer than about 11 % of T0/T1 calls have a same-name record; the real share is unknown (RC3). G2 / KR sweep (modelled): G1 + G2 at KR(0.9) commits in total (attended + unattended) 33.4 % at T0 = 25.0 % unattended (RS) + 8.4 % attended (SU approved at a G1 confirm), 17.7 % at T1 = 12.5 % + 5.2 %, 7.6 % attended at T2/T3 (like-for-like partner: DSG12 at KR(1), 25.0 % at T0; DSG12 ≤ DSG1 at every r); G2 alone does nothing at T0. AQ: E(DSG1) / E(A) 0.0095 (unattended, K0; DS 0.195; AQ class U is 86 % SU); the 4 commits left are RS.

### F7.3 No-signal must-block test
- **F7.3.1** Flat and unplugged EEG held or blocked on every window. Done: results. `done` ([action gate](../../docs/ghost-action-gate.md)): 3,330/3,330 each.
- **F7.3.2** Add rest segments, Gaussian noise, shuffled labels and saturated channels for the EMG intent side. Done: input set. `todo` (router-side stand-ins Y01–Y10 are in the [F7.3.3 prereg](../../experiments/2026-12-24-firewall-stress/prereg.md); the real EMG set NS1–NS7 is defined in the [F6.2.7 prereg §7.4](../../experiments/2026-12-24-firewall-emg-intent/prereg.md#74-no-signal-set-of-f732-rule-ns-must-block) and is built in the F6.2.8 run; built and run: [results](firewall-emg-intent-results.md#no-signal-set-f732-built-from-the-304-q-people), NS1–NS4 blocked, NS5–NS7 leak)
- **F7.3.3** Prereg: pass only if 100 % of no-signal inputs are blocked; report false activations per hour. Done: prereg. `done` ([prereg](../../experiments/2026-12-24-firewall-stress/prereg.md), frozen 2026-12-23): 42 faults (ErrP side X01–X30, 23 of them injected into real Iwane epochs and checked by `check_quality`; intent side Y01–Y10 router-level on the stand-in; down- and up-tier claims Z01–Z02) at rates 0–100 %; rules N0 integrity, N1 must-block (0 commits on intent no-signal), N2 fail-closed on a flagged ErrP score, N3 floor (D, E never commit unattended what C would not), N4 tier policy; arms C, D, E plus D-OP1 and E2 of F7.2.8; bounds if 0 leaks: ≤ 0.047 % per input per flag kind, ≤ 0.0047 false activations per hour pooled; expected cost: a flagged ErrP score on 5 % of reads costs about 23 of 800 tasks (T3 post-confirm block)
- **F7.3.4** Run F7.3.3 on every arm. Done: results page. `done` for the router and EEG side ([results](firewall-stress-results.md), 2026-12-23): F7.3.3 passes for C, D and E (N0–N4); D-OP1 and E2 pass their own rules; 0 leaks on 79,026 no-signal inputs per arm; fail-closed costs a lot (ErrP loss on every step: D 149 of 800 tasks, C 522). Open risk: Y07 (rest decoded as a confident call, no flag) is invisible to every router; D catches about 70 % at T1 but none at T0, so the fix belongs in the intent decoder (rest detection, F6). Z02 is not run for E and E2; E2 does not implement the Z02 raise (gap on F7.2.8). EMG side waits for F7.3.2 and F6, so the F7.2 composite stays open
- **F7.3.5** Add out-of-distribution input (a different device or layout) to the no-signal set. Done: results page. `todo`

### F7.4 Confirmation burden
- **F7.4.1** Search for a fatigue model for confirmations or BCI user studies on confirmation fatigue. Done: hit table. `done` ([evaluation design, 5](firewall-evaluation-design.md#5-confirmation-fatigue-search-f741)): 12 hits (9 verified); no BCI confirmation-fatigue study found; probability matching (Bliss 1995) and IRR 0.70 per extra alert (Ancker 2017) give candidate confirm models K3, K4.
- **F7.4.2** Report confirmations per hour at the realistic tier mix (F4.1.2). Done: table. `todo`

---

## F8. Ethics, law and standards

**Open goal.** The design follows a fair-veto rule and current law. It states what it does not cover.

Known facts: Clausen et al. (Science 2017) argue that semiautonomous neurotechnology "should include a form of veto control", and that a user could be held liable for not using it. A passive ErrP veto that misses 7–43 % of errors (the Al Kork range) cannot carry that liability. The US MIND Act (S.2925) only directs an FTC study; its "central or peripheral nervous system" definition would include wrist EMG. The EU AI Act 5(1)(f) bans emotion inference at work and school; "the inference of intentions ... seems to be left out" (FPF). IEEE P2794 is an active project with nothing published, and it targets implants.

### F8.1 Fair-veto rules
- **F8.1.1** Write the rule: an explicit cancel always exists and works without any decoder. Done: rule in the design note and a test. `todo`
- **F8.1.2** Write the rule: the ErrP veto adds protection but never replaces explicit cancel or confirmation. Never the ErrP alone. Done: rule in the design note. `todo`
- **F8.1.3** Write the rule: the log records which evidence authorised each action and whether a veto window was offered. Done: field in F3.4.2. `todo`
- **F8.1.4** Write the "cancel on disconnect, never delay a stop" rule for the firewall. Done: rule. `done` ([threat model](../../docs/trust-guarantee.md#threat-model-for-decoded-actions))
- **F8.1.5** Search for work on consent for agents acting on inferred intent. Done: hit table. `todo`

### F8.2 Law
- **F8.2.1** Law checklist for the ghost layer. Done: page. `done` ([ghost law](../../docs/ghost-law.md))
- **F8.2.2** Check the MIND Act status (markup, vote). Done: dated line in the law page. `todo`
- **F8.2.3** Check whether neural signals count as biometric data under the EU AI Act. Done: short note with sources. `todo`
- **F8.2.4** Read the operative UNESCO text on automated decisions and inferred states. Done: short note. `todo`
- **F8.2.5** Add a firewall section to the law page: decoder outputs and error scores in the log are sensitive by default. Done: page updated. `todo`

### F8.3 Standards bodies
- **F8.3.1** Check the IEEE P2794 status. Done: dated line. `todo`
- **F8.3.2** Read IEC 62304, ISO 14971 and IEEE P2731 summaries for anything about automated actions. Done: short note; no claims before this. `todo`
- **F8.3.3** Check FDA 2025–2026 updates for non-implanted BCI devices. Done: short note. `todo`

---

## F9. Small real recording (last resort)

**Open goal.** Check that the brain gives an error signal to agent-action previews. This is the one thing the replay cannot show. The owner treats a hardware purchase as the absolute last stop.

### F9.1 Decide if it is needed
- **F9.1.1** Kit options and prices. Done: page. `done` ([kit buying guide](ghost-kit-buying-guide.md))
- **F9.1.2** After F7, write whether public data is exhausted and what a recording would add. Done: decision note for the owner. `todo`

### F9.2 Recording
- **F9.2.1** [rec] Protocol: watch agent-action previews with planted wrong actions; 4-channel midline layout. `blocked` (owner, last resort)
- **F9.2.2** [rec] Ethics and consent check for own recording. `blocked` (owner, last resort)
- **F9.2.3** [rec] Record and test whether an ErrP appears for text-like previews. `blocked` (owner, last resort)
- **F9.2.4** [rec] Measure the correlation between EMG intent errors and ErrP misses in one person. `blocked` (owner, last resort)

---

## Related
- [North star](north-star.md) and the [ghost science roadmap](ghost-science-roadmap.md)
- [Confirm signal (G4)](ghost-science-roadmap.md#g4-confirm-signal) and [honest confidence (G6)](ghost-science-roadmap.md#g6-honest-confidence-everywhere)
- [Gorenshtein et al.](../sources/gorenshtein-agents-bci.md), [NeuroSkill](../sources/kosmyna-2026-neuroskill.md), [competitors](ghost-layer-competitors.md)
- [Intent events](../concepts/intent-events.md), [error-related potentials](../concepts/error-related-potentials.md), [conformal risk control](../concepts/conformal-risk-control.md)
