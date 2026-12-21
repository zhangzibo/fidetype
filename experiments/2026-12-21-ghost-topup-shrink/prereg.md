> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Card G1.1.4: shrink the top-up map toward the session-1 map (pre-registration)

**FROZEN 2026-12-20** (folder date 2026-12-21 is the planned run day). `freeze.json` holds the SHA-256 of this file and of the C2, C2b and G1.1.2 preregs. This file was written before any blended or shrunk map was fitted and before any new number on the scoring set was computed. Roadmap task: [G1.1.4](../../wiki/questions/ghost-science-roadmap.md#g11-session-top-up-design). Parent: [G1.1.2 top-up curve prereg](../2026-12-21-ghost-topup-curve/prereg.md) (SHA-256 `93150206…7f33`) and its [results](../../wiki/questions/ghost-topup-curve-results.md). Dataset: [BNCI 013-2015](../../wiki/entities/bnci-013-2015-errp-dataset.md), **CC BY-NC-ND 4.0: every number from this card is an "internal benchmark"**. No weights are committed. Data and per-trial outputs stay in `<bci-data>/derived/2026-12-21-ghost-topup-shrink/`.

## 0. Motivation and exposure (honest statement)

| Item | Statement |
|---|---|
| Why this card exists | In G1.1.3, the session-1 Platt map M0 is overconfident on the later session-2 trials (G_0.3 = +0.177). Every fitted top-up map flips to underconfident, even the forced fit on 5 % (G_0.3 −0.103 to −0.126). So the truth seems to lie between the two maps. A blend of the two maps can test this. |
| Earlier verdicts | **C2, C2b and G1.1.3 stand.** This card changes none of their numbers, rules or results. |
| Not a fresh test | The scoring set R is the G1.1.2 R (§2 there). We saw the G1.1.3 results on R: M0 and the top-up maps U_f, F_f and L_f, with their G_0.3, HCE and reliability bins. A blend in logit space lies between its two ends, so a middle weight is likely to reduce \|G_0.3\|. **This card cannot show that a blend works on fresh data.** It can show whether a weight that is fixed in advance meets all the rules at the same time (target, no overshoot, no residual overconfidence), and how sensitive the result is to the weight. |
| Looked at before the freeze | Nothing new. The label counts are those of G1.1.2 §2a. No map in this card was fitted, and no metric was computed. |

## 1. Question

Per person, the classifier and τ are fixed (G1.1.2 §2). Does a fixed blend of the session-1 map M0 and the session-2 top-up map stop the overshoot, while it keeps the calibration gain of the top-up?

## 2. What stays the same as G1.1.2

| Item | Rule |
|---|---|
| Data, epochs, classifier, τ, time order | G1.1.2 prereg §2 (C2 classifier, session 1 runs 1–8; τ from session 1). |
| Scoring set R | G1.1.2 prereg §2: per person, session-2 positions ⌈0.40 · n₂⌉ … n₂ − 1. 1,995 trials, 404 errors (G1.1.2 §2a). |
| Top-up sets T_f | G1.1.2 prereg §2: the first ⌈f · n₂⌉ session-2 trials. **Primary f = 20 %.** Secondary f = 10 % and 40 %. (5 % is not run: no person meets the minimum there.) |
| Top-up map U_f | G1.1.2 prereg §3: `platt_fit` (L2 1e-3) on the scores of T_f, parameters (a_T, c_T). |
| Session-1 map M0 | C2 Platt map from the session-1 calibration split, parameters (a_0, c_0). |
| Minimum-error rule | G1.1.2 prereg §3a: T_f is usable only with ≥ 10 errors and ≥ 10 correct trials; no extension; otherwise the person falls back to M0. From G1.1.2 §2a: at 10 % persons 2, 5, 6 fit; at 20 % and 40 % all 6 fit. Exception: the pooling arm P (§3), see there. |
| Abstain band δ | C2 rule, recomputed on T_f with each map's own p on T_f. Fallback: M0 δ. |
| Metrics | G1.1.2 prereg §4: ECE, HCE, \|H\|, Brier, AUC, G_0.3, G_H, reliability bins, balanced accuracy, abstain rate. |
| Bootstrap | G1.1.2 prereg §4a: paired, within each person, over R; 2,000 reps, `default_rng(0)`, 95 % percentile CI; the same indices for every map. |

## 3. Maps

| Id | Role | Map |
|---|---|---|
| **W_0.50 at 20 %** | **PRIMARY** | convex blend of the Platt parameters: a = w · a_T + (1 − w) · a_0, c = w · c_T + (1 − w) · c_0, with **w = 0.50**; p = σ(a · s + c) |
| W_w, w ∈ {0.25, 0.50, 0.75} | secondary grid (all sizes) | the same blend form |
| W_0 = M0, W_1 = U_f | anchors | w = 0 is M0; w = 1 is the G1.1.3 top-up map |
| P_n0, n0 ∈ {50, 100, 200} | secondary: pooling prior | Platt fitted on T_f plus the session-1 calibration split, where the calibration split counts as **n0 pseudo-trials** in all (each calibration trial has weight n0 / n_cal; each top-up trial has weight 1). Loss: the weighted mean of the logistic loss (weights normalised to sum 1), + 0.5 · 1e-3 · a² (same L2 as `platt_fit`); L-BFGS-B from zero, `maxiter` 1000. |
| CV | secondary: weight from the top-up alone | w chosen from {0, 0.25, 0.50, 0.75, 1} by inner cross-validation on T_f only (§3b); then the blend of M0 and the full U_f with that w |

Because the blend is linear in (a, c), it is also a blend in logit space: logit p = w · logit p_T + (1 − w) · logit p_0.

### 3a. Why w = 0.50 is primary (a-priori reasons)

1. It is the one weight that gives no preference to either map. We have one overconfident map and one underconfident map, and no model of how the score separation changes over the session.
2. A fixed weight is simple to ship and to audit. It needs no extra fitting and no extra labels.
3. We do not pick the primary after the run. If another weight or arm does better, that is a finding for a new card, not a new primary.

The exposure in §0 applies: we know the two ends, so w = 0.50 is not a blind choice.

**Pooling arm P.** The shrinkage strength is fixed in trial units. A short top-up then moves the map less than a long one. n0 = 100 is about the size of T_0.20 (108–115 trials), so it is close to w = 0.50 at 20 %. The pooling prior is itself the guard against a small top-up. So P **does not use the minimum-error rule**: it needs only ≥ 1 error and ≥ 1 correct trial in T_f (all T_f meet this, G1.1.2 §2a).

### 3b. Inner cross-validation (arm CV)

- Only if T_f is usable (§2 minimum-error rule); otherwise M0.
- Split T_f in time order into 5 contiguous blocks of near-equal size (`numpy.array_split`).
- For each held-out block: fit `platt_fit` on the other 4 blocks (skip the block if those 4 have no error or no correct trial). For each w in the grid, blend with M0 and compute the logistic loss (log loss) on the held-out block.
- Sum the log loss over the blocks that were not skipped. Pick the w with the smallest sum. Tie: the smaller w.
- Report the chosen w per person and size.

## 4. Rules

### 4a. Integrity rules (fail = stop and report a bug, not a FAIL verdict)

| Id | Rule |
|---|---|
| I0 | `freeze.json` matches this file and the C2, C2b and G1.1.2 preregs (SHA-256 over the working-tree bytes). |
| I1 | M0 on R equals the C2 per-trial p restricted to R (G1.1.2 prereg I1): max \|Δp\| ≤ 1e-9. |
| I2 | W_1 at each size equals the G1.1.3 U_f per-trial p (`U_10__p`, `U_20__p`, `U_40__p` in `<bci-data>/derived/2026-12-21-ghost-topup-curve/per_trial_predictions.npz`): max \|Δp\| ≤ 1e-9. W_0 equals M0 exactly. |
| I3 | The trial and error counts of T_f and R equal G1.1.2 §2a. |

### 4b. Per-map lines (every map and size, on R)

| Line | Rule |
|---|---|
| Beats M0 | P1–P4 of G1.1.2 prereg §5b: ΔHCE (map − M0) upper CI < 0; ΔECE point ≤ +0.010; ΔBrier point ≤ +0.002; \|H\| ≥ 60. |
| Target | HCE point ≤ 0.10 and HCE upper CI ≤ 0.15, plus P2–P4 (G1.1.2 §5b S_target rule). |
| Overshoot flag | G_0.3 point ≤ −0.05 and G_0.3 upper CI < 0 (G1.1.2 §5b). |
| Overconfidence flag (new) | G_0.3 point ≥ +0.05 and G_0.3 lower CI > 0. This stops a map that is simply M0 again from counting as clean. |
| **Clean** | beats M0 **and** target **and** no overshoot flag **and** no overconfidence flag. |
| Against U_f (reported) | Δ\|G_0.3\| = \|G_0.3\|(map) − \|G_0.3\|(U_f), paired bootstrap CI; ΔHCE (map − U_f) with CI. |

### 4c. Verdict

**G1.1.4 PASS** only if the **primary map W_0.50 at 20 %** is **clean**. Otherwise **G1.1.4 FAIL**. A FAIL is a complete, valid result. All secondary lines (grid, sizes 10 % and 40 %, P, CV) are reported with their own lines. They do not change the verdict.

Headline outputs: the clean status of each map and size; per arm, the smallest clean size; the range of w in the grid that is clean at 20 % (a sensitivity check). No correction for the number of maps.

Pre-stated reading (an expectation, not a rule):

| Result | Reading |
|---|---|
| PASS, and the grid is clean over a range of w | a fixed half-way blend is a robust default for a top-up. Next: test it on P300 (G1.1.5) and in the update gate (G1.2). |
| PASS only at w = 0.50 | the result is weight-sensitive. A fixed weight is risky. |
| FAIL because HCE misses the target | blending removes the overshoot but gives back too much of the gain. |
| P or CV clean where W is not | a data-dependent strength is needed. |

## 5. What ships

Nothing ships from this card. `src/fidetype/ghost/detectors/errp.py` does not change. The data is NC-ND, so a shipped top-up rule needs a licence-clean multi-session test first ([inventory](../../wiki/questions/ghost-multisession-inventory.md)).

## 6. Outputs

| Output | Place |
|---|---|
| `run.py` | this folder; written after the freeze; its SHA-256 goes into `results/summary.json` |
| `results/summary.json`, `results/run.log` | this folder; aggregate numbers only |
| per-trial p, map parameters, chosen CV weights, fallbacks | `<bci-data>/derived/2026-12-21-ghost-topup-shrink/` (outside the repo) |
| results page | `wiki/questions/ghost-topup-shrink-results.md` |

## 7. Not changed after results

The blend form, the primary weight and size, the grid, the pooling strengths and loss, the CV rule, the minimum-error rule and its exception for P, the metrics, the bootstrap, the integrity rules, the flags and the verdict rule are fixed here. Any change needs a dated amendment in `freeze.json` before a re-run, and the first-run numbers stay in the results.
