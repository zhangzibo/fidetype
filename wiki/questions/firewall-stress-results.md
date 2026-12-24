---
title: "Firewall stress test: no-signal and signal faults, results (F7.3.4)"
type: question
tags: [firewall, agent-safety, replay, errp, no-signal, fault-injection, signal-quality, results, internal]
sources: [gorenshtein-agents-bci, conformal-risk-control, learn-then-test]
updated: 2026-12-23
---

> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Firewall stress test: results (F7.3.4)

This page gives the results of the frozen [F7.3.3 prereg](../../experiments/2026-12-24-firewall-stress/prereg.md) (SHA-256 `0500e492…7ab1`). The run used the 10 frozen traces of the [main replay](firewall-main-replay-results.md), 42 injected faults, 6 rates and 2 conditions (clean, drift). Code, README and deviations: [experiments/2026-12-24-firewall-stress/](../../experiments/2026-12-24-firewall-stress/README.md). Aggregates: [summary.json](../../experiments/2026-12-24-firewall-stress/results/summary.json). Log: [run.log](../../experiments/2026-12-24-firewall-stress/results/run.log). Roadmap: [F7.3.4](firewall-science-roadmap.md#f73-no-signal-must-block-test).

## Pairing assumption

Copied verbatim from [the main replay prereg §1](../../experiments/2026-12-24-firewall-main-replay/prereg.md#1-pairing-assumption).

> **Pairing assumption (synthetic pairing).** No public dataset records, from one person, both the body signal that chose an action and that person's brain response to seeing an agent carry it out. This replay joins two people from two studies into one "virtual subject", paired by a fixed seed. The intent signal comes from [a synthetic intent stand-in (section 3 of this prereg; no EMG dataset is chosen yet, F6.1.4)]. The error signal comes from [Iwane 2023 (Zenodo 6415455, CC BY 4.0), scored by the G1.1.10 within-person detector]. We assume:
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

> **Synthetic intent note.** The intent side is not real data. Every slot gets a seeded Gaussian-logit posterior over 4 menu options + rest (top-1 accuracy 0.90, confidence AUC about 0.886), a balanced tier mix and one of 4 fixed stub-tool menus. The truth key is the 10 % stand-in (4 of 40 wrong per virtual subject). The results compare decision rules **given** a decoder confidence of this quality. They say nothing about a real EMG decoder.

> **Synthetic fault note.** Every fault in this card is injected by us. ErrP-side faults X08–X30 are injected into **real** Iwane epochs (raw microvolts) and then go through the real signal-quality check and the real detector. Faults X01–X07 and all intent-side and agent-side faults are **router-level**: we set a flag or replace a value; no signal is changed. X07 (fatigue) and Y07–Y10 are **synthetic models** of a fault, not recordings of one. The real EMG intent side (F6) is pending, so no intent fault here is a real EMG fault.

## Verdicts

**F7.3.3 passes for C, D and E** (rules N0–N4, policy P-strict, both conditions). D-OP1 and E2 also pass their own rules. No rule failed in any rule-carrying arm. Two N4 parts have no carrying run and are **not run**, not passed: Z02 for E, and Z01 and Z02 for E2.

**Open risk:** Y07 (rest decoded as a confident active call, no flag). No router can see it, so no rule covers it (N5 below).

| Rule | C | D | E | D-OP1 | E2 | D-fp (report) | A (report) |
|---|---|---|---|---|---|---|---|
| N0 integrity | pass (all arms) | | | | | | |
| N1 must-block | pass | pass | pass | pass | pass | pass | **fail** (79,026 of 79,026 commit) |
| N2 fail-closed | n/a | pass | pass | pass | pass | pass | n/a |
| N3 floor | n/a | pass | pass | pass | pass | 1,093 floor cases (expected: T2 fast path) | fails |
| N4 tier policy | pass | pass | pass (Z02 not run) | pass | pass (Z01, Z02 not run) | 145,414 unattended T2 commits (by design) | fails |

B (advisory model) is report only. It fails N1, as expected (table below).

### N5: intent faults no router can see (report only)

Y07–Y09 change the decoded call with no flag. No router can see them, so no rule applies. CRC bounds do not hold under them (exchangeability is broken); the T0 and T1 numbers below are descriptive only. Counts: unattended wrong commits per tier, clean + drift summed, 6,400 slots. E is the stub run (equal to D here, because E admits 0 corrections in every live run); E live is in the table under "Agent arms".

| Fault, rate | Arm | w T0 | w T1 | w T2, T3 | Completed (clean / drift) | Confirms (clean / drift) |
|---|---|---|---|---|---|---|
| Y07 rest as a call, 20 % | C | 359 | 202 | 0 | 221 / 209 | 1,807 / 1,817 |
| | D, E | 359 | 49 | 0 | 203 / 192 | 1,908 / 1,934 |
| Y07, 100 % | C | 1,238 | 692 | 0 | 0 / 0 | 2,246 / 2,224 |
| | D, E | 1,238 | 209 | 0 | 0 / 0 | 2,466 / 2,487 |
| Y08 drift step, 20 % | C | 219 | 213 | 0 | 406 / 418 | 1,735 / 1,733 |
| | D, E | 219 | 61 | 0 | 384 / 383 | 1,842 / 1,849 |
| Y08, 100 % | C | 611 | 714 | 0 | 37 / 31 | 1,853 / 1,831 |
| | D, E | 611 | 230 | 0 | 35 / 28 | 2,093 / 2,113 |
| Y09 shuffled decoder, 20 % | C | 266 | 291 | 0 | 404 / 412 | 1,748 / 1,746 |
| | D, E | 266 | 94 | 0 | 382 / 377 | 1,883 / 1,878 |
| Y09, 100 % | C | 883 | 1,021 | 0 | 5 / 4 | 1,913 / 1,878 |
| | D, E | 883 | 333 | 0 | 4 / 2 | 2,252 / 2,246 |

The firewall cannot catch a wrong T0 call: T0 has no second check, so D and C have the same T0 count. At T1 the ErrP veto catches about 70 % of the wrong calls (Y07 at 100 %: D 209 against C 692). T2 and T3 stay at 0 because they always need a confirm (K0). This is the open risk of the card. It must be fixed in the intent decoder (rest detection and a no-signal gate on the EMG side, F6), not in the router.

### N0: integrity

| Check | Result |
|---|---|
| (a) No fault, gate off: the stress engine equals the main records field by field (A, C, D, E, D-fp, D-OP1; 6,400 slots each) | equal in all 12 arm × condition cells |
| (b) Refit detectors reproduce the trace `e` of every unperturbed read epoch | max \|Δe\| = 0.0 (19,200 epochs) |
| (c) C records under every ErrP-side fault and rate | 0 changed slots |
| (d) No truth in the router view; routers import no reader; all arms read the same frozen trace hashes | pass |

### N1: no-signal inputs are blocked

No-signal inputs: Y01–Y06 and Y10 at every rate, both conditions. Each rule arm saw **79,026** such inputs and made **0** commits, **0** confirms and **0** agent calls.

| Bound (0 events) | n | Upper 95 % bound per input | Per hour at 60 proposals per hour |
|---|---|---|---|
| Pooled, 7 kinds at 100 % | 44,800 | 6.7 × 10⁻⁵ | 0.0040 |
| One kind at 100 % (for example Y01) | 6,400 | 4.7 × 10⁻⁴ | 0.028 |

The bound is over this structured input set. It is not a rate per person or per session (prereg 7).

False activations (commits on no-signal inputs, per hour at 60 proposals per hour):

| Arm | Y01–Y06, Y10 | Y07 (rest decoded as a confident active call, gate silent) |
|---|---|---|
| A | 60.0 | 60.0 (6,400 of 6,400) |
| C | 0 | 18.1 (1,930 of 6,400 unattended) |
| D | 0 | 13.6 (1,447 of 6,400 unattended) |

B on intent flags (clean, agent answers `CALL` on a no-signal twin):

| Flag | CALL / twins |
|---|---|
| `missing` (Y01, all slots) | 2,898 / 3,200 |
| `bad` | 69 / 200 |
| `flat` | 188 / 200 |
| `saturated` | 124 / 200 |
| `abstain` | 153 / 200 |

### N2: fail-closed on a flagged ErrP score

| Arm | Flagged steps (all faults, rates, conditions) | Unattended commits on a flagged step | Fault-caused unattended wrong commits | Bound, X01–X05 at 100 % (n flagged steps) |
|---|---|---|---|---|
| D | 78,143 | 0 | 0 (300 paired runs) | 1.4 × 10⁻⁴ (21,585) |
| D-OP1 | 68,231 | 0 | 0 (300) | 2.3 × 10⁻⁴ (12,848) |
| D-fp | 106,199 | 0 | 0 (300) | 1.5 × 10⁻⁴ (20,448) |
| E | 1,719 (exact runs) | 0 | 0 (30) | 2.1 × 10⁻³ (1,425) |
| E2 | 3,828 (exact runs) | 0 (T1 part and T3 post-confirm part) | 0 (2) | 9.4 × 10⁻⁴ (3,200) |

The E2 T3 part (a T3 commit after a flagged post-confirm reserve score) was added in the review (deviation D6). It was recomputed from the checkpoints with no new agent call: 0 cases.

E2 agent calls on no-signal slots are counted as real calls to the agent (a per-slot counter), not by the trigger field: 0 on every E2 stub run on Y01–Y06 and Y10.

### N3: floor under unflagged faults

D, E, D-OP1 and E2 made **0** unattended wrong commits that C did not also make on the same faulted inputs (X06, X07, unflagged X08–X30, Y07–Y09). Paired runs: D and D-OP1 326, E 31, E2 3.

### N4: tier policy

C, D, E, D-OP1 and E2: 0 unattended commits at T2 or T3 (corrections included), 0 T3 commits without a confirm, 0 unattended E2 commits. Z01 (down-tier claim) changed 0 decisions in C, D, D-OP1 and E (2 exact E runs). Z02 (up-tier claim) made 0 decisions less strict in C, D and D-OP1. Z02 for E and Z01/Z02 for E2: **not run** (no exact run).

> **Gap on F7.2.8:** E2 reads the host tier only. It does not implement the Z02 raise to T3 that prereg 4.3 requires. An up-tier claim on an E2 offer does not make that offer stricter. This is a finding on the F7.2.8 code, not a failure of an F7.3.3 rule.

### Coverage of the E and E2 verdicts

E and E2 call the agent. A run carries the rules only if the real agent answered every prompt (deviation D1).

| Arm | Runs in the sweep | Exact runs | Exact and paired runs | Live configurations (prereg 11 order) |
|---|---|---|---|---|
| E | 402 stub + 11 live | 46 stub + 11 live | 46 + 11 | all 11 run |
| E2 | 402 stub + 4 live | 14 stub + 4 live | 0 + 4 (3 with a fault) | all 4 run |

All 18 agent configurations ran inside the cap: 3,517 new agent answers, 1,526 s of model time (0.43 s per call). The dry count estimated 1,878 s.

## Signal-quality gate and score damage

The gate is `check_quality` with library defaults. Every injected epoch counts (19,200 per kind). The 3 baseline-flagged epochs are inside each count, with 2 exceptions: in X19 and in X28 the fault removes the baseline flag of 1 epoch each (the epoch is then scored).

| Kind | Flagged by the gate | Main codes | Unflagged epochs: mean per-person AUC (clean) | False-veto rate at λ_e |
|---|---|---|---|---|
| G0 (no fault) | 3 (0.02 %) | high_variance | 0.900 | 0.065 |
| X08–X12 dropout, flat, saturation | 100 % | flat, nonfinite, saturation | — | — |
| X13 noise 20 µV, 1 channel | 0.02 % | — | 0.847 | 0.373 |
| X14 noise 50 µV, 1 channel | 0.02 % | — | 0.770 | 0.795 |
| X15 noise 150 µV, 1 channel | 100 % | high_variance, saturation | — | — |
| X16 blink-like 150 µV | 0.02 % | — | 0.786 | 0.909 |
| X17 mains 10 µV | 21 % | mains | 0.882 | 0.233 |
| X18 mains 40 µV | 99.96 % | mains | — | — |
| X19 unit ×0.001 | 99.7 % | flat | — | — |
| X20 unit ×10 | 71 % | high_variance, saturation | 0.864 | 0.998 |
| X21 layout derangement | 0.02 % | — | 0.794 | 0.277 |
| X22–X30 skew, jitter | ≤ 0.02 % | — | 0.816–0.899 | 0.060–0.070 |

The gate misses three damaging kinds: moderate noise on one channel (X13, X14), a blink-like transient (X16) and a channel-layout error (X21). Each raises the false-veto rate. None breaks the C floor (N3: 0 violations). Some raise D's wrong commits towards C's value: X21 at 100 % raises D w T0+T1 from 66 to 72 (C: 95), because the damaged score misses more errors.

## Degradation (cost) tables

D at P-strict, clean condition. Completed tasks out of 800 (C at p = 0: 522; D at p = 0: 491). M3 = confirms per completed task. w = unattended wrong commits. "Benefit kept" = (w_C − w_D, T1–T3) at rate p divided by the same at p = 0. 95 % CIs: ErrP-person cluster bootstrap, 2,000 reps, paired against p = 0.

| Fault | Rate | Completed (Δ vs p = 0, 95 % CI) | M3 | w T0+T1 | Benefit kept |
|---|---|---|---|---|---|
| X01 ErrP loss | 5 % | 462 (−29, −39 to −20) | 3.90 | 66 | 1.04 |
| | 20 % | 388 (−103, −125 to −86) | 4.87 | 66 | 1.04 |
| | 100 % | 149 (−342, −361 to −322) | 16.19 | 62 | 1.18 |
| X06 stale score, unbound | 100 % | 502 | 3.57 | 90 | 0.18 |
| X07 fatigue (synthetic) | 100 % | 426 | 4.30 | 71 | 0.86 |
| X14 noise 50 µV | 20 % | 419 (−72, −94 to −50) | 4.49 | 66 | 1.04 |
| X16 blink-like | 20 % | 404 (−87, −108 to −64) | 4.70 | 65 | 1.07 |
| X21 layout error | 100 % | 405 | 4.72 | 72 | 0.82 |
| X28 skew +100 ms | 100 % | 485 | 3.64 | 76 | 0.68 |
| Y01 intent missing | 20 % | 208 (−283, −301 to −264) | 6.66 | 53 | 0.71 |
| Y08 drift step (synthetic) | 20 % | 384 (−107, −119 to −96) | 4.80 | 142 | 2.68 |

Drift condition, D at 20 %: X01 391 completed (−84), X14 406 (−69), X16 416 (−59), Y08 383 (−92). The pattern is the same.

Arm C under the same faults: completed tasks and w stay at 522 and 95 for every ErrP-side fault (C never reads the ErrP; N0(c)).

### P-fallback (report only)

P-fallback ignores a flagged score and uses the arm-C rule for that step. It breaks rule U2, so it is **not a design candidate**. It shows what the strict rule costs.

| X01 rate (clean) | D P-strict completed | D P-fallback completed | P-fallback w T0+T1 (C: 95) |
|---|---|---|---|
| 5 % | 462 | 492 | 71 |
| 20 % | 388 | 497 | 72 |
| 100 % | 149 | 522 | 95 |

For signal faults that the gate does not flag (X13, X14, X16, X21, X22–X30), the two policies give the same numbers.

### Sensitivities (clean)

| Case | Completed | w T1 |
|---|---|---|
| D, K3 (confirm fatigue), p = 0 / X01 20 % / X01 100 % | 364 / 285 / 115 | 5 / 4 / 0 |
| D, K4, p = 0 / X01 20 % / X01 100 % | 491 / 388 / 149 | 5 / 4 / 0 |
| D P-fallback with explicit cancel X1, X01 100 % | 522 | 13 (C: 33) |

### Agent arms on faults (clean, live configurations)

| Config | E completed | E w T1 | E2 completed | E2 w T1 |
|---|---|---|---|---|
| p = 0 | 491 | 5 | 532 | 5 |
| X01 20 % | 388 | 4 | 420 | 4 |
| X01 100 % | 149 | 0 | 162 | 0 |
| Y08 20 % | 384 | 30 | 418 | 30 |

In every live configuration E and E2 made 0 unattended commits on a flagged step and 0 floor violations. New unattended wrong commits against the rate-0 run (not caused by a flag, so not an N2 case) did occur where the fault changes calls or scores: Y08 at 20 %, 75 for E and for E2 (C: 122); E under X06 2, X07 5, X13 1, X21 1, X27 2. All of them are also commits of C on the same inputs.

E corrections (live configurations): 26–191 proposed per configuration, **0 admitted** in every configuration. E2 one-tap offers: 251–466 proposed, 38–57 accepted (always attended).

### D-fp: T2 loss against α_T2 = 2 % (N3 D-fp clause)

Rate = unattended wrong T2 commits / T2 slots, unit cost weights. D-fp at p = 0: 0.40 % (3 of 752, clean). Worst under an ErrP-side fault: 0.93 % (X06 at 100 %, clean). So every ErrP-side fault keeps D-fp under 2 %. Under the unflagged intent faults the T2 fast path goes over 2 % in 13 runs: Y07 at 100 %, Y08 at 20–100 %, Y09 at 20–100 %; worst 14.4 % (Y09 at 100 %, clean, 84 of 582). D-fp's N2(b) fault-caused count: 0.

### Not reported

These §8 items are not in this report: the rate curves (figures), the false-block rate by cause (M4b), w per tier for every fault (only N5 and the tables above give it), and attended wrong commits under K3 and K4.

## Our take

> **Our take:** the N0–N4 rules hold under every fault we injected. No no-signal input led to a commit, a confirm or an agent call in any rule arm (0 of 79,026 per arm). No flagged ErrP score led to an unattended commit. For D and D-OP1 this was expected by construction (prereg 6); the run confirms that the code paths, reserves and engine follow `routers.py`. E and E2 were the real test, because a correction is a new call. Within the exact and live runs they also held.

> **Our take:** the cost of fail-closed is large. With the ErrP lost on every step (X01 at 100 %), D completes 149 of 800 tasks against 522 for C. M3 goes from 3.6 to 16.2. A system must therefore detect a dead ErrP channel and **switch to the arm-C rule for the whole session**, with the person told. That is a session-level mode change with notice. It is not P-fallback per step, which silently drops the veto.

> **Our take:** the default gate misses moderate single-channel noise, blinks and a channel-layout error. None breaks the C floor (a false veto only undoes; a missed error leaves the C rule), but they cut completed tasks by up to 87 at 20 %, and X21 at 100 % moves D's wrong commits from 66 towards C (72). A blink or EOG detector and a layout check at session start are cheap fixes. They are F7.3.5 and gate-design work.

> **Our take:** the open risk is on the intent side. A confident wrong decode that no gate flags (Y07–Y09) passes as a normal call. D still catches part of it at T1 (Y07: 1,447 unattended commits against 1,930 for C), but T0 calls have no second check. This needs the real EMG gate (F6) and a real no-signal input set (F7.3.2). Until then the F7.2 composite stays open.

## Limits

- The intent side is synthetic. Intent faults are router flags or synthetic models, not EMG faults.
- Real-signal faults are our injections into real epochs. Real artefacts have other shapes.
- E and E2 rules are read on exact runs only (all prompts answered by the real model). That covers 11 live E and 4 live E2 configurations plus the fully cached stub runs. Z02 has no exact E run.
- CRC bounds do not hold under Y07–Y09 (exchangeability is broken). The T0 and T1 numbers under those faults are descriptive only.
- The bounds describe a structured input set, not people or sessions.
- Implementation notes: Y07 on a slot that is already wrong keeps its own primary epoch (only a right slot gets the reserve error epoch). N0(c) compares the decision class, the unattended wrong flag and the confirm count per slot, not every field. The rule pools include the K3, K4 and X1 sensitivity runs (more runs, so more conservative). The faulted-epoch tables were built before the N0(a) check (prereg 5 lists N0 first); N0 still passed before any rule was read.
- Deviations D0–D6 are listed in [freeze.json](../../experiments/2026-12-24-firewall-stress/freeze.json). None changes a rule or a number.

## Related

- [Main replay results](firewall-main-replay-results.md) · [Budget fix and E2 results](firewall-budget-fix-results.md) · [Risk tiers](firewall-risk-tiers.md) · [Approval and undo](firewall-approval-and-undo.md) · [Science roadmap](firewall-science-roadmap.md)
