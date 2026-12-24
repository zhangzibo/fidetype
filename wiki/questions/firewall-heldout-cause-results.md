---
title: "Firewall held-out cause test of the F7.2.12 G-S5 failure: results (F7.2.13)"
type: question
tags: [firewall, agent-safety, replay, emg, grabmyo, conformal, session-shift, cross-fit, results, internal]
sources: [conformal-risk-control, conformal-covariate-shift]
updated: 2026-12-24
---

> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Firewall held-out cause test of the F7.2.12 G-S5 failure: results (F7.2.13)

Pre-registered in [F7.2.13](../../experiments/2026-12-29-firewall-heldout-cause/prereg.md) (frozen 2026-12-24, master 2026122900, replicates 2026122901–05). Amendments A1–A4 and notes N0–N4 are in `freeze.json`; all were written before the run, except N4 (the run record). Code, run commands and outputs:
- [experiment README](../../experiments/2026-12-29-firewall-heldout-cause/README.md)
- [summary.json](../../experiments/2026-12-29-firewall-heldout-cause/results/summary.json) (SHA-256 `d9fcf168…`)
- [operating_points.json](../../experiments/2026-12-29-firewall-heldout-cause/results/operating_points.json) (SHA-256 `421ffc99…`, hashed before any held-out or session-2 / 3 slot was replayed)
- [run.log](../../experiments/2026-12-29-firewall-heldout-cause/results/run.log) (exit 0, 166 s, peak RAM 0.34 GB)

Parent result: [fresh EMG people](firewall-fresh-emg-results.md) (F7.2.12). There, C10 at T1 gave 105 unattended wrong commits in 807 T1 slots (13.0 %) against α = 5 %. **That failure shaped every question of this card.** The three candidate causes are named in that page.

Data (**all reused**):
- [GRABMyo](../entities/grabmyo.md) Flow extension, people 44–63, wrist ring W1–W12. Session 1 runs 3–7 were fit and calibration data in F7.2.12. Sessions 2–3 were the F7.2.12 test.
- GRABMyo v1.1.0 Rg (16 people), sessions 1–3 (days 1, 8, 29), 12 wrist or 28 channels.
- Priors, floors, gate, λ_p, T and τ_off: the frozen F7.2.12 and F6.2.8 values, not refit.
- Error signal: [Iwane 2023](../entities/iwane-2023-errp-multisession.md). C10 reads no ErrP epoch.

The estimand is R_t = unattended wrong commits at tier t / **all slots** at tier t. This is the G-S5 estimand of F7.2.10 (amendment A1). Every line is C10, tier T1, unless the row says otherwise.

**Short answer.**
- **All gates pass.** C0 reproduces F7.2.12 exactly (G-R7: 5 of 5 layer hashes equal; 105 / 807 at T1 and 60 / 752 at T0). G-F, G-OP, G-I, G-NC, G-SF and G-N all pass.
- **Holm rejects H1, H2 and H3.**
  - H1, session shift: R on sessions 2–3 exceeds R on the held-out session-1 run. The test plan shape also differs ((1, 4) held-out against (8, 32) on sessions 2–3).
  - H2, in-sample optimism: λ calibrated on the fit runs gives a higher R than λ calibrated on other runs.
  - H3, channels: on Rg, the wrist stack has a higher R than the 28-channel stack. This contrast also changes the τ source (A2 hedge, below). p 0.0252: it passes only at Holm's third step and would fail at the second step (0.025).
- **W holds:** on held-out runs of session 1, the cross-fit λ meets α (1.96 %, CI upper 3.41 %).
- **No fix candidate is shown to meet α with margin on Flow** (CI upper ≤ 5 %; see the fix table for how this differs from the G-S5 gate rule).
  - FX1 reaches 0 wrong commits only because its λ is infeasible in every cell, so every T1 call is confirmed.
  - FX2 has a session-3 point value under 5 % on Flow, but its CI upper bound is 9.0 %.
- **Gap:** About 3.8 pp lies between F7.2.12 (13.0 %) and C1-in (9.17 %) and is untested. It is within sampling noise (F7.2.12 CI [9.95, 16.24] %, C1-in CI [5.94, 13.43] %), so neither "explained" nor "unexplained" is shown.

## Hypotheses (one-sided, EMG-person cluster bootstrap, 10,000 reps; Holm at 0.05)

| Line | Contrast | Estimate | One-sided lower 95 % | p | Holm level | Result |
|---|---|---|---|---|---|---|
| H2 | Δ_O = R_23(C1-in) − R_23(C1-out), Flow (20 clusters) | +3.32 pp (367 vs 234 of 4,004) | +2.27 pp | < 0.0001 | 0.0167 | **rejects** |
| H1 | Δ_S = R_23(C1-out) − R_1h(C1-out), Flow (20 clusters) | +3.89 pp (234 / 4,004 vs 10 / 511) | +1.05 pp | 0.0058 | 0.025 | **rejects** |
| H3 | Δ_C = R_23(C3-w) − R_23(C3-28), Rg (16 clusters) | +2.07 pp (210 / 4,083 vs 124 / 4,031) | +0.33 pp | 0.0252 | 0.05 | **rejects** |

G-N (T1 called slots): held-out 381 (C1), 386 / 385 (C3); sessions 2–3 2,714 (C1), 2,860 / 2,911 (C3). All lines are read.

**A2 hedge on H3.** Δ_C contrasts the channel set **and** the τ source. C3-w uses the P_w τ_off of F7.2.12 A1. C3-28 uses the frozen X_G-prior τ_off of F6.2.12 (no τ_off was ever fit for a 28-channel P). H3 supports "12 wrist channels with the P_w τ_off against 28 channels with the X_G τ". It does not isolate the channel count.

## Rates (C10, T1; two-sided 95 % CI, 2,000 reps)

| Row | Set | R | 95 % CI | Wrong / slots | Lost actions |
|---|---|---|---|---|---|
| C0 (F7.2.12 reproduction) | Flow | 13.0 % | (as F7.2.12) | 105 / 807 | — |
| R_1h C1-out (**W**) | Flow | 1.96 % | [0.76, 3.41] % | 10 / 511 | 63 |
| R_1h C1-in | Flow | 4.31 % | [1.59, 7.36] % | 22 / 511 | 63 |
| R_1h C2 | Flow | 0.60 % | [0, 1.29] % | 3 / 496 | 205 |
| R_23 C1-out | Flow | 5.84 % | [3.05, 9.62] % | 234 / 4,004 | 1,053 |
| R_23 C1-in | Flow | 9.17 % | [5.94, 13.43] % | 367 / 4,004 | 1,053 |
| R_23 C2 (X_w prior only) | Flow | 0.86 % | [0.26, 1.58] % | 35 / 4,055 | 1,970 |
| R_1h C3-w | Rg | 1.39 % | [0, 3.04] % | 7 / 503 | 45 |
| R_1h C3-28 | Rg | 0.20 % | [0, 0.60] % | 1 / 504 | 16 |
| R_23 C3-w | Rg | 5.14 % | [3.17, 7.30] % | 210 / 4,083 | 1,142 |
| R_23 C3-28 | Rg | 3.08 % | [1.49, 4.79] % | 124 / 4,031 | 447 |
| Δ_P = R_23(C1-out) − R_23(C2) | Flow | +4.98 pp | [+2.15, +8.73] pp | | |
| Δ_people = R_23(C1-out, Flow) − R_23(C3-w, Rg) (not paired) | both | +0.70 pp | [−2.96, +5.23] pp | | |
| Δ_O share of the C1-in excess, Δ_O / (R_23(C1-in) − 5 %) | Flow | 0.80 | [0.39, 2.98] | | |

"Lost actions" counts the active T1 slots that are not committed right. Per-fold R_1h(C1-out): 0.98, 3.03, 1.94, 1.90, 1.96 % (folds 0–4, about 100 T1 slots each). T0 rows and arm A rows are in `summary.json`. Arm A (no firewall) R_23 at T1 is 13.9 % (C1), 17.7 % (C3-w) and 3.15 % (C3-28).

## Cause-reading table (prereg 8.2)

| Pattern | Outcome | Reading |
|---|---|---|
| H1 rejects and W holds | yes | **(c) session shift is supported** |
| W fails | no | no within-session miscalibration shown |
| H2 rejects | yes | **(a) in-sample optimism is supported**; share 0.80 [0.39, 2.98] of the C1-in excess; Δ_O is 41 % of the F7.2.12 8.0 pp excess |
| H3 rejects | yes | **(b) the channel change is supported** (Rg, reused; with the A2 hedge) |
| Δ_P lower bound > 0 | yes (+2.15 pp) | "the personal fit, not the prior, carries the excess" (see the C2 caveat below) |
| R_23(C1-out) CI upper ≤ 5 % | no (9.62 %) | the cross-fit alone is not shown to repair G-S5 on Flow |

**C2 caveat (a fact of the run).** The C2 λ_T1 is infeasible in 12 of 25 cells. The median is 19 called T1 calibration items, and the CRC needs about 19 or more at α 5 %. An infeasible λ confirms every T1 call. C2 also calls fewer slots (1,710 against 2,714 called) and loses more actions (1,970 against 1,053). Its low R comes partly from fewer and confirmed commits, not only from a better decoder.

## Fix candidates (report rows; no rule)

| Id | R (C10, T1) | 95 % CI | Wrong / slots | Meets α with margin (CI upper ≤ 5 %)? |
|---|---|---|---|---|
| FX1, λ at α/2 on L_j | 0.00 % | [0, 0] % | 0 / 4,004 | **Not as a fix.** λ_T1 at 2.5 % is infeasible in 25 of 25 cells (median 29 called items; the CRC needs about 39). So all 2,714 called T1 slots are confirmed: there is no unattended T1 mode left. Lost actions stay at 1,053. T0: 6.15 % [2.65, 11.34] % against 10 %. |
| FX2 Flow, λ on session 2, test session 3 | 4.14 % | [0.72, 9.00] % | 29 / 701 | No: point under 5 %, but the upper bound is 9.0 %. T0: 8.76 % [4.61, 14.40] %. |
| FX2 Rg, λ on day 8, test day 29 | 1.18 % | [0, 2.81] % | 8 / 677 | Under α with margin on Rg (reused; Rg C10 never failed G-S5 here). |

The margin column is stricter than the G-S5 gate rule. The gate fails a row only when the lower bound exceeds α. By the gate rule, C1-out on sessions 2–3 (lower 3.05 %) and FX2 Flow (lower 0.72 %) would not fail; they are only not shown to meet α with margin.

## Do the parts add up?

- The F7.2.12 excess is 13.0 − 5.0 = 8.0 pp.
- Inside this design, R_23(C1-in) − R_1h(C1-out) = 9.17 − 1.96 = 7.21 pp = Δ_O + Δ_S (3.32 + 3.89). This sum is an identity of the definitions; it does not show that the two causes are independent.
- C1-in (the F7.2.12 rule at the fold size) gives 9.17 %, not 13.0 %. The remaining 3.8 pp lies between F7.2.12 and C1-in. Those two differ in fit size (5 against 2 runs), calibration shape ((5, 20) against (2, 8)) and slot draws. No line here tests that gap. About 3.8 pp lies between F7.2.12 (13.0 %) and C1-in (9.17 %) and is untested. It is within sampling noise (F7.2.12 CI [9.95, 16.24] %, C1-in CI [5.94, 13.43] %), so neither "explained" nor "unexplained" is shown.
- Δ_C is measured on Rg, not on Flow. It overlaps with the Flow parts and is not added to them. Δ_people (+0.70 pp, CI across 0): no difference shown between the Flow and Rg wrist stacks.

> **Our take:**
> - The three causes overlap, and each is supported inside these reused sets. Within this design, in-sample λ (a) and session shift (c) together move R from 9.17 % to 1.96 % (7.2 pp); the shift part alone takes the cross-fit from 1.96 % to 5.84 %. Optimism carries about 80 % of the C1-in excess over α (wide CI); that is 41 % of the F7.2.12 8.0 pp excess. The 3.8 pp gap to F7.2.12 is within sampling noise, so it is neither explained nor unexplained.
> - The within-session check matters most: no within-session failure is shown (1.96 %, upper 3.41 %). The CRC machinery does not look broken. Its in-sample use and the move across sessions appear to be what breaks it.
> - The channel line (b) is weaker evidence than its rejection suggests. It changes τ with the channels, it is on reused Rg people, and it passed only at the last Holm step (p 0.0252; it would fail at the second step, 0.025). On Rg the 28-channel decoder also loses far fewer actions (447 against 1,142), so part of Δ_C is decoder quality, not only a firewall effect.
> - "The personal fit carries the excess" should be read with the C2 caveat. The prior-only decoder commits less, and half of its λ cells are infeasible. A fair Δ_P needs λ feasibility equal on both sides.
> - None of FX1 or FX2 is a repair yet. FX1 shows the calibration set is too small for an α/2 margin. FX2 on Rg is the one row under α with margin; on Flow its point is under α but its CI is wide. A test of later-session calibration on fresh people, with more calibration slots, is the natural next card.
> - All data are reused, and F7.2.12's failure chose these questions. The rejections are evidence for mechanisms inside these sets; they are not a fresh confirmation.

## Process

- Deviations: none from the prereg and the pre-run amendments (A1 estimand, A2 C3-28 τ source, A3 FX2 shape (7, 28), A4 bootstrap and builder keys). The run used the scripts of smoke s3 (hashes equal, N3).
- Code notes before the run: N2(5) gates W on the held-out G-N; N2(6) adds the C10 lost actions, the FX2 fold keys and the C0 counts.
- The Δ_O-share row at T0 has an unstable denominator (R_23(C1-in) at T0 is close to α_T0); it is report only.
- Claims: run claim c31ddcf5 and task claim 21a97119 released after the run.
