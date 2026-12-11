# No-brain audit: first run on a real pipeline (exploratory)

Written 2026-12-10, before the run. Edited the same day after a code review: internal task codes removed (this page is linked from public docs), and the `contextswap` condition added before the second run.

## Question
How much of the `willett-hw` handwriting decoder's score comes from the neural signal, and how much from the language model alone? Does the new audit (`fidetype audit no-brain`, `src/fidetype/benchmark/no_brain.py`) give the expected answers on a real pipeline?

## Status
Exploratory tool demonstration. No pre-registered claim, no pass criterion for the decoder. The run checks that the tool runs end to end on real data on CPU and gives plausible numbers.

## Data and pipelines
- Data: the Willett handwriting data set (CC0-1.0), local raw files. The 80 held-out test sentences of the `willett-hw` split: per session, the last block with a usable sentence (`readers.willett_test_block`), sentences with characters outside the model vocabulary dropped (the same rule as the earlier LM-readout runs). Expected count: 80.
- Model: `willett-hw` (local weights, SHA-256 checked by `fidetype.pretrained.load`). Context per item: the session id (it goes with the signal under `shuffled`).
- Pipelines on the same condition inputs:
  1. `greedy`: decoder log-probs, greedy CTC text, no LM.
  2. `lm`: decoder log-probs, CTC beam with the packaged character n-gram LM, the no-signal gate off (`use_gate=False`).
  3. `guarded`: the packaged LM-readout trust guard (`model.guard(readout="lm")`), its default gate and offer gates.
- Conditions: real, zeroed, noise (pooled per-channel mean and SD), phase (per-item phase randomisation), shuffled (signal and session of another item), contextswap (own signal, session of another item; added after review). Seed 0. 1,000 bootstrap draws.

## Expected (not a criterion)
- `greedy`: low LM-alone share; real retrieval far above 0.5.
- `lm`: on zeroed / noise inputs the beam writes LM text; BLEU-1 of the null conditions may be above the floor.
- `guarded`: few or no commits on null conditions.

## Outputs
- `results/report-<pipeline>.json` and `results.md` in this folder: aggregate numbers only, no text.
- Per-item rows (texts) only in the local folder `<bci-data>/derived/2026-12-10-no-brain-audit/` (never committed).

## Run
```
set HIP_VISIBLE_DEVICES=-1
set CUDA_VISIBLE_DEVICES=-1
set OMP_NUM_THREADS=1
set FIDETYPE_PRETRAINED_DIR=C:\Users\<user>\bci-data\pretrained
.venv\Scripts\python.exe -I experiments/2026-12-10-no-brain-audit/run.py
```
