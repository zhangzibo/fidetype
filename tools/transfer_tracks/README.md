# P15-09 · Paired transfer tracks

[Earlier comparisons](../../experiments/2026-11-19-p15-08-e1-cross-body/results/notes-2026-12-16-transfer-comparison.md)
used other budgets, directions or oracle key times. None supplies these measurements.
The [roadmap item](../../wiki/questions/roadmap-standard.md#p15-09-new-modality-benchmark-and-reverse-transfer)
remains open pending reviewed runs.

| Lane | Target | Comparisons on the same target windows |
| --- | --- | --- |
| Clean | KT-sEMG (CC BY) | Scratch and E1b. The single-typist reference cannot supply a within-dataset new-user comparison. |
| Research only | One held-out emg2qwerty user (CC BY-NC-SA) | Scratch, same-sensor new-user transfer from other users, and E1b |

E1b jointly pretrains on Willett handwriting and T15 speech (CC0) and fine-tunes on EMG.
**Cross-person vs cross-modality** remains confounded with task and source exposure.
Keep each row's caveat with every score. Never combine lanes or reuse research
weights in the clean lane. Keep single-user research rows local. Before any
real research E1b run, resolve the [emg2qwerty intended-use warning](../../wiki/entities/emg2qwerty.md)
about combining data types in independent review.

## Generated checks

From the repository root in the editable environment, run

```powershell
$env:HIP_VISIBLE_DEVICES='-1'; $env:CUDA_VISIBLE_DEVICES='-1'
$env:OMP_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'
.venv\Scripts\python.exe -I -B -m unittest discover -s tools/transfer_tracks -p test_tracks.py
```

For a full synthetic fit, use the same masks and interpreter with `-I -B -` and this input.

```python
import sys
sys.path.insert(0, "tools/transfer_tracks")
from test_tracks import CLEAN, RESEARCH, generated, t

for plan in (CLEAN, RESEARCH):
    rows = t.benchmark(plan, generated, generated)
    assert len(rows) == (12 if plan is CLEAN else 18)
```

## Contract for a later approved run

Call `benchmark(plan, train, heldout)` separately per lane. Each reader takes a
`Key` and returns an `Example` with the same key, frames and integer labels.
Use private, stable integer ordinals. Only aggregate rows leave the function.
There is no data loader, scheduler, validation selection or checkpoint import.

Before fitting, independently freeze the source keys in order, target person,
chronological session ordinals and complete window counts in `Plan`. Verify
provenance, licenses, split membership, timing, normalization and reader
bindings upstream. The runner checks roster structure and key agreement.
It cannot authenticate a relabeled input or detect omitted sessions outside the plan.
Keep sources small enough to fit in memory. Report source seconds alongside gains.

- Use only [Willett training blocks](../../experiments/2026-11-19-p15-08-e1-cross-body/plan.md)
  and T15 training trials, both tagged `train`. Exclude validation and test.
  Use whole sentences with 20 ms features, summing successive pairs of 10 ms
  Willett counts (192 channels) and using T15's 512 features. Freeze any
  trailing-bin rule and feature scaling in advance.
- For research use the [P11-01 split](../../experiments/2026-11-16-p11-01-emg-decoder/plan.md).
  Only other generic-training users supply `generic_train`. Number target sessions
  from zero in date order. Reserve the last two for test and the preceding two
  for validation, which stays unopened. For KT use separately authorized earlier
  training and later evaluation runs. Existing reserved runs remain off limits.
- Both EMG targets and generic EMG use 32-channel RMS over nonoverlapping
  40-sample bins at 2 kHz. Start at session origin. Keep every complete 4 s
  window including silence, omit the incomplete tail and never bridge sessions.
  Assign events to half-open windows. Use lowercase letters 1–26 and space 27
  in event order, excluding other symbols without retrospective corrections.
  Use the same alphabet on implant transcripts. No key times enter the model.
- The target reader receives `personal_train` for the first 150 windows and
  `test` for the complete approved evaluation roster, once all fits finish.
  Prefixes of 30, 75 and 150 windows give exactly 2, 5 and 10 minutes.
  Repeated epochs count once toward exposure. A short roster fails the grid.

## Prospective interpretation

Each fit uses signed log compression, a sensor-specific projection, a shared
three-frame causal convolution and greedy character CTC with reset per example.
Only the temporal kernel and bias transfer. The target projection, head,
Adam state and example order match scratch at each seed (0 and 1).
Use three shuffled passes per fit at 0.003, final weights and no language model.

CER sums edits over windows and divides by total reference characters.
A positive scratch-minus-arm gain favors transfer. Report every seed and budget.
The per-arm flag `controls_pass` requires strictly worse CER with both shuffled
evaluation frames (C1) and refitted deranged nonempty target labels (C2).
On transfer rows, `paired_controls_pass` requires that arm and scratch to
pass at the same seed and budget. Scratch rows have no pair and use `None`.
A failed control or mixed gain signs are inconclusive. A descriptive win
requires positive gains and `paired_controls_pass` on both seeds.
The controls probe target signal use. They cannot establish which source helped,
population generalization or an isolated sensor effect.
