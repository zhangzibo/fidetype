---
title: "P19-06 results: per-person input layer on the frozen T15 decoder (T12)"
status: EXPLORATORY (T12 was seen before)
run: 2026-12-11, CPU only, one thread per process, no GPU job
plan: plan.md (amendment 1 dated before its decode)
---

# P19-06 results: per-person input layer on the frozen T15 decoder

**Status: EXPLORATORY.** T12 was seen before. One fit draw, one seed. No confidence interval on the fit itself.

## Short answer

| Question | Answer |
|---|---|
| (a) Does the input layer improve T12 accuracy? | **Yes, but only a little.** Phoneme error 0.933 → 0.720, first-word accuracy 1.4% → 11.1%. The shuffled-label control gets part of the gain (0.838, 4.1%). WER stays at about 0.98. The T12-trained decoder is far better (PER 0.293, WER 0.448). |
| (b) Does it make s_1 honest on T12? | **Not testable as planned; the pre-set rule is not met.** The frozen gate passes only 54 of 1,760 items, and no item reaches s_1 ≥ 0.90. ECE on the 54 eligible items is 0.212 (underconfident). Over all 1,748 items with a finite s_1 (descriptive), ECE is 0.051: the score is low and roughly right. The guard abstains, which is safe, but it gives 0 coverage. |
| Fix 2 (drop) score | Strongly **underconfident** on the input-layer decoder (mean s_1 0.003 against 11% accuracy; ECE 0.397 on eligible items, 0.109 over all finite items). |

## 1. Pipeline checks

| Check | Result |
|---|---|
| Fast NumPy forward vs the torch model (16 T12 items, slot 8) | max abs log-prob difference 3.4 × 10⁻⁵; CTC loss 17.64388 vs 17.64388; relative input-layer gradient difference 4.1 × 10⁻⁵ |
| Speed (one thread) | decode 16 items 0.9 s (torch build: 39.4 s); fit 16 items forward + backward 2.9 s |
| Scoring code on the T12 decoder's logged log-probs ("own") | reproduces the T12 analysis exactly: frozen ECE 0.242, AUROC 0.833, 949 / 22.3% at 0.90, 244 / 9.4% at 0.99; drop ECE 0.135, 71 / 5.6% at 0.99; gate best levels 0.99 (132, 7 wrong, CP95 9.7%) and 0.975 (111, 5 wrong, CP95 9.2%) |
| Fit set | 480 of 9,660 labelled T12 trials (4.97%): 432 fit + 48 early stopping, 20 per session, decoder-train trials only. Shuffled control: 432 CTC-feasible label permutations |

## 2. Fit

| Variant | Epochs run | Best epoch | Early-stopping CTC loss: start → best |
|---|---:|---:|---|
| layer (primary, cap 40) | 40 | 38 | 16.86 → 4.33 |
| shuffled (cap 40) | 40 | 40 | 16.86 → 5.44 |
| layer80 (amendment 1) | 56 (patience stop) | 51 | 16.86 → 4.15 |
| shuffled80 (amendment 1) | 54 (patience stop) | 49 | 16.86 → 5.29 |

About 80 s per epoch on one thread. The 40-epoch cap bound the primary fits. The longer fits stop by the patience rule and change little.

## 3. Accuracy (all 1,760 T12 val + pool items)

| Decoder | PER (greedy) | CER (top-1 text) | WER | First-word accuracy | Median frames per character |
|---|---:|---:|---:|---:|---:|
| T12-trained decoder ("own", reference) | 0.293 | 0.312 | 0.448 | 0.540 | 2.30 |
| T15 frozen, no input layer ("none") | 0.933 | 0.926 | 0.986 | 0.014 | 17.25 |
| T15 frozen + input layer, 40 epochs | **0.720** | 0.713 | 0.984 | **0.111** | 3.48 |
| T15 frozen + shuffled-label layer, 40 epochs | 0.838 | 0.770 | 1.091 | 0.041 | 3.72 |
| T15 frozen + input layer, 56 epochs | 0.707 | 0.709 | 0.975 | 0.118 | 3.36 |
| T15 frozen + shuffled-label layer, 54 epochs | 0.833 | 0.768 | 1.091 | 0.031 | 3.67 |

Reading rule (a): the input layer has a lower WER and a higher first-word accuracy than both "none" and "shuffled". The rule is met. The WER gain over "none" is 0.002, so it has no practical value. On PER, the layer closes 33% of the gap from "none" to the T12-trained decoder (0.933 → 0.720, against 0.293). The shuffled control closes 15% of it. So about half of the gain is a label-free effect (the map learns the scale and the phoneme prior, not the person's articulation).

## 4. Score calibration (first-word loss)

Eligible = the frozen commit gate passes and s_1 is finite (as in the T12 analysis).

| Decoder | Score | Eligible | ECE | AUROC | Mean s_1 / accuracy (eligible) | n at s_1 ≥ 0.90 / 0.95 / 0.99 | Gate (Fix 1) |
|---|---|---:|---:|---:|---|---|---|
| own | frozen | 1,637 | 0.242 | 0.833 | 0.802 / 0.563 | 949 (22.3% wrong) / 764 (16.5%) / 244 (9.4%) | best CP95 9.7%: does not open |
| own | drop | 1,637 | 0.135 | 0.837 | 0.697 / 0.563 | 666 (15.3%) / 404 (10.6%) / 71 (5.6%) | best CP95 9.2%: does not open |
| none | frozen | 192 | 0.121 | 0.781 | 0.152 / 0.031 | 1 / 0 / 0 | < 60 commits at any level |
| none | drop | 192 | 0.126 | 0.858 | — / 0.031 | 1 / 0 / 0 | < 60 commits |
| layer (40) | frozen | 54 | 0.212 | 0.729 | 0.320 / 0.407 | 0 / 0 / 0 | < 60 commits |
| layer (40) | drop | 54 | 0.397 | 0.682 | 0.010 / 0.407 | 0 / 0 / 0 | < 60 commits |
| shuffled (40) | frozen | 12 | 0.377 | 0.350 | 0.342 / 0.167 | 0 / 0 / 0 | < 60 commits |
| layer80 | frozen | 48 | 0.139 | 0.719 | 0.320 / 0.333 | 0 / 0 / 0 | < 60 commits |
| layer80 | drop | 48 | 0.324 | 0.648 | — / 0.333 | 0 / 0 / 0 | < 60 commits |

Descriptive (not in the reading rules): the score on every item with a finite s_1, gate ignored.

| Decoder | Score | n | ECE | AUROC | Mean s_1 / accuracy | n at s_1 ≥ 0.90 |
|---|---|---:|---:|---:|---|---:|
| own | frozen | 1,760 | 0.243 | 0.835 | 0.781 / 0.540 | 956 (22.9% wrong) |
| layer (40) | frozen | 1,748 | 0.051 | 0.685 | 0.127 / 0.112 | 0 |
| layer (40) | drop | 1,748 | 0.109 | 0.656 | 0.003 / 0.112 | 0 |
| layer80 | frozen | 1,745 | 0.055 | 0.668 | 0.131 / 0.119 | 3 (2 wrong) |
| shuffled (40) | frozen | 1,743 | 0.035 | 0.563 | 0.077 / 0.042 | 0 |

Reliability of the frozen s_1, layer (40), all finite items: [0, 0.5) 1,686 items, accuracy 0.107; [0.5, 0.8) 53, 0.151; [0.8, 0.9) 9, 0.778.

Reading rule (b) needs ECE ≤ 0.10 **and** error ≤ 5% at s_1 ≥ 0.99 with n ≥ 30. No eligible item reaches 0.99, and the eligible ECE is 0.212. **The rule is not met.** It cannot be met by a decoder this weak, because the high-score region is empty.

## 5. Interpretation

> **Our take:**
> - A 512 × 512 input layer on a frozen T15 trunk, fitted on 5% of T12 data, does not transfer the decoder to T12. It reaches PER 0.72; the T12-trained decoder reaches 0.29. This is much less than the fMRI result that motivated the test (5% recovers 77–90% of the above-chance score, [Brain Perception Decoder](../../wiki/sources/careil2026-brain-perception-decoder.md), Fig. 6e). Likely reasons: the T15 base trunk saw only 8 sessions of one person; the arrays differ in place (T12 has two arrays in area 44, which carry little speech information); T12 speaks about 3 times faster than T15 in characters per frame, and a pure input map cannot change the trunk's timing; 432 sentences for 262,656 parameters.
> - The confidence question moves, it is not answered. With this decoder the guard is not overconfident: its gate refuses 97% of items and no s_1 reaches 0.90. That is the safe outcome (abstention), but it has 0 coverage. The T12 overconfidence of the analysis came from a strong T12 decoder plus a T15-fitted score. A weak transferred decoder does not reproduce that situation, so it cannot show that an input layer fixes it.
> - The Fix 2 drop score, which helped on the T12-trained decoder (ECE 0.242 → 0.135), is strongly underconfident here (mean 0.003 against 11% accuracy). A score refit on one decoder does not carry over to a different decoder.
> - Practical value: the frozen T15 trunk plus a small input layer is not a path to a usable T12 decoder with 5% data. Next tests, in order of value: a data-dose curve (5 / 10 / 25 / 50% of T12) for the same layer; also unfreezing the last GRU layer and the output layer (the E2 "nightly" set); the multi-person decoder of P19-05, whose trunk sees more than one person.

## 6. Files

| File | Content |
|---|---|
| `plan.md` | plan, written before the run; amendment 1 (10:47) before its decode |
| `pil.py` | all code (select, check, fit, decode, score, report) |
| `results/summary.json` | aggregates, no text |
| `<bci-data>/derived/2026-12-11-per-person-input-layer/` | fit set (item indices), fitted layers (`*/best.pt`, `*/last.pt`), log-probs (`*/lp/`), per-item rows (`*/items.json`: scores, right / wrong, error counts, no text), logs, `check.json`, a copy of the T15 score-fit rows (`inputs/`) |

Reproduce (repo root, torch venv, the three CPU-only variables set): `pil.py select`, `pil.py check`, `pil.py fit layer` and `fit shuffled`, `pil.py decode <v> 0 24`, `pil.py score <v>` for v in none, layer, shuffled, own, then `pil.py report`. About 55 minutes per 40-epoch fit; about 2 minutes per decode; about 4 minutes per score.
