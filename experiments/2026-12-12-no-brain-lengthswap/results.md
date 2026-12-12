# No-brain audit: the `lengthswap` condition on `willett-hw` (exploratory)

Run 2026-12-12, CPU only, 446 s. Not pre-registered. This run is a demonstration of the new audit condition, not a claim. Runner: [run.py](run.py). Code: `src/fidetype/benchmark/no_brain.py` (report schema 0.2). Docs: [no-brain audit](../../docs/no-brain-audit.md#length-shortcut-or-language-model-prior).

## Why
In the step-3 EMG test (P19-09, [results-step3.md](../2026-12-11-gaddy-emg-path/results-step3.md), section 5), `lm_share` was 0.458 on `noise` and 0.413 on `timeshuffle`. Both keep the recording length. Part of this "language-model share" can be a length shortcut. The new `lengthswap` condition gives each item the `noise` input with the duration of another item (the `shuffled` derangement, so always a different text). `length_shortcut` = share(`noise`) − share(`lengthswap`). The P19-09 test split is spent; this run does not use it.

## Setup
- The same 80 held-out Willett handwriting sentences, 10 sessions, seed 0 and loader as [the first audit](../2026-12-10-no-brain-audit/results.md). Context: the session id.
- Conditions: real, zeroed, noise, lengthswap. Pipelines: greedy readout, and the character-LM beam without gate. 1,000 bootstrap draws.
- The correlation of the input steps with the reference characters is 0.741, so a length shortcut is possible in principle. Every item's length donor has another duration (`length_differs_rate` 1.0, computed after the run with the same pairing; the reports in `results/` predate this field).
- `results/` holds aggregate reports only (no text). The run writes no per-item rows.

## Results (main metric: character accuracy)

| Pipeline | Share, own length (`noise`) | Share, other length (`lengthswap`) | `length_shortcut` (95 % CI) | `length_item_retrieval` | Verdict |
|---|---|---|---|---|---|
| greedy | −0.026 | −0.032 | 0.007 (−0.006 to 0.020) | 0.509 | pass |
| LM beam, no gate | −0.029 | −0.033 | 0.004 (−0.003 to 0.011) | 0.507 | pass |

The real, zeroed and noise scores and shares are the same as in the first audit (for example greedy noise share −0.026, CI −0.136 to 0.091). So `lengthswap` does not change the other conditions.

> **Our take:** the condition works as designed on a real pipeline. This decoder has no LM share and no length shortcut: both shares are at the floor, and the outputs do not follow the duration (retrieval of the length item about 0.5). The synthetic `duration` demo shows the opposite case (share 1.000 with its own length, 0.080 with another item's length). The informative test is the EMG pipeline. Run it there only on a new held-out set or as a disclosed second use under a new pre-registration.

## Limits
- One decoder, one data set, one seed. Exploratory.
- `lengthswap` breaks the link between the item and its duration. A model that writes sentences of a typical length keeps that part of its share.
