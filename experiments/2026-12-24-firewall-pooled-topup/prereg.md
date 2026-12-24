> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Cards F5.4.4 + F5.4.5 + F5.4.6: pooled ErrP detector with a personal top-up, calibration, conformal check and stronger nulls (pre-registration)

**FROZEN 2026-12-23** (folder date 2026-12-24 is the planned run day). `freeze.json` holds the SHA-256 of this file, of the parent F5.4.2 prereg, `run.py`, `label_counts.py`, `freeze.json` and `results/summary.json` (seen), of the G1.1.10 prereg and `run.py`, of the G6.2.2 conformal prereg, of `src/fidetype/ghost/detectors/errp.py` and `src/fidetype/trust/conformal.py`, and of the parent per-trial score files on disk (hash only, not opened for this prereg). This file was written before any top-up map was fitted on a pooled score, before any pooled-score metric was computed on the split blocks of §2, before any conformal cutoff was computed on a pooled score and before any label-free baseline was fitted on training people only. Roadmap tasks: [F5.4.4, F5.4.5, F5.4.6](../../wiki/questions/firewall-science-roadmap.md#f54-pooled-cross-person-detector). Parent: [F5.4.2 prereg](../2026-12-23-firewall-pooled-errp/prereg.md) ([F5.4.3 results](../../wiki/questions/firewall-pooled-errp-results.md)). Map recipes: [G1.1.10 / G1.1.11 prereg](../2026-12-21-ghost-iwane-fresh/prereg.md) ([results](../../wiki/questions/ghost-iwane-fresh-results.md)). Conformal rule: [G6.2.2 prereg](../2026-12-21-ghost-conformal/prereg.md). Datasets (both **CC BY 4.0**): [Iwane 2023](../../wiki/entities/iwane-2023-errp-multisession.md), Zenodo 6415455; [Kueper 2024 orthosis](../../wiki/entities/kueper-2024-orthosis-errp.md), Zenodo 8345429. No weights are saved. Derived outputs go only to `<bci-data>/derived/2026-12-24-firewall-pooled-topup/`.

This is phase 1 (prereg + freeze). Phase 2 writes `run.py` after the freeze and runs it.

## 0. Motivation and exposure (dated statement, 2026-12-23)

| Item | Statement |
|---|---|
| Why this card exists | F5.4.3: the pooled leave-one-person-out detector ranks errors for new people (Iwane S2 0.887, Kueper 0.818), but its Platt map fails the calibration rule (HCE upper CI 0.163 / 0.188 > 0.15). The firewall needs a probability it can use. This card asks if a short personal top-up fixes the map, and if a conformal guard keeps its coverage per person. The post-hoc review of F5.4.3 showed that the one-seed shuffled null is weak for a pooled model. This card adds several seeds and a label-free baseline (F5.4.6). |
| Earlier verdicts | F5.4.2 / F5.4.3, G1.1.10 / G1.1.11 and G6.2.2 stand. This card changes none of their numbers or rules. |
| Already seen: F5.4.3 (2026-12-23) | Everything in the parent `summary.json` (hash in `freeze.json`): per-arm AUC, nulls (N1 seed 1 only), M0 and B calibration on **all** test trials, reliability bins (arm A underconfident by +0.05 to +0.10 in bins 0.5–0.9; arm K overconfident in bins 0.5–0.7), cross-display arms, per-person AUC. |
| Already seen: F5.4.3 post-hoc review (2026-12-23, not pre-registered) | Arm A only, all S2 trials: N1 with 8 shuffle seeds 0.42–0.72 (mean 0.59, SD 0.12; seed values are not recorded in the repo); fold weight cosines 0.88–0.94; label-free per-person AUC: epoch variance 0.764, Cz peak-to-peak 0.749, grand-average projection about 0.81 (template from the fit trials of **all 16** people, so the test person was in it). Supervision margin about 0.08. |
| Already seen: within-person maps | G1.1.11 on the personal detector, S2 R: M0 ECE 0.031 / HCE 0.056; U20 0.015 / 0.027; W 0.75 0.017 / 0.032; P 100 0.029 / 0.057. G6.2.2 (personal M0, S2 R → S3 R, α 0.10): mean coverage 91.71 %, 11 / 16 people ≥ 90 %, error-class coverage 76.59 %. |
| Not seen | Any pooled-score metric on the blocks T, G or R of §2 (R is a subset of the parent test set, so M0 on R is **not** a fresh test; the top-up arms are fresh). Any top-up map on a pooled score. Any conformal cutoff on a pooled score. Any N1 seed on R. Any label-free baseline with a template from training people only. Any Kueper number split by set. The detector top-up arm DT20. The parent per-trial files `per_trial_A.npz` and `per_trial_K.npz` were not opened for this prereg; only their hashes were taken. |
| Choices made with that knowledge | The label-free margin 0.05 (§6d) was fixed after the post-hoc margin of about 0.08 was seen. It equals the parent gap-class limit. The map recipes, the minimum-error rule and α = 0.10 are copied from G1.1.11 and G6.2.2 without change. The number of shuffle seeds (10) is fixed here. |

## 1. Questions

- **Q1 (F5.4.4, primary, Iwane).** The pooled detector of F5.4.3 plus a Platt top-up on the earliest 20 % of the test person's S2 (U20): does it pass the calibration rule (ECE ≤ 0.05, HCE ≤ 0.10, HCE upper CI ≤ 0.15) on the last 60 % of S2, and does it keep the AUC?
- **Q2 (F5.4.4, secondary).** The same for the blended maps W 0.75 and P 100 (G1.1.4 forms).
- **Q3 (F5.4.5).** Does split-conformal coverage at α = 0.10 hold **per person**: (a) with a cutoff from training people only (day one), (b) with a cutoff from a personal block after the top-up?
- **Q4 (F5.4.6).** Is the pooled detector above (a) the shuffled-label null over 10 fixed seeds and (b) a label-free baseline by a fixed margin?
- **Q5 (second display, Kueper).** Q1–Q4 on Kueper, with the top-up on the person's earliest 2 sets.
- **Reported only.** DT20: the detector itself refitted with the test person's T trials added (the F5.4.4 roadmap line refers to G1.3.3).

A negative result is a complete result.

## 2. Data and splits

Everything not listed here is the parent F5.4.2 §2–§3: people, sessions, sets, labels, markers, units, channels, references (Kueper FCz rule), windows (Iwane 0–0.70 s, Kueper 0–0.50 s), preprocessing, epoch validity (amendment A5), and the parent caches. S3, the Kueper extra sets and every cross-display arm are not used.

**Pooled detector.** Exactly the parent arms A (Iwane) and K (Kueper): fold for test person p = `ErrPDetector` (`xdawn-ts`, parent §3) fitted on the fit epochs of all other people of the same set, Platt map **M0** on their cal epochs. No data of the test person enters the detector or M0.

**Test-person blocks.** Trials of the test person in time order: Iwane S2 by (run, trial); Kueper by (set ordinal, marker order), set ordinal = rank of the numeric set N among the 10 main sets. With n trials: **T** = positions 0 … ⌈0.20 · n⌉ − 1, **G** = ⌈0.20 · n⌉ … ⌈0.40 · n⌉ − 1, **R** = ⌈0.40 · n⌉ … n − 1. For Iwane this is the G1.1.11 rule (T and R are the same sets as there; G was never used). For Kueper (n = 300) T = sets 1–2, G = sets 3–4, R = sets 5–10.

| Block | Iwane S2, per person | Iwane, all 16 | Kueper, per person | Kueper, all 8 |
|---|---|---|---|---|
| T (top-up) | 80 trials, 17–28 errors | 1,280 (376) | 60 (12) | 480 (96) |
| G (personal conformal calibration) | 80, 18–29 errors | 1,280 (379) | 60 (12) | 480 (96) |
| R (scoring) | 240, 61–89 errors | 3,840 (1,160) | 180 (36) | 1,440 (288) |

Counts are from labels only (G1.1.11 §2b table, the parent `label_counts.txt`, and 6 errors + 24 correct per Kueper set). They are before epoch drops. No T or G trial is ever in R.

## 3. Arms

### 3a. Maps (F5.4.4), per test person, all scored on R

| Id | Role | Map on the pooled score s |
|---|---|---|
| **M0** | baseline (not fresh) | parent M0: `platt_fit` (L2 1e-3) on the training people's cal scores |
| **U20** | Q1 primary | `platt_fit` refitted on the test person's T scores, minimum-error rule (§3c) |
| **W0.75** | Q2 | (a, c) = 0.75 · U20 + 0.25 · M0 (G1.1.4 §3 blend) |
| **P100** | Q2 | pooling prior, n0 = 100 (G1.1.4 §3, exact loss and optimizer): T trials weight 1 each, the training people's pooled cal trials count as 100 pseudo-trials in all (each weight 100 / n_cal); needs ≥ 1 error and ≥ 1 correct trial in T |
| B | reported | parent beta map (`c2b.fit_beta` on the training cal scores) |

### 3b. Conformal guard (F5.4.5), per test person, scored on R

`SplitConformal` (`src/fidetype/trust/conformal.py`), α = **0.10**, score `lac`, mode `conditional`, vector (1 − p, p), true index y, as G6.2.2: cutoff = one-based rank ⌈(n + 1) · 0.90⌉ of the n calibration scores 1 − vector[y] (infinity if above n); include label j if 1 − vector[j] ≤ cutoff + 1e-12. One cutoff per arm and test person, frozen before R is scored. No adaptive update.

| Id | Role | Map | Calibration set for the cutoff |
|---|---|---|---|
| **CF-pool** | Q3a (day one) | M0 | the training people's pooled cal trials (scored by the same fold detector and M0) |
| **CF-own** | Q3b | U20 | the test person's **G** block (80 Iwane / 60 Kueper trials) |

A set covers if it holds the true label. Empty set = miss. Both labels = covers, abstains. A kept answer = a singleton with native abstain false. Native abstain: the C2 band rule on the map's own fit set (training cal for M0; T for U20), as G1.1.11 §4a.

### 3c. Minimum-error rule

As G1.1.11 §4a: T is usable for U20 (and so W0.75 and CF-own) only with ≥ 10 errors and ≥ 10 correct trials; otherwise U20 = M0 for that person and CF-own uses M0. Known now (§2): no Iwane person and no Kueper person falls back. A fallback in the run means a counting bug (§6a I4).

### 3d. Nulls and baselines (F5.4.6), on R and reported on all test trials

| Id | Rule |
|---|---|
| **N1×10** | labels shuffled within each training person (fit + cal together), the parent A3 rule, for each seed in **1, 2, …, 10** (`numpy.random.default_rng(seed)`, permutations in person order); the same pipeline and folds; test with true labels. Seed 1 is the parent N1. |
| **LF-var** | per epoch: mean over the 8 recipe channels of the channel variance of the preprocessed epoch (after detrend, 10 Hz low-pass, decimation). No parameter; no label. |
| **LF-ga** | per fold: template = mean of the preprocessed fit + cal epochs of the **training people only**, all trials, no label (channels × samples). Score = inner product of the flattened epoch with the flattened template. |
| LF-p2p | reported: Cz peak-to-peak of the preprocessed epoch. No parameter. |

The label-free scores have a fixed sign: a larger score means "error". AUC of a label-free score uses the per-person AUC; its group value is **oriented**: LF AUC = max(mean AUC, 1 − mean AUC), with the same flip in every bootstrap draw. This is conservative: it can only raise the baseline.

### 3e. Detector top-up DT20 (reported only)

Per fold: the same pipeline fitted on the training people's fit epochs plus the test person's T epochs (concatenated, weight 1 each), Platt M0 form on the training people's cal epochs. Per-person AUC on R; paired Δ against the pooled detector. No pass rule.

## 4. Metrics and bootstrap

| Item | Rule |
|---|---|
| AUC | per person on R; group value = mean of per-person AUC. |
| Calibration | on R, pooled over test people: ECE (10 equal-width bins, C2 `ece()` binning), HCE (bins 5–9 under the scored map), \|H\|, Brier, G_0.3, reliability bins, abstain rate, balanced accuracy at τ. |
| Paired differences | ΔECE, ΔHCE, ΔBrier (map − M0) and ΔAUC (DT20 − pooled; detector − LF; detector − N1 seed). |
| Conformal | per person: coverage, empty, both, singleton, wrong singleton, native abstain, kept, wrong kept (each over all R events); singleton risk and kept risk (over their own counts); the same per true class. Group: equal-person means, pooled rates, number of people with coverage ≥ 0.90. Check: misses = empty + wrong singletons. |
| CI | **person-level bootstrap**: one draw matrix per person set from `numpy.random.default_rng(0)`, shape (2,000, n_people) (16 Iwane, 8 Kueper), shared by every arm, null, baseline and difference (parent A4). AUC and conformal CI = percentile CI of the mean of the drawn per-person values; calibration metrics pool the trials of the drawn people. 95 % percentile CI. Draws with an undefined metric are dropped for that metric and counted. |

## 5. Not run

Any top-up size other than 20 %; a beta or isotonic top-up; CV weights; Mondrian (class-conditional) conformal; any α other than 0.10; adaptive conformal; domain alignment; any channel, window or reference change; S3; cross-display arms; the eye null N2, the pre-marker null N3 and the accelerometer null N4 (the parent values on all test trials stand); BNCI, Ehrlich, Alati data.

## 6. Rules

### 6a. Integrity rules (fail = stop and report a bug, not a verdict)

| Id | Rule |
|---|---|
| I0 | `freeze.json` matches the hashed files (SHA-256 over working-tree bytes; derived files over their bytes on disk). |
| I1 | The parent I1 data MD5s (Iwane zip `324c99737a6758c6ed996627f22416e0`; Kueper `EEG.zip` `d482a403159f0dd74d729676ddcf02f9`, `Metadata.zip` `082685188c372a6d733e2742c66596f7`). |
| I2 | The refitted pooled scores on every test trial equal the parent `per_trial_A.npz` / `per_trial_K.npz` scores (max \|Δs\| ≤ 1e-9), and the mean per-person AUC on all test trials reproduces 0.887 / 0.818 to 3 decimals. |
| I3 | N1 seed 1 on all test trials reproduces the parent N1: arm A 0.691, arm K 0.550 (3 decimals). |
| I4 | Per person, T, G and R are disjoint, in time order and cover all trials; counts before drops equal §2; no fallback (§3c). |
| I5 | W at w = 1 equals U20 and W at w = 0 equals M0 exactly. |
| I6 | In every fold the test person is absent from the fit, cal, conformal-pool calibration and LF-ga template sets (asserted; train lists logged). |
| I7 | Conformal control: a constant p = 0.5 on both sides gives the full set for every R trial (coverage 1, kept 0). |

### 6b. F5.4.4 lines (Iwane primary; the same lines on Kueper as the second display)

| Line | Pass if |
|---|---|
| **U20-calibrated** (primary) | U20 on R: ECE point ≤ 0.05, HCE point ≤ 0.10 and HCE CI upper bound ≤ 0.15 |
| **AUC-kept** | every fitted U20 slope a > 0 (then the per-person AUC on R equals the M0 AUC exactly); if any a ≤ 0: mean per-person ΔAUC (U20 − M0) ≥ −0.01 |
| **Usable-R** | pooled detector AUC on R, CI lower bound > 0.70 (the parent limit) |
| W0.75-calibrated, P100-calibrated | as U20-calibrated (each with its own AUC-kept check) |
| M0-on-R calibrated | as U20-calibrated; reported as the comparator, not fresh (§0) |
| Flags (reported) | overshoot: G_0.3 point ≤ −0.05 and upper CI < 0; overconfidence: G_0.3 point ≥ +0.05 and lower CI > 0 (G1.1.11 §6c) |

**F5.4.4 verdict** per display: "a 20 % top-up calibrates the pooled detector" if U20-calibrated, AUC-kept and Usable-R all pass. W0.75 and P100 are separate secondary claims.

### 6c. F5.4.5 lines (per display)

| Line | Pass if |
|---|---|
| **Coverage-mean** (per arm CF-pool, CF-own) | equal-person mean coverage on R (unrounded) ≥ 0.90 |
| **Coverage-per-person** (per arm) | no person is significantly below 0.90: for each person, one-sided exact binomial test of H0 "coverage ≥ 0.90" on that person's R trials, p ≥ 0.05 / n_people (Bonferroni; 16 Iwane, 8 Kueper). Trials are treated as independent. |
| **Holds per person** (per arm) | Coverage-mean and Coverage-per-person both pass |

Reported, no pass rule: error-class coverage, kept rate, error among kept, people at ≥ 0.90, the CIs.

**F5.4.5 verdict** per display: the F5.4.4 calibration lines plus "holds per person" for CF-pool (day one) and CF-own (after the top-up).

### 6d. F5.4.6 lines (pooled detector on R, per display)

| Line | Pass if |
|---|---|
| **Real-N1×10** | detector AUC CI lower bound > the **largest** CI upper bound over the 10 N1 seeds. (This implies that the lower bound is above the largest seed point value.) The 10 seed values, min, median, max, mean and SD are reported. |
| **Real-LF** | paired Δ = detector − LF\* per person, where LF\* = the label-free baseline (LF-var or LF-ga) with the higher oriented AUC on R; mean Δ CI lower bound **> 0.05** |
| Real-LF0 (reported) | the same Δ, CI lower bound > 0 |

**F5.4.6 verdict** per display: "real" if Real-N1×10 and Real-LF both pass. The parent A-real / K-real verdicts stand either way.

Why 0.05: it is the parent gap-class limit and the smallest AUC change we count as meaningful in these cards. The post-hoc margin of about 0.08 (all S2, a template that included the test person) was seen before this rule (§0).

No correction for the number of lines. Each line is fixed here.

### 6e. Pre-stated reading (an expectation, not a rule)

| Result | Reading |
|---|---|
| U20 calibrated, CF-pool holds | day one: pooled ranking and a usable guard; a 20 % top-up then gives a probability. Firewall default: "pooled start, personal Platt top-up". |
| U20 calibrated, CF-pool fails, CF-own holds | the guard needs personal labels too; the firewall plans about 160 labelled trials (T + G) per person. |
| U20 not calibrated | a calibration-only top-up does not fix the pooled map; next: DT20 as a card, or more personal data. |
| Real-LF fails | most of the pooled AUC is label-free amplitude structure; the "works for new people" claim must state that margin. |
| Kueper differs from Iwane | 7 training people and 36 R errors per person are small; read the Kueper lines as the second display only. |

## 7. Outputs

| Output | Place |
|---|---|
| `run.py` | this folder; written after the freeze (phase 2); its SHA-256 goes into `results/summary.json` |
| `results/summary.json`, `results/run.log` | this folder; aggregate numbers only |
| per-trial scores, maps, cutoffs, fold lists | `<bci-data>/derived/2026-12-24-firewall-pooled-topup/` (outside the repo) |
| results page | `wiki/questions/firewall-pooled-topup-results.md` |

## 8. Not changed after results

Splits, block rule, maps and their parameters, the minimum-error rule, α, the conformal score and mode, the calibration sets of the cutoffs, the seeds, the label-free baselines and their sign rule, the metrics, the bootstrap, the integrity rules, the pass lines, the 0.70 and 0.05 limits and the Bonferroni rule are fixed here. Any change needs a dated amendment in `freeze.json` before a re-run, and the numbers of the earlier run stay in the results.
