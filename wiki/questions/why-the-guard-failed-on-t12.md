---
title: "Why the commit guard failed on T12 but passed on T15"
type: question
tags: [trust-core, commit-guard, calibration, transfer, new-person, t12, t15, precision, ltt, depth, exploratory]
sources: [brain-to-text-25-copytask, learn-then-test]
updated: 2026-12-11
---

# Why the commit guard failed on T12 but passed on T15

**Question.** The frozen commit guard met the 5% error bound among commits on T15 (feedback-updated decoder: 29/1,046 and 26/958 wrong, CP95 3.76% / 3.75%). On participant T12 it failed (103 commits, 14 wrong, 13.59%, lower bound 8.41%, label T-F). Why? This is the first step of the depth item "works on a new person" (P19-01). Evidence: [results](../../experiments/2026-12-04-commit-guard-v2/results.md), [plan §9](../../experiments/2026-12-04-commit-guard-v2/plan.md), [T12 error analysis](../../experiments/2026-12-04-commit-guard-v2/results/notes-2026-12-06-t12-error-analysis.md), [T12 review](../../experiments/2026-12-04-commit-guard-v2/results/notes-2026-12-06-t12-cold-results-review.md).

**Short answer.** The first-word score s_1 does not transfer. On T12 it is strongly overconfident (calibration error 0.24, against 0.05 on T15 with feedback). About 40% of that comes from one feature, frames per character, that is out of the T15 fit range on 99.3% of T12 items. The rest is a low ceiling: even the top 7% of T12 scores are 7% wrong, and no threshold on s_1 reaches 5% with any per-person recalibration we tried. The check block cannot see this, because it tests wrong commits per item, not per commit. Decoder quality, vocabulary, the normaliser and session effects do not explain the failure.

**Status of the numbers.** Everything below is **exploratory**. The T12 data was seen before this analysis. All thresholds and recalibrations tuned here need a confirmatory test on new data (section 7).

**Related outside evidence (2026-12-10).** Two Meta FAIR papers agree that decoders are person-specific: an fMRI decoder keeps only 41–55 % of its above-chance score on a new person, and 5 % of that person's data recovers 77–90 % with a per-person readout ([Brain Perception Decoder](../sources/careil2026-brain-perception-decoder.md), Fig. 6e); NeuralBench avoids new people in stimulus tasks because decoding them "is often near chance" ([Universal Brain Model](../sources/banville2026-universal-brain-model.md), A.1.4). Neither reports score calibration on a new person. See [per-person input layer](../concepts/per-person-input-layer.md).

**Method (CPU, read only).** We ran the frozen guard and the E2 word route on all 1,760 T12 val and pool streams (sessions 1–24, block and phase C), with the same normaliser as the registered replay. We took the first-word feature row of each item. For T15 we used the logged block and phase-C items of the F run (fixed decoder, seed 2) and the FB run (seed 2), 6,115 items each. "Eligible" = the commit gate passes and s_1 is finite. First-word right = the registered first-word loss is 0. Scratch scripts and per-item files stay outside the repo.

## 1. Score calibration (main cause)

### 1a. Summary

| Measure | T12 (1,760 items) | T15 F, fixed decoder | T15 FB, updated decoder |
|---|---:|---:|---:|
| Eligible items | 1,637 | 3,297 | 5,031 |
| First-word accuracy (all items) | 0.540 | 0.198 | 0.641 |
| Share of items with s_1 ≥ 0.90 | 53.9% | 5.4% | 29.1% |
| Mean s_1 when s_1 ≥ 0.90 | 0.971 | 0.952 | 0.958 |
| Accuracy when s_1 ≥ 0.90 | 0.777 | 0.867 | 0.967 |
| Gap (mean s_1 − accuracy) | **+0.194** | +0.085 | −0.009 |
| ECE (10 equal-width bins) | **0.242** | 0.092 | 0.047 |
| AUROC of s_1, all eligible | 0.833 | 0.854 | 0.881 |
| AUROC of s_1 when s_1 ≥ 0.90 | 0.709 | 0.650 | 0.701 |

### 1b. Reliability (accuracy of the first word by s_1 bin, eligible items)

| s_1 bin | T12 n | T12 acc | T15 F n | T15 F acc | T15 FB n | T15 FB acc |
|---|---:|---:|---:|---:|---:|---:|
| [0.90, 0.95) | 185 | 0.535 | 145 | 0.807 | 677 | 0.939 |
| [0.95, 0.97) | 184 | 0.745 | 83 | 0.892 | 361 | 0.981 |
| [0.97, 0.98) | 121 | 0.793 | 46 | 0.891 | 223 | 0.987 |
| [0.98, 0.99) | 215 | 0.856 | 41 | 0.951 | 285 | 0.986 |
| [0.99, 0.995) | 116 | 0.879 | 11 | 1.000 | 145 | 0.986 |
| [0.995, 1] | 128 | 0.930 | 5 | 1.000 | 89 | 0.989 |

### 1c. Error among items above a fixed threshold (would a higher floor help?)

| Threshold t | T12 n ≥ t | T12 wrong | T12 error | T12 coverage | T15 FB error | T15 FB coverage |
|---:|---:|---:|---:|---:|---:|---:|
| 0.90 | 949 | 212 | 22.3% | 53.9% | 3.3% | 29.1% |
| 0.95 | 764 | 126 | 16.5% | 43.4% | 1.5% | 18.0% |
| 0.97 | 580 | 79 | 13.6% | 33.0% | 1.3% | 12.1% |
| 0.98 | 459 | 54 | 11.8% | 26.1% | 1.3% | 8.5% |
| 0.99 | 244 | 23 | 9.4% | 13.9% | 1.3% | 3.8% |
| 0.995 | 128 | 9 | 7.0% | 7.3% | 1.1% | 1.5% |
| 0.998 | 36 | 3 | 8.3% | 2.0% | 0.0% | 0.2% |

On T12 phase C alone (700 items, no block rule), a fixed floor of 0.995 gives 61 commits and 4 wrong (6.6%, CP95 upper 14.4%, coverage 8.7%). **No fixed floor reaches a 5% point error on T12.** The ranking quality (AUROC) is similar on both people. The problem is the level: the T12 items with the highest scores are still about 7–10% wrong.

### 1d. Which score features moved (utterance-level features only)

The score is a logistic model fitted on 1,997 T15 prefix rows. Prefix features (agreement, share, word count) differ for every first-word row, so we compare only the features that are the same for every prefix of an item. "Logit shift" = weight × mean standardised shift, after the clip to the fit range.

| Feature | Weight | T12 mean | T15 fit mean | T12 items outside fit range | Logit shift |
|---|---:|---:|---:|---:|---:|
| frames_per_char | −0.603 | 2.37 | 7.48 | 99.3% below the minimum 4.4 | **+0.90** |
| acoustic_per_char | +0.326 | −0.656 | −0.542 | 0.1% | −0.12 |
| p_top1 | +0.546 | 0.321 | 0.373 | 0.4% | −0.15 |
| guard_risk | −0.120 | 0.656 | 0.557 | 0% | −0.05 |
| lm_per_word | +0.850 | −7.00 | −6.89 | 0.3% | −0.06 |
| log_n_words | −0.535 | 1.93 | 1.99 | 1.8% | +0.12 |

Both decoders emit 80 ms frames. The T15 phase items have a median of 7.9 frames per character. T12 has 2.37. So T12 produces about 3.3 times more characters per second. The model reads "few frames per character" as strong evidence, and every T12 item gets about +0.9 logit.

| Correction (exploratory, fitted or checked on T12) | ECE | Error at s ≥ 0.99 | n at s ≥ 0.99 |
|---|---:|---:|---:|
| None (registered score) | 0.242 | 9.4% | 244 |
| Set frames_per_char to the T15 mean (−0.896 logit) | 0.150 | 6.5% | 107 |
| Best single logit shift, in sample (−2.11) | 0.053 | 9.4% (same ranking) | fewer |

Among T12 items with s_1 ≥ 0.97 (580 items, 79 wrong), the mean character confidence separates right from wrong (standardised 1.00 vs 0.44). The LM score per word does not (0.67 vs 0.63).

> **Our take:** Calibration is the main cause. The score was fitted on one person's speaking rate and one decoder, and it is not invariant to either. The frames-per-character shift is a clear, fixable bug in the feature design. It explains about 40% of the calibration error. A shift does not change the ranking, so it cannot by itself create a 95%-correct subset.

### 1e. Per-person recalibration on T12 labels (precision / coverage trade-off)

Forward chaining per session j = 5…24. Calibration data = all items of sessions 1–4 + the check blocks of sessions 5…j (up to 1,060 labelled items). Threshold = the lowest value with at least 60 calibration commits and a CP95 upper bound of error among commits ≤ 5% (a scan, so the level is optimistic). Test = phase C of session j.

| Rule | Sessions with a threshold | Phase-C commits | Wrong | Coverage |
|---|---:|---:|---:|---:|
| Threshold on raw s_1 | 0 / 20 | 0 | 0 | 0% |
| Platt recalibration of logit(s_1) | 0 / 20 | 0 | 0 | 0% |
| Platt + character confidence | 3 / 20 | 14 | 1 | 2.0% |
| Refit of all 12 score features | 0 / 20 | 0 | 0 | 0% |
| Same raw-s_1 rule on T15 FB seed 2 (own blocks, sessions 9–44) | 23 / 36 | 574 | 14 (2.4%) | 12.8% |

> **Our take:** With honest per-person calibration, the right answer on T12 is "almost never commit". The current score features hold too little information to find a set with at most 5% wrong first words on T12. The same rule keeps useful coverage on T15, so it is a safe default, not a fix for coverage.

## 2. Vocabulary, language model and normaliser

| Check | Result |
|---|---|
| T12 phase-C first words out of the word-route vocabulary | 0% (registered replay) |
| Raw T12 truths with digits / hyphens / apostrophes | 0 / 0 / 516 of 1,760 |
| Normalised first words with characters other than a–z and apostrophe | 0 |
| T12 truth first words also seen as T15 first words | 89.9% |
| Share of the 10 most common first words | T12 44.9%, T15 50.2% |

Error types of wrong first words (predicted vs true first word):

| Error type | T12, s_1 ≥ 0.97 (79 wrong) | T12, s_1 ≥ 0.99 (23 wrong) | Registered phase-C commits (14 wrong) | T15 FB, s_1 ≥ 0.97 (10 wrong) |
|---|---:|---:|---:|---:|
| A different word | 57 | 14 | 8 | 4 |
| One word is a prefix of the other | 10 | 7 | 5 | 2 |
| 1-character edit | 10 | 1 | 1 | 3 |
| Homophone | 1 | 0 | 0 | 1 |
| Apostrophe only (normaliser) | 1 | 1 | 0 | 0 |

| T12 items at s_1 ≥ 0.97 | n | Error |
|---|---:|---:|
| True first word among T12's 20 most common first words | 508 | 6.5% |
| Other true first words | 72 | 63.9% |
| Same split at s_1 ≥ 0.99: common / other | 223 / 21 | 4.5% / 61.9% |
| Predicted first word among T15's 20 most common first words (usable at decision time), s_1 ≥ 0.99 | 226 | 7.5% |

The true first word of a wrong item is longer than that of a right item (mean 3.8 vs 2.4 characters at s_1 ≥ 0.97). The predicted first word of a wrong item is short (mean 2.9 characters).

> **Our take:** Vocabulary and the normaliser are not causes: nothing is out of vocabulary, and only 1 of 79 errors is an apostrophe difference. The language model is a contributing cause. When the true first word is less common, the decoder plus the T15-tuned word route often outputs a common short word with a high score. The score cannot see this conflict, because its LM feature rewards common words. A filter on the predicted word does not help (7.5% at 0.99).

## 3. Decoder quality

| Measure | T12 | T15 F | T15 FB seed 2 |
|---|---:|---:|---:|
| Word error rate of the top-1 text (word route) | 0.448 | 0.881 | 0.487 |
| Phoneme error rate | 0.27 (decoder test report) | 0.653 (logged items) | 0.338 (logged items) |
| First-word accuracy | 0.540 | 0.198 | 0.641 |
| Accuracy at matched score s_1 in [0.97, 0.99) | 0.833 | 0.919 | 0.986 |
| Registered commits by session threshold | 0.97–0.99 | 0.90 (8/35 wrong), 0.94 (2/35), 0.96 (3/24) | mostly 0.90 (24/774) |

> **Our take:** Decoder quality is not the cause. The T12 decoder is as good as the T15 FB decoder by word error rate, yet it is far less accurate at the same score. The T15 fixed decoder fails for a different reason: its score is roughly calibrated, and its walk reaches 0.90–0.96, where about 10% of first words are wrong. T12 fails at 0.97–0.99, which only miscalibration explains. One untested decoder hypothesis: the T12 decoder overfits strongly (train-subset phoneme error 0.016 vs validation 0.293 at the last epoch), which can make its outputs over-sharp.

## 4. Check block, its size and validation reuse

| T12 role | Items | First-word accuracy | n at s_1 ≥ 0.99 | Wrong at s_1 ≥ 0.99 | Wrong / n at s_1 ≥ 0.97 |
|---|---:|---:|---:|---:|---:|
| Sessions 1–4 (not used) | 160 | 0.338 | 0 | 0 | 1 / 4 |
| Block, validation items | 800 | 0.569 | 117 | 6 (5.1%) | 40 / 296 (13.5%) |
| Block, first 5 pool items | 100 | 0.630 | 15 | 1 | 3 / 36 |
| Phase C | 700 | 0.540 | 112 | 16 (14.3%) | 35 / 244 (14.3%) |

- Validation items versus phase C at 0.99: Fisher p = 0.024. At 0.97 and 0.98 the rates are close (13.5% vs 14.3%; 11.6% vs 13.0%). This is one of three thresholds checked.
- At the walk ends of the 14 certified sessions, the blocks hold 126 commits and 0 wrong, by construction: the walk stops before the first wrong block commit. Phase C then gives 14 wrong in 103.
- The block test controls wrong commits per block item. On T12 that guarantee held: 2.00% of phase-C items, upper bound 3.11%.
- A 45-item block can never show precision ≤ 5%. That needs at least 59 commits with 0 wrong (0.95^59 = 0.048).
- The 6 uncertified sessions each had a wrong block item at s_1 ≥ 0.99. The block caught the problem in 6 of 20 sessions.

> **Our take:** The block design is the reason the miscalibration reached phase C, but it is not specific to T12. It certifies per-item risk, and a low commit rate turns 2% per item into 14% per commit. On T15 FB the score's top end is underconfident, so the same design passed. Validation reuse made the block a little optimistic at 0.99 only. It is a minor cause.

## 5. Session effects

| Check | Result |
|---|---|
| Wrong vs right at s_1 ≥ 0.97 across sessions 5–24 | χ² = 25.8, df = 19, p = 0.14 |
| Wrong items at s_1 ≥ 0.97 per session | 0 to 8 |
| Sessions 1–4 | first-word accuracy 0.28–0.45; 4 items at s_1 ≥ 0.97 |

> **Our take:** No clear session effect. The errors spread over most sessions, which fits a person-level calibration shift better than a few bad days.

## 6. Ranking of causes

| Rank | Cause | Evidence | Weight |
|---:|---|---|---|
| 1 | s_1 miscalibrated on a new person | ECE 0.242 vs 0.047; gap +0.19; accuracy 0.78 at s_1 ≥ 0.90 | main |
| 1a | — frames_per_char out of fit range | 99.3% of items clipped; +0.90 logit; ECE 0.242 → 0.150 when neutralised | about 40% of the calibration error |
| 2 | Low accuracy ceiling at the top of the score, linked to the LM prior | top 7% still 7% wrong; 57 of 79 errors at ≥ 0.97 are a different (common, short) word | main, limits any recalibration |
| 3 | Block certifies per-item risk, not precision | 126 block commits, 0 wrong vs 14/103 in phase C; 45 items < 59 needed | lets causes 1–2 through |
| 4 | Validation items in the block | 5.1% vs 14.3% at 0.99 only (p = 0.024) | minor |
| — | Decoder quality, vocabulary, normaliser, sessions | WER 0.448 vs 0.487; OOV 0; 1 apostrophe error; p = 0.14 | not causes |

## 7. What a confirmatory test needs

Every threshold and correction above was chosen after seeing T12. A confirmatory test needs data that no guard has scored.

| Option | Data | Status | Cost |
|---|---|---|---|
| A. T12 held-out sessions | Retrain the T12 decoder on sessions 1–16 only. Test on sessions 17–24: 3,120 competition train-partition trials (including the validation block) plus 320 pool items, never scored by a guard | Data is local (`<bci-data>/raw/b2t24`, CC0) | about 3.5 GPU h to train (100 s per epoch, up to 120 epochs) + 0.5 GPU h to decode |
| B. T12 competition hold-out | 15 hold-out session files | Labels are not local | — |
| C. Another speech participant | None local. Local T5 handwriting data (`willett-handwriting`, `falcon-h2`) is a different modality | Needs a new decoder and route | large build |

Option A is the practical test. Freeze the rule and all constants first. Register the endpoint as precision among commits plus coverage, with the T-V / T-F / T-P labels of [plan §9c](../../experiments/2026-12-04-commit-guard-v2/plan.md).

## 8. Fixes to test, ranked

| Rank | Fix | Expected effect (exploratory) | Cost |
|---:|---|---|---|
| 1 | **Per-person precision gate.** Before any commit, require a precision bound over the person's pooled labelled items (CP95 upper ≤ 5% with ≥ 60 commits at the threshold). Keep the per-session block test. | T12: about 0 commits, so T-F becomes T-V (safe abstention). T15 FB: 12.8% coverage at 2.4% error | CPU, about 3 h (replay on logged T15 and T12 scores, tests) |
| 2 | **Rate-invariant score features.** Replace frames_per_char with a per-person standardised value or drop it, then refit on the T15 calibration items | ECE on T12 about 0.24 → 0.15; error at 0.99 about 9.4% → 6.5%. Not enough alone | CPU, 2–4 h if the calibration features are logged; else about 1 GPU h to decode them again |
| 3 | **Person-matched word route.** Use the T12 route (Tatoeba trigram, β 2.0; its loader failed in the registered shadow) or a per-person LM weight | Targets the 57 of 79 "common short word" errors; size unknown | CPU, 2–4 h (fix the file path, decode 1,760 streams) |
| 4 | **First-word conflict features.** Add acoustic-only first-word confidence and n-best first-word disagreement to the score | Character confidence separates right from wrong (1.00 vs 0.44); with Platt it gave only 14 commits | CPU, 4–8 h design + refit on T15 |
| 5 | **Confirmatory test (section 7, option A)** of the frozen fixes 1–4 | Needed before any claim of transfer | about 4 GPU h + 1 CPU h |
| 6 | Check block without validation items, or ≥ 60 items | Small: affects only the 0.99 level | CPU, < 1 h on existing data; needs a new layout for a real test |

> **Our take:** Fix 1 is a safety fix and should go first: it makes the guard refuse on a new person instead of committing wrong words. Fixes 2–4 are the path to useful coverage on a new person. Test them together in the option A confirmatory run.

## 9. Exploratory fixes (2026-12-08)

**Status.** Every number in this section is **exploratory**. T12 was seen before this analysis (sections 1–8). Fix 1 uses the logged scores. Fix 2 uses a new CPU decode with the frozen E2 base decoder. That decode reproduces the logged T15 F scores (maximum difference 7 × 10⁻⁴, CPU against GPU). No GPU job ran.

### 9a. Fix 1: per-person precision gate

Rule: commit only if the person's pooled labelled items give a one-sided CP95 upper bound ≤ 5% on error among commits, with ≥ 60 labelled commits at the threshold. Otherwise offer only. The labelled items are the check-block items (T15 phase B; T12 validation items plus the first 5 pool items of sessions 5–24). Labels arrive in arrival order. At session j the gate sees the blocks of sessions before j plus the block of session j, which comes before phase C. It never sees phase-C labels or future labels. Threshold: the lowest level on the grid 0.995, 0.990, …, 0.900 that passes ("scan"). The strict variant stops at the first level that fails. The scan rule is optimistic: it does not correct for testing many levels. Endpoint: phase C (T12 700 items, T15 4,495 items per run).

| Person / run (exploratory) | Commits | Wrong | Precision | CP95 upper | Coverage | Gate opens | Labelled items when it opens |
|---|---:|---:|---:|---:|---:|---|---:|
| T12 seed 2 | 0 | 0 | — | — | 0% | never (20 sessions) | — |
| T12 seed 3 | 0 | 0 | — | — | 0% | never (20 sessions) | — |
| T12, sessions 1–4 also labelled (both seeds) | 0 | 0 | — | — | 0% | never (24 sessions) | — |
| T15 F seed 2 | 0 | 0 | — | — | 0% | never (36 sessions) | — |
| T15 F seed 3 | 0 | 0 | — | — | 0% | never (36 sessions) | — |
| T15 FB seed 2 | 557 | 13 | 97.7% | 3.69% | 12.4% | session 21 (13th of 36) | 585 |
| T15 FB seed 3 | 84 | 0 | 100% | 3.50% | 1.9% | session 29 (21st of 36) | 945 |

| Variant (exploratory) | T12 | T15 F | T15 FB seed 2 | T15 FB seed 3 |
|---|---|---|---|---|
| Gate + the registered per-session block rule (both must pass) | 0 commits | 0 commits | 494 commits, 11 wrong, CP95 3.66%, coverage 11.0% | 79 commits, 0 wrong, CP95 3.72%, coverage 1.8% |
| Strict fixed sequence (stop at the first failing level) | 0 commits | 0 commits | never opens | 83 commits, 0 wrong, threshold 0.985 |

| Labelled commits needed for CP95 upper ≤ 5% | True error 0% | 1% | 2% | 3% |
|---|---:|---:|---:|---:|
| Commits at the threshold | 59 | 93 | 124 | 311 |

T12 with all 841 eligible labelled block items: the best level is 0.99, with 132 commits, 7 wrong, CP95 9.7%. At 0.995 there are 67 commits and 5 wrong. The gate never comes near 5%.

### 9b. Fix 2: speaking-rate-invariant score features

Recipe as for the frozen guard: the 544 T15 calibration items (S0–S7 validation + S8), the seed-0 split, the first 340 items fitted (1,997 prefix rows, 893 right), and LTT re-certification on the other 204. A refit with the frozen features reproduces the frozen weights and the frozen T12 scores exactly. Variants: **drop** = frames_per_char removed. **Per person** = frames_per_char replaced by its z-score against the same person's earlier items only (no labels needed; 0 during the first 20 items). Each refit score is applied frozen to T12 (1,637 eligible of 1,760 items), to the T15 F items of every fourth session (S9, S13, …, S41; 786 eligible of 1,414) and to the 204 held-out T15 calibration items (193 eligible). T15 FB cannot be scored: its decoder changes each session, and only the final checkpoint is kept.

| Score (exploratory) | Person | ECE | AUROC | Error at s_1 ≥ 0.90 (n) | Error at ≥ 0.95 (n) | Error at ≥ 0.99 (n) |
|---|---|---:|---:|---:|---:|---:|
| Frozen | T12 | 0.242 | 0.833 | 22.3% (949) | 16.5% (764) | 9.4% (244) |
| Drop | T12 | **0.135** | 0.837 | 15.3% (666) | 10.6% (404) | **5.6% (71)** |
| Per person | T12 | 0.169 | 0.829 | 18.0% (771) | 14.5% (551) | 7.6% (145) |
| Frozen | T15 F (9 sessions) | 0.099 | 0.855 | 10.5% (95) | 8.9% (56) | 0.0% (5) |
| Drop | T15 F | 0.085 | 0.856 | 8.5% (82) | 8.9% (45) | 0.0% (4) |
| Per person | T15 F | 0.108 | 0.855 | 11.1% (99) | 7.9% (63) | 0.0% (6) |
| Frozen | T15 held-out 204 | 0.053 | 0.913 | 3.4% (118) | 3.1% (97) | 0.0% (35) |
| Drop | T15 held-out 204 | 0.046 | 0.915 | 4.3% (115) | 2.2% (92) | 0.0% (29) |
| Per person | T15 held-out 204 | 0.056 | 0.914 | 4.3% (116) | 2.1% (97) | 0.0% (33) |

Reliability on T12 (first-word accuracy by s_1 bin; n / accuracy):

| s_1 bin | Frozen | Drop | Per person |
|---|---:|---:|---:|
| [0, 0.5) | 260 / 0.096 | 436 / 0.163 | 369 / 0.127 |
| [0.5, 0.8) | 241 / 0.299 | 310 / 0.439 | 288 / 0.424 |
| [0.8, 0.9) | 187 / 0.465 | 225 / 0.667 | 209 / 0.574 |
| [0.90, 0.95) | 185 / 0.535 | 262 / 0.775 | 220 / 0.732 |
| [0.95, 0.97) | 184 / 0.745 | 167 / 0.850 | 161 / 0.752 |
| [0.97, 0.98) | 121 / 0.793 | 81 / 0.914 | 118 / 0.890 |
| [0.98, 0.99) | 215 / 0.856 | 85 / 0.918 | 127 / 0.874 |
| [0.99, 0.995) | 116 / 0.879 | 46 / 0.957 | 79 / 0.911 |
| [0.995, 1] | 128 / 0.930 | 25 / 0.920 | 66 / 0.939 |

T15 check with the frozen recipe (LTT on the 204 held-out items, prefix loss, α 0.05, δ 0.1):

| Score (exploratory) | LTT threshold | LTT empirical risk | LTT commit rate | Weights that changed most |
|---|---:|---:|---:|---|
| Frozen | 0.90 | 2.45% | 57.8% | — |
| Drop | 0.92 | 1.96% | 52.9% | acoustic_per_char 0.33 → 0.87; lm_per_word 0.85 → 0.59 |
| Per person | 0.92 | 1.96% | 54.9% | frames_per_char −0.60 → −0.48 (now a z-score) |

### 9c. Fix 1 + Fix 2 together

| Score in the gate (exploratory) | T12 seeds 2 / 3 | T15 F seeds 2 / 3 (9 sessions) | Best T12 level with all labelled block items |
|---|---|---|---|
| Frozen | 0 commits | 0 commits | 0.99: 132 commits, 7 wrong, CP95 9.7% |
| Drop | 0 commits | 0 commits | 0.975: 111 commits, 5 wrong, CP95 9.2% |
| Per person | 0 commits | 0 commits | 0.985: 122 commits, 7 wrong, CP95 10.5% |

The strict variant also gives 0 commits everywhere. On the 9-session T15 F subset the gate cannot open with any score: it has only 229 block items, with 24–27 at s_1 ≥ 0.90. On T12 phase C with the drop score, s_1 ≥ 0.99 gives 34 items and 2 wrong. With the frozen score it gives 112 items and 16 wrong.

> **Our take:** Fix 1 does what it should. It changes the T12 result from "wrong commits" (T-F) to "safe abstention" (T-V). It costs nothing on T15 F, which had no safe commits, and it keeps 12.4% coverage on T15 FB seed 2. The cost is a long wait before the first commit (585–945 labelled items on T15 FB) and coverage that depends on the seed (12.4% vs 1.9%).
>
> Dropping frames_per_char is the better form of Fix 2. On T12 it nearly halves the calibration error (0.242 → 0.135), and the error above 0.99 falls from 9.4% to 5.6%. It keeps the ranking (AUROC 0.837) and the T15 calibration (ECE 0.085 and 0.046). The per-person z-score helps less. A plausible reason: the refit without the rate feature moves weight from the language-model term to the acoustic term, which targets the "common short word" errors of section 2.
>
> On T15 the drop score costs a little coverage. The LTT commit rate falls from 57.8% to 52.9% (10 of 204 items, about 1.4 standard errors), and the threshold rises from 0.90 to 0.92. This is within noise but points down. T15 FB, the case that matters most, could not be checked.
>
> Fix 2 alone does not make T12 committable. Combined with Fix 1 it still gives 0 commits: the best T12 bound is about 9%, against a 5% target. Coverage on a new person needs fixes 3–4 as well.

### 9d. What the confirmatory test must fix in advance

The test is option A of section 7 and fix 5 of section 8: retrain the T12 decoder on sessions 1–16, then apply the frozen fixes to sessions 17–24 (about 4 GPU h).

| Freeze before the run | Value proposed from this section |
|---|---|
| Score | Refit without frames_per_char on the T15 calibration items (seed-0 split, 340 fitted, LTT on 204). Hash the file. |
| Precision gate | CP95 upper ≤ 0.05, ≥ 60 labelled commits, grid 0.995 → 0.900 in steps of 0.005. Choose scan or strict now. Strict is the honest choice. |
| Labelled items | Exactly which items count (check blocks only, or also the session 1–16 items decoded by the retrained decoder), in arrival order |
| Per-session block rule | Kept as registered (walk 1.00 → 0.90, n_min 3) |
| Endpoint | Precision among commits and coverage on phase C of sessions 17–24, with the T-V / T-F / T-P labels of [plan §9c](../../experiments/2026-12-04-commit-guard-v2/plan.md) |
| T15 control | The same frozen rule replayed on T15 FB seeds 2 and 3 with a pre-registered coverage floor. The two seeds differ (12.4% vs 1.9%). FB must be decoded again, because its per-session decoders are not kept. |
| Expected label | T-V (abstention) unless fixes 3–4 are added. State this before the run. |

**Label caveat.** Sessions 17–24 hold 8 check blocks, about 360 labelled items. On T15 FB the gate needed 585 and 945 labelled items before it opened. With block labels only, the gate will probably never open on sessions 17–24, so the test can show safety (T-V) but not coverage. To test coverage, pre-register one of these: (a) count labels from sessions 1–16 decoded by the retrained decoder, or (b) accept T-V as the expected outcome.

## 10. Per-person input layer on the frozen T15 decoder (2026-12-11, P19-06)

**Status.** Exploratory: T12 was seen before. CPU only. [Plan and results](../../experiments/2026-12-11-per-person-input-layer/results.md); concept: [per-person input layer](../concepts/per-person-input-layer.md).

**Question.** Does a 512 × 512 input layer, fitted on 5% of T12 data (480 of 9,660 trials) in front of the frozen T15 base decoder, raise T12 accuracy and make s_1 honest? The scoring code reproduces sections 1 and 9b exactly on the T12-trained decoder (ECE 0.242 frozen, 0.135 drop).

| Decoder (all 1,760 items) | PER | WER | First-word acc. | Gate passes | Frozen s_1: ECE (eligible) | n at s_1 ≥ 0.90 | Drop s_1: ECE (eligible) |
|---|---:|---:|---:|---:|---:|---:|---:|
| T12-trained (sections 1, 9b) | 0.293 | 0.448 | 0.540 | 1,637 | 0.242 | 949 (22.3% wrong) | 0.135 |
| Frozen T15, no input layer | 0.933 | 0.986 | 0.014 | 192 | 0.121 | 1 | 0.126 |
| Frozen T15 + input layer | 0.720 | 0.984 | 0.111 | 54 | 0.212 | 0 | 0.397 |
| Same, shuffled labels (control) | 0.838 | 1.091 | 0.041 | 12 | 0.377 | 0 | — |

Over all items with a finite s_1 (gate ignored, descriptive), the input-layer decoder gives ECE 0.051 (mean s_1 0.127 against accuracy 0.112). The drop score is strongly underconfident on it (mean 0.003). A longer fit (56 epochs) changes little (PER 0.707, first-word accuracy 0.118).

> **Our take:** the input layer helps a little (PER 0.93 → 0.72; about half of that gain also appears with shuffled labels) but stays far from usable. The guard is not overconfident on it: it abstains on 97% of items and no score reaches 0.90. So this decoder does not reproduce the T12 situation of section 1 (a strong decoder plus a T15-fitted score), and it cannot show whether an input layer fixes calibration. The confirmatory run ([P19-11](roadmap-standard.md#p19-11-t12-confirmatory-run-with-the-frozen-fixes)) should keep the T12-trained decoder. A transferred decoder needs more than an input layer on a one-person trunk: a data-dose curve, unfrozen last layers, or a multi-person trunk ([P19-05](roadmap-standard.md#p19-05-multi-person-decoder-and-guard-for-new-person-onboarding)).

## Related

- [Next commit-guard design](next-commit-guard-design.md) — the design that fixed the 0.90 floor and the block rule.
- [Confirmatory test on T12](confirmatory-t12.md) — the earlier T12 test (0 commits).
- [Learn then test](../sources/learn-then-test.md) — the block certification method.
- [B2T '25 copy task](../sources/brain-to-text-25-copytask.md) — the T15 data.
