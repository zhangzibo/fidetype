---
title: Ghost "mattered" detector results (G2.2.3)
type: question
tags: [ghost-layer, mattered, subsequent-memory, dm, eeg, erp, band-power, artefacts, permutation-test, conditional-test, ds009147, public-data]
sources: []
updated: 2026-12-21
---

# Ghost "mattered" detector: results (roadmap G2.2.3)

**Verdict: FAIL by the pre-registered rule.** Public data, OpenNeuro [ds009147](../entities/ds009147-production-effect-memory.md), **CC0**.

- **The question:** do study-phase EEG features add to a model of artefacts plus word and list-position features when the model predicts which silently read words a **new** person will later "remember" vs forget?
- **The answer:** they add a small amount. The EEG gain is **Δ = +0.017** AUC (95 % CI **+0.003 to +0.031**). The CI is above 0, and the EEG-only model beats the shuffled-label null (p_E = 0.01). But the rule needs **Δ ≥ 0.02**, and +0.017 is below it. So the verdict is FAIL.
- **The conditional test** (C5c style; a label only) also finds that the gain is real: the gain is +0.029 above a null that keeps the artefact and word information, p = 0.001. The label is false because it needs M PASS first.
- **The best predictor is not EEG.** Word and position features alone (model B) reach AUC **0.626**. Word memorability (how often other people remembered the same word) carries most of this.
- **The shipped detector** (`MatteredDetector`, artefact + EEG features, no word features) reaches AUC **0.582** (CI 0.554–0.612), ECE **0.054**. It meets the pre-registered "usable" flag (CI > 0.5 and ECE ≤ 0.10), **but only with a whole-session baseline**. It is weak, and its EEG part does not add measurably to its artefact part alone (Δ_A = +0.024, CI −0.009 to +0.056).
- **The per-person SD scaling carries the gain.** The pre-registered baseline is the mean and SD over **all 120 silent study epochs** of each person (about 12 minutes of the study phase, including the scored epochs and later ones). It uses no labels. Post-hoc reviewer checks (below) show: with mean centring only, E falls to 0.518; with a baseline from the first 30 silent epochs only (an online-like case), A+E is at chance (0.496). **So the detector is not usable online yet.** Follow-up: roadmap G2.2.5.

| Item | Where |
|---|---|
| Literature | [Subsequent-memory effect](../concepts/subsequent-memory-effect.md) |
| Pre-registration (frozen before any EEG feature) | [prereg.md](../../experiments/2026-12-21-ghost-mattered/prereg.md), SHA-256 `ab129b1f...09da` in [freeze.json](../../experiments/2026-12-21-ghost-mattered/freeze.json). No amendments. |
| Script | [run.py](../../experiments/2026-12-21-ghost-mattered/run.py) (about 95 s on CPU, 8 processes). It checks the prereg, the dataset file lists and every file it reads against the SHA-256 list. Prereg §12 names the output `results/summary.json`; the run writes `results/aggregate.json` (same content: all hashes and the run.py SHA-256). Run 1 gave identical numbers with an earlier run.py hash; run 2 only added the mattered.py hash to the output and fixed one JSON flag type. After the run, mattered.py changed (docstring, baseline hardening, epoch crop), so its current SHA-256 differs from the one in aggregate.json; `epoch_features`, the only part run.py uses, is unchanged. |
| Numbers | [aggregate.json](../../experiments/2026-12-21-ghost-mattered/results/aggregate.json) (all hashes, run.py and mattered.py SHA-256), [per_person_auc.json](../../experiments/2026-12-21-ghost-mattered/results/per_person_auc.json), [null_distribution.json](../../experiments/2026-12-21-ghost-mattered/results/null_distribution.json), [run.log](../../experiments/2026-12-21-ghost-mattered/results/run.log) |
| Detector | `src/fidetype/ghost/detectors/mattered.py` (`MatteredDetector`, state `"mattered"`). No weights ship. |

## Method (short)

| Item | What |
|---|---|
| Rows | silent study words with a later `remember` (y = 1) or `forgotten` (y = 0) label: 2,844 rows from 38 people (977 / 1,867). Aloud words are in secondary S2 only, because speech moves muscles inside the window, and aloud words are remembered better. |
| Epoch | −1.0 to +2.5 s around word onset; re-referenced to mean(TP9, TP10); Fp1 rebuilt as −mean(TP9, TP10). No epoch was dropped. |
| A: artefacts (18) | blink count, eye-proxy ranges and slope, eye-proxy ERP and delta power, 30–55 Hz muscle power on 8 frontal and temporal channels |
| E: EEG (224) | 28 channels × (ERP means in 5 windows from 0.3 to 1.9 s + theta, alpha, beta power in 0.3–1.5 s). E_strict: 22 channels (no F7, F8, FT9, FT10, T7, T8) |
| B: word and position (8) | block, trial, primacy, 4 word norms, word memorability from fit-split people only. There is no behaviour at study (no response, fixed 2-s word), so there is no dwell-time or reaction-time baseline. |
| Normalisation | per-person z-score over that person's 120 unlabelled silent epochs, then fit-split z-score |
| Model | L2 logistic regression (λ 0.1, class-balanced); Platt scaling and abstain band on a separate calibration split |
| Splits | 8 test folds of 4–5 people; per fold 7 calibration and 26–27 fit people |
| Metric | mean per-person AUC over the 33 people with ≥ 10 rows per class (sub-15, 27, 29, 30, 32 have too few "remember" words); paired person bootstrap (10,000) |

## Main results (33 people)

| Model | Mean AUC | 95 % CI | Pooled AUC | ECE | Abstain | Bal. acc. (kept) |
|---|---|---|---|---|---|---|
| B (word + position) | 0.626 | 0.594–0.658 | 0.584 | 0.046 | 0.200 | 0.575 |
| A (artefacts) | 0.559 | 0.522–0.596 | 0.530 | 0.036 | 0.222 | 0.535 |
| E (EEG) | 0.583 | 0.554–0.614 | 0.550 | 0.053 | 0.209 | 0.552 |
| A+B | 0.628 | 0.596–0.660 | 0.589 | 0.046 | 0.203 | 0.573 |
| **A+E (shipped)** | **0.582** | 0.554–0.612 | 0.547 | 0.054 | 0.198 | 0.546 |
| **A+B+E (primary)** | **0.645** | 0.613–0.676 | 0.605 | 0.043 | 0.206 | 0.588 |
| A+B+E_strict | 0.640 | 0.608–0.672 | 0.600 | 0.041 | 0.202 | 0.587 |

| Gain | Δ AUC | 95 % CI |
|---|---|---|
| **Δ = A+B+E − A+B (primary)** | **+0.017** | +0.003 to +0.031 |
| Δ_strict = A+B+E_strict − A+B | +0.013 | +0.001 to +0.025 |
| Δ_A = A+E − A | +0.024 | −0.009 to +0.056 |
| Δ_B = A+B − B | +0.002 | −0.007 to +0.011 |

## Gates, nulls and the verdict

| Check | Value | Result |
|---|---|---|
| G-E: `round(onset × fs)` = `sample`; dropped primary rows ≤ 1 % | all equal; 0 of 2,844 dropped | hold |
| G: shuffled-label null mean AUC of A+B+E in [0.45, 0.55] | 0.503 (99 reps) | hold |
| Δ CI lower bound > 0 | +0.003 | yes |
| **Δ ≥ 0.02** | **+0.017** | **no** |
| p_E ≤ 0.05 (E-only vs shuffled labels; 99 reps, so 0.01 is the minimum) | 0.01 | yes |
| **Verdict** | | **FAIL** |
| Strict label | Δ_strict +0.013 | false |
| Conditional test (CP): null mean, p, margin | −0.012; p 0.001; +0.029 (gates CG1, CG2 hold; stratum mix 0.85 / 0.94 / 0.96) | label false (needs M PASS) |
| Detector usable (A+E): CI lower > 0.5 and ECE ≤ 0.10 | 0.554; 0.054 | **true (whole-session baseline only;** chance with a first-30-epoch baseline, see post-hoc checks) |

> **Our take:** the rule did what it was set to do. The EEG gain is real in the statistical sense: the CI excludes 0, and the conditional null excludes it. But it is smaller than the size we set as useful before the run. We do not move the threshold after the result.

### Calibration of the shipped model (A+E, pooled test rows)

| p bin | Rows | Mean p | Fraction remembered |
|---|---|---|---|
| 0.1–0.2 | 235 | 0.171 | 0.260 |
| 0.2–0.3 | 755 | 0.257 | 0.306 |
| 0.3–0.4 | 873 | 0.349 | 0.372 |
| 0.4–0.5 | 876 | 0.432 | 0.360 |
| 0.5–0.6 | 98 | 0.531 | 0.439 |

(Bins with ≤ 6 rows are left out of this table. All bins are in aggregate.json.) Almost all scores lie between 0.1 and 0.6. The model rarely says more than "a little more or less likely than the base rate (0.34)".

## Secondary analyses (reported only; they do not change the verdict)

| Name | Result |
|---|---|
| S1a remember **or know** vs forgotten (38 people) | weaker: A+B+E 0.570, A+B 0.563, E 0.524; Δ +0.008 (CI −0.0003 to +0.016) |
| S1b primary scores on "know" words | know vs forgotten 0.539 (CI 0.519–0.559, 38 people); remember vs know 0.609 (CI 0.579–0.638, 33 people). "Know" words score close to forgotten words. |
| S2 all words, condition in B (33 people) | condition-stratified Δ +0.014 (CI +0.005 to +0.023). Within aloud words (speech muscle present): A+B+E 0.629, Δ +0.003 (CI −0.010 to +0.017). Within silent words: Δ +0.024. Unstratified AUC is higher (A+B+E 0.667) because the condition itself predicts memory. |
| S3 fit-split normalisation only (no per-person baseline) | EEG and artefact models fall to chance (E 0.506, A+E 0.504); Δ −0.030 (CI −0.066 to +0.001) |
| S4 literature ROI model (6 features) | Δ_roi +0.004 (CI −0.002 to +0.009) |
| S5 reject epochs > 150 µV (31 people) | 84 remember, 221 forgotten and 201 know epochs dropped; Δ +0.012 (CI −0.007 to +0.031) |
| S6 conditional test | above |
| S7 within-person 5-fold CV (33 people, no word features) | A 0.531, E **0.562** (CI 0.523–0.599), A+E 0.563 |
| S8 paper sample (28 people) | A+B+E 0.652, A+B 0.639; Δ +0.013 (CI −0.002 to +0.028) |

Top 10 standardised weights of A+B+E (mean over folds): memorability (+0.54), block (+0.16), then 8 EEG features with weights of 0.05–0.07 (P3 ERP 0.3–0.5 s, T8 theta, FC6 ERP 1.5–1.9 s, FT9 ERP 0.5–0.8 s, F8 ERP 0.3–0.5 s, FC5 beta, C3 beta, F8 theta). Several are at frontal and temporal edge sites. We make no source claim from weights.

## Post-hoc checks (reviewer, not pre-registered)

An independent reviewer re-ran the primary pipeline on the cached features with other per-person baselines. Same 33 people, splits, model and metric. These checks were done after the result; they do not change the verdict.

| Per-person baseline | E | A+E | A+B | A+B+E | Δ (A+B+E − A+B) |
|---|---|---|---|---|---|
| Primary: mean and SD over all 120 silent epochs | 0.583 | 0.582 | 0.628 | 0.645 | +0.017 |
| Mean only (centring, no SD scaling), silent epochs | 0.518 | 0.518 | 0.628 | 0.638 | +0.010 |
| Mean and SD over the aloud epochs only | 0.551 | 0.555 | 0.631 | 0.631 | +0.001 |
| Mean and SD over the first 30 silent epochs only | 0.534 | **0.496** | 0.621 | 0.593 | −0.028 |

> **Our take:** the EEG signal that the detector uses depends on scaling each feature by the person's own SD over the whole silent session. No label enters this step, so it is not a label leak. But the scale comes from 120 epochs that include the scored epochs and later ones. A live detector has only the epochs seen so far. With 30 epochs, the A+E model is at chance. The prereg §3e text says the baseline uses data "that an online detector can collect in its first minutes"; its own rule (all 120 epochs) does not match that text. We do not edit the prereg. G2.2.5 will test how many unlabelled epochs, and which, the detector needs.

## Comparison with published work

| Study | Split | Result |
|---|---|---|
| Li, Pazdera & Kahana 2024 (scalp, 88 people, about 22 sessions of training data per person) | within person | AUC 0.60 (all events), 0.59 (serial position re-sampled) |
| Noh et al. 2014 (18 people) | within person | accuracy 59.6 % (combined pre- and during-stimulus) |
| **This run, S7** (silent words, about 75 rows per person) | within person | E 0.562, A+E 0.563 |
| **This run, primary** | **new people** | E 0.583, A+E 0.582; with word and position features 0.645 |

> **Our take:** the EEG-only AUC on new people (0.58) is near the within-person numbers of this run (0.56) and a little below the large within-person study (0.59–0.60). This is a weak signal, as the literature predicts. The within-person numbers here use far less training data per person than Li et al. 2024. The comparison has limits: different tasks (recognition remember / know vs free recall), different channel counts (31 vs about 100), and different metrics (Noh reports accuracy).

## Limits

- **Low power.** Silent "remember" counts are small (6–60 per person; 977 in all). Five people are out of the per-person AUC. Per-person AUCs from about 25 vs 50 rows are noisy.
- **Per-person SD scaling over the whole session is required.** Without the per-person step every EEG and artefact model is at chance (S3); with centring only, E is 0.518; with a first-30-epoch baseline, A+E is at chance (post-hoc checks). The prereg argued that the per-person centre cannot raise a person's AUC through the label mix, and no label is used. But the baseline spans all 120 silent epochs (about 12 minutes, including the scored and later epochs), which a live detector does not have. The prereg §3e phrase "first minutes" does not match its own 120-epoch rule.
- **No EOG.** The artefact model uses frontal-channel proxies only. They also hold frontal brain activity. Eye activity that the proxies miss can still be in E. Several top EEG weights are at edge sites (F8, FT9, T8).
- **Not a brain-source claim.** The gain is over the 18 measured artefact features and the 8 word and position features only.
- **The reported AUCs are for the unfloored path.** The G2.2.3 run normalised each person with SD + 1e-9 (its own code in run.py, no floor). The shipped detector now floors the baseline SD at max(SD, 0.1 × fit-split SD, 1e-3) and needs ≥ 60 baseline epochs, so its numbers can differ a little from the ones above. Future runs should prepare pooled rows with `MatteredDetector.normalise_per_person` (the same floored path as `set_baseline`).
- **Word memorability is the strongest feature.** It needs other people's labels for the same words. A live user sees new items, so B is not available to the shipped detector. That is why the detector implements A+E.
- **One dataset**, one task (word reading, remember / know recognition later in the same session), 31 channels.
- **Many models and secondaries.** Only the pre-registered rule decides.

## What ships

`MatteredDetector` (`fidetype.ghost.detectors`), state `"mattered"`, model A+E, `needs_baseline=True` by default. Its docstring states the FAIL verdict, the weak AUC, that the usable flag holds with a whole-session baseline only, and that it is not usable online yet. After the run (code hardening, no effect on any number here), `set_baseline` needs at least 60 epochs (`min_baseline_rows`) and floors the baseline SD at max(SD, 0.1 × fit-split SD, 1e-3); the run itself used SD + 1e-9. Synthetic tests only (`tests/test_ghost_mattered.py`). No weights.

Related: [science roadmap](ghost-science-roadmap.md) G2.2 · [subsequent-memory effect](../concepts/subsequent-memory-effect.md) · [ds009147](../entities/ds009147-production-effect-memory.md) · [workload results (C5)](ghost-workload-results.md) · [C5c conditional test](ghost-workload-conditional-results.md)
