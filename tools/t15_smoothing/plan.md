# P14-27 · Future context in T15 smoothing

Prospective comparison, December 24. No run permission or GPU allocation.
Test one change to the [long-run recipe](../../experiments/2026-11-15-m4-13-long-train/plan.md).
The historical outcomes are known. Do not modify the original runner or
the original results.

## Intervention

Keep dedicated_0, 45 training sessions, 8,065 examples, seed 0, batch 64,
bucket sampler, 1,000 warmup steps and 115,000 updates. Keep all other
settings, including the dropout and fast-GRU patches. Select the earliest
minimum greedy validation phoneme error rate (PER) among the 20 checkpoints
on 722 val_select trials. No early stopping for favorable results.

For the new arm build with `centered_model(cfg)` before the trainer's
`patch_model(model)`. Use the same builder and strict state loading during
decoding. Never export these weights to the causal SDK. Apply a normalized
Gaussian with standard deviation two bins, offsets -4 to +4 and zero
padding at both trial edges. Mask batch padding before filtering. The
baseline uses the original one-sided kernel. The explicit lookahead branch
stays at zero. **Centered smoothing still needs 80 ms of future input.**
This arm is offline. The kernel support and normalization also change.

## Endpoints

Use a separate approved queue entry with fresh output, training input
and source pins, device verification and an agreed compute cap before
starting. Stop for nonfinite loss, incomplete data or resource refusal.
Do not substitute a half-length run. Before scoring require the original
word and guard pipeline to reproduce the historical aggregate reference.

- On the same 701 val_eval trials compare greedy PER, word error rate
  (WER), exact sentence fraction and safe words per minute (WPM).
  Use the original T15 word decoder, LM 1.0, edit penalty 12 and bonus 3.
  Use its sorted guard-input top choice for exactness. Report raw decoder
  exactness separately. The [sorted reference](../../wiki/questions/safe-wpm-bottleneck.md)
  has 257 exact choices. The [original T=1 report](../../experiments/2026-11-15-m4-13-long-train/results.md)
  has 256. Do not interchange them.
- Repeat the [original calibration](../../experiments/2026-11-16-p14-05-safe-wpm/results.md)
  separately per decoder. Keep 180 fit, 271 grid and 271 LTT examples,
  alpha 0.05 and delta 0.1. Use safe-wpm/0.1 with measured trial windows
  and rewrite cost. Retain all null controls and the certification status.
  Report centered minus causal on unrounded values. A failed guard,
  failed control or missing evidence precludes a safe-speed gain claim.
- For each certified result, project the exact fraction required for
  4.02 WPM by multiplying observed exact fraction by 4.02 / observed
  safe WPM. Hold the fraction of correct sentences committed, words per
  correct commit and total minutes fixed. A value above one is out of
  range. With no correct words, report undefined. This conditional
  projection does not predict PER or WER. Do not extrapolate those rates
  from two observations.

## Historical baseline and checks

With CPU masks and one thread, run
`.venv\Scripts\python.exe -I -B tools/t15_smoothing/comparison.py`.
This reads the pinned aggregate only. The historical 504 correct words
over 218.2863 neural minutes and 8.1982 correction minutes give 2.225317
WPM. With 257/701 sorted exact choices the projection is 66.2292%.

Run `python -I -B -m pytest --noconftest -p no:cacheprovider tools/t15_smoothing`
in the project CPU environment with CPU Torch installed. Generated tensors
exercise the original training patches and decoder forward path. Model
training, GPU compatibility and paired evaluation remain open.
