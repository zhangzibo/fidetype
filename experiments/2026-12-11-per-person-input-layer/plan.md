---
title: "P19-06 plan: per-person input layer on the frozen T15 decoder (T12)"
status: EXPLORATORY
written: 2026-12-11 (before any fit or decode of this experiment)
roadmap: P19-06 (gap 524), under P19-01
---

# P19-06 plan: per-person input layer on the frozen T15 decoder

**Status: EXPLORATORY.** T12 was seen before (commit guard v2 replay, the [T12 analysis](../../wiki/questions/why-the-guard-failed-on-t12.md) sections 1-9). This run cannot confirm a claim. It tells us whether the idea is worth a confirmatory run ([P19-11](../../wiki/questions/roadmap-standard.md#p19-11-t12-confirmatory-run-with-the-frozen-fixes)).

## 1. Question

Does a small per-person input layer on the **frozen** T15 base decoder, fitted on 5 % of T12's labelled data,

- (a) improve T12 accuracy, and
- (b) make the guard's confidence score s_1 honest on T12 (ECE; error at s_1 ≥ 0.90 / 0.95 / 0.99; AUROC),

compared with no input layer, and with the Fix 2 score (frames_per_char dropped)?

## 2. Design

| Item | Choice |
|---|---|
| Decoder | E2 base decoder `<bci-data>/derived/p15-49/base/final.pt` (T15, sessions 0-7; hash-checked by `cg2.Ctx`). All trunk weights frozen. Lookahead 0, eval mode. |
| Input layer | One affine map A (512 × 512) + c (512), then the decoder's own softsign, in the place of the T15 day layer. One layer for the whole person (all 24 T12 sessions). Style of Levin / Roy input-affine recalibration. |
| Channel mismatch | T12 (B2T '24) and T15 (B2T '25) both give 512 features per 20 ms bin: threshold crossings + spike-band power on 256 electrodes. But the arrays sit in different places (T12: 2 arrays in 6v and 2 in area 44; T15: 4 arrays in precentral gyrus), so channel k of T12 does not match channel k of T15. **Design choice:** a full dense 512 → 512 map. It can send any T12 channel to any T15 input slot. No hand-made channel matching. Both inputs are already z-scored per session (T12: causal rolling window of the confirmatory-t12-v2 prep), so the scales agree. |
| Initialisation | A, c = T15 day layer 7 (close to identity) = the "no input layer" baseline. |
| Fit data | 5 % of the 9,660 labelled T12 trials: 20 random decoder-train trials per session × 24 sessions = 480 (4.97 %), seed 0, items with a known phonemisation and a feasible CTC length. 432 fit, 48 for early stopping. None of the 1,760 evaluation items is in the fit set. |
| Fit recipe | CTC loss (phonemes), Adam lr 1e-3, batch 16, input noise and random cut of the T15 training recipe, at most 40 epochs, stop after 5 epochs without a better early-stopping loss; keep the best epoch. Checkpoint every epoch; resume from the last one. |
| Controls | **none** = no input layer (day layer 7). **shuffled** = the same fit with the phoneme labels permuted among the 432 fit items (seed 1). **own** = the T12-trained decoder of the earlier replay (reference, from the logged log-probs). |
| Evaluation items | All 1,760 T12 val + pool items (sessions 1-24), as in sections 1 and 9 of the T12 analysis. |
| Scores | **frozen** = the registered guard score s_1. **drop** = Fix 2, refitted without frames_per_char exactly as in section 9b (T15 calibration rows, seed-0 split, 340 fitted). Eligibility = commit gate passes and s_1 is finite (frozen guard). |
| Word route, guard | The frozen guard `start_guard.json` and the E2 word route, unchanged. Truth = the T15 normaliser. |
| Compute | CPU only, one thread per process, no GPU job. The torch build has a slow CPU BLAS, so the matrix products run in NumPy inside torch autograd (`FastNet`; checked against the torch model before any fit). |

## 3. Measures

| Measure | Definition |
|---|---|
| Accuracy | First-word accuracy (all 1,760 items), WER and CER of the top-1 word-route text, greedy phoneme error rate (PER). |
| Calibration | ECE (10 equal-width bins) of s_1 for the first-word loss, on eligible items. |
| Precision | Error and n at s_1 ≥ 0.90, 0.95, 0.99; coverage = n / 1,760. |
| Ranking | AUROC of s_1 (right vs wrong first word). |
| Precision gate (Fix 1) | As section 9c: on all labelled block items (val + first 5 pool items of sessions 5-24), the grid level 0.995 … 0.900 with ≥ 60 commits and the lowest CP95 upper bound. The gate "opens" if that bound is ≤ 5 %. |

## 4. Reading rules (fixed before the run)

- (a) **Accuracy improves** if the input layer gives a lower WER and a higher first-word accuracy than **none** and than **shuffled**. A gain over **none** that **shuffled** also gets is not a real mapping.
- (b) **The score is honest** on T12 if ECE ≤ 0.10 **and** the error at s_1 ≥ 0.99 is ≤ 5 % (with n ≥ 30). ECE ≤ 0.05 is the T15 level (0.047, FB decoder).
- Comparison baseline for (b): the frozen score on the T12 own decoder (ECE 0.242, section 1) and the Fix 2 drop score on it (ECE 0.135, section 9b).
- Every number is exploratory. One fit draw and one seed: no confidence interval on the fit itself.

## 4a. Amendment 1 (2026-12-11 10:47, after the 40-epoch fits, before any decode or score of a fitted layer)

The early-stopping loss of both fits still fell at epoch 40 (the cap bound, not the patience rule). Added secondary variants **layer80** and **shuffled80**: copy the epoch-40 state and continue the same recipe to at most 80 epochs (same patience rule). The 40-epoch variants stay the primary result. The reading rules of section 4 apply unchanged to both.

## 5. Outputs

- `results/summary.json` (aggregates, no text) and `results.md`.
- Per-item rows (scores, right/wrong, error counts; no sentence text), log-probs and the fitted layers only under `<bci-data>/derived/2026-12-11-per-person-input-layer/`. No weights in git.
