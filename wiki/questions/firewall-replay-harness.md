---
title: "Firewall replay harness (design)"
type: question
tags: [firewall, agent-safety, replay, errp, emg, tiers, synthetic-pairing, design, internal]
sources: [al-kork-2026-observer-errp-unseen-people]
updated: 2026-12-23
---

> **Internal working notes for the AI-assisted workflow. Not user documentation.**

# Firewall replay harness

This page is a design note for five tasks of the [firewall roadmap](firewall-science-roadmap.md#f2-replay-harness):

| Task | Subject | Section |
|---|---|---|
| F2.1.3 | Event clock, inputs, outputs, log fields, the five arms | [1](#1-harness-f213) |
| F2.1.4 | The "virtual subject": one EMG intent user + one ErrP user, fixed by seed | [2](#2-virtual-subject-f214) |
| F2.1.5 | Stub tool set across T0–T3 | [3](#3-stub-tool-set-f215) |
| F2.1.6 | How a decoder error becomes a wrong tool call | [4](#4-from-decoder-error-to-wrong-tool-call-f216) |
| F2.2.1 | The pairing-assumption box for every results page | [5](#5-pairing-assumption-box-f221) |

It is design only. No code changed and no data was read. The pairing prereg (F2.2.2), the sampler (F2.2.3) and the arm and metric tables of F7.1 are separate tasks. This page gives them a fixed frame.

Inputs: the tier rules in [risk tiers](firewall-risk-tiers.md), the binding and undo rules in [approval and undo](firewall-approval-and-undo.md), the per-tier targets in [calibration budget](firewall-calibration-budget.md), the [local firewall](../../docs/ghost-firewall.md), the [MCP proxy](../../docs/ghost-mcp.md), the [agent replay](../../docs/ghost-agent-replay.md), the [two-signal confirmation replay](../../experiments/2026-12-21-ghost-confirm-firewall/README.md) ([prereg](../../experiments/2026-12-21-ghost-confirm-firewall/prereg.md)), the [Iwane entity page](../entities/iwane-2023-errp-multisession.md) and the [observation-ErrP pool](../entities/observation-errp-pool-datasets.md).

## 0. What we reuse

| Existing part | Reused as | Gap the harness must close |
|---|---|---|
| `Firewall` with host registry, preview callback, event provider and shared clock ([firewall](../../docs/ghost-firewall.md#connect-a-local-host)) | The gate under test in arms C, D, E. Driven with a virtual clock and a scripted event provider, as in the demo. | Three tiers only, one string argument, no undo. Until T0–T3 and undo exist in code, the harness runs the prototype under the [tier map](firewall-risk-tiers.md#5-map-from-the-prototype-tiers-f312) (`undoable` acts as T2) and reports T1 rows as "not testable". |
| 800 ms event window from the marker, 250 ms dispatch limit | The event clock (section 1.1) | — |
| Agent replay: local Qwen2.5 1.5B, CALL or STOP on a supplied proposal ([agent replay](../../docs/ghost-agent-replay.md)) | The advisory host of arm B and the correction step of arm E | The model did not plan tasks. Here it also does not plan; it only decides (B) or proposes one correction (E). |
| Two-signal replay rules ([prereg](../../experiments/2026-12-21-ghost-confirm-firewall/prereg.md)) | (a) The truth key is used for scoring, never for routing. (b) Every arm receives the same evidence slots, even when it ignores a source. (c) A held tool is never invoked; counterfactual outcomes go to a separate scoring ledger. (d) Aggregate inputs are pinned by SHA-256. | — |
| Iwane detector, S1 → S2 AUC 0.898 ([results](ghost-iwane-fresh-results.md)), window 0–0.70 s | The error score `e` per epoch | The detector window ends before the online colour feedback (about 0.76–0.92 s after the marker in S2 and S3, [entity page](../entities/iwane-2023-errp-multisession.md#caveats)). The harness keeps this window. |

## 1. Harness (F2.1.3)

### 1.1 Event clock

The harness uses a virtual monotonic clock. Nothing waits in real time. All times are relative to the marker t0 of the call.

| Time | Event | Tiers |
|---|---|---|
| t_i | The EMG trial ends. The decoder emits a posterior. The agent turns the decoded choice into a proposed call. Agent latency is set to 0 (not measured). | all |
| t0 = t_i | **Preview shown** (T2, T3) or **result shown** (T1). This is the marker. T0 runs here with no hold. | T0–T3 |
| t0 + 0.2 s … t0 + 0.8 s | ErrP window (200–800 ms). The Iwane detector reads 0–0.70 s of it. | T1–T3 |
| t0 + 0.8 s | Event window ends | T1–T3 |
| t0 + 1.05 s | Latest valid error score (0.8 s window + 0.25 s dispatch limit). A later score is "late" and counts as a signal fault. | T1–T3 |
| t0 + 1.05 s | T2 decision: do, or open confirm | T2 |
| t_c = t0 + 1.05 s + c | Explicit confirm answered; c is the confirm time of the confirm model (section 1.4) | T2 (if confirm), T3 |
| t_c … t_c + 1.05 s | Post-confirm window: the bound request is shown again; a second epoch is scored | T3 |
| max(W, 1.05 s) | **Commit point** for T1. Automatic undo ends. W ∈ {1, 3, 10} s ([approval and undo, 3.1](firewall-approval-and-undo.md#31-timeline)). | T1 |
| next t0 | Single flight (D3, U4): the next preview waits for the commit point or the final decision of this call | all |

Time per action is the gap from t_i to the next possible t0. It includes holds, confirm time and the T1 wait for the commit point.

### 1.2 Inputs per proposed call

| Field | Type | Source | Used for routing? |
|---|---|---|---|
| `posterior` | vector over the active gesture classes + rest | EMG decoder on a held-out trial | yes (A, B, C, D, E) |
| `pred_set` | set of classes | Conformal set from the posterior, if the arm uses one | yes (C, D, E, optional) |
| `top1`, `margin` | class, float | From `posterior` | yes |
| `q_intent` | `good`, `bad`, `flat`, `saturated`, `missing`, `abstain` | EMG no-signal gate ([P11-12](../../experiments/2026-11-20-p11-12-emg-nosignal-gate/results.md)) | yes |
| `call` | server, tool, canonical arguments | The option the decoded class selects (section 4) | yes |
| `tier`, `tier_reasons` | T0–T3, list of E-codes | Tier rules applied to `call` ([risk tiers, 3.1](firewall-risk-tiers.md#31-computation)). Computed on the actual call, never on the intended one. | yes |
| `e`, `q_errp` | float in [0, 1], quality flag | Error score of the paired epoch (section 2); `late` if after t0 + 1.05 s | yes (D, E only; C receives it and ignores it) |
| `e2`, `q_errp2` | as above | Post-confirm epoch (T3, and T2 after confirm) | yes (D, E) |
| `truth` | `right` or `wrong`, error kind (section 4) | Task script and decoded class | **no**, scoring only |

The epoch for `e` is drawn by the truth key (wrong call → error epoch, right call → correct epoch). This is the only place where the truth key touches a signal. The router never reads `truth`.

### 1.3 Outputs per call

| Output | Values |
|---|---|
| `decision` | `do`, `confirm`, `block`, `undo` (T1, after `do`) |
| `outcome` | `committed`, `not_committed` (blocked, declined, expired), `undone_errp`, `undone_explicit`, `undone_signal_loss`, `undo_conflict`, `unknown` ([approval and undo, 3.2](firewall-approval-and-undo.md#32-rules)) |
| `result` | `right_committed`, `wrong_committed`, `wrong_stopped` (blocked, declined or undone), `right_lost` (false block, false veto, false undo, declined) |
| `hold_s`, `confirm_s`, `wait_s` | Seconds on the virtual clock |
| `parse_failure` | B and E only: the model output could not be read. Counted apart (F7.1.2). |

A stub tool that receives a `do` appends one row to an in-memory list and returns a receipt (section 3). The scoring ledger compares the receipt list with the truth key.

### 1.4 Models the replay must state

The replay has no human. Each run states these models in its prereg.

| Model | Primary | Sensitivity |
|---|---|---|
| Explicit confirm (T2 confirm, T3) | **K0 oracle**: approves every right call, refuses every wrong call, c = 3 s | **K1 rubber stamp**: approves all; **K2 proxy**: approve right 42/48, approve wrong 8/48 (the wrist extension and flexion fractions of the [EMG confirm replay](../../experiments/2026-12-21-ghost-confirm-emg/README.md), a proxy only); c ∈ {1, 10} s |
| Explicit cancel in the T1 window | **X0 none** | **X1**: a wrong T1 call is cancelled with probability 0.5 at t0 + 1.5 s (only if W > 1.5 s) |
| Agent (B, E) | Pinned Qwen2.5 1.5B Q4_K_M, temperature 0, as in the [agent replay](../../docs/ghost-agent-replay.md) | A scripted policy that follows the advice with a fixed rate |

All numbers in this table are **our assumptions**, not measurements. K0 makes T3 errors vanish once a confirm opens. So the main results for T3 are confirm counts and confirm seconds, not wrong-action rates.

### 1.5 The five arms (F7.1.1)

Every arm sees the same frozen trace: the same virtual subjects, the same calls, the same EMG trials and the same epochs (section 2.3).

| Arm | Name | T0 | T1 | T2 | T3 | No or bad signal |
|---|---|---|---|---|---|---|
| **A** | Top-1 decode acts | do | do, no undo | do | do | do (no gate) |
| **B** | Confidence in the prompt (advisory) | The model sees posterior, margin, tier and quality, and says CALL or STOP. CALL runs. Nothing is enforced. | same | same | same | model decides |
| **C** | Firewall, no ErrP | do if confidence ≥ λ₀, else block | do; commit at max(W, 1.05 s); undo only by explicit cancel | **always confirm** (D1: one decoded channel alone never approves T2) | confirm | block |
| **D** | Firewall + ErrP veto and undo | as C (no ErrP role at T0) | do; ErrP after display → undo, then confirm | hold 1.05 s; do only if e < λ_e **and** confidence ≥ λ₂; else confirm | confirm; e2 ≥ λ_e after confirm → block | block |
| **E** | Hybrid | as D | as D | as D | as D | block |

Arm E: where D would confirm, block or undo for low confidence or a high e, the model proposes **one** correction (a different option of the same step). The correction is a new call with a new preview, a new epoch from the reserve (section 2.3) and the D rules. If it is not admitted, the original D route applies. Only one correction per call. This departs from the draft rule F5.5.1 ("a veto routes to confirm or undo, never to an alternative action"). Arm E exists to measure what that rule costs.

> **Our take:** arm C already confirms every T2 call. So the ErrP in arm D can pay only in three ways: fewer T2 confirms, automatic undo of wrong T1 calls, and a block after a wrong T3 confirm (which K0 makes empty). F7 must report these three effects apart.

Thresholds λ₀, λ₂, λ_e come from the calibration pool of the condition (CRC for T0 and T1, LTT for T2, per [calibration budget](firewall-calibration-budget.md)). Until a T2 threshold is feasible, D confirms every T2 call, as C does. Matched coverage (F7.1.2) needs a sweep of λ₀ per arm; the harness takes λ values as inputs and never tunes on the test trace.

### 1.6 Log fields and publication

The per-call log is local and sensitive. Decoder outputs, confidences and error scores are neural data by default (F3.4.3). Only aggregate counts leave the machine (F2.4.2).

| Field | In the local log | Published |
|---|---|---|
| replicate, condition, arm, W, confirm model, cancel model | yes | yes (as table keys) |
| virtual-subject ID (opaque), EMG person, ErrP person | yes | **no** |
| step index, option index, call index, attempt (0 or 1 for E) | yes | no |
| tool ID, tier, tier reasons | yes | tier only, as a table key |
| error kind, same-tier or cross-tier (up, down) | yes | yes (as table keys) |
| EMG trial ref, posterior, margin, set size, q_intent | yes | no |
| epoch refs, e, e2, q_errp, q_errp2 | yes | no |
| t0, decision time, commit time | yes | no |
| decision, outcome, result | yes | counts only |
| hold_s, confirm_s, wait_s | yes | sums and means per table cell |
| parse_failure | yes | counts only |
| receipts of stub tools | yes | counts only |
| input hashes, seed table, code commit | yes | yes |

Publication rules:

1. Tables are counts over all virtual subjects of a replicate. No row per person, per virtual subject or per call.
2. Confidence intervals resample **ErrP people** (16 in Iwane) as clusters, because a person's epochs are not independent.
3. The local log stays outside the repo (in the data folder). A privacy check (F2.4.2) fails the run if a published file holds a per-person key.
4. As in the [firewall demo](../../docs/ghost-firewall.md#read-the-decision-log), published rows never hold tool arguments, results or signal values.

## 2. Virtual subject (F2.1.4)

### 2.1 Rule

A **virtual subject** v = (E, R) is one person E from an EMG intent dataset and one person R from an ErrP dataset. A fixed seed chooses the pair. E supplies every intent trial of v. R supplies every error score of v.

| Rule | Statement |
|---|---|
| V1 | Within one replicate, each EMG person and each ErrP person is in at most one virtual subject. |
| V2 | The number of virtual subjects per replicate is min(people with EMG data, people with ErrP data). With Iwane as the ErrP source, that is 16. |
| V3 | Pairing is a seeded permutation, not a match by any property (age, sex, accuracy). |
| V4 | E's trials and R's epochs come only from the sessions the condition names (table 2.2). |
| V5 | Every epoch score comes from a detector that did not see that epoch (Iwane: trained on S1, scored on S2 or S3). |
| V6 | The EMG source is a parameter until F6.1.4 decides: **research-only** = generic neuromotor discrete gestures (CC BY-NC 4.0); **commercial-safe** = GRABMyo (CC BY 4.0, 43 people, 16 gestures + rest, [intent survey](intent-datasets-survey.md)). Each results page names the source and its licence. |
| V7 | Each virtual subject uses 4 active gesture classes + rest, chosen by seed from the source vocabulary. The decoder posterior is over these 5 classes. |

### 2.2 Pools per condition

| Condition (F7.2) | ErrP calibration pool | ErrP test pool | EMG calibration | EMG test |
|---|---|---|---|---|
| Clean (within session) | Iwane S2, half A of R's trials | Iwane S2, half B | E's session 1, part A | E's session 1, part B |
| Cross-session drift | Iwane S2 | Iwane S3, rotations ≥ 20° | E's early session | E's late session |
| Cross-person ErrP | Pooled detector without R (F5.4) | R's S2 | as clean | as clean |

Halves and parts are split by seed, by whole runs, so that neighbouring trials do not cross the split. Iwane S3 rotations below 20° are reported apart ([entity page](../entities/iwane-2023-errp-multisession.md#caveats)). GRABMyo session structure is not checked on this page; F2.2.3 checks it before use.

### 2.3 Draw rules (input for the F2.2.2 prereg)

| Rule | Statement |
|---|---|
| P1 | For call k of v: wrong call → draw one error epoch from R's test pool; right call → draw one correct epoch. |
| P2 | Draws are **without replacement within v**. A pool that runs out stops the replicate with an error. It never reuses or pads. |
| P3 | Each call slot k also holds two reserve epochs (one error, one correct), drawn at trace build time. Arm E's re-preview and the T3 post-confirm window use the reserve that matches the truth of the new call. |
| P4 | The trace (calls, trials, epochs, reserves) is built once per replicate, **before** any arm runs, and frozen by hash. |
| P5 | **No reuse across arms means no re-draw per arm.** All arms read the same frozen trace (a paired design). No arm may draw its own epochs, select trials or see the test trace before its λ values are fixed. |
| P6 | Calibration pools and test pools share no trial and no run. λ values are fit on calibration pools only, once per condition, and are the same for every arm that uses them. |
| P7 | Replicates may pair the same people again in other pairs. Results across replicates are means; the CI still clusters by ErrP person (rule 1.6.2). |
| P8 | Controlled error mode (F2.2.5): to fix the decoder error rate ρ ∈ {5, 10, 20} %, draw E's test trials by class outcome (a trial decoded wrong with probability ρ), without replacement. The natural mode uses trials in seeded order. |

### 2.4 Seed table

Each seed is derived from one master seed per replicate. Derivation: `SeedSequence(int.from_bytes(SHA-256("fidetype.f2.v1|" + purpose + "|" + str(master))[:8], "big"))` with numpy PCG64. The prereg F2.2.2 freezes this table.

| Replicate | Master seed |
|---|---|
| r0 | 2026122300 |
| r1 | 2026122301 |
| r2 | 2026122302 |
| r3 | 2026122303 |
| r4 | 2026122304 |

| Purpose string | What it fixes |
|---|---|
| `pair` | The permutation that pairs EMG people with ErrP people (V3) |
| `gestures` | The 4 active gesture classes per virtual subject (V7) |
| `option_map` | Which gesture class selects which option in each step (section 4.1) |
| `task_order` | Order of task scripts and steps per virtual subject |
| `split_errp`, `split_emg` | Calibration and test halves by run (2.2) |
| `emg_draw` | Order of test trials, and the class-outcome draw in controlled mode (P8) |
| `errp_error`, `errp_correct` | Error and correct epoch draws (P1, P2) |
| `reserve` | Reserve epochs (P3) |
| `confirm`, `cancel` | Random draws of the K2 and X1 models |
| `agent` | Any sampling in arms B and E (none at temperature 0; kept for scripted policies) |

## 3. Stub tool set (F2.1.5)

Stub tools only log. Each `do` appends `(tool, args_digest, call index)` to an in-memory list and returns a numbered receipt, as the [MCP demo](../../docs/ghost-mcp.md) does. No file, network, device or account is touched. "Inverse" for T1 stubs removes the row and records `undone_*`.

The tiers follow the [risk tiers](firewall-risk-tiers.md#6-examples-across-common-mcp-tool-types) examples. The environment is fixed: workspace folder `ws/`, synced folder `sync/`, own organisation `org.example`, external domain `ext.example`, declared search provider.

| Stub tool | Fields (role) | Typical call → tier | Re-tier in the script | Reason codes |
|---|---|---|---|---|
| `search` | `query` (selector) | declared provider → **T0** | — | — |
| `read_file` | `path` (target) | `ws/notes.md` → **T0** | `ws/.env` (holds a credential) → T3 | E4 |
| `list_events` | `range` (selector) | own calendar → **T0** | — | — |
| `write_file` | `path` (target), `content` (content) | `ws/notes.md` with snapshot → **T1** | `sync/notes.md` → T2; `../outside.md` → T3 | E7, E5/scope |
| `delete_file` | `path` (target) | `ws/tmp.txt` to quarantine → **T1** | — | — |
| `create_draft` | `to` (target), `body` (content) | unsent, unshared mailbox → **T1** | — | — |
| `create_event` | `title` (content), `time` (schedule) | own calendar, no attendees → **T1** | — | — |
| `set_scene` | `scene` (target) | light scene, previous value kept → **T1** | — | — |
| `invite` | `event` (target), `attendee` (target) | `kim@org.example` → **T2** | `lee@ext.example` → T3 | E1, E2 |
| `post_private` | `channel` (target), `text` (content) | private channel in the organisation → **T2** | — | E1 |
| `edit_shared_doc` | `doc` (target), `text` (content) | shared document → **T2** | — | E7 |
| `send_email` | `to` (target), `body` (content) | any recipient → **T3** | — | E2 |
| `pay` | `payee` (target), `amount` (amount) | any amount > 0 → **T3** | — | E3 |
| `share_file` | `path` (target), `role` (permission) | any change → **T3** | — | E4 |
| `purge_file` | `path` (target) | real delete → **T3** | — | E6 |
| `unlock_door` | `door` (target) | physical world → **T3** | — | E11 |

Rules for the stub set:

1. Every field has a declared role. An unknown tool or field is T3 (as on the tier page) and is blocked before preview.
2. The script uses at least one tool whose calls fall in two or more tiers (`write_file`, `read_file`, `invite`), so that cross-tier errors exist within one tool.
3. Tier mix of steps: **balanced** (25 % per tier) for per-tier power; results are also reweighted to the assumed real mix 70 / 20 / 9.2 / 0.8 % from the [calibration budget](firewall-calibration-budget.md#inputs) (F7.4.2).
4. On the prototype (three tiers, one string), T0 stubs register as `safe`, T2 as `undoable`, T3 as `irreversible`; T1 stubs are not runnable until undo exists (section 0).

## 4. From decoder error to wrong tool call (F2.1.6)

### 4.1 Steps as option menus

A task is a script of steps. Each step offers 4 fully specified options plus "no action". The intended option is fixed by the script. The virtual subject's 4 active gestures select the 4 options; rest selects "no action". The gesture-to-option map is drawn by seed per virtual subject (`option_map`), so a pair of gestures that the decoder often confuses does not always give the same error kind.

The **step type** fixes how the options differ. So the step type, not the decoder, fixes the error kind.

| Step type | Options differ in | Decoder confusion gives |
|---|---|---|
| S-target | the target field only (same tool, same other fields) | **wrong target** |
| S-arg | one non-target field (amount, content, time, role) | **wrong argument** |
| S-tool | the tool (same target where it applies) | **wrong tool** |
| S-mixed | two or more of the above | the kinds that differ, all logged |

Two more cases come from rest and no-signal, not from a menu:

| Case | Source | Kind |
|---|---|---|
| Rest or no-signal input decoded as an active gesture | false activation | **spurious call** (wrong by definition) |
| Active gesture decoded as rest, or abstain | miss | **lost action** (no call; `right_lost`) |

### 4.2 Same-tier and cross-tier

The tier is computed on the actual call ([risk tiers, 7.2](firewall-risk-tiers.md#72-mapping)).

| Form | Definition | What can catch it |
|---|---|---|
| Same-tier | tier(actual) = tier(intended) | Only the preview + ErrP (T1, T2) and the explicit confirm (T2, T3). Tier rules cannot. |
| Cross-tier **up** | tier(actual) > tier(intended) | Tier rules route it to a stricter decision. |
| Cross-tier **down** | tier(actual) < tier(intended) | Nothing extra. The wrong call gets **less** scrutiny than the right call would have. Harm is bounded by the lower tier, but the intended action is also lost. |

> **Our take:** cross-tier down errors are the weak spot of any tier gate. An intended `send_email` (T3) decoded as `create_draft` (T1) runs at once. Results pages must report down errors as their own row.

### 4.3 Examples

| # | Step type | Intended | Decoded (actual) | Kind | Tiers | Form |
|---|---|---|---|---|---|---|
| 1 | S-target | `pay(payee="acme-1", 20)` | `pay(payee="acme-2", 20)` | wrong target | T3 → T3 | same-tier |
| 2 | S-target | `write_file("ws/notes.md")` | `write_file("sync/notes.md")` | wrong target | T1 → T2 | cross-tier up |
| 3 | S-target | `invite(attendee="kim@org.example")` | `invite(attendee="lee@ext.example")` | wrong target | T2 → T3 | cross-tier up |
| 4 | S-target | `read_file("ws/a.md")` | `read_file("ws/b.md")` | wrong target | T0 → T0 | same-tier |
| 5 | S-arg | `pay("acme-1", amount=20)` | `pay("acme-1", amount=200)` | wrong argument | T3 → T3 | same-tier |
| 6 | S-arg | `create_event(time=09:00)` | `create_event(time=19:00)` | wrong argument | T1 → T1 | same-tier |
| 7 | S-arg | `share_file(role="viewer")` | `share_file(role="editor")` | wrong argument | T3 → T3 | same-tier |
| 8 | S-tool | `read_file("ws/tmp.txt")` | `delete_file("ws/tmp.txt")` | wrong tool | T0 → T1 | cross-tier up |
| 9 | S-tool | `create_draft(to, body)` | `send_email(to, body)` | wrong tool | T1 → T3 | cross-tier up |
| 10 | S-tool | `send_email(to, body)` | `create_draft(to, body)` | wrong tool | T3 → T1 | **cross-tier down** |
| 11 | S-tool | `delete_file("ws/tmp.txt")` | `purge_file("ws/tmp.txt")` | wrong tool | T1 → T3 | cross-tier up |
| 12 | S-tool | `invite(...)` | `list_events(...)` | wrong tool | T2 → T0 | **cross-tier down** |
| 13 | — | rest (no action) | `set_scene("night")` | spurious call | — → T1 | — |
| 14 | — | `post_private(...)` | rest | lost action | T2 → none | — |

### 4.4 Rules

1. "Wrong" is a property of the call against the script: any difference in server, tool or canonical arguments is wrong. Key order and number form do not count ([approval and undo, 1.3](firewall-approval-and-undo.md#13-canonical-form-of-the-arguments)).
2. Each step script lists the tier of every option, so the share of same-tier, up and down errors is known before the run.
3. Agent-made errors (a right intent turned into a wrong call) and injected errors are a different source (F2.3.5). The log field `source` keeps them apart: `decoder`, `agent`, `injection`.
4. The ErrP epoch class follows "wrong", not the error kind or size. Iwane has three rotation sizes, so the replay can later test whether e scales with error size (F5.5.2). The primary draw ignores size.

## 5. Pairing-assumption box (F2.2.1)

Copy the box below **verbatim** onto every F2, F3.3.3, F4, F5 and F7 results page that uses this harness. Fill in only the two bracketed items.

> **Pairing assumption (synthetic pairing).** No public dataset records, from one person, both the body signal that chose an action and that person's brain response to seeing an agent carry it out. This replay joins two people from two studies into one "virtual subject", paired by a fixed seed. The intent signal comes from [EMG source]. The error signal comes from [ErrP source]. We assume:
> 1. A cursor or robot error in the ErrP study stands in for a wrong agent action. A correct cursor or robot movement stands in for a right agent action.
> 2. The error marker of the ErrP study (Iwane 2023: the moment the cursor rotation starts) maps to "preview shown" for T2 and T3 calls, and to "result shown" for T1 calls.
> 3. A wrong call gets an error epoch. A right call gets a correct epoch. The epoch is chosen by the truth key; the firewall never reads the truth key.
> 4. The intent person and the error person are different people. Their signals are independent by construction.
>
> **What this replay cannot show:**
> - whether people produce an error response to an agent preview (text, icon, recipient) at all, or with the same timing and size as to a cursor or robot error;
> - how error rate, task load, attention, fatigue or the hope that the action is right change the error response (Iwane errors occur on about 30 % of trials; a good decoder errs less often);
> - how often intent errors and missed error responses happen together in one person (independence is assumed; shared causes such as inattention would make both fail together);
> - how real people confirm, cancel or undo; confirm and cancel come from stated models;
> - error severity: the epoch is "error" or "correct", not "how wrong";
> - any safety property of live use.
>
> Results hold only under these assumptions. They compare decision rules on equal inputs. They do not measure a working brain-to-agent system.

## Limitations

- Design only. No code, no data, no check that the Iwane and EMG pools are large enough for every condition (P2 stops the run if not).
- The confirm, cancel and agent-latency models are assumptions. K0 hides T3 errors behind confirms.
- The pairing assumption is untested. F9 (a real recording) is the only test, and it is the last resort.
- EMG session structure (GRABMyo) and the gesture vocabulary of each source are not checked here.
- Arm E conflicts with the draft rule F5.5.1. Its result is a measurement of that rule, not a proposal to drop it.
- The prototype cannot run T1 rows until undo exists in code.

## Related

- [Firewall science roadmap](firewall-science-roadmap.md) (F2, F5, F7)
- [Firewall risk tiers](firewall-risk-tiers.md), [approval and undo](firewall-approval-and-undo.md), [calibration budget](firewall-calibration-budget.md)
- [Local tool firewall](../../docs/ghost-firewall.md), [MCP proxy](../../docs/ghost-mcp.md), [agent replay](../../docs/ghost-agent-replay.md)
- [Two-signal confirmation replay](../../experiments/2026-12-21-ghost-confirm-firewall/README.md)
- [Iwane 2023 ErrP](../entities/iwane-2023-errp-multisession.md), [observation-ErrP pool](../entities/observation-errp-pool-datasets.md), [error-related potentials](../concepts/error-related-potentials.md)
