---
title: P14-65 willett-hw v2 (tuned R recipe), a Tatoeba LM without the emg2qwerty filter, and new guards - pre-registration
type: experiment
task: P14-65 (gap 240), LM option C of the P14-67 audit, aim P14-47 (gap 138)
updated: 2026-11-29
---

# P14-65: `willett-hw` v2 with new LM and new guards (pre-registration, 2026-11-29)

Roadmap: P14-65 (gap 240); the LM option C of the [licence audit](../../docs/weights-licence-audit.md#willett-hw-the-language-model-file-is-on-hold); aim P14-47 (gap 138). User decisions of 2026-11-29: (1) repackage `willett-hw` with the tuned R recipe of P15-50; choose the checkpoint by val CER only; give new and old test CER; keep the old version. (2) Rebuild the character 6-gram LM from Tatoeba with the Willett blocklist only (no emg2qwerty prompt filter; nothing derived from emg2qwerty enters the release), then calibrate new guard versions with the recipe and checks of the shipped guards.

This plan is committed **before** any val or test number of this work is computed. Known at this time: the P15-50 results (`5069baf`; stored per-run val curves and test CER, e.g. R-ball-s0 test CER 0.180), the shipped `willett-hw` v1 numbers, and the structure of the stored checkpoints (`best.pt` of R-ball-s0 has step 6,000, the same step as `final.pt`). No number below is computed by this work yet.

## 1. Decoder (P14-65)

| Item | Rule |
|---|---|
| Candidates | the 10 stored checkpoints (`best.pt`, `final.pt`) of the 5 stage-2 R+ runs of P15-50 (`derived/p15-50/s2/R/runs/R-ball-s{0..4}`, recipe LR 5e-4, 6,000 steps). Each run's `licence.json` must say `research_only: false` (clean track) |
| Choice (val only) | the lowest stored val CER at the checkpoint's step (`metrics.jsonl`; the val blocks, 106 sentences). Ties: `final.pt` before `best.pt`, then the lower seed. No test number is read for the choice |
| Confirm | export to the NumPy release format (`tools/pretrained/export_weights.py`, CPU torch). D1: NumPy vs PyTorch-CPU log-probs on the first 10 val sentences, max abs diff <= 1e-3. D2: NumPy greedy val CER within 0.002 of the stored val CER. If D1 or D2 fails: stop and report |
| Package | a new model `willett-hw-v2` (manifest version "2", own cache folder). `willett-hw` v1 stays unchanged and available |
| Primary readout | greedy test CER on the 80 test blocks (pooled), next to v1 (0.3051). Descriptive: per-sentence paired bootstrap CI95 of v1 - v2 (10,000 resamples, seed 0) |

Split: the P15-08 split (salt `fidetype-p15-08-2026-11-19`; test = last block per session, 80 sentences; val = 106; pool = 781), recomputed as P14-41 and checked equal to `derived/p15-08/willett/splits.json`.

## 2. LM (option C)

Recipe = the P11-11 / P15-38 build (`experiments/2026-11-08-lm-beam/build_lms.py`: Tatoeba English export, normalised, de-duplicated, permutation seed 20261108, the project's own `corpus.py` sentences removed, 5,000 held-out, 600,000 train, order 6, modified Kneser-Ney) with **one** extra block: every Willett handwriting text (all trials of the 10 `sentences.mat` files, normalised), exact match plus containment both ways for texts of >= 15 characters. **No emg2qwerty file is read** (the code does not open any emg2qwerty path). File: `eng_tatoeba_6gram_mkn_noWillett.npz` (local only).

| Check | Pass if |
|---|---|
| LM0 | the same code with an empty Willett block gives arrays and header equal to the shipped base LM `eng_tatoeba_6gram_mkn.npz` (the t15 text file) |
| LMa | 0 Willett texts exactly in the LM train or held-out text |
| LMb | 0 LM train or held-out sentences hit a Willett text by the containment rule |
| LMc | no emg2qwerty input: the build reads only the Tatoeba export, the Willett `sentences.mat` files and `fidetype.streams.corpus` (recorded list of opened inputs) |

If LM0, LMa, LMb or LMc fails: no LM readout and no guard of v2 is packaged.

## 3. Guards (same recipe as the shipped v1 guards)

Inputs (as P14-41): val and test log-probs of v2 on real, time-shuffled (the P14-41 generators, seed 0) and zero input; frame-shuffled and near-uniform test inputs with the P14-41 generators. Extra time-shuffled val draws d = 1..10 (generator `sha256("p14-65|ts|<d>|val|<i>")`) for the threshold rule of step G2.

| Step | What (val only for every fit) | Source recipe |
|---|---|---|
| G1 | LM readout gate: form C5 fixed (logistic score over peak, neg_entropy, nb_share, kps, log(1 + n_keys); k_min 1; r_max = 2 x the largest real kps), `ScoreGate.fit("logit", ...)` on the 66 non-LTT val positions S (the `_split(106)` sizes, seed-0 permutation), real vs time-shuffled d = 0. No candidate selection | P14-49 (C5) |
| G2 | `lo` = `quantile_lo(real S scores (66), null scores (66 x 11: d = 0..10), q 0.03, null_q 0.99)` | P14-58 / P14-59 |
| G3 | built-in guard: `fidetype.trust.calibrate` on the 106 val sentences, `null_inputs` = 106 time-shuffled val inputs, alpha 0.05, delta 0.1, seed 0, built-in decoder (beam 16), `decoder_name` `fidetype-willett-hw-v2`, version "2" | P14-41 |
| G4 | LM guard: the same call with `decode_fn` = gated LM readout (G1 + G2 gate, LM settings w 0.5, bonus 1.0, beam 8, prune -8, 8-best), `decoder_name` `fidetype-willett-hw-v2-lm-f`, version "1" | P14-49 / P14-59 |
| G5 | `coherence` offer gate of each guard: tau = the smallest `coherence` over the real S offers (feature `coherence` only, no other feature or tier) | P14-54 tier 1 / P14-59 |
| G6 | direction offer gate `lm_beam_direction >= 0` (fixed threshold 0, not fitted), with the new LM, after the coherence gate | P5-37 / P14-60 |

### Rules (each guard separately)

| Id | Pass if | Source |
|---|---|---|
| R-cal | calibrate does not refuse; the three commit controls (uniform, frame-shuffled, user) pass | P14-41 |
| R-S | the P5-31 rule on S passes with `coherence >= tau` (selection nulls: 300 uniform, 300 frame-shuffled, 66 user; seed 5454) | P14-54 |
| R-OC | `recheck_offer_control` of the guard with the full gate list (G5, G6) passes the P5-31 rule for all three controls; `commits_match_sheet` true. This block goes into the manifest as `offer_control` (verdict must be `pass`) | P5-31 / P14-56 / P14-60 |
| R-P1 | pool (781 sentences, decoder-seen): `rev_out` (`lp[::-1]`) offers with both gates <= 39 / 781 | P5-37 P1 |
| R-P2 | pool: real offers removed by the direction gate <= 39 / 781 (reference: coherence only) | P5-37 P2 |
| R-C | P5-37 checks C1 (`D(real) = -D(rev_out)`, 1e-9) and C2 (both-gate action = coherence action, then withhold if D < 0) on the pool real and `rev_out` inputs | P5-37 |
| R-null | test: commits on time-shuffled, zero, frame-shuffled and near-uniform input <= 4 / 80 each; wrong commits on these = all their commits | P14-41 V6 / P14-59 G2 |
| R-gate (LM guard only) | readout level, test: real gated <= 4 / 80; the gated readout emits text on time-shuffled, zero and uniform input <= 4 / 80 each | P14-59 G3 |
| R-off (test) | gated guard offers on time-shuffled, zero and uniform input <= 4 / 80 each; real offers removed by the offer gates <= 4 / 80 (descriptive if the guard commits); frame-shuffled offers pass the P5-31 rule against the real test offers | P14-54 R4-R6 |

**Ship rule (fixed now):** a guard of v2 is packaged only if all its rules pass. A guard that fails is not packaged, and the reason is reported. The LM readout of v2 is packaged only if LM0-LMc and R-gate pass. Every v1 file and manifest value stays unchanged in every case.

## 4. P14-47 (aim)

P14-47 is met only if a packaged v2 guard is certified (LTT feasible), commits on the test blocks (commits > 0) with a non-vacuous safe WPM v0.1, and passes the null controls (commits and offers). The calibrate split of 106 val sentences gives 40 LTT items, and alpha 0.05 / delta 0.1 needs at least 45. So with this split we **expect "not feasible"** for both guards, whatever the decoder. We do not change the split, alpha or delta here (that would be a new pre-registration). Reported: `feasible`, `n_ltt`, `n_ltt_min`, LTT commits; test commits, wrong commits (Clopper-Pearson CP95), offers, withholds, safe WPM v0.1; descriptive: right top-1 texts among the 40 LTT items and the 80 test offers, and the number of val sentences a feasible split would need.

## 5. Reported numbers

Greedy test CER v2 vs v1; greedy val CER v2; LM readout test CER (ungated, gated) v2, with the v1 values (0.1743 / 0.1769) beside it; test overlap of the new LM (exact and containment, expected 0); for each guard: config_id, sheet (feasible, n_ltt, controls), tau, offer-control counts, pool P1/P2, test counts per input. Aggregates only in `results/`.

## 6. Run

CPU only (`HIP_VISIBLE_DEVICES` and `CUDA_VISIBLE_DEVICES` = -1, a GPU job runs), at most 2 processes, 2 threads each, below-normal priority, detached, logged, resumable (each stage writes a checkpoint and skips finished work; a `STOP` file stops it). Derived outputs (weights, LM, log-probs, per-item records, guard files) stay local in `C:\Users\zhang\bci-data\derived\p14-65\` and the local model cache `C:\Users\zhang\bci-data\pretrained\willett-hw-v2\` (new folder). No file of `derived/p15-49` is opened. Estimated CPU time: about 4-5 h in total, no single stage above about 1.5 h; peak memory below 3 GB. If a stage would need more than about 3 h or 8 GB, it stops and the estimate is reported.

## Amendments

**A1 (2026-11-29, LMc input list; written down 2026-12-02).** The first `lm` run failed LMc on two files only: the Python standard-library archive `python312.zip` and `numpy-*.dist-info/direct_url.json` (both opened by the Python runtime at import, not by the build). Change: files under `sys.prefix` and `sys.base_prefix` (the Python runtime and its installed packages) are left out of the LMc input list; the repo `src/` and `experiments/` rules are unchanged. The second run passed LM0, LMa, LMb and LMc with the same LM file (SHA-256 `849fbee0...`, equal in both runs). No decoder, guard or test number was known at the time of the change. The report also writes data paths relative to `<bci-data>` (the data folder is a junction to another drive).

## Licence

Willett data CC0 1.0 (the R+ runs are random-init, clean track). LM text: Tatoeba contributors, CC BY 2.0 FR (attribution required). Our code Apache-2.0. No weights, LM file, log-probs or text go into git; the manifest holds SHA-256 values and sizes only. Nothing is uploaded, tagged or released.
