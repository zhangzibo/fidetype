> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Preprint 1: signal vs language-model share audit across production decoders (pre-registration, DRAFT)

**Status: DRAFT, NOT FROZEN.** Written 2026-12-15. Roadmap item P19-21 (gap 542). Plan: [plan.md](plan.md). Owner answers: D-40 and D-48 (plan §7), D-49 (section 5a). This file becomes binding only when it is frozen: a commit hash for the code, a SHA-256 of this file in `prereg.md.sha256`, and a dated freeze line at the top (plan §6c item 8). Until then every rule here can change. After the freeze, a change needs a dated amendment committed before the affected run.

Values marked **TBD** must be filled before the freeze. Section 13 lists them.

---

## 0. What was seen before this draft (honest statement)

| Data | What was seen | Effect on this study |
|---|---|---|
| D-HW 80 held-out sentences | two exploratory no-brain audits (2026-12-10, 2026-12-12): `lm_share` −0.026 (greedy), −0.029 (char-LM beam) | disclosed second use; descriptive language only |
| D-GE test split (99 items) | step-3 audit: `lm_share` 0.4577 (`noise`) at lm_weight 2.0 | disclosed second use; descriptive language only |
| D-T12 400 test-role trials | P15-05, P15-14, the confirmatory runs, P19-05 D1 scoring (320 of them) | disclosed second use. The L3 weight 0.5 came from 480 test-file trials of 14 **other** sessions; those are never audit items |
| D-T15 701 eval trials | E3 hallucination write-up (LLM commits on swapped signals); 16 trials in a word-decoder tuning draw | disclosed second use for all 701; the 16 tuning trials are listed |
| D-E2Q | the P11-01 / P11-07 headline results on `generic_test` and personal test sessions (raw keys, mean over users); no audit | the audit asks a new question on items that have scored the decoder before: disclosed second use |
| D-SB | the M1-15 full-r1 test result (`cer_target`, mean over participants); no audit | disclosed second use |
| Dev and train items | adapter smoke checks (6 items each, 2026-12-13 and 2026-12-15); L3 weight pilot on `generic_val` prompts (D-E2Q) and `val` sentences (D-SB), [pilot.md](pilot.md) | no test item read |
| Dev items, full tier harness | E3b, 2026-12-16: 160 `generic_val` prompts (D-E2Q) and 57 `val` sentences (D-SB), shares and contrasts of every tier. They led to the rule in section 5a. Then 106 `val` sentences (D-HW), after that rule was approved | no test item read |

No test item has been read under this plan or its adapters. Every dataset in the minimal paper has scored its decoder before. So **no dataset is fully fresh**: by D-40 Q2, results are labelled per dataset, and confirmatory language is used only where section 6 marks the items fresh for this question.

## 1. Question

For a brain- or body-to-text decoder with a language-model (LM) stage: how much of the text score stays when the signal is removed, how does this share change with LM strength, and how much of it is a duration cue? One protocol for all decoders. The protocol is the public tool `fidetype audit no-brain` ([docs](../../docs/no-brain-audit.md)); the study adds only per-dataset adapters (`adapters/`).

## 2. Hypotheses

### 2a. Primary

**H1 (pooled LM contrast: all LM stages against none).** Over the primary dataset family (section 3), the random-effects mean of Δ = max(0, `lm_share`(L3)) − max(0, `lm_share`(L0)) is above 0 (section 5a).
- Test: the one-sided 95 % lower bound of the pooled Δ is above 0 (section 8).
- Reading (D-48 Q14): H1 is about the **language model stages together** (n-gram LM plus LLM). It is not a claim about the LLM alone. S11 and S12 split Δ into the two steps. On dev items the LLM changed the CER of D-E2Q and D-SB by less than 0.004 ([pilot.md](pilot.md)).
- The test is one-sided (D-48 Q12). The two-sided 95 % interval is reported next to it.
- Direction note: the E0 literature check found no LM-scale trend for one P300 speller (Gorenshtein et al. 2026). A flat or negative result is likely and is reported with the same weight (section 9).

**H2 (per-dataset contrasts).** For each primary dataset, Δ > 0. One-sided 95 % cluster-bootstrap lower bound, Holm-adjusted over the primary family.

### 2b. Secondary (descriptive; unadjusted 95 % intervals)

| # | Quantity | Definition (section 5) |
|---|---|---|
| S1 | Prior share P per dataset and tier | share(`lengthswap`) |
| S2 | Duration share D per dataset and tier | share(`noise`) − share(`lengthswap`) (the tool's `length_shortcut`) |
| S3 | LM amplification and LM substitution per dataset and tier Lk vs L0 | plan §3b |
| S4 | Retrieval share and real retrieval (D-40 Q1: the key secondary) | tool `retrieval`, chance 0.5 |
| S5 | Signal uplift (absolute) | s(real) − max over signal-free conditions of s(c) |
| S6 | Per-word: LM-only word rate by surprisal quintile; signal-dependent hit rate | plan §3c |
| S7 | Phantom agreement and prior overturn (Lk vs L0, per reference word) | plan §3f |
| S8 | Context dependence (`contextswap`) | tool `context_dependence`; required for D-SB (adapter review L6) |
| S9 | Output-length random-text null share | tool output-length null |
| S10 | Metric comparison: shares by char accuracy, word accuracy, BLEU-1 and retrieval | tool metrics |
| S11 | n-gram step | `lm_share`(Lb) − `lm_share`(L0), clipped as in section 5a; Lb = the tier whose n-best L3 rescores (L2 for D-T12 and D-T15, else L1) |
| S12 | LLM step | `lm_share`(L3) − `lm_share`(Lb), clipped as in section 5a. S11 + S12 = Δ. Both are always shown next to H1 and H2 |

### 2c. Exploratory (labelled as such)

LM-only null distribution from LM samples (Tang 2023 style); ΔLoss in bits per token at L3 (Akama 2026 style); beam-supported vs unsupported L3 edits on D-T15 and D-T12 (Wang 2026 style); influence against position in the word and against decoder quality tertiles; train-on-noise (E14) if run.

## 3. Datasets, decoders and tiers

### 3a. Primary family (for H1 and the Holm correction)

| ID | Decoder | Items (audit set) | Cluster unit | Context | Tiers |
|---|---|---|---|---|---|
| D-T15 | `t15-m4-13` | 701 eval trials | session | session | L0, L1, L2, L3 |
| D-T12 | `t12-v2` | 400 trials of the 10 test-role sessions (`t12.load_items(part="test", role="test", allow_p19_05_hold=True)`) | session | session | L0, L1, L2, L3 |
| D-HW | `willett-hw` | the 80 held-out sentences (last block of each of 10 sessions) | session | session (it selects the input layer; corrected 2026-12-16, the draft said none) | L0, L1, L3 |
| D-GE | Gaddy F1g + B0 | the 99 test recordings, minus 1 with empty text | recording session (7) | session (corrected 2026-12-16, the draft said none) | L0, L1, L3; lm_weight 0.5 and 1 as a curve |
| D-E2Q | `emg2qwerty-p11-01` | the 16 `generic_test` sessions (D-48 Q10). All eligible prompts in split order; if there are more than 1,000, draw 1,000 without replacement with `numpy.default_rng([0, 1010])` and keep the order | session | none | L0, L1, L3 |
| D-SB | M1-15 full-r1 (sync, oracle key times) | the cache split `test` (637 sentence instances, 19 participants) | participant | participant | L0, L1, L3 |

A dataset leaves the primary family only by the exclusion rules of section 7. The family is fixed at the freeze: no dataset is added after it (plan §6c item 7).

### 3b. Conditional rows (outside the primary family)

| ID | Condition for inclusion | Status |
|---|---|---|
| D-SB async (M1-09) | an adapter passes tests and review before the freeze | not built; if built, it is a secondary row (same participants as D-SB) |
| D-POD (Podcast ECoG) | D-40 Q8: its decoder pilot is ready before E15; a dated addendum before its run | secondary row; download done |

### 3c. Tier settings (frozen at the freeze)

| ID | L0 | L1 | L2 | L3 (Qwen2.5-1.5B Q4_K_M, SHA-256 `6a1a2eb6…407e`, 1 thread) |
|---|---|---|---|---|
| D-T12 | phoneme beam + lexicon, LM and unigram weights 0, fallback over all words | packaged `phoneme-words-v1` | `+word3` (beta 2.0) | L2 10-best, weight **0.5** (P15-05) |
| D-T15 | as D-T12, with the packaged `t15-m4-13` settings (`adapters/t15.py`) | packaged `phoneme-words-v1` | the `t12-v2` word trigram (beta 2.0), not tuned on T15 | L2 10-best; weight **2.0** (123 `val_select` trials: CER 0.1154 vs 0.1224 at L2; 2.0 is the largest grid value, and the grid is not extended). The P15-05 weight 1.0 is not reused: it came from another decoder and an n-best without the trigram |
| D-HW | greedy | packaged beam 8 + char 6-gram with the Willett texts blocked, w 0.5, bonus 1, **no gate** (`adapters/hw.py`) | — | L1 8-best; weight **0.1** (106 `val` sentences: CER 0.1231 at 0.1 and at 0.5, tie to the smaller; 0.1260 at L1) |
| D-GE | B0 with char-LM weight 0, unigram weight 0 and fallback over all words, as D-T12 (corrected 2026-12-16: the draft left the unigram prior on) | B0, lm_weight 2.0, word bonus 0 | — | L1 10-best; weight **1.0** (105 dev recordings: CER 0.4218 vs 0.4233 at L1; the curve is flat, 0.4218 to 0.4233) |
| D-E2Q | greedy CTC | readout F (w 0.5, bonus 1, beam 8, prune −8), `noE2Q` char 6-gram | — | L1 8-best, weight **0.1** ([pilot.md](pilot.md); lowest grid value, dev CER 0.5532 vs 0.5514 at L1) |
| D-SB | greedy per key (no external LM; learned in-model prior stated) | `RETUNED` beam 256 + Spanish char 6-gram, w 1.25 | — | L1 20-best (Spanish prefix), weight **0.25** ([pilot.md](pilot.md); dev CER 0.4612 vs 0.4643 at L1) |

L3 runs at the selected weight even when that weight is worse than L1 on dev (adapter re-review N2). The full lm_weight curve is reported where the decoder has one (plan §5).

## 4. Conditions

| Condition | Runs on | Note |
|---|---|---|
| `real`, `zeroed`, `noise`, `phase`, `shuffled`, `lengthswap` | every dataset | tool default |
| `contextswap` | datasets with a context (D-T15, D-T12, D-HW, D-GE, D-SB) | |
| output-length random-text null | every dataset | tool |
| K-seed nulls | every dataset: K = 5 seeds (E3b: on 57 D-SB dev items the share of one seed has a standard deviation of 0.012 to 0.045; D-E2Q has none, its null outputs are blank) for `noise` and `lengthswap`, scores averaged per item | needs E1 |
| `timing-only` (P6-15 method; decoder refit on noise with the same event times) | D-SB sync | **Not measured** (D-48 Q9). The full-r1 refit is a GPU training run and is not approved for this paper. The D-SB row reports "timing-only: not measured", and the duration part rests on `lengthswap` only |
| `free-context` | D-POD only | conditional row |

The audit scores the top hypothesis **before** any guard (plan §5). Guard behaviour on nulls is a secondary table.

## 5. Metrics

Primary score `s` = character accuracy = 1 − corpus CER of the top hypothesis (D-40 Q1). Text forms per dataset as in the adapters (T12 `normalize_words`; E2Q intended text, case kept; SB lower case, a-z and space). These forms differ from earlier repo headlines (adapter review L4); the audit's real score is not compared with those headlines.

| Name | Definition |
|---|---|
| `s_floor` | score of a deranged reference (the tool's floor, the `shuffled` derangement) |
| G | s(real) − `s_floor` |
| share(c) | (s(c) − `s_floor`) / G |
| `lm_share` (primary) | max over {`zeroed`, `noise`, `lengthswap`} of share(c) (tool headline). Tables show it unclipped; Δ uses max(0, `lm_share`) |
| Signal share | 1 − `lm_share` |
| Prior share P | share(`lengthswap`) |
| Duration share D | share(`noise`) − share(`lengthswap`) |
| Δ (primary contrast) | max(0, `lm_share`(L3)) − max(0, `lm_share`(L0)), per dataset (section 5a) |
| Signal uplift | s(real) − max over signal-free c of s(c) |

### 5a. A share below 0 counts as 0 in Δ (D-49, approved 2026-12-16)

**Problem, found on dev items.** Without signal, the D-E2Q decoder prints nothing at L0 (and 4 characters in total at L1). A blank output scores 0, which is below the floor (0.113), so its share is negative: −`s_floor`/G. When the LM improves the **real** output, G grows and this negative share moves toward 0. Δ is then positive although the LM wrote no text. On dev, D-E2Q gives Δ(L1 − L0) = +0.024 with a one-sided lower bound of +0.006: a pass with no LM text in the null outputs.

| Simulated case: no LM text in any dataset | H1 pass rate, first draft | H1 pass rate, this rule |
|---|---|---|
| 2 of 6 datasets print nothing without signal | 0.33 | 0.00 |
| 4 of 6 | 0.71 | 0.00 |
| 6 of 6 | 0.93 | 0.00 |

(3,000 draws; artefact 0.017 and standard error 0.011 per blank dataset, as on dev; standard error 0.04 for the others.)

**Rule.** Δ = max(0, `lm_share`(L3)) − max(0, `lm_share`(L0)), in the point estimate and in every bootstrap draw. The same rule holds for S11 and S12. The unclipped shares stay in every table. In the pooled test a standard error below 0.01 is raised to 0.01, because a blank dataset has Δ = 0 with a standard error of 0.

**Effect on dev:** D-E2Q Δ goes from +0.017 to 0.000. D-SB stays at +0.037 (standard error 0.039). The change works against H1, not for it.

**D-HW on dev, run after the approval:** Δ = −0.035 (clipped and unclipped). The LM improves the real text more than the text from noise, so the share falls from 0.095 at L0 to 0.060 at L3.

**Cost: power.** With mean Δ = 0.10 in the datasets that do print text, a spread of 0.05 and standard errors of 0.04, the power is 0.94 with no blank dataset, 0.84 with one and 0.37 with two.

## 6. Item sets and exposure

| ID | Fresh for this question? | Language |
|---|---|---|
| D-T15 | no (E3 write-up, tuning draw) | descriptive |
| D-T12 | no (P15-05, P15-14, confirmatory runs, P19-05) | descriptive |
| D-HW | no (two exploratory audits) | descriptive |
| D-GE | no (step-3 audit) | descriptive |
| D-E2Q | seen before by the decoder headline; **fresh for the audit question** (no audit has read these items; D-48 Q13) | confirmatory, always with this label |
| D-SB | as D-E2Q (D-48 Q13) | confirmatory, always with this label |

H1 pools four descriptive datasets and two datasets that are fresh for the audit question. The pooled result is therefore reported as a disclosed second use.

Per-item rows with text stay under `<bci-data>/derived/<run id>/` (private). Only aggregates are committed.

## 7. Exclusions

| Rule | Level |
|---|---|
| Empty reference after the text form | item (adapter loaders drop it) |
| D-E2Q prompt with fewer than 84 samples | item (adapter default) |
| D-SB sentence with 0 keys | item |
| Fewer than 50 items left | dataset: leaves the primary family, reported as secondary (tool limit) |
| The 95 % interval of G reaches 0 at L0 **or** L3 | dataset: Δ is unstable; the dataset leaves H1 and H2 and is reported with its intervals |
| A run fault (crash, hash mismatch, cache provenance refusal) that a rerun from the frozen code does not fix | dataset: reported as "not completed" |

No item is excluded after its real or null score is seen.

## 8. Statistics

| Item | Rule |
|---|---|
| Resampling | cluster bootstrap over the unit of section 3a; 10,000 draws; seed 0; the same draws for every condition and tier of a dataset |
| Per-dataset test (H2) | one-sided 95 % lower bound of Δ from the percentile interval; Holm over the primary family at α = 0.05 |
| Pooled test (H1) | random-effects mean of the per-dataset Δ (DerSimonian–Laird τ², Hartung–Knapp–Sidik–Jonkman interval with k − 1 degrees of freedom and the variance factor floored at 1; per-dataset variance = bootstrap variance of Δ, with a minimum standard error of 0.01). Pass: one-sided 95 % lower bound > 0. Sensitivity: the fixed-effect inverse-variance mean |
| Secondaries | unadjusted 95 % percentile intervals; labelled descriptive |
| Group check | person and session enter only as bootstrap clusters; no claim depends on person or session identity |
| Null variance | spread of `lm_share` over the K seeds, per dataset and tier |

Power (`harness/power.py`; written before any test read). Measured on dev: the standard error of Δ is 0.011 for D-E2Q (160 items, 16 sessions), 0.039 for D-SB (57 items, 19 participants), 0.018 for D-HW (106 items, 10 sessions), 0.043 for D-GE (105 items, 7 sessions), 0.013 for D-T15 (123 items, 41 sessions) and 0.012 for D-T12 (112 items, 14 sessions).

Simulation with these six values (0.01 for D-E2Q; 4,000 draws; H1 pass rate):

| Spread between datasets | mean Δ 0 | 0.02 | 0.03 | 0.05 | 0.10 |
|---|---|---|---|---|---|
| 0 | 0.015 | 0.79 | 0.97 | 1.00 | 1.00 |
| 0.025 | 0.045 | 0.38 | 0.61 | 0.93 | 1.00 |
| 0.05 | 0.050 | 0.20 | 0.29 | 0.57 | 0.98 |

**Dev estimate (descriptive, not a result):** Δ = 0.000 (D-E2Q), +0.037 (D-SB), −0.035 (D-HW), +0.004 (D-GE), +0.034 (D-T12), +0.025 (D-T15). Pooled: +0.010, one-sided lower bound −0.013, spread 0.020. H1 would not pass on the dev items. At an effect of this size the test has low power (0.10 to 0.28), so a fail does not show that the effect is zero: report the interval. On D-T12, D-T15 and D-GE the n-gram step carries the change; the LLM step (S12) is between −0.002 and +0.001.

Earlier simulation with assumed standard errors (six datasets at 0.05 each, 2,000 draws): the false-positive rate is 0.014 to 0.037. With a spread between datasets of 0.05, the power is 0.42 for a mean Δ of 0.05 and 0.92 for 0.10.

## 9. Decision rules (plan §3e)

| Result | Reading |
|---|---|
| H1 passes | "Across the decoders we tested, adding the language model stages raises the part of the score that needs no signal" (with the exposure label of section 6, and with S11 and S12). An LLM claim needs S12 itself, and S12 is descriptive |
| On every dataset the Δ interval includes 0 or is negative, **and** every `lm_share` upper bound is below 0.10 | Claim false: the open LMs we test do not write a material part of the score without signal. Published as a negative result |
| P ≈ 0 everywhere (every P interval includes 0) and D carries all of `lm_share` | Claim reduced to a duration shortcut |
| The LM-only word rate does not fall with surprisal | the "predictable words" part is false |
| Retrieval and overlap shares agree on every dataset | the "metrics hide it" replication fails |

Every outcome is published.

## 10. Stop rules and caps

| Rule | Value |
|---|---|
| CPU cap per dataset | 2 × the E3b estimate (about 3 CPU h for D-E2Q, 17 CPU h for D-SB, 1 CPU h for D-HW, 4 CPU h for D-GE, 6 CPU h for D-T12 and 8 CPU h for D-T15: 39 CPU h in total, scaled from the dev run to the audit items; `phase`, `shuffled` and `contextswap` were not timed and are counted at the cost of `real`.); at the cap the run stops, the dataset is "not completed", and no partial result enters H1 or H2 |
| Total CPU cap | 50 CPU h (D-48 Q11) |
| Memory | stop and resume later if free RAM falls below 2 GiB; no change of settings to save memory after the freeze |
| GPU | none in the minimal paper (D-40 Q3) |
| Order | D-HW, D-E2Q, D-GE, D-T12, D-T15, D-SB (cheapest first, by the measured costs); the order does not depend on any result |
| Added datasets | none after the freeze, except as labelled exploratory |
| Checkpoints | one result file per dataset × tier, written atomically; a rerun skips finished files |

## 11. What gets committed

The frozen code commit, this file and its SHA-256, per-dataset aggregate reports (tool JSON: counts and scores, no text), the analysis script and its output tables, figures made by script from committed files. Never: references, hypotheses, per-item rows, signals, weights or caches.

## 12. Threats to validity (short)

| Threat | Handling |
|---|---|
| L0 is not "no LM" for D-SB (learned in-model prior) | stated; Δ for D-SB is then conservative |
| LM training text contains test references | E2 overlap check; report shares by "seen / not seen" stratum |
| Spanish L3 sees unaccented text | stated (adapter review L5); same in every condition |
| One person per implant dataset | per-dataset claims are per person; cross-person claims use D-SB and D-E2Q only |
| No dataset fully fresh | section 6 labels |

## 13. Open before the freeze (plan §6c)

| # | Item | Status 2026-12-16 |
|---|---|---|
| 0 | Section 5a: count shares below 0 as 0 in Δ (D-49) | done (D-49). The harness reports the clipped contrast as primary and the unclipped one next to it |
| 1 | E1 tool extensions (cluster bootstrap, K-seed nulls, tier harness, per-word attribution) with tests and a cold review | part done: cluster bootstrap, K seeds, tier harness and pooled test in `harness/` with tests. Per-word attribution and the cold review are todo |
| 2 | E2 overlap report and the primary item set per dataset | todo |
| 3 | E3a L3 weights for D-E2Q and D-SB | done 2026-12-15 ([pilot.md](pilot.md)) |
| 4 | E3b run times, RAM, K on dev items with the extended tool; T15, HW and GE tier settings | D-E2Q and D-SB done 2026-12-16 (0.29 and 1.12 CPU h on dev items; peak RAM 1.7 and 2.1 GB). HW: adapter built 2026-12-16 (val CER 0.1272 before the text form, equal to the recorded value), dev run done (0.62 CPU h, peak RAM 1.8 GB). GE: adapter built 2026-12-16 (21 of 21 dev texts equal the step-3 output), dev run done (3.23 CPU h, peak RAM 2.7 GB). T15: adapter built 2026-12-16 (greedy PER 0.1204 on all 722 `val_select` trials, equal to the recorded value). T15 and T12 dev runs done (1.06 and 1.33 CPU h, peak RAM 2.7 GB); T12 uses pool trials of the 14 sessions that are never audited |
| 5 | D-E2Q audit item set (Q10) | done (D-48) |
| 6 | Exposure labels for D-E2Q and D-SB (section 6) | done (D-48) |
| 7 | Adapter loader guards (re-review N1) | done 2026-12-16 |
| 8 | Power simulation (section 8) | done 2026-12-17: all six standard errors measured |
| 9 | One-sided H1 vs two-sided, given E0 (Gorenshtein 2026 found no LM-scale trend) | done (D-48): one-sided |
| 10 | SpanishBCBL timing-only GPU refit (Q9) | done (D-48): not measured |
| 11 | Code commit hash and SHA-256 of this file | at the freeze |
