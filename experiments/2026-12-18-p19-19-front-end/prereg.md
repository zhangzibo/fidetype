> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# P19-19 pre-registration: a stronger Gaddy front end by regularisation, on a new held-out set

Written 2026-12-18, before any training of this study and before any held-out item is read. Owner GPU approval: [D-53](../../wiki/questions/decision-queue.md#decided) (about 5 GPU h, after the preprint 1 audit). Code: [run.py](run.py). Lock: `freeze.json` (SHA-256 of this file, `run.py` and the six P19-09 files it uses).

## 1. Question and reason

The P19-09 front end F1g reaches dev greedy PER 0.3693 ([step-3 results](../2026-12-11-gaddy-emg-path/results-step3.md)). Its training CTC loss falls to 0.29 while dev PER stops near 0.37, so it overfits. **Question:** does stronger regularisation (dropout, weight decay, time masking) give a lower phoneme error rate on recordings that no model has seen?

The used test split (third use, P19-17) cannot carry a new claim. So this study makes a **new held-out set H** from the training sentences.

## 2. Data and split

| Part | Rule |
|---|---|
| H (new) | 150 distinct texts of silent training recordings with phoneme targets. Chosen by `choose_h`: sorted texts, permutation with seed 1919, in order; a text is skipped if it would leave a session with fewer than 5 silent training recordings. **Every** recording of an H text (silent and its voiced twin) leaves training. H is scored on its silent recordings only |
| train | the P19-09 train rows less H |
| dev | the P19-09 dev split (200 silent), for model selection only |
| P19-09 test | not read |

H is built from ids and texts only (`run.py split`); no EMG of H is read before training ends. `results/split.json` records counts and a SHA-256 of the H id list. The language model needs no rebuild: its corpus already blocks every Gaddy sentence, train sentences included ([build_lm.py](../2026-12-11-gaddy-emg-path/build_lm.py)).

## 3. Arms (fixed now)

All arms are F1g (`config-gpu.json` of P19-09: d 384, stride 4, 6 Transformer layers, 50 epochs, the same curriculum, lr and schedule) with these changes:

| Arm | Dropout | Weight decay | Time masking (spans × max fraction) |
|---|---|---|---|
| A0 (baseline, F1g retrained without H) | 0.1 | 0.01 | 2 × 0.10 |
| A1 | 0.25 | 0.05 | 4 × 0.10 |
| A2 | 0.4 | 0.1 | 4 × 0.15 |

Seeds 0 and 1 for each arm: 6 runs. Each run selects its epoch by the lowest dev greedy PER (the P19-09 trainer, unchanged). Budget cap 0.75 GPU h per run, so at most 4.5 GPU h in all. One GPU job at a time, detached, resumable; it starts only after the preprint 1 audit writes DONE.

## 4. Selection (dev only)

The selected arm S has the lowest mean dev PER over its two seeds. A0 wins a tie.

## 5. Measures on H (read once, after all 6 runs are DONE)

Greedy CTC PER on the silent H recordings: edits over reference phonemes, pooled over items. Each item's edits and reference length are summed over the two seeds.

| ID | Test | Pass rule |
|---|---|---|
| **H1 (primary)** | PER(S) − PER(A0) on H | S ≠ A0 and the one-sided 95 % upper bound of the item bootstrap (10,000 draws, seed 1919) < 0 |
| C1 (control) | PER on H with time-shuffled frames (seed 1234), each run | > 0.9 for every run (the models use the time course) |
| D1 (descriptive) | PER on H for every arm and run; dev PER | reported |

If S = A0, H1 is not tested; the result is "numbers say why not": regularisation of this kind does not help on dev.

## 6. Readings

| Result | Reading |
|---|---|
| H1 passes | regularisation gives a stronger front end on unseen recordings of this speaker; the next step is the end-to-end path (WER, word-level commit, audit) on H under a dated amendment written before any H decode by the back end |
| H1 fails, S ≠ A0 | the dev gain does not hold on H |
| S = A0 | the F1g setting is already at the best of these three levels |

One speaker only: no cross-person claim. H shares sessions with training (as dev does), so it measures new sentences, not new sessions.

## 7. What is not in this study

The F2 raw-EMG model (36-72 GPU h, not approved) and voiced-to-silent alignment losses. More data (P19-20).
