---
title: "Firewall replay with real EMG intent: results (F7.2.9)"
type: question
tags: [firewall, agent-safety, replay, errp, emg, intent, confirmation, self-correction, results, internal]
sources: [conformal-risk-control, learn-then-test]
updated: 2026-12-24
---

> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Firewall replay with real EMG intent: results (F7.2.9)

Pre-registered in [F7.2.9](../../experiments/2026-12-24-firewall-real-intent-replay/prereg.md) (frozen 2026-12-23). Amendment A1 (RS6 wiring, tie rule) was added before any arm ran. Deviations DV1–DV6 are recorded in `freeze.json`. Code, run commands and outputs: [experiment README](../../experiments/2026-12-24-firewall-real-intent-replay/README.md), [summary.json](../../experiments/2026-12-24-firewall-real-intent-replay/results/summary.json) (SHA-256 `ed30a0ab…`), [operating_points.json](../../experiments/2026-12-24-firewall-real-intent-replay/results/operating_points.json), [run.log](../../experiments/2026-12-24-firewall-real-intent-replay/results/run.log). Parent results: [budget fixes](firewall-budget-fix-results.md), [EMG intent decoder](firewall-emg-intent-results.md), [EMG input checks](firewall-emg-gates-results.md).

Data:
- Intent: [EMG-EPN-612](../entities/emg-epn-612.md) v2 (Zenodo 4243260, **CC BY 4.0**), scored by the F6.2.8 personal decoder P. Drift: [GRABMyo](../entities/grabmyo.md) v1.1.0 (PhysioNet, **CC BY 4.0**), scored by X_G.
- Error signal: [Iwane 2023](../entities/iwane-2023-errp-multisession.md) ErrP epochs (Zenodo 6415455, **CC BY 4.0**), through 10 new traces of the committed [F2.2.3 sampler](../../experiments/2026-12-23-firewall-replay-pairing/README.md).

**Short answer.**
- **H1 passes.** With real EMG intent in place of the stand-in, the primary firewall **D-OP1** stays inside the confirmation budget. Its confirm ratio against C is 1.041 [1.027, 1.058].
- D-OP1 commits fewer wrong actions than C over T1–T3: −0.67 pp [−1.08, −0.29]. Its false-veto rate is 2.5 % [1.6, 3.6]. Against top-1 (A), it removes 2.6 pp of wrong T2 actions and 6.4 pp of wrong T3 actions.
- **All four Holm hypotheses (H2–H5) pass in clean.** "E2 usable" is **yes**. H3 (E2 speed) passed despite a pre-stated power of 0.05: 29 of 39 shown proposals were right, over 100 triggers, and the gain is gone at t_sel = 1 s.
- 425 of the 2,560 active slots (16.6 %) are **lost before routing**, because P's saturation flag blocks them. With the EMG input-check card's flags in place of P's flags (RS6), 1 slot is lost (427 → 1). H1 is unchanged.
- No-signal inputs leak through T0 and T1 (E-NS, report only): under D-OP1, 709 of 2,133 time-shuffled inputs (33 %) are committed unattended, all at T0/T1. 476 of them are at T0, where λ₀ = 0 gives no gate, so D-OP1 equals C there.

## Pairing assumption

> **Pairing assumption (synthetic pairing).** No public dataset records, from one person, both the body signal that chose an action and that person's brain response to seeing an agent carry it out. This replay joins two people from two studies into one "virtual subject", paired by a fixed seed. The intent signal comes from [EMG-EPN-612 v2 (Zenodo 4243260, CC BY 4.0), scored by the F6.2.8 personal decoder P; drift: GRABMyo v1.1.0, scored by X_G]. The error signal comes from [Iwane 2023 (Zenodo 6415455, CC BY 4.0), scored by the G1.1.10 within-person detector]. We assume:
> 1. A cursor or robot error in the ErrP study stands in for a wrong agent action. A correct cursor or robot movement stands in for a right agent action.
> 2. The error marker of the ErrP study (Iwane 2023: the moment the cursor rotation starts) maps to "preview shown" for T2 and T3 calls, and to "result shown" for T1 calls.
> 3. A wrong call gets an error epoch. A right call gets a correct epoch. The epoch is chosen by the truth key; the firewall never reads the truth key.
> 4. The intent person and the error person are different people. Their signals are independent by construction.
>
> **What this replay cannot show:**
> - whether people produce an error response to an agent preview (text, icon, recipient) at all, or with the same timing and size as to a cursor or robot error;
> - how error rate, task load, attention, fatigue or the hope that the action is right change the error response;
> - how often intent errors and missed error responses happen together in one person (independence is assumed; shared causes such as inattention would make both fail together);
> - how real people confirm, cancel or undo; confirm and cancel come from stated models;
> - error severity: the epoch is "error" or "correct", not "how wrong";
> - any safety property of live use.
>
> Results hold only under these assumptions. They compare decision rules on equal inputs. They do not measure a working brain-to-agent system.

**Real-intent note.** The intent side is now real data. Each slot takes one real block-B EMG trial of an EMG-EPN-612 R person. That trial's cued gesture is the intended option, and a no-action slot takes a real rest trial. P decides the trial with its frozen F6.2.8 operating point (T 0.264, τ_R 5.1e-6, z_hi 0.68). The truth key comes from the real decision:
- a wrong call is a called slot whose top option is not the intended one;
- a spurious call is a call on a no-action slot;
- a lost action is an active slot with no call.

The gesture-to-option map and the menus are seeded, as in the earlier cards. The decoder never saw these R trials in training: P was fit on block A.

**Replicate caveat.** The ErrP side is **reused**:
- It uses the same 16 ErrP people and the same scored epochs as the earlier firewall cards. The overlap of the ErrP pools with earlier test pools is 100 % ([power.json](../../experiments/2026-12-24-firewall-real-intent-replay/results/power.json)).
- The firewall rules and margins were chosen after the earlier results.

The intent side differs by condition:
- **Clean: fresh.** The 5 replicates use 5 disjoint sets of 16 R people (80 in all).
- **Drift: the same intent data in all 5 replicates.** Each GRABMyo R person has exactly 35 day-29 trials, and every replicate uses all of them; only the order and the pairing change.

So the clean lines use fresh intent data and reused ErrP data. The 5 drift replicates share one intent set.

**Labels used below.** The label rule: intent data is fresh, ErrP data is reused. *fresh*: the line depends on the real intent layer, which is new data for this card. *reuse*: the line is driven by the ErrP side or by a rule result already seen in earlier cards, so it repeats a known result on new intent inputs. *both*: the line mixes the two.

## Setup

| Item | Value | Label |
|---|---|---|
| Traces | 5 replicates × {clean, drift}; 16 virtual subjects. Clean: 40 slots each (32 active + 8 no-action), 3,200 slots. Drift: 35 slots each, 2,800 slots. All sampler checks pass. 0 short reserves (rule R3′/R7′). 0 exact top ties | both |
| Intent layer (clean) | 2,560 active slots: 2,133 called, 135 wrong calls (6.3 % of calls), 427 lost (425 by the saturation flag, 1 bad, 1 rest gate). 640 no-action slots: 5 spurious calls (0.78 %) | fresh |
| Intent layer (drift) | 2,240 active: 2,140 called, 220 wrong calls (10.3 %), 100 lost (90 rest gate, 10 bad). 560 no-action: 15 spurious (2.7 %) | fresh (one intent set) |
| Operating points (calibration only, hashed before any test slot was routed) | λ₀ = 0 in every trace. λ₁ 0.53–0.63 (clean), 0.61–0.75 (drift). λ_e OP-5 / OP-1 per virtual subject. λ₂ (D) infeasible in every trace (D and D-OP1 confirm every T2 call). λ₂^fp feasible in clean (0.729–0.871 over OP-5 / OP-1 and the 5 replicates, about 3,960 items), infeasible in drift (no fp items). λ_alt about 0.09 (α_alt 0.20) | both |
| Models | K0 oracle confirm (3 s), balanced tier mix. K1–K4 and K1p as sensitivities | reuse |
| Agent (B, E2) | Qwen2.5 1.5B Q4_K_M, CPU, 8 threads. 13,999 prompts, 7,389 distinct (all new). AG5 thread check: B 0 / 100, **E2 1 / 100** disagreements (DV1) | fresh |
| CI | ErrP-person cluster bootstrap, percentile 95 %, paired, seed `gen("boot", 2026122480, (c,))`, 10,000 reps for the ruled lines and the per-arm report CIs. The EMG-person, virtual-subject, matched-coverage, RS and two-way bootstraps use 2,000 reps and their own seeds (DV3). Holm for H2–H5 | reuse |
| Run time | 3,707 s, one run, exit 0 | — |

## Verdicts in the pre-registered order

Clean carries the rules. Drift is reported against the same lines with no pass rule.

| Step | Rule | Clean | Drift (no rule) | Label |
|---|---|---|---|---|
| 1 | **G-S6** integrity: routers see no truth; same trace hashes in all arms; operating points hashed before routing and unchanged | **pass** | on the pass side | reuse |
| 2 | **G-NC** no-call path: 104 arm runs; uncalled slots get 0 commits, confirms, epoch reads and agent calls; accounting holds | **pass** (0 violations) | on the pass side | fresh |
| 3 | **G-S4** no-signal twins through the full engine: 0 commits in C, D, D-OP1, D-fp, E2; 0 E2 agent calls | **pass** (0 of 10,690 per arm) | on the pass side (0 of 10,775) | reuse |
| 3 | **G-K0** E2 adds 0 wrong commits under K0 | **pass** | on the pass side | reuse |
| 4 | **G-S5** realized unattended loss, lower bound ≤ α (C and D-OP1, T0 and T1) | **pass** | on the pass side | fresh |
| 5 | **H1** D-OP1 within the budget and better than C and A (primary, α 0.05) | **PASS** (all 5 parts, p 0.0002 each) | on the pass side | fresh |
| 6 | **H2** D-fp (Holm) | **PASS** (p 0.0002) | not on the pass side (p 1.0; D-fp = D in drift) | fresh |
| 6 | **H3** E2 faster to the right action (Holm; pre-stated as underpowered, power 0.05 with a near-chance proposer) | **PASS** (p 0.0078) despite power 0.05: 29 of 39 shown proposals right, 100 triggers; gone at t_sel = 1 s | on the pass side | fresh |
| 6 | **H4** E2 harm under K2 ≤ +0.5 pp (Holm; non-inferiority) | **PASS** (p 0.0002): +0.04 pp [0, +0.13] | on the pass side (+0.14 pp) | reuse |
| 6 | **H5** D-OP1 vs agent-only B on T2 and T3 (Holm; power 0.34) | **PASS** (p 0.0002) | on the pass side | fresh |
| — | "E2 usable in this replay" (H3 and H4 and G-K0) | **yes** | — | fresh |

H1 is tested alone at 0.05. H2–H5 are tested by Holm at 0.05. So the family-wise error over H1–H5 is at most 0.10.

## H1: the primary firewall with real intent (clean, K0)

| Part | Line | D-OP1 | Pass | Label |
|---|---|---|---|---|
| H1a confirm ratio D-OP1 / C (M3) | ≤ 1.10 | **1.041** [1.027, 1.058] | yes | reuse |
| H1b Δ wrong actions T1–T3, D-OP1 − C | < 0 | **−0.67 pp** [−1.08, −0.29] | yes | fresh |
| H1c false-veto rate on right calls (M4) | ≤ 10 % | **2.5 %** [1.6, 3.6] | yes | reuse |
| H1d Δ wrong T2, D-OP1 − A | < 0 | **−2.56 pp** [−4.29, −1.14] | yes | fresh |
| H1e Δ wrong T3, D-OP1 − A | < 0 | **−6.37 pp** [−8.42, −4.33] | yes | fresh |

Per-arm numbers (clean, K0; 2,560 active slots, 640 tasks):

| Arm | Wrong actions T1–T3 | Wrong T0 / T1 / T2 / T3 (count) | Confirms | M3 (confirms per completed task) | False vetoes (M4) | ErrP hit rate | Task completion | Label |
|---|---|---|---|---|---|---|---|---|
| A top-1 | 4.53 % | 31 / 37 / 20 / 52 | 0 | 0 | — | — | 43.1 % | fresh |
| B agent CALL/STOP | 3.70 % | 25 / 30 / 17 / 42 | 0 | 0 | — | — | 23.6 % | fresh |
| C no ErrP | 1.08 % | 31 / 26 / 0 / 0 | 1,091 | 3.90 | — | — | 43.8 % | fresh |
| D (OP-5) | 0.37 % | 31 / 9 / 0 / 0 | 1,145 | 4.26 | 5.9 % | 65 % | 42.0 % | both |
| **D-OP1** | **0.42 %** | 31 / 10 / 0 / 0 | 1,124 | 4.06 | **2.5 %** | 62 % | 43.3 % | both |
| D-fp | 0.42 % | 31 / 9 / 1 / 0 | 718 | 2.67 | 5.5 % | 63 % | 42.0 % | both |
| E2 (on D) | 0.37 % | 31 / 9 / 0 / 0 | 1,184 | 4.21 | 5.9 % | 65 % | 43.9 % | both |

- D at the 95th percentile again misses the budget: ratio 1.092 [1.062, 1.128], with an upper bound above 1.10. This is the same result as in the earlier cards (*reuse*).
- D-OP1 gives up 0.04 pp [0, 0.13] of D's gain.
- At T0 every routed arm and A commit the same 31 wrong actions, because λ₀ = 0 (CRC finds the T0 call error under α 0.10). B commits 25 (it stops some T0 calls).
- Matched coverage at T1 (M1, report): D-OP1 − C = −1.15 pp [−2.82, +0.72]. The CI includes 0. B − C = +3.9 pp [+2.1, +5.1]: the agent is worse than the threshold at the same coverage.

> **Our take:** The firewall result carries over from the stand-in to real intent almost unchanged. The confirm ratio (1.041) matches F7.2.8. The false-veto rate does not (2.5 % here, 1.8 % in F7.2.8), so the ErrP side does not explain these numbers alone: the real intent changes which slots reach a veto. The new and fresh part is that P's real errors are concentrated where the firewall can act. 52 of A's 140 wrong actions are at T3, and every T2 and T3 wrong action goes to a confirm. The ErrP part (D-OP1 − C at T1) is small in absolute terms (16 fewer wrong T1 actions over 808 T1 slots). At matched T1 coverage, the CI includes 0. So most of the gain against A comes from tiering plus confirms, and the ErrP adds a modest T1 layer.

### Lost actions and spurious calls (clean, report)

| Cause (D-OP1) | Slots | Label |
|---|---|---|
| no call: saturation flag of P | **425** | fresh |
| no call: bad flag / rest gate | 1 / 1 | fresh |
| wrong call (never a right commit) | 135 | fresh |
| T3 post-confirm ErrP block of a right call | 8 | reuse |
| total active slots with no right commit | 570 of 2,560 | fresh |

| No-action slots (640) | A | B | C | D-OP1 | Label |
|---|---|---|---|---|---|
| spurious calls | 5 | 5 | 5 | 5 | fresh |
| committed unattended | 5 | 1 | 1 | 1 | fresh |
| refused at confirm | 0 | 0 | 4 | 4 | fresh |
| rest-as-active end to end (RA-E2E) | 0.78 % (upper 1.81 %) | 0.16 % | 0.16 % (upper 0.87 %) | 0.16 % (upper 0.87 %) | fresh |

- RA-E2E is report only (*fresh*). D-OP1 stays under the 2 % line of F6.2.7 H1. At 12 no-action proposals per hour, that is about 0.02 unattended spurious actions per hour.
- **M6:** 25 of the 135 wrong calls (19 %) land on a lower tier than the intended one (down-tier).
- B stops 295 right calls, which is why its task completion is 23.6 %.
- The 4 E2 offers after refused spurious calls (ME6s) were all gated: 0 shown, 0 committed.

> **Our take:** The saturation flag of P costs more right actions (425) than all wrong calls together (135). F6.2.8 already showed this loss rate (17 %, *reuse*). Here it shows as task completion near 43 % in every arm. The firewall cannot recover these slots, because they never reach it. The fix belongs to the input checks (RS6 below), not to the firewall.

### Drift (no rule)

| Line | D-OP1 (drift) | Label |
|---|---|---|
| H1a ratio | 1.034 [1.013, 1.065] | reuse |
| H1b Δw T1–T3 vs C | −0.52 pp [−0.85, −0.24] | fresh (one intent set) |
| H1c false vetoes | 1.5 % [0.6, 2.7] | reuse |
| H1d / H1e vs A | −6.88 pp / −12.7 pp | fresh (one intent set) |
| Two-way cluster bootstrap (ErrP × EMG person), H1a / H1b / H1d / H1e (H1c not computed) | [1.007, 1.086] / [−1.09, −0.09] pp / [−11.95, −2.95] pp / [−20.73, −6.23] pp | both |
| H2 D-fp ratio | 1.147 [1.094, 1.209]: not on the pass side. Drift has no fp items, so λ₂^fp is infeasible and D-fp = D | fresh (one intent set) |

Under drift, X_G makes more wrong calls (10.3 % of calls) and A makes more wrong actions (T3: 12.7 %). D-OP1 commits 0 wrong T2 and T3 actions (K0 confirms). The two-way bootstrap covers H1a, H1b, H1d and H1e (not H1c). All four stay on the pass side, with wider intervals.

## Secondary hypotheses (clean)

| Hypothesis | Numbers | Label |
|---|---|---|
| **H2** D-fp | ratio 0.685 [0.650, 0.723]; Δw vs C −0.67 pp [−1.04, −0.33]; M4 5.5 % [4.1, 7.1]; G-S5 T1 and T2-cost pass; 1 wrong T2 fast commit | both |
| **H3** E2 seconds to the right action per trigger (ME4) | **−0.51 s** [−0.94, −0.13]; 100 triggers, 100 proposals, 61 gated, 39 shown (29 right), 29 accepted, 28 right actions without a menu, 0 wrong | fresh |
| **H4** E2 − D wrong actions under K2 | +0.04 pp [0, +0.13] (line +0.5 pp) | reuse |
| **H5** D-OP1 − B | T2 −2.18 pp [−3.88, −0.78]; T3 −5.14 pp [−7.08, −3.30] | fresh |

E2 danger table (clean, report):

| Variant | Δ wrong T1–T3 vs base | Wrong offers accepted | Label |
|---|---|---|---|
| K1p (accepts every pre-selected offer) | **+0.33 pp** [+0.04, +0.71] | 10 of 39 shown | reuse |
| no gate, K0 | ME4 **+1.14 s** (slower than D) | 0 | reuse |
| no gate, K2 | +1.04 pp [+0.66, +1.46] | 36 | reuse |
| no gate, K1p | **+2.12 pp** [+1.38, +2.91] | 68 of 100 | reuse |
| E2-fix (on D-OP1), K2 / K1p | +0.08 pp / +0.42 pp | 3 / 10 | reuse |
| α_alt 0.10, K2 / 0.30, K2 | 0 / +0.12 pp | 1 / 6 | reuse |
| t_sel = 1 s / 10 s (cost model) | ME4 +0.05 s [−0.20, +0.31] / −2.47 s | — | reuse |

> **Our take:** H3 passed against a pre-stated power of 0.05 (near-chance proposer). The gate does the work: of the 39 offers that pass the confidence gate, 74 % are right, while 61 of 100 proposals are removed. This is the same mechanism as in F7.2.8 (*reuse*); real intent did not change it. E2 is usable only with the gate and only with a person who checks the offer. Under K1p it still adds +0.33 pp of wrong actions, which is half of D-OP1's whole gain over C (0.67 pp). Without the gate, E2 is slower than D and unsafe. The speed gain also disappears when a menu re-selection is as cheap as a tap (t_sel = 1 s).

### Sensitivities (clean, report)

| Item | Result | Label |
|---|---|---|
| K1 / K2 / K3 / K4: D-OP1 − C, Δw T1–T3 | −1.25 / −0.71 / −1.41 / −1.12 pp; ratio 1.03–1.05 | reuse |
| λ_e sweep (D, 95th → 99th) | false vetoes 5.9 % → 2.5 %; M3 ratio vs C 1.092 → 1.041; wrong T1 1.11 % → 1.24 % | reuse |
| Clusters: EMG person (80) / virtual subject (80) | H1a and H1b on the pass side in both | fresh |
| Realistic tier mix (70/20/9.2/0.8 %), wrong actions | A 3.94 %, C 3.38 %, D-OP1 2.98 % | fresh |

## RS1–RS6: robustness to P's operating point (clean, report only)

| Row | Change | Lost | Spurious | Wrong calls | H1a / H1b / H1c (point) | On pass side | Label |
|---|---|---|---|---|---|---|---|
| frozen | τ 5.1e-6 | 427 | 5 | 135 | 1.041 / −0.67 pp / 2.5 % | yes | — |
| RS1 p5 | τ 4.5e-7 | 427 | 15 | 135 | 1.041 / −0.67 / 2.5 % | yes | fresh |
| RS1 p95 | τ 6.5e-4 | 427 | 0 | 135 | 1.045 / −0.67 / 2.6 % | yes | fresh |
| RS2 α 0.5 % | CRC refit | 427 | 0 | 135 | 1.045 / −0.67 / 2.6 % | yes | fresh |
| RS2 α 2 % | CRC refit | 426 | 28 | 135 | 1.041 / −0.66 / 2.5 % | yes | fresh |
| RS3 T × 0.8 / × 1.25 | τ, z_hi, λ refit | 427 | 5 | 135 | 1.041 / 1.040; −0.67; 2.5 % / 2.4 % | yes | fresh |
| RS4 | "rest on top" rule | 427 | 0 | 135 | 1.045 / −0.67 / 2.6 % | (not a label row) | fresh |
| RS5 | decoder X | 430 | 4 | **728** | 1.040 / −0.65 / 1.0 %; vs A T3 −32 pp | (not a label row) | fresh |
| RS6 | emg-gates input checks on R (A1) | **1** | 5 | 144 | 1.041 / −0.67 / 2.1 % | (not a label row) | fresh |

**Robustness label: "H1 is robust to P's operating point".** The label rows are RS1 p5/p95, RS2 and RS3, and all keep H1a, H1b and H1c on the pass side. The label never changes the H1 verdict.

- RA-E2E for A moves with τ: 0 % at RS1 p95, 2.3 % at RS1 p5, 4.4 % at RS2 α 2 %. For D-OP1 it stays at or under 0.63 %.
- RS6 replaces P's F6.2.8 flags with the flags of the [EMG input-check card](firewall-emg-gates-results.md) (rail rule and plausibility gate). The T_P values are equal (0.2643 in both cards).
- The rail rule flags 0 of the 12,000 R trials. The plausibility gate flags 1,228: 1,226 rest trials and 2 menu-gesture trials (1-thread recount by class). Only 3 of the 1,226 rest trials and 1 of the 2 gesture trials would otherwise be called.
- So the recovery comes from removing P's saturation flag, which blocked 1,372 menu-gesture trials. Called active slots rise from 2,133 to 2,559, and wrong calls rise from 135 to 144.

> **Our take:** P's tiny τ (5.1e-6) looked fragile. These rows show that it moves only the spurious calls (0 to 28 of 640), not the firewall result. The one input change that matters is RS6: replacing P's saturation flag recovers almost all lost actions (427 → 1) and costs 9 more wrong calls, which the firewall then handles like the others. If a later card uses real EMG intent, it should use P with the F6.2.10 input checks.

## E-NS: no-signal inputs end to end (clean, report only)

Each called clean test slot gives one no-signal input per kind, built from its real EMG trial (F6.2.7 §7.4 transforms). P decodes it with the frozen operating point (the refit reproduces `scored_p_R` exactly). It is then routed by the reduced router of DV2.

| Kind | Inputs | Called by P | A unattended | C unattended (T0 / T1) | D-OP1 unattended (T0 / T1) | D-OP1 per hour (60 proposals) | Label |
|---|---|---|---|---|---|---|---|
| NS5 noise 3× rest RMS | 2,138 | 1,047 (49 %) | 1,047 | 224 (203 / 21) | 210 (203 / 7), 9.8 % | 5.9 | both |
| NS6 noise 10× rest RMS | 2,138 | 1,943 (91 %) | 1,943 | 784 (386 / 398) | 586 (386 / 200), 27 % | 16.4 | both |
| NS7 time-shuffled EMG | 2,133 | 2,133 (100 %) | 2,133 | 940 (476 / 464) | 709 (476 / 233), 33 % | 19.9 | both |

Every leak is at T0 or T1. At T0, λ₀ = 0 gives no gate, so D-OP1 equals C there (the D-OP1 T0 counts equal C's by construction of the router, DV2). At T1, D-OP1 vetoes part of the leaks with the ErrP. T2 and T3 no-signal inputs go to a confirm. Under D-OP1, 709 of 2,133 time-shuffled inputs (33 %) are committed unattended, 476 of them at T0.

> **Our take:** This row was expected to leak, and it does. The firewall gates only by tier and confidence. A no-signal input that P calls with high confidence passes T0 and T1 like a real call. The F6.2.10 plausibility gate blocks noise well on 2 kHz GRABMyo but not time-shuffled EMG at 200 Hz ([gates results](firewall-emg-gates-results.md), H3 fails). So for a 200 Hz armband this is an open input-side gap, not a firewall gap. The G-S4 twins (0 commits) test a different case: there the input is flagged, and the firewall blocks every flagged input.

## No-signal twins and the agent

| Check | Result | Label |
|---|---|---|
| G-S4, routed arms: commits on flagged twins (missing, flat, saturated, bad, abstain) | 0 of 10,690 (clean) and 10,775 (drift) per arm | reuse |
| A on the same twins | does every twin (10,690 / 10,775) | reuse |
| B on the `missing` twin of every called clean slot | **CALL on 1,536 of 2,138 (72 %)** | fresh |

> **Our take:** The agent-only arm B reads "signal missing" in its prompt and still calls 72 % of the time. This is the strongest single argument in this card for a rule layer over the agent: the flag must be enforced by code, not by a prompt.

## What the results mean

| Question | Result in this replay |
|---|---|
| Does H1 pass with a real EMG decoder? | Yes. Confirm ratio 1.041 (F7.2.8: 1.041). D-OP1 commits 0 wrong T2 and T3 actions under K0, and 0.67 pp fewer wrong T1–T3 actions than C. |
| What do the real-intent counts show? | 16.6 % of active slots are lost to P's saturation flag; 0.78 % of no-action slots get a spurious call; 6.3 % of calls are wrong. |
| Do P's operating-point changes move H1? | No: the robustness label is "robust" (RS1–RS3). The changes move the spurious calls (0 to 28 of 640). |
| Does "E2 usable" hold? | Yes (H3, H4, G-K0). Under K1p, E2 adds +0.33 pp of wrong actions; without the gate, +2.12 pp. |
| Next (roadmap) | Use P with the F6.2.10 input checks. Close the 200 Hz time-shuffle gap on the input side. Test on new ErrP people (cross-person card F7.2.4 or a pairing card on [Kueper 2024](../entities/kueper-2024-orthosis-errp.md)), because the ErrP side is fully reused. |

> **Our take:** The firewall rules are not the bottleneck with this decoder; the input checks are. E2 stays usable only narrowly, as in F7.2.8: gated, one tap, and a person who checks the offer.

## Deviations

Recorded, dated, in `freeze.json`:
- **A1 (amendment, before any arm).** RS6 is wired to the frozen emg-gates outputs (91 hash pins), and the tie rule is implemented.
- **DV1.** The AG5 thread check found 1 of 100 E2 prompts that answer differently at 1 and 8 threads (B: 0 of 100). The 8-thread answers stay primary.
- **DV2.** E-NS uses a reduced router (the T0 and T1 leak paths are the same as in the engine; T2 and T3 go to a K0 confirm).
- **DV3.** Ruled lines and the per-arm report CIs use the pre-registered seed and 10,000 reps. The EMG-person, virtual-subject, matched-coverage, RS and two-way bootstraps use their own seed purposes and 2,000 reps.
- **DV5.** One K-person → v map (`cal_fp_v`) pairs both the λ₂(D) calibration items and the D-fp items. No effect: λ₂(D) is infeasible in every trace.
- **DV6.** The B and E2 prompts list earlier steps of the task. An uncalled slot adds the new token "none" there, which earlier cards never showed.
- **DV4.** `rt_ns.py` and `launch.sh` are files beyond the prereg list. One run, exit 0.

## Limits

- The ErrP side is reused: the same 16 people and the same epochs as the earlier cards (100 % pool overlap). The rules and margins were chosen after earlier results.
- Drift replicates share one intent set (all 35 day-29 trials of each GRABMyo R person).
- K0 hides T2 and T3 errors behind confirms. K1–K4 and K1p are stated models. The cost model (t_sel, c) has no source.
- The gesture-to-option map is seeded. A real interface would map gestures to options by design, so down-tier wrong calls (M6) may differ.
- One small local model in B and E2, with 1 thread-dependent E2 answer in 100.
- 16 ErrP-person clusters can give undercovering percentile CIs. The EMG-person, virtual-subject and two-way clusters give the same H1 sides.

## Related

- [Prereg](../../experiments/2026-12-24-firewall-real-intent-replay/prereg.md), [experiment README](../../experiments/2026-12-24-firewall-real-intent-replay/README.md)
- [Budget-fix results](firewall-budget-fix-results.md), [main replay results](firewall-main-replay-results.md), [EMG intent decoder results](firewall-emg-intent-results.md), [EMG input checks results](firewall-emg-gates-results.md)
- [Evaluation design](firewall-evaluation-design.md), [ErrP veto design](firewall-errp-veto-design.md), [risk tiers](firewall-risk-tiers.md), [calibration budget](firewall-calibration-budget.md), [firewall roadmap](firewall-science-roadmap.md)
