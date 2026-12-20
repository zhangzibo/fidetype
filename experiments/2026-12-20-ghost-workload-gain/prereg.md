> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# P21-10b (card C5b): is the C5 EEG gain real? EEG-block permutation test (pre-registration)

**FROZEN 2026-12-20.** `freeze.json` holds the SHA-256 of this file. No null Δ of this card was computed before the freeze. Parent card: C5 ([prereg](../2026-12-20-ghost-workload/prereg.md), [results](../../wiki/questions/ghost-workload-results.md)). Dataset: [STEW](../../wiki/entities/stew-dataset.md). Every number is an **"internal benchmark"** until the STEW licence version is confirmed.

## 0. Status of this test (honest statement)

- This is a **new** pre-registered test. It was written **after** the C5 result was seen. The C5 result motivated it: the C5 gain CI excluded 0, but the C5 shuffled-label null was too wide to test a gain.
- **The C5 verdict (FAIL) stands.** C5b does not change, re-score or amend C5. C5b has its own verdict.
- Already known before this freeze (from C5): Δ = +0.0462 [+0.0168, +0.0781], Δ_strict = +0.0377 [+0.0159, +0.0621], the per-subject AUCs of A, A+E and A+E_strict, and the C5 null. Nothing else was computed.

## 1. Question

Is the C5 EEG gain larger than the gain from EEG features that carry **no** link to the label or to the artefact features? The artefact features A stay fixed in every null run. Only the EEG block is permuted.

## 2. Reused from C5 without change

| Item | C5 prereg section |
|---|---|
| Data, windows, preprocessing, no rejection | §2 |
| Artefact features A (14), EEG primary block (56), EEG strict block (24) | §3a, §3b, §3c |
| Primary normalisation: fit-split mean and SD only (the transductive variant is not used here) | §3d (primary) |
| Model: L2 logistic regression, λ 0.1, class-balanced; Platt on the calibration split | §4, §5 |
| Splits: 8 folds of 6 test people (seed 0); calibration 8 / fit 34 (seed 100 + k) | §5 |
| Metric: mean over the 48 people of per-person AUC; Δ = mean of [AUC_{A+E}(s) − AUC_A(s)] | §6 |

The C5 feature cache (`<bci-data>/derived/ghost-workload/features_cache.npz`) and the `WorkloadDetector` code are reused. `run.py` of C5b checks the C5 prereg SHA-256 (`954fefdf…0e4e`) and the STEW zip SHA-256 as well as its own prereg.

## 3. Permutation scheme

The unit is the **recording** (96 recordings = 48 people × hi/lo). A recording's EEG block is its 37 × D EEG feature rows (D = 56, or 24 for strict), in window order *k* = 0 … 36.

| Null | Rule | Role |
|---|---|---|
| **P (primary): class-blind recording permutation** | `default_rng(seed).permutation(96)` gives π. Recording *r* gets the EEG block of recording π(*r*), window *k* to window *k*. Applied to **all** rows (fit, calibration and test). A and labels are not changed. The full §2 pipeline is then rerun for A+E; AUC uses the true labels. | **verdict** |
| S1 (secondary): same-class swap between people | for each class separately, a permutation of the 48 people; person *s*'s EEG block of that class is replaced by person σ(*s*)'s block of the same class. | reported only |
| S2 (secondary): within-recording window shuffle | the 37 EEG rows of each recording are permuted among its own windows. | reported only |

Why P is the primary: under P the EEG block is independent of the label and of A. S1 and S2 keep the link between the EEG block and the class (a "hi" block stays with a "hi" label). So under S1 and S2 the gain is expected to remain. They test other things: S1 tests whether the gain needs the EEG of the same person; S2 tests whether it needs window-by-window pairing of EEG and artefact features. Neither can show that the gain is real.

| Item | Rule |
|---|---|
| Permutations | **999** for P; 199 each for S1 and S2. |
| Seeds | P: 1 … 999. S1: 10001 … 10199. S2: 20001 … 20199. Each seed feeds `numpy.random.default_rng(seed)`. |
| Statistic | Δ_null = mean over the 48 people of [AUC_{A+E, permuted}(s) − AUC_A(s)]. AUC_A is the C5 value (A does not change). |
| p value | p = (1 + #{Δ_null ≥ Δ_obs}) / (N + 1), with N = 999 for P. |
| Strict | the same P scheme on the strict block (seeds 1 … 999), with Δ_strict. |

## 4. Gates

| Gate | Rule | If it fails |
|---|---|---|
| G1 reproduction | Δ_obs and Δ_strict,obs recomputed by C5b equal the C5 values within 1e-9 | **INVALID** |
| G2 null sanity | mean of Δ_null under P ≤ +0.01 | **INVALID** (the permuted EEG block still adds signal: pipeline leak) |

An INVALID run is reported as INVALID. A fix needs a dated amendment before a re-run.

## 5. PASS / FAIL rules

| Check | Rule |
|---|---|
| **C5b PASS** ("the EEG gain is larger than a no-information EEG block gives") | G1 and G2 hold, **and** p ≤ 0.05 under P, **and** the C5 Δ CI lower bound > 0, **and** C5 Δ ≥ 0.02. |
| Note | the last two conditions are already met by the C5 numbers (+0.0168 > 0; +0.0462 ≥ 0.02). So the verdict depends on p under P. |
| C5b PASS (strict) | C5b PASS, and the same rules hold for Δ_strict (its own P null, p ≤ 0.05; C5 CI lower +0.0159 > 0; +0.0377 ≥ 0.02). A label only. |
| **C5b FAIL** | G1 and G2 hold, and p > 0.05 under P. Reported as "the C5 EEG gain is not larger than a no-information EEG block gives". A negative result counts as done. |

S1 and S2 are reported with their null mean, 2.5 / 97.5 percentiles and p. They do not change the verdict.

## 6. Limits (stated before the run)

- **A PASS does not show a brain source.** All C5 confounds hold (C5 prereg §1a; C5 results "Confounds"): the label is task vs rest, the forehead and temple channels carry eye and muscle activity, volume conduction spreads it to all channels, and each person has one recording per class.
- **P is not a conditional test.** It also breaks the link between EEG and A. If the EEG block only repeats information already in A, adding it changes AUC little, while a no-information block can lower AUC a little (overfitting). That can make p small without a real gain. The rule Δ ≥ 0.02 limits this risk; it does not remove it. A conditional test (permute EEG only among windows with similar A) is not done here.
- One test only: p is not corrected for S1, S2 or the strict label, because they do not decide the verdict.

## 7. Not changed after results

The scheme, N, seeds, gates and rules are fixed here. Any change needs a dated amendment before a re-run, and the first-run numbers stay in the results. `run.py` is written after the freeze. It checks the SHA-256 values above, stops on a mismatch, and writes them and its own SHA-256 into `results/aggregate.json`.
