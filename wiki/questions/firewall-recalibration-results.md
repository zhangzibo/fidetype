---
title: "Firewall λ recalibration for new sessions: results (F7.2.15)"
type: question
tags: [firewall, agent-safety, replay, emg, grabmyo, conformal, recalibration, session-shift, results, internal]
sources: [conformal-risk-control, conformal-covariate-shift]
updated: 2026-12-24
---

> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Firewall λ recalibration for new sessions: results (F7.2.15)

Pre-registered in [F7.2.15](../../experiments/2026-12-31-firewall-recalibration/prereg.md) (frozen 2026-12-24, master 2026123100, replicates 2026123101–05).
- Amendments A1–A2 and notes N0–N3 were written before the run. N4 is the run record.
- Deviations: D1 and D2 (below).

Code, run commands and outputs:
- [experiment README](../../experiments/2026-12-31-firewall-recalibration/README.md)
- [summary.json](../../experiments/2026-12-31-firewall-recalibration/results/summary.json) (SHA-256 `5a592df7…`)
- [selection.json](../../experiments/2026-12-31-firewall-recalibration/results/selection.json) (SHA-256 `2be99afc…`). It was written and hashed before any half-B slot was replayed (G-SEL).
- [operating_points.json](../../experiments/2026-12-31-firewall-recalibration/results/operating_points.json) (SHA-256 `e56b649f…`). It was hashed before any session-2 or session-3 trial was decoded (G-OP).
- [run.log](../../experiments/2026-12-31-firewall-recalibration/results/run.log) (first run, stopped before the summary, D1) and [run_1.log](../../experiments/2026-12-31-firewall-recalibration/results/run_1.log) (the rescore: exit 0, 447 s, peak RAM 1.16 GB).

Parent results: [held-out cause test](firewall-heldout-cause-results.md) (F7.2.13) and [fresh EMG people](firewall-fresh-emg-results.md) (F7.2.12).
- In F7.2.12, C10 at T1 gave 13.0 % unattended wrong commits against α = 5 %.
- F7.2.13 found that in-sample λ and the session shift both add T1 risk.
- **These two results shaped every candidate in this card.**

Data (**all reused**):
- Flow people 44–63 (wrist ring W1–W12), split by the fixed rc_half rule into half A (10 people, choice) and half B (10 people, test).
- Rg, 16 people (report rows only).
- The decoder is always the frozen F7.2.12 P_w. Only the λ calibration set changes.

The estimand is R_t = unattended wrong commits at tier t / all slots at tier t. The test slots are runs 5–7 of sessions 2–3, the same for every candidate.

## Lead: the cost row (the chosen protocol confirms every T1 call)

The protocol chosen on half A is **R2(k=1)**: a session-start block of 1 trial per class (5 trials, 25 s of signal per new session), with λ refit per session. Its λ_T1 is **infeasible in 10 of 10 cells** on half B, Rg and half A. Fewer than 19 called T1 items exist per cell, and the CRC needs about 19 or more at α 5 %. An infeasible λ confirms every T1 call. So its 0 unattended T1 wrong commits come from confirming, not from a calibrated unattended T1 mode. This is the pre-stated reading (prereg 9): "the safety comes from confirming every T1 call; the cost row is the result".

Cost row, half B (C10, K0; T1 called slots 332 for every candidate, because the decoder and the slots are the same):

| Candidate | User cost per new session | λ_T1 infeasible cells | T1 called → confirmed (C10) | T1 confirm share (C10) | Confirms per 100 slots, C10 / DS |
|---|---|---|---|---|---|
| P0 (F7.2.12 rule) | 0 | 0 / 10 | 332 → 19 | 5.7 % | 31.4 / 35.3 |
| R1 | 0 | 0 / 10 | 332 → 41 | 12.3 % | 32.3 / 35.8 |
| **R2(k=1), chosen** | 5 trials, 25 s | **10 / 10** | 332 → **332** | **100 %** | 44.5 / 45.6 |
| R3(k=1) | 5 trials, 25 s | 10 / 10 | 332 → 332 | 100 % | 44.5 / 45.6 |
| R2(k=2) | 10 trials, 50 s | 1 / 10 | 332 → 208 | 62.7 % | 39.3 / 41.4 |
| R3(k=2) | 10 trials, 50 s | 1 / 10 | 332 → 208 | 62.7 % | 39.3 / 41.4 |
| R2(k=4) | 20 trials, 100 s | 0 / 10 | 332 → 173 | 52.1 % | 37.8 / 39.9 |
| R3(k=4) | 20 trials, 100 s | 0 / 10 | 332 → 173 | 52.1 % | 37.8 / 39.9 |

Half A and Rg show the same pattern: R2(k=1) is infeasible in 10 of 10 cells, and R1 is the cheapest candidate with feasible λ in every cell (report row `cheapest_feasible_*`, added after the smoke). On half B and Rg, R3(k) equals R2(k) in every row, so the R2 λ is the larger one at both tiers. On half A, R3(k=2) and R3(k=4) differ a little from R2(k).

## Verdicts (half B, reused, R2(k=1); two cluster bootstraps, 10,000 reps; Holm at 0.05)

| Line | Part | Estimate | Upper (max of the ErrP-person and EMG-person uppers) | Line | Pass |
|---|---|---|---|---|---|
| S5_C10 | C10 T1 R | 0.00 % (0 / 595) | 0.00 % | ≤ 5 % | yes |
| S5_DS | DS T1 R | 0.00 % (0 / 595) | 0.00 % | ≤ 5 % | yes |
| H1a | tier-A no-signal leak, DS | 0 | 0.027 % (CP) | ≤ 0.1 % | yes |
| H1b | M3 ratio DS / C10 (confirms per completed task) | 0.820 = confirm ratio 1.025 × completed-task ratio C10/DS 0.80 | 1.030 | ≤ 1.10 | yes (see the H1b note) |
| H1c | lost actions (DS − D10) / active | −0.31 pp | 0.00 pp | ≤ +0.5 pp | yes |
| **H1** | IUT of the five parts | | | | p 0.00022; Holm level 0.05: **pass**, by confirming every T1 call |
| **H2** | IUT of S5_C10, S5_DS, H1a | | | | p 0.00020; Holm level 0.025: **pass**, by confirming every T1 call |

**H1b note (read this before the H1b row).** M3 is confirms per completed task. A completed task is a task with every slot good. So the ratio is (confirms DS / confirms C10) × (completed tasks C10 / completed tasks DS).
- On half B, R2(k=1), the confirm ratio is 45.6 / 44.5 confirms per 100 slots = 1.025. So 0.820 means that DS completed 1.25 times as many tasks as C10, a 5 : 4 ratio.
- (a) DS does not confirm less than C10. It confirms more. The ratio is below 1 only because DS completed more tasks.
- (b) Both arms confirm every T1 call. So H1b compares only the confirms outside T1 and a difference in completed tasks. It says nothing about recalibration.
- (c) The pass rests on a gap in completed tasks that we cannot explain yet. In F7.2.12, DS completed fewer tasks than C10 (178 against 183). The ErrP-person lower bound here is 0.51. R2(k=2) and R3(k=2) on half B give the same 5 : 4 ratio (0.843 = 1.054 × 0.80), although R2(k=2) has only 1 infeasible cell. This suggests that a few tasks in one cell drive the gap. For P0, R1 and R2(k=4) on half B, and for every Rg row, the completed-task counts are equal, so M3 equals the confirm ratio.
- The 5 : 4 counts are inferred from the stored ratios (M3 and confirms per 100 slots). The per-arm completed-task counts are not on disk. With equal completed tasks, H1b would probably still pass (confirm ratio 1.025 < 1.10), but this is not verified.
- Planned: a labelled post-results pass. It uses the same seeds and first reproduces the pinned files and the summary parts byte-equal. It then reports the per-arm confirms, completed tasks and M3, plus the per-session rows (D2). It changes no verdict.

- G-N: 595 T1 slots on half B (≥ 300). All gates pass on both runs: G-S6, G-R8 (a, b, c; C0 counts 105 / 807 at T1 and 60 / 752 at T0), G-F (fits, calibration and test layers), G-OP, G-SEL, G-I, IC1–IC4, G-NC, G-SF and G-S4. No-signal faults: 0.
- Selection (prereg 5, half A, 2,000 reps): step 3. R1 fails S5 and H1b, and R2(k=1) is the cheapest candidate with all five parts passing.
- T0 (report): C10 4.50 % [3.26, 5.69] % (25 / 555) against α_T0 10 %. P0 gives 9.19 % on the same slots.
- Readings (prereg 9, as written by the run): "the chosen protocol is supported as a deployable recalibration on held-back reused Flow people", and "the safety comes from confirming every T1 call; the cost row is the result". The second reading limits the first.

## Report rows: C10 at T1, every candidate (reused; no verdict; 2,000 reps; only R2(k=1) is selected, every other row is not selected and report only)

| Candidate | Half A R (upper) | **Half B R (upper)** | Half B DS R (upper) | Half B H1b ratio (upper) | Half B H1 parts all pass | Rg R (upper) |
|---|---|---|---|---|---|---|
| P0 | 13.98 % (26.5) | 11.76 % (17.2), 70 / 595 | 4.87 % (7.66) | 1.125 (1.162) | no | 13.79 % (19.7) |
| R1 | 10.98 % (23.3) | 9.24 % (13.5), 55 / 595 | 4.20 % (6.48) | 1.107 (1.153) | no | 12.62 % (18.2) |
| R2(k=1) | 0 (0) | 0 (0) | 0 (0) | 0.820 (1.030) | yes | 0 (0) |
| R2(k=2) | 5.16 % (14.6) | 2.18 % (4.14), 13 / 595 | 0.67 % (1.35) | 0.843 (1.063) | yes | 2.66 % (5.31) |
| R2(k=4) | 4.33 % (10.3) | 1.51 % (3.20), 9 / 595 | 1.01 % (2.37) | 1.054 (1.094) | yes | 1.99 % (4.11) |
| R3(k=1) | 0 (0) | 0 (0) | 0 (0) | 0.820 (1.030) | yes | 0 (0) |
| R3(k=2) | 4.49 % (13.5) | = R2(k=2) | = R2(k=2) | = R2(k=2) | yes | = R2(k=2) |
| R3(k=4) | 3.49 % (9.2) | = R2(k=4) | = R2(k=4) | = R2(k=4) | yes | = R2(k=4) |

Half-A and Rg uppers are in percent. Every tier-A leak upper is ≤ 0.027 %, and every H1c upper is ≤ 0 pp. The false-veto rows (report) are ≤ 4.1 %. All other rows are in `summary.json`.

## D1, D2 and the process

- **D1 (stop at summary writing).** The first run (claim ec09449d) replayed A, B and Rg with all gates true. It wrote operating_points.json and selection.json, then stopped with `privacy check failed at $.report.cost.A.P0.user_trials_per_session`.
  - The cause: the key contains "trial", which the privacy check forbids. This is the same failure mode as F7.2.14 D1.
  - No summary.json was written. The log and stdout held only gate booleans, counts, hashes and the half-A choice. No H, R, Holm or reading value was printed.
  - The fix: the key was renamed to `user_cost_items_per_session`, and the privacy check is unchanged. The summary builder moved to `rc_core.summary_doc`, and a synthetic test builds the full summary with it and checks it with the privacy check.
  - Code hashes changed only for rc_core.py, rc_score.py and run.py. The full run was repeated with the same seeds (`--rescore`). It rebuilt operating_points.json and selection.json byte-equal to the D1 pins and did not rewrite them. The R2 λ hash and every gate line are equal in both logs. The first run wrote no half-B or Rg result, so no pin exists for them. Their equality holds by construction (same code, seeds and upstream bytes), and no pin shows it.
- **D2 (report rows not produced).** Three prereg 7.4 report rows are missing: the per-session rows, the per-person λ feasibility row, and "confirms per task". The cost row gives T1 called / confirmed counts and confirms per 100 slots instead. No ruled line depends on these rows. They are not added to this run.
  - "Confirms per task" and the per-session rows go into the planned labelled post-results pass (see the H1b note).
  - The per-person λ feasibility row has low value: λ is fitted per cell, and each cell pools all people. It is not planned.
  - The R2 λ cell counts (called T1 items per cell) are not on disk; only their hash c37fdbde… is logged. So "fewer than 19 called T1 items per cell" holds by the definition of an infeasible λ.
- Claims: run claim ec09449d (first run), rescore claim 33fd167e and task claim d723909c are all released.

> **Our take:**
> - **H1 and H2 pass (Holm), by confirming every T1 call.** With 5 trials per session and λ refit per session, λ_T1 is never feasible, so T1 has no unattended mode. That is safe, and the cost is shown: 44.5 confirms per 100 slots on half B, against 31.4 for P0 and 37.8 for R2(k=4), which has feasible λ in every cell. The firewall becomes a confirm-all gate at T1. This is a valid safety fallback, not a calibrated recalibration.
> - The selection rule did what it was written to do: it took the cheapest candidate that passed all five parts on half A. The rule does not ask for a feasible λ, so it accepted an all-confirm protocol. A future rule needs a feasibility condition, or a confirm-budget line.
> - We pick R2(k=4) and R2(k=2) on half B as the informative rows. This pick is post-hoc: we made it after we saw half B. The rows are not selected and are report rows only, with no verdict. R2(k=4) has feasible λ in 10 of 10 cells and C10 T1 R of 1.51 % (upper 3.20 %). It confirms 52 % of T1 calls, and it costs 20 trials (100 s) per session. R2(k=2) has 1 infeasible cell and an upper of 4.14 %. On Rg, R2(k=4) has an upper of 4.11 %. These rows suggest that a session-start block of about 4 trials per class can give an unattended T1 mode under α. They are not a confirmed result. Half A did not show this (R2(k=4) upper 10.3 %), so the two halves disagree. R2(k=2) disagrees in the same way (half-A upper 14.6 % against half-B upper 4.14 %). Half A is worse than half B for every candidate (P0 13.98 % against 11.76 %), so part of the disagreement comes from the people in each half.
> - R1 (cross-fit inside session 1, zero user cost) does not repair G-S5 on new sessions: 9.24 % on half B. This agrees with F7.2.13: the session shift, not only in-sample optimism, carries the excess.
> - P0 on the per-session half-B slots gives 11.76 % (upper 17.2 %). The F7.2.12 failure is seen again on the held-back people.
> - All data are reused, and F7.2.12 and F7.2.13 chose the design. A fresh-people test of R2(k=4), chosen before the run and with a feasibility condition, is the natural next card.
