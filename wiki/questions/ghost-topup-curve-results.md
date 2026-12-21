---
title: Ghost ErrP top-up size curve (G1.1.3, internal benchmark)
type: question
tags: [ghost-layer, errp, error-detection, eeg, calibration, session-shift, top-up, internal-benchmark]
sources: []
updated: 2026-12-20
---

> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Ghost ErrP top-up size curve (G1.1.3)

> **Internal benchmark.** All numbers on this page come from [BNCI 013-2015](../entities/bnci-013-2015-errp-dataset.md) (CC BY-NC-ND 4.0, non-commercial, no derivatives). They must not back a shipped model or a commercial claim. No weights are saved or committed. Per-trial outputs and map parameters stay in `<bci-data>/derived/2026-12-21-ghost-topup-curve/`.

**Verdict: G1.1.3 PASS.** A top-up of 10 % of the new session is the smallest size that beats the session-1 map (S_min = 10 %) (3 of 6 people fitted; the others kept M0). The HCE target (≤ 0.10, upper CI ≤ 0.15) is first met at 40 % (S_target = 40 %). **No size gives calibration without overshoot (S_clean = none).** From 20 % up, the map becomes underconfident above p ≈ 0.3. Going from 20 % to 40 % changes almost nothing.

| Item | Where |
|---|---|
| Question | how much labelled new-session data the ErrP Platt map needs, and whether a larger top-up removes the C2b M4 overshoot ([C2b results](ghost-errp-recal-results.md#m4-same-person-short-top-up-from-the-new-session)). The C2 and C2b verdicts stand. |
| Pre-registration | [prereg.md](../../experiments/2026-12-21-ghost-topup-curve/prereg.md), SHA-256 `93150206…7f33` in [freeze.json](../../experiments/2026-12-21-ghost-topup-curve/freeze.json). It was committed (`cef770fd`) before run.py existed. |
| Run script and numbers | [run.py](../../experiments/2026-12-21-ghost-topup-curve/run.py) (SHA-256 `5a469d93…af60`), [results/summary.json](../../experiments/2026-12-21-ghost-topup-curve/results/summary.json), [results/run.log](../../experiments/2026-12-21-ghost-topup-curve/results/run.log). Runtime 26 s on the CPU. |
| Integrity checks | I0: the three freeze hashes match (working-tree bytes). I1: M0 reproduces the C2 per-trial p on R (max \|Δp\| = 0). I2: B reproduces the C2b beta per-trial p (max \|Δp\| = 0). I3: the 20 % map equals the C2b M4 map (max \|Δ\| = 0). I4: all label counts match the prereg. |
| Code change | none (prereg §6). |

## Design in one table

| Item | Rule |
|---|---|
| Classifier | C2, unchanged: fitted per person on session 1 runs 1–8. |
| Map | Platt, refitted on the top-up only. τ stays as in C2. |
| Top-up U_f | the first f = 5, 10, 20, 40 % of session 2, in time order. |
| Minimum | ≥ 10 errors and ≥ 10 correct trials, else fall back to M0. |
| Scoring set R | the last 60 % of session 2, the same for every map: 1,995 trials, 404 errors. |
| Baselines | M0 = C2 Platt (session 1). B = C2b beta (session 1; the shipped default). |
| Secondary arms | F_f = the same top-up with no minimum. L_f = the same size, but taken just before R (recency). |
| Statistics | paired bootstrap within each person over R, 2,000 reps, seed 0, 95 % CI. |

## The curve (primary arm U, scored on R)

HCE = calibration error for trials with p ≥ 0.5 under the scored map. G_0.3 = mean p − observed error rate for trials with p ≥ 0.3. A negative G_0.3 means underconfident. Δ = map − M0. Overshoot flag: G_0.3 ≤ −0.05 with upper CI < 0.

| Map | People fitted | ECE | HCE [CI] | \|H\| | Brier | G_0.3 [CI] | ΔHCE vs M0 [CI] | Beats M0 | Beats B | Target | Overshoot |
|---|---|---|---|---|---|---|---|---|---|---|---|
| M0 (no top-up) | — | 0.054 | 0.252 [0.203, 0.302] | 351 | 0.1350 | +0.177 [+0.138, +0.219] | — | — | — | no | no |
| B (C2b beta) | — | 0.052 | 0.240 [0.191, 0.291] | 338 | 0.1330 | +0.166 [+0.125, +0.207] | −0.012 [−0.022, +0.000] | — | — | no | no |
| U 5 % | 0 of 6 (= M0) | 0.054 | 0.252 [0.203, 0.302] | 351 | 0.1350 | +0.177 | 0.000 [0.000, 0.000] | no (P1) | no | no | no |
| **U 10 %** | 3 of 6 | 0.044 | 0.210 [0.154, 0.268] | 251 | 0.1292 | +0.106 [+0.062, +0.152] | −0.042 [−0.075, −0.008] | **yes** | no | no | no |
| U 20 % | 6 of 6 | 0.033 | 0.083 [0.052, 0.154] | 141 | 0.1183 | −0.115 [−0.169, −0.063] | −0.168 [−0.233, −0.067] | yes | yes | no (upper CI 0.154) | **yes** |
| U 40 % | 6 of 6 | 0.028 | 0.077 [0.049, 0.149] | 145 | 0.1146 | −0.106 [−0.158, −0.057] | −0.174 [−0.232, −0.073] | yes | yes | **yes** | **yes** |

AUC is 0.831 for every map (Platt keeps the order). Balanced accuracy at τ stays 0.735–0.751. The abstain rate goes from 26.6 % (M0) to 19.6 % (U 20 %) and 20.5 % (U 40 %).

| Headline (prereg §5b) | Result |
|---|---|
| **S_min** (smallest size that beats M0) | **10 %** |
| **S_target** (HCE ≤ 0.10, upper CI ≤ 0.15, P2–P4) | **40 %** |
| **S_clean** (S_target and no overshoot) | **none** |
| **Card verdict** | **PASS** (S_min exists) |

Step from one size to the next (ΔHCE, 95 % CI): 5 → 10 %: −0.042 [−0.075, −0.008]; 10 → 20 %: −0.127 [−0.197, −0.019]; **20 → 40 %: −0.006 [−0.051, +0.057]**.

> **Our take:** the 10 % pass is weak. Only 3 of 6 people had 10 errors in their first 55–58 trials. The other 3 kept the M0 map. So "10 % is enough" holds only for a person who makes enough errors early. The gain from 10 to 20 % is large. Above 20 %, more data does not help. That suggests a fixed amount of top-up (about 110 trials, 16–28 errors) is enough for the shift part, and the remaining error is not about data size.

## Overshoot

From 20 % up, the map is underconfident above p ≈ 0.3. This repeats the C2b M4 overshoot on a later part of the session. Each cell: n / mean p / observed error rate.

| Bin | M0 | U 10 % | U 20 % | U 40 % |
|---|---|---|---|---|
| 0.3–0.4 | 100 / 0.351 / 0.310 | 100 / 0.350 / 0.410 | 75 / 0.343 / 0.493 | 101 / 0.340 / 0.455 |
| 0.4–0.5 | 90 / 0.451 / 0.411 | 71 / 0.449 / 0.479 | 54 / 0.443 / 0.593 | 65 / 0.444 / 0.600 |
| 0.5–0.6 | 67 / 0.548 / 0.343 | 47 / 0.545 / 0.383 | 47 / 0.543 / 0.638 | 39 / 0.552 / 0.692 |
| 0.6–0.7 | 62 / 0.650 / 0.339 | 40 / 0.650 / 0.325 | 28 / 0.647 / 0.679 | 30 / 0.640 / 0.667 |
| 0.7–0.8 | 60 / 0.750 / 0.483 | 39 / 0.747 / 0.564 | 23 / 0.742 / 0.870 | 26 / 0.755 / 0.769 |
| 0.8–0.9 | 55 / 0.859 / 0.545 | 41 / 0.855 / 0.561 | 18 / 0.843 / 1.000 | 27 / 0.842 / 0.963 |
| 0.9–1.0 | 107 / 0.963 / 0.757 | 84 / 0.963 / 0.810 | 25 / 0.934 / 0.960 | 23 / 0.945 / 1.000 |

- M0 is overconfident (G_0.3 = +0.177). U 10 % is still overconfident (+0.106). U 20 % and U 40 % flip to underconfident (−0.115, −0.106). In U the flip appears between 10 and 20 %, but only because 3 of 6 people fall back to M0 at 10 %. Every fitted top-up flips, even at 5 % (F arm: F 5 % −0.103, F 10 % −0.126).
- The forced-fit arm shows the same flip at every size: F 5 % (−0.103), F 10 % (−0.126). Even 27–29 trials with 2–7 errors are enough to flip the sign.

> **Our take:** the top-up map does not just fix a lack of data. It overcorrects. One possible cause: the early part of session 2 has a worse score separation than the later part, so a map fitted there is too flat for later trials. A shrinkage between the session-1 map and the top-up map (G1.1.4) can test this directly. Its weight must sit between "M0" (overconfident) and "top-up" (underconfident).

## Recency arm (L_f, reported only)

L_f has the same size as U_f, but it is the block of trials just before R.

| Size | U: HCE / G_0.3 | L: HCE / G_0.3 | L people fitted |
|---|---|---|---|
| 5 % | 0.252 / +0.177 (= M0) | 0.252 / +0.177 (= M0) | 0 of 6 |
| 10 % | 0.210 / +0.106 | 0.167 / +0.106 | 4 of 6 |
| 20 % | 0.083 / −0.115 | **0.071 / −0.061** | 6 of 6 |
| 40 % | 0.077 / −0.106 | 0.077 / −0.106 (same set) | 6 of 6 |

L 20 % has the lowest ECE of all maps (0.021) and the smallest overshoot among the fitted 20–40 % maps. It still has the overshoot flag (G_0.3 −0.061 ≤ −0.05, CI [−0.110, −0.013]). It meets the HCE target at 20 % (S_target for arm L = 20 %). The prereg did not fix a paired test of L against U, so we give the point values only.

> **Our take:** recent data helps a little, so drift inside session 2 may be real (point values only, no paired test). A rolling top-up (recent trials only) is a candidate for G1.1.4 or G1.2. It does not remove the overshoot by itself.

## Comparison to C2b beta (B)

B (the shipped default, fitted on session 1) is only slightly better than M0 on R (ΔHCE −0.012, CI up to +0.000). Every fitted top-up of 20 % or more beats B on HCE (for example U 20 %: −0.157 [−0.222, −0.054]). U 10 % does not beat B (−0.030 [−0.065, +0.006]).

## Limits

- **Licence:** CC BY-NC-ND 4.0. Every number here is an internal benchmark. It cannot back a shipped default.
- **6 people**, one dataset, one task (watching a cursor). The 10 % point rests on 3 people.
- **Not a fresh test.** R is a subset of the C2 test split and of the C2b M4 scoring set. We saw those results before the prereg. The 20 % pass was expected.
- The size and the position of the top-up change together in the primary arm. The recency arm separates them only in part, with no pre-registered paired test.
- No correction for the number of sizes.
- The 20 % target miss is narrow (HCE upper CI 0.154 against the limit 0.15).
- A top-up costs the person labelled trials (54–230 here).

## Next

- G1.1.4: shrinkage between the session-1 map and the top-up map, with fixed weights, to stop the overshoot.
- G1.1.6: a label-free shift fix (score mean and spread matching).
- A licence-clean ErrP set with 2 or more sessions (see the [multi-session inventory](ghost-multisession-inventory.md)).

Fresh test on new data: [Iwane 2023 fresh test (G1.1.11)](ghost-iwane-fresh-results.md). The overshoot does not replicate there.

Related: [Top-up shrinkage (G1.1.4)](ghost-topup-shrink-results.md) · [Iwane fresh test (G1.1.11)](ghost-iwane-fresh-results.md) · [C2b ErrP recalibration](ghost-errp-recal-results.md) · [Ghost ErrP results (C2)](ghost-errp-results.md) · [ghost science roadmap](ghost-science-roadmap.md) · [BNCI 013-2015](../entities/bnci-013-2015-errp-dataset.md)
