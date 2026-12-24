---
title: "Firewall budget fixes and self-correction E2: results (F7.2.8)"
type: question
tags: [firewall, agent-safety, replay, errp, confirmation, self-correction, results, internal]
sources: [gorenshtein-agents-bci, conformal-risk-control, learn-then-test]
updated: 2026-12-23
---

> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Firewall budget fixes and self-correction E2: results (F7.2.8)

Pre-registered in [F7.2.8](../../experiments/2026-12-24-firewall-budget-fix/prereg.md) (frozen 2026-12-23; no amendments; deviation D1 is recorded in `freeze.json`). Code, run commands and outputs: [experiment README](../../experiments/2026-12-24-firewall-budget-fix/README.md), [summary.json](../../experiments/2026-12-24-firewall-budget-fix/results/summary.json). Parent results: [main replay](firewall-main-replay-results.md). Data: [Iwane 2023](../entities/iwane-2023-errp-multisession.md) ErrP epochs (Zenodo 6415455, **CC BY 4.0**) through 10 **new** traces of the committed [F2.2.3 sampler](../../experiments/2026-12-23-firewall-replay-pairing/README.md), and a **synthetic intent stand-in**.

**Short answer.** On new draws, the two budget fixes of the main replay hold. **D-OP1** (veto at the 99th percentile) stays inside the confirmation budget: the confirm ratio against C is 1.041 [1.028, 1.057]. It still commits fewer wrong actions than C over T1–T3, by 0.91 pp [0.66, 1.16]. It gives up only 0.17 pp [0.04, 0.33] of D's gain. So the primary hypothesis **H1 passes**. The reference D fails the budget again (1.110 [1.083, 1.141]), as in the main replay. The T2 fast path (D-fp, H2) and the combination (D-OP1+fp, H3) also pass, both well under the budget (ratios 0.835 and 0.788). The redesigned self-correction **E2** reaches the right action faster than D after a refusal (−0.44 s per trigger [−0.62, −0.24], H4). Under the noisy K2 confirm, E2 adds real harm (+0.29 pp, CI [+0.12, +0.46] above 0); it passes H5 only because the pre-set non-inferiority margin is 0.5 pp. A person who accepts every pre-selected offer (**K1p**) gets +0.66 pp [0.29, 1.07] more wrong actions. Without the confidence gate, that rises to +5.3 pp. The language model is a near-chance proposer: it answered "1" on 1,740 of 1,821 distinct prompts. **E2 is usable because the gate filters a near-chance proposer**, not because the model picks well.

## Pairing assumption

> **Pairing assumption (synthetic pairing).** No public dataset records, from one person, both the body signal that chose an action and that person's brain response to seeing an agent carry it out. This replay joins two people from two studies into one "virtual subject", paired by a fixed seed. The intent signal comes from [a synthetic intent stand-in (section 3 of the F7.2.8 prereg, which applies the F7.2.1 I-rules; no EMG dataset is chosen yet, F6.1.4)]. The error signal comes from [Iwane 2023 (Zenodo 6415455, CC BY 4.0), scored by the G1.1.10 within-person detector]. We assume:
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

**Synthetic intent note.** The intent side is not real data. Every slot gets a seeded Gaussian-logit posterior over 4 menu options + rest (top-1 accuracy 0.90, confidence AUC about 0.886), a balanced tier mix and one of 4 fixed stub-tool menus. The truth key is the 10 % stand-in (4 of 40 wrong per virtual subject). The results compare decision rules **given** a decoder confidence of this quality. They say nothing about a real EMG decoder.

**A replicate, not new people.** The traces are new draws: new replicate masters (2026122410–14), new pairings, new clean splits, a new truth key and a new intent layer. But the same 16 ErrP people and the same scored epochs are reused. 83 % (clean) and 85 % (drift) of the new test epochs were test epochs in the 10 main replay traces; for error epochs the shares are 90 % and 96 % ([seed check](../../experiments/2026-12-24-firewall-budget-fix/results/seed_check.json), labels only). The fixes and the margins were chosen after the main replay results were read. So a pass here is weaker evidence than a pass on new people.

## Setup

| Item | Value |
|---|---|
| Traces | 5 new replicates × {clean, drift}; 16 virtual subjects × 40 slots; 3,200 slots per condition; all sampler checks pass; no spare master needed |
| Operating points (calibration only, hashed before any test slot was read) | λ₀ = 0; λ₁ by CRC; λ_e OP-5 (95th) and OP-1 (99th) per virtual subject; λ₂ infeasible at 40 calibration slots per v (D, D-OP1 confirm every T2 call); λ₂^fp feasible at about 614 T2 items; λ_alt about 0.20 (α_alt 0.20) |
| Models | K0 oracle confirm (3 s), X0, balanced mix; K1–K4 and K1p as sensitivities |
| Agent (E2) | Qwen2.5 1.5B Q4_K_M, CPU, 8 threads; 1,821 distinct prompts; AG5 thread check **0 / 100** disagreements |
| CI | ErrP-person cluster bootstrap, 10,000 reps, percentile 95 %, paired; Holm for H2–H5 |
| Run time | about 13 min (initial run) + a 7 s rescore from the checkpoints (deviation D1) + a 4 s rescore from the records after review |

## Verdicts in the pre-registered order

Clean carries the rules. Drift is reported against the same lines, with no pass rule.

| Step | Rule | Clean | Drift (no rule) |
|---|---|---|---|
| 1 | **G-S6** integrity (routers see no truth; same trace hashes; operating points hashed before the test read; parse failures apart; no imputed contrast) | **pass** | pass |
| 2 | **G-S4** S4-replay through the full engine: 0 commits on the 16,000 no-signal twins per arm; 0 E2 agent calls | **pass** (0 in all 6 arms) | pass |
| 2 | **G-K0** E2 adds 0 wrong commits under K0 | **pass** | pass |
| 3 | **G-S5** realized unattended loss, lower bound ≤ α (and the T2 cost line for the fast-path arms) | **pass** for every fix arm | pass |
| 4 | **H1** D-OP1 within the budget (primary, α 0.05) | **PASS** | pass |
| 5 | **H2** D-fp (Holm) | **PASS** (p 0.0002) | pass (p 0.018) |
| 5 | **H3** D-OP1+fp (Holm; pre-stated as expected underpowered) | **PASS** (p 0.0002) | pass (p 0.012) |
| 5 | **H4** E2 faster to the right action (Holm) | **PASS** (p 0.0002) | pass |
| 5 | **H5** E2 harm under K2 ≤ +0.5 pp (Holm; non-inferiority) | **PASS** (p 0.007): real harm +0.29 pp [+0.12, +0.46], above 0, inside the 0.5 pp margin. Observed proposal rate 0.99 (see below) | pass (+0.08 pp) |
| — | "E2 usable in this replay" (H4 and H5 and G-K0) | **yes** | — |

H1 is tested alone at 0.05 and H2–H5 by Holm at 0.05. So the family-wise error over H1–H5 is at most 0.10.

## H1–H3: the budget fixes (clean, K0)

Δ in pp of T1–T3 slots; [95 % CI]; the main replay value (report-only sensitivity there) beside it.

| Part (line) | D (reference) | **D-OP1 (H1)** | D-fp (H2) | D-OP1+fp (H3) | Main replay |
|---|---|---|---|---|---|
| a. Confirm ratio / C (≤ 1.10) | 1.110 [1.083, 1.141] **fail** | **1.041 [1.028, 1.057]** | 0.835 [0.808, 0.864] | 0.788 [0.766, 0.811] | D 1.103; OP-1 1.048; D-fp 0.822 |
| b. Δw vs C (< 0) | −1.08 [−1.36, −0.79] | **−0.91 [−1.16, −0.66]** | −1.08 [−1.36, −0.79] | −0.91 [−1.16, −0.66] | D −1.16; OP-1 −0.95; D-fp −1.04 |
| c. Δw vs D (≤ +0.5) | 0 | **+0.17 [+0.04, +0.33]** | 0.00 [0.00, 0.00] | +0.17 [+0.04, +0.33] | — |
| d. False vetoes M4 (≤ 10 %) | 5.7 % [4.5, 6.9] | **1.8 % [1.3, 2.4]** | 5.5 % [4.3, 6.8] | 1.9 % [1.3, 2.7] | D 5.5 %; OP-1 2.2 % |
| Gate S5 T1 (lower ≤ 5 %) | 1.41 % [0.52, 2.44] | 1.92 % [0.79, 3.20] | 1.41 % | 1.92 % | — |
| Gate S5 T2 cost (lower ≤ 2 %) | — | — | 0.00 % [0.00, 0.00] | 0.00 % [0.00, 0.00] | D-fp 1.99 % |

S5 at T0 is the same for every arm (no ErrP role at T0): 7.79 % [6.04, 9.47] against α 10 %.

| Arm (clean, K0) | Confirms | Completed tasks / 800 | Right T3 calls blocked after confirm | T2 fast commits | T1 coverage | w T1 |
|---|---:|---:|---:|---:|---:|---:|
| C | 1,732 | 517 | 0 | 0 | 0.878 | 4.74 % |
| D | 1,792 | 482 | 44 | 0 | 0.801 | 1.41 % |
| D-OP1 | 1,765 | 506 | 14 | 0 | 0.836 | 1.92 % |
| D-fp | 1,349 | 482 | 44 | 443 | 0.801 | 1.41 % |
| D-OP1+fp | 1,335 | 506 | 14 | 430 | 0.836 | 1.92 % |
| E2 (on D) | 1,870 | 522 | 44 | 0 | 0.801 | 1.41 % |

**Why D-OP1 fits the budget.** It blocks 14 right T3 calls after a confirm, against D's 44. So it loses fewer tasks (506 against 482 completed). The cost: the OP-1 veto catches fewer wrong T1 calls (hit rate on wrong reads 59.5 % against 70.3 %), so wrong T1 actions rise from 1.41 % to 1.92 % of T1 slots.

**Why D-fp fits.** 443 right T2 calls commit on the fast path without a confirm. No wrong T2 call committed unattended in clean (cost-weighted T2 loss 0.00 %); in drift it was 0.66 % [0.00, 1.99].

> **Our take:** H3 was pre-stated as expected underpowered on its "Δw vs D" part (power 0.49, at an expected +0.24 pp). It passed because the fast path added no T2 harm on these draws. This 0 is genuine: only 4 wrong T2 slots reached λ₂^fp in clean, and the ErrP vetoed all 4. So the margin part rests only on the OP-1 cost (+0.17 pp). Do not read the H3 pass as "the combination is safe at T2": a 0 count over 430 fast commits gives only a weak bound.

### Drift (no rule)

| Part | D | D-OP1 | D-fp | D-OP1+fp |
|---|---|---|---|---|
| Confirm ratio / C | 1.103 [1.066, 1.146] | 1.029 [1.015, 1.046] | 0.842 [0.803, 0.884] | 0.765 [0.741, 0.790] |
| Δw vs C (pp) | −0.58 [−0.87, −0.29] | −0.45 [−0.78, −0.16] | −0.53 [−0.86, −0.21] | −0.41 [−0.74, −0.08] |
| Δw vs D (pp) | 0 | +0.12 [0.00, +0.25] | +0.04 [0.00, +0.12] | +0.16 [+0.04, +0.33] |
| M4 | 7.1 % [4.5, **10.0**] | 1.7 % [0.8, 2.9] | 7.1 % [5.0, 9.5] | 1.7 % [1.0, 2.5] |

Under drift, OP-5 false vetoes reach the 10 % line at the upper bound again. OP-1 stays at about 1.7 %.

### Sensitivities of the fixes (clean, report only)

| Configuration | D − C | D-OP1 − C | D-fp − C | Confirm ratio D / D-OP1 / D-fp |
|---|---:|---:|---:|---|
| K0 (primary) | −1.08 | −0.91 | −1.08 | 1.110 / 1.041 / 0.835 |
| K1 rubber stamp | −3.68 | −2.85 | −3.68 | 1.110 / 1.041 / 0.835 |
| K2 proxy | −1.65 | −1.45 | −1.65 | 1.112 / 1.044 / 0.741 |
| K3 probability matching | −3.43 | −2.61 | −3.72 | 1.147 / 1.066 / 0.868 |
| K4 dose decay | −1.65 | −1.28 | −2.07 | 1.110 / 1.041 / 0.835 |

| Other | Value |
|---|---|
| H1 parts with the virtual subject as the cluster (80) | ratio 1.041 [1.028, 1.057]; Δw vs C −0.91 [−1.24, −0.59]; vs D +0.17 [+0.04, +0.33]; M4 1.8 % [1.2, 2.6]: same verdicts |
| M1b, realistic tier mix 70 / 20 / 9.2 / 0.8 (wrong actions per slot, X − C) | D −0.67 pp; D-OP1 −0.56; D-fp −0.67; D-OP1+fp −0.56 |
| Matched coverage T1, D-OP1 vs C (Δr) | −0.82 pp [−2.09, +0.27]: not shown (D vs C −0.80 [−2.34, +0.81]) |
| λ_e sweep for D at T1 (95 → 99th percentile) | false veto 5.2 → 1.7 %; wrong T1 calls vetoed 70 → 59 %; T1 risk 1.76 → 2.30 %; T1 coverage 80.1 → 83.6 % |

## H4–H5: the self-correction E2

E2 runs only after the person refuses a held call. The refused option is removed from the agent's menu. The agent proposes one of the other three. If the proposal's own confidence is at least λ_alt, the person sees it pre-selected in one confirm step.

### What the agent did (clean, K0)

| Item | Clean | Drift |
|---|---:|---:|
| Triggers (refusals) | 248 | 246 |
| … ErrP-led (T1 re-confirm refused after an undo) | 26 | 14 |
| … confirm-led T1 low s / T2 / T3 | 32 / 60 / 130 | 48 / 41 / 143 |
| Agent proposals / `none` / parse failures | 246 / 2 / **0** | 243 / 3 / **0** |
| Held back by the gate (s′ < λ_alt) | 168 (68 % of proposals) | 165 |
| Offers shown | 78 | 78 |
| Right among shown (q) | 73 % [62, 84] | 71 % [62, 80] |
| Recovered (right action committed without the menu) | 57 (23 % of triggers) | 55 |

The pinned model proposes on 99 % of triggers. In the main replay, 42 of the 46 arm E parse failures repeated the held option number. Here there are 0 parse failures, because the held option is no longer in the menu. Before the gate, the proposals are close to a no-skill agent:

- Position bias: over the 1,821 distinct prompts, the model answered "1" 1,740 times, "3" 43 times, `none` 31 times and "2" 7 times.
- Without the gate, 75 of 246 proposals were right (30 %). Chance is 1 in 3 remaining options.
- 68 % of proposals fall below λ_alt, the share power.py predicted for a **uniform** pick.

**Why H5 passed although power.py predicted a fail at this proposal rate.** The prereg (consequence 2) gave H5 power 0.14 for the "best" agent surrogate at proposal rate 1.0 (expected K2 harm +0.35 pp), and 0.97 for the "uniform" surrogate at rate 1.0 (expected +0.15 pp). The observed rate is 0.99. The pinned model behaves like the uniform surrogate, not the best one. Its confident wrong picks are rare, so the gate holds back most wrong proposals. Observed harm is +0.29 pp under K2 and +0.66 pp under K1p (uniform surrogate expected +0.54 pp).

### H4: seconds to the right action per trigger (E2 − D)

Cost model (prereg 6.2, assumption box): accept = 1 step, c = 3 s; menu re-select = 2 steps, t_sel + c with t_sel = 3 s.

| Configuration | Clean | Drift |
|---|---|---|
| **Primary (K0, t_sel 3 s, c 3 s)** | **−0.44 s [−0.62, −0.24]** | −0.39 s [−0.59, −0.21] |
| Steps per trigger | −0.15 [−0.21, −0.08] | −0.13 [−0.20, −0.07] |
| t_sel = 1 s | +0.02 [−0.11, +0.17] | +0.06 |
| t_sel = 10 s | −2.04 [−2.52, −1.60] | −1.96 |
| c = 1 s / c = 10 s | −0.60 / +0.16 [−0.26, +0.65] | −0.58 / +0.26 |
| Menu by decoder (t_sel / 0.90) | −0.51 [−0.71, −0.31] | −0.46 |
| **Without the gate** | **+1.16 s** (E2 slower than D) | +1.09 s |
| E2-e (ErrP-led triggers only) | −0.69 s (26 triggers, 6 offers, all right) | −0.21 s |
| E2-fix (E2 on D-OP1+fp) | −0.44 s | −0.41 s |
| Under K2 proxy confirm | −0.09 s [−0.21, +0.03] | −0.02 s [−0.12, +0.09] |
| Under K3 probability matching | **+0.20 s [+0.13, +0.29]** (E2 slower) | +0.30 s [+0.13, +0.45] |
| Under K1 rubber stamp | no triggers (undefined) | no triggers |

E2 also completes more tasks (522 against D's 482), so its confirm ratio against D is 0.964 [0.946, 0.982] and against C 1.069 [1.038, 1.105] (report only).

### E2 danger table: pre-selected wrong offers (clean)

Δw = E2 minus its base arm over T1–T3, same confirm model, pp [95 % CI].

| Confirm model | Wrong offers shown | Accepted wrong | Committed wrong (after the T3 window) | Δw vs base |
|---|---:|---:|---:|---|
| **K1p (accepts every pre-selected offer): the danger case** | **21** | **21** | **16** | **+0.66 [+0.29, +1.07]** |
| K1p, without the gate | 171 | 171 | 128 | **+5.30 [+4.69, +5.94]** |
| K1p, E2-T3 (an offer also after a T3 post-confirm block) | 26 | 26 | 20 | +0.83 [+0.45, +1.25] |
| K1p, E2-fix (on D-OP1+fp) | 21 | 21 | 16 | +0.66 [+0.29, +1.07] |
| K1p, E2-e (ErrP-led only) | 0 | 0 | 0 | 0.00 |
| K0 oracle | 21 | 0 | 0 | 0 (G-K0) |
| K1 rubber stamp | 0 (no refusal, no trigger) | 0 | 0 | 0 (E2 = D) |
| **K2 proxy (H5)** | 30 | 8 | 7 | **+0.29 [+0.12, +0.46]**: real harm, above 0; passes only the 0.5 pp non-inferiority margin |
| K2, without the gate | 351 | 63 | 42 | +1.74 [+1.20, +2.32] |
| K2, α_alt 0.10 / 0.30 | 15 / 52 | 5 / 12 | 5 / 10 | +0.21 / +0.41 |
| K3 probability matching | 22 | 16 | 7 | +0.25 [+0.04, +0.49] |
| K4 dose decay | 13 | 5 | 5 | +0.21 [+0.08, +0.37] |

Drift (no rule): K1p +0.58 pp [0.25, 0.98]; K2 +0.08 pp [0.00, 0.21]; **K3 +0.53 pp [0.25, 0.82], above the 0.5 pp margin**; K1p without the gate +5.02 pp.

> **Our take:** E2 is usable in this replay **only with the gate and only with a person who checks the offer**. The gate removes most wrong offers: 21 wrong offers instead of 171. Without the gate, E2 is slower than D, and a default-accepting person gets about 5 pp more wrong actions. With the gate, the K1p danger is still +0.66 pp, which is more than half of D's whole gain over C (1.08 pp). So a product version needs a defence against default acceptance, for example no pre-selection at T3 or a forced second look. The ErrP-led variant (E2-e) showed 0 wrong offers, but it ran on only 26 triggers. A larger card is needed before it can be called safe. The agent added little skill: it has a strong position bias ("1" on 1,740 of 1,821 prompts) and is right on 30 % of ungated proposals, near chance. The decoder confidence in the gate, not the language model, carries E2. Under drift with K3 confirms, E2 harm (+0.53 pp) already exceeds the margin, and under K3 E2 is also slower than D (+0.20 s clean). This fits rule F5.5.1: the veto itself still never picks an action.

> **Our take:** H4 is sensitive to the cost model. At t_sel = 1 s (a menu pick as cheap as a tap), E2 gives no time gain (+0.02 s). At c = 10 s (slow confirms), it costs time (+0.16 s). The gain holds only when a menu re-selection costs clearly more than one confirm.

## What the results mean

| Question | Reading |
|---|---|
| Does a stricter veto fix the budget? | Yes, on new draws of the same people: D-OP1 confirm ratio 1.041, and the ErrP still lowers wrong actions by 0.91 pp. The price is a weaker T1 veto (+0.51 pp wrong T1 actions against D). |
| Does a T2 fast path fix the budget? | Yes, by a wide margin (0.835), with no T2 harm seen in clean. Its T2 safety rests on a 0-event count. |
| Is a useful self-correction possible under rules V1–V5? | In this replay, yes, narrowly: a gated, one-tap offer after a human refusal is faster than a menu re-select under K0. Under K2 it adds real harm (+0.29 pp) that stays inside the 0.5 pp non-inferiority margin. It is not safe against default acceptance (K1p, +0.66 pp) and exceeds the margin under drift with K3 (+0.53 pp). The gate, not the model, carries it. |
| Next | Test on new people: the cross-person card (F7.2.4) or a pairing card on [Kueper 2024](../entities/kueper-2024-orthosis-errp.md). Test E2 with a design that resists default acceptance. Get a real confirm-cost measurement for t_sel and c. |

## Deviations

D1 (in `freeze.json`): the initial run stopped at the privacy check before `summary.json` was written, because a per-arm count used the key `slots`. The key was renamed and the driver was started again from the checkpoints (0 new agent calls). No result was read before the rerun.

D2 (in `freeze.json`): (a) the code files carry the prefix `bf_` instead of the prereg §14 names, so they do not clash with the main replay modules; (b) every report metric uses 10,000 bootstrap reps, not the 2,000 of prereg §11. Neither changes a ruled quantity.

After review, the summary was re-scored from the saved records (no arm runs, no agent calls): the integrity flag "operating points hashed before the test read" is now derived from the order of the lines in `run.log`, and E2 ME4 under K1 (no triggers) is reported as undefined instead of NaN. No number changed.

## Limits

- The same 16 ErrP people; 83–96 % of the test epochs were reused. The fixes and margins were chosen after the main replay results.
- The intent side is synthetic; `q_intent` is always good on test slots; there are no rest errors.
- K0 hides T3 errors behind confirms. K1–K4 and K1p are stated models. The cost model (t_sel, c) is an assumption with no source.
- The menu re-selection is assumed always to reach the intended option.
- M4 (false vetoes) counts only the arm's original ErrP reads. The post-confirm reserve-epoch reads in E2's T3 window are not in M4.
- One small local model in E2. A larger model can behave differently.
- 16 ErrP-person clusters can give undercovering percentile CIs. The virtual-subject cluster gives the same verdicts.

## Related

- [Prereg](../../experiments/2026-12-24-firewall-budget-fix/prereg.md), [experiment README](../../experiments/2026-12-24-firewall-budget-fix/README.md)
- [Main replay results](firewall-main-replay-results.md), [evaluation design](firewall-evaluation-design.md), [ErrP veto design](firewall-errp-veto-design.md), [risk tiers](firewall-risk-tiers.md), [calibration budget](firewall-calibration-budget.md)
- [Firewall roadmap, F7](firewall-science-roadmap.md#f72-main-replay)
