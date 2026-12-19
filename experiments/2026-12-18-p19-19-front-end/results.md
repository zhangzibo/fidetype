> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# P19-19 results: a stronger Gaddy front end by regularisation, on a new held-out set

Pre-registration: [prereg.md](prereg.md). Code: [run.py](run.py). Aggregates: [results/summary.json](results/summary.json). Split record: [results/split.json](results/split.json). One speaker: every statement below is for this one speaker and this split.

**Status (2026-12-19).** Done. All 6 training runs finished (50 of 50 epochs each, none capped, 3.332 GPU h in all, cap 4.5 GPU h). The held-out set H was read **once** by `run.py eval` (CPU, 1 thread, GPU hidden; start 08:11:01, end 08:54:15 local time, exit code 0).

**Short answer.** Stronger regularisation gives a lower phoneme error rate on H. The selected arm A2 has H PER 0.3648, against 0.3861 for the baseline A0. The difference is -0.0213, and its one-sided 95 % upper bound is -0.0165. So **H1 passes**. But the control **C1 fails** for 3 of 6 runs: with time-shuffled input, PER is 0.8394 to 0.8899 for those runs, below the pre-registered 0.9.

## 1. Freeze check

`freeze.json` lists 8 files. All 8 SHA-256 values match (`run.py` normalises CRLF to LF before it hashes). `run.py eval` checks the freeze again before it reads any data. The pre-registration, `run.py` and `freeze.json` are not changed.

## 2. Split (from `results/split.json`)

| Measure | Value |
|---|---|
| H texts | 150 |
| H silent recordings (scored) | 150 |
| Voiced twins removed from training | 150 |
| Training rows left | 7755 |
| H items in the eval (silent, with targets, at least 20 frames) | 150 |

## 3. Pre-registered tests

| ID | Test | Pass rule (as pre-registered) | Result | Verdict |
|---|---|---|---|---|
| Selection | lowest mean dev PER over two seeds; A0 wins a tie | (rule, not a test) | A0 0.3851, A1 0.3627, **A2 0.3610** | S = A2 |
| **H1 (primary)** | PER(S) − PER(A0) on H | S ≠ A0 and the one-sided 95 % upper bound of the item bootstrap (10,000 draws, seed 1919) < 0 | diff −0.0213 (−0.021302559), upper bound −0.0165 (−0.016480558), 150 items | **PASS** |
| C1 (control) | PER on H with time-shuffled frames (seed 1234), each run | > 0.9 for every run | 3 of 6 runs above 0.9; lowest 0.8394 (A2-s0) | **FAIL** |
| D1 (descriptive) | PER on H for every arm and run; dev PER | reported | see section 4 | reported |

## 4. Numbers per arm and run (D1, C1)

Per arm (H PER: edits and reference lengths summed over the two seeds, then pooled over items):

| Arm | Dropout / weight decay / masking | Mean dev PER | H PER (seeds pooled) |
|---|---|---|---|
| A0 | 0.1 / 0.01 / 2 × 0.10 | 0.3851 | 0.3861 |
| A1 | 0.25 / 0.05 / 4 × 0.10 | 0.3627 | 0.3695 |
| A2 | 0.4 / 0.1 / 4 × 0.15 | 0.3610 | 0.3648 |

Per run:

| Run | Selected epoch | Dev PER | GPU h | H PER | H PER, time-shuffled | C1 (> 0.9) |
|---|---|---|---|---|---|---|
| A0-s0 | 50 | 0.3847 | 0.5754 | 0.3824 | 0.9912 | pass |
| A0-s1 | 45 | 0.3855 | 0.5668 | 0.3897 | 0.9336 | pass |
| A1-s0 | 39 | 0.3660 | 0.5484 | 0.3710 | 0.9301 | pass |
| A1-s1 | 43 | 0.3593 | 0.5477 | 0.3680 | 0.8899 | **fail** |
| A2-s0 | 43 | 0.3598 | 0.5476 | 0.3641 | 0.8394 | **fail** |
| A2-s1 | 48 | 0.3623 | 0.5461 | 0.3654 | 0.8510 | **fail** |

Values are rounded to 4 decimals. Full values are in [results/summary.json](results/summary.json).

## 5. Reading

The prereg reading table (section 6) gives one row for "H1 passes": regularisation gives a stronger front end on unseen recordings of this speaker. That row assumes the control holds. C1 fails, so we do not use that reading without a qualification.

What the numbers show:

- On real input, every regularised run is better than both A0 runs, on dev and on H. The order on H (A2 < A1 < A0) is the same as on dev.
- On time-shuffled input, the regularised runs score better than the baseline does (0.84-0.93 against 0.93-0.99). The gap between real and shuffled input is still large for every run (at least 0.47 PER).

> **Our take:** The models still use the time course: real input gives about 0.36 PER, shuffled input about 0.84 or more. The C1 threshold 0.9 was set from the P19-09 baseline (shuffled dev PER 1.0072). Stronger regularisation seems to give a better output prior that partly survives frame shuffling (for example, fewer insertions or a better guess of common phonemes). This is a guess: we did not measure insertion, deletion and substitution counts. Thus the H1 gain is real on H, but a part of it may come from a better prior and not only from better reading of the EMG time course. A test that separates the two is future work.

Limits: one speaker; H shares sessions with training, so H measures new sentences, not new sessions; greedy CTC PER only, no language model, no WER.

## 6. Next step under the prereg

The prereg (section 6) says the next step after an H1 pass is the end-to-end path on H (WER, word-level commit, audit), under a dated amendment written before any back-end decode of H. Because C1 failed, that amendment should also state how the C1 failure is handled (for example, a shuffled-input control at the WER level). No such amendment is written here.

## 7. Notes

- The eval prints one line "Failed to get device count". This is a warning from the ROCm build when the GPU is hidden. It has no effect on the CPU eval.
- The full eval output (with per-item edit counts, no sentence texts) stays outside the repo in the local data folder. SHA-256 of that file: `a84c08b6fa7f83ec2ea761d73b6b0cf16ed90e2f9d3e157b1e4c9635cf6ad381`. The repo copy holds aggregates only.
- The C1 pass/fail per run is computed from the eval output by the rule in the prereg; `run.py` itself reports only the numbers.
