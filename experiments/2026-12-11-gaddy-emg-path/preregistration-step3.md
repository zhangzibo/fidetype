# P19-09 step 3 pre-registration: GPU front end F1g on Gaddy silent EMG

Written 2026-12-11, after the step-2 test run, the [stall check](stall-check.md) and a 13-minute GPU timing probe, **before** any F1g training. Frozen by `preregistration-step3.md.sha256` (SHA-256 of this file with LF line ends). `gpu_frontend.py` refuses a GPU run (exit 2) when the hash does not match. Plan: [plan.md](plan.md) (F1 on GPU, section 3). Owner budget: [D-37](../../wiki/questions/decision-queue.md) (about 5 GPU h, 2026-12-11). Code review: "fix first" findings fixed before this freeze.

The step-2 pre-registration ([preregistration.md](preregistration.md)) is closed and stays unchanged. This file is a new pre-registration for a new run. Section 6 lists every change against step 2, with its reason.

One speaker. Every claim is "for this one speaker, on this split". No cross-person claim.

## 1. Data and split

The same as step 2, section 1: train 8,038 recordings with a target (silent + voiced), dev 199, test 98 (PER) / 99 (WER). Features `feat-v1` (112 columns, 100 Hz), normalised per (group, session) with training recordings only. Targets `targets-v2.jsonl`.

**Dev is not clean.** The stall check used dev PER to diagnose the plateau (no model or setting was selected on it for this run, but we looked at it). From now on, dev PER is a selection value and is not an unbiased estimate. Only the test numbers count as results.

## 2. Front end F1g (fixed before training)

| Item | Value |
|---|---|
| Code | [gpu_frontend.py](gpu_frontend.py), [config-gpu.json](config-gpu.json), launcher [launch_gpu.py](launch_gpu.py), tests [test_gpu_frontend.py](test_gpu_frontend.py) (41 CPU tests); imports [frontend.py](frontend.py) and [train_frontend.py](train_frontend.py) (step-2 code, unchanged) |
| Architecture | per-session affine 112 -> 112 (identity start); linear 112 -> 384 + mode embedding; 2 convs k=5 stride 2 (100 -> 25 Hz, as F1c); padded frames set to 0 before each strided conv and after the last one; 4 residual dilated conv blocks (dilations 1, 2, 4, 8; `frontend.Block`); 6 pre-norm Transformer encoder layers (6 heads, feed-forward 1536, key padding mask); LayerNorm; linear -> 41. 16,031,657 parameters (24 sessions) |
| Batches | at most 32,000 padded frames (step-2 rule); time axis zero-padded to a multiple of 64 frames |
| Loss | CTC, blank 0, `zero_infinity=True`; infeasible items logged (0 in step 2 at 25 Hz) |
| Optimiser | AdamW, lr 5e-4, weight decay 1e-2, warm-up 3 epochs (counted in curriculum batches), cosine decay to 0 over the planned steps of **50 epochs**, gradient clip 1.0, seed 0 |
| Length curriculum | epochs 1-10: only training recordings with at most 800 frames (8 s; 5,024 of 8,038; 72 batches per epoch); from **epoch 11**: all recordings (196 batches per epoch) |
| Regularisation | dropout 0.1 (input, conv blocks, before the output; inside the Transformer layers on the attention weights, after the attention and in the feed-forward part); time masking (2 spans, each up to 10 % of the length, set to 0) from epoch 5 on |
| Compute | one GPU job through `tools/gpu_queue` (RX 7800 XT, ROCm 7.2.1, torch 2.9.1); `MIOPEN_FIND_MODE=FAST`; detached; checkpoint at an epoch end every 4 min or more, with every new `best.pt`, and before a stop. Resume continues from the checkpoint; it is bit-exact on the CPU only (GPU kernels are not deterministic) |
| **Budget cap** | **5.5 h**: the training and dev time of the saved epochs, summed over restarts, plus the current attempt; checked after every batch. Time of epochs lost in a crash is not counted (at most the 4 min between checkpoints). At the cap the job writes DONE with `capped: true`; the best dev epoch so far is the selected model |
| Selection | the epoch with the lowest **dev** greedy PER (199 items). No other front-end selection. The job never loads the test split |

### 2a. GPU probe (2026-12-11, 12.9 min of GPU time, counted against the 5.5 h)

[gpu_probe.py](gpu_probe.py), random-init weights, default MIOpen find mode (before `MIOPEN_FIND_MODE=FAST` was added):

| Measure | Value |
|---|---|
| NaN / inf in loss, log-probs, gradients | none (35 training steps, 1 dev evaluation) |
| Eval-mode output against train mode with all dropout 0 (other Transformer kernel path) | max abs log-prob difference 0.0032 |
| GPU against CPU (eval mode, same weights) | max abs log-prob difference 3.4e-5 |
| Peak GPU memory | 3.93 GB of 16 GB |
| Longest batch (one 54 s recording): first step / repeated step | 5.27 s / 0.26 s |
| New batch shapes (warm-up, 20 typical, 10 curriculum batches) | 35-46 s, mean 19.3 s, mean 21.7 s per step |
| Dev evaluation (199 items, new shapes) | 35.5 s |

Reading: the compute is fast (0.26 s for the longest batch once its kernels are known), but MIOpen searched kernels for each new conv shape. With that search, an epoch would take about 1,600 s (curriculum) and 3,800 s (all). `MIOPEN_FIND_MODE=FAST` now skips the search. **The steady-state epoch time was not measured.** Our estimate: about 1.5 s per typical batch (32,000 frames, scaled from the 0.26 s of 5,430 frames), so about 140 s per curriculum epoch and about 330 s per full epoch including dev. 10 + 40 epochs = about 4.1 h, about 75-80 % of the cap. If the run is slower, the cap stops it before the schedule ends, and the best dev epoch so far is used (the run log and `summary.json` show this).

## 3. After the GPU job (CPU, later stage)

The back end B0, the commit guard, the test decode and the no-brain audit run on the CPU in a later stage, with the step-2 code paths and the step-2 B0 grid (dev selection only). That stage needs a small adapter that loads `best.pt` of F1g in the pipeline. It is **not written yet**; it gets its own review before it runs. The test split is scored once, after `frozen.json` of this step exists.

**Guard threshold rule (fixed here).** Risk per sentence as in step 2 (`HallucinationGuard`, default `GuardConfig`, `risk = max(low_evidence_frac, 1 - consistency)`). `tau` = the smallest dev risk value at which at least 20 % of the 200 dev recordings commit, **with two clauses**:
1. Never commit at risk 1.0: a recording commits only if its text is not empty and `risk <= tau` **and** `risk < 1.0`.
2. If the 20 % floor needs `tau = 1.0` (that is, fewer than 20 % of the dev recordings have a non-empty text with risk below 1.0), then **commit nothing** (`tau` = none), and report this as a **floor failure**. The test run then reports coverage 0, commit precision "not defined", and the floor failure.

## 4. Pre-registered criteria (test, scored once)

| ID | Criterion | Pass if |
|---|---|---|
| C1 | front end reads the time course | test PER (real) below the time-shuffled control, bootstrap 95 % interval of (shuffled - real) above **0.05** |
| C2 | end-to-end text better than nothing | test WER < 1.0 with the bootstrap 95 % upper bound < 1.0 |
| C3 | language model alone | audit `lm_share` < 0.25 |
| C4 | guard on signal-free input | WITHHOLD rate >= 95 % on each of `zeroed` and `noise` |
| C5 | commit precision | reported with its one-sided 95 % bound; no pass threshold. A floor failure (section 3) is reported as such |

## 5. Expectations (not criteria)

- Dev PER 0.40-0.60. In the stall check, the CPU model F1c without dropout, trained on the 5,024 recordings of at most 8 s, reached dev PER 0.533 after 10 epochs against 0.821 time-shuffled.
- At the switch to all recordings (epoch 11), the training CTC loss per batch rises for a few epochs (longer targets), and dev PER may stop falling for 1-3 epochs. We expect no return to the plateau. If dev PER returns to the time-shuffled level after epoch 11, the best epoch (likely epoch 10 or earlier) is still the selected model; we report it. (The switch itself is tested on the CPU: `test_curriculum_uses_short_items_first`.)
- Test WER 0.75-1.0 with B0.

## 6. Disclosed changes against step 2

| Part | Step 2 (F1c) | Step 3 (F1g) | Why |
|---|---|---|---|
| Training lengths | all recordings (up to 54 s) from epoch 1 | length curriculum: recordings of at most 8 s in epochs 1-10, then all | **Main stall cause** ([stall-check.md](stall-check.md)): with long recordings in the batches, the model stays on the phoneme-prior plateau; with recordings of at most 8 s it leaves the plateau within 5-6 epochs |
| Regularisation | dropout 0.2 at the input, in each of 8 blocks and before the output; time masking from epoch 1 | dropout 0.1 at the same places; masking from epoch 5 | Stall check: the step-2 regularisation delays the escape from the plateau (about 2x more epochs on 1,500 short recordings) |
| Transformer dropout | none (no Transformer) | dropout 0.1 on the attention weights, after the attention and in the feed-forward part (`nn.TransformerEncoderLayer`, `dropout=0.1`) | standard setting for a Transformer of this size; not tested in the stall check |
| Model | conv only: width 256, 8 residual blocks (dilations 1, 2, 4, 8 twice), 4.15 M parameters | width 384, 4 residual blocks (dilations 1, 2, 4, 8), then 6 Transformer layers; 16.03 M parameters | more capacity and whole-sentence context within the GPU budget (D-37). The Transformer layers give the long-range context that the second set of 4 dilated blocks gave in F1c. Width 384 = a common size for 6 heads of 64. **Not tested in the stall check** (it used F1c only) |
| Learning rate | 1.5e-3 | 5e-4 | a common peak lr for a pre-norm Transformer of this size, lower than for the conv-only F1c. **Not tested in the stall check** at full scale; the overfit test showed that 3e-4 to 5e-3 all fit 16 recordings, which says nothing about the full data |
| Warm-up | 1 epoch | 3 epochs (in curriculum batches: 216 steps) | a longer warm-up for the Transformer layers; not tested |
| Schedule length | cosine over 60 epochs (196 batches each) | cosine over the planned steps of 50 epochs: 10 curriculum epochs (72 batches) + 40 full epochs (196 batches) = 8,560 steps | set by the GPU probe so that the schedule ends at about 80 % of the 5.5 h cap (section 2a; steady-state time estimated, not measured) |
| Padding | padded frames leak into the last valid frames through the strided convs | padded frames set to 0 before each strided conv and after the last one; time axis padded to a multiple of 64 | the valid output no longer depends on the batch padding (test for strides 1, 2, 4) |
| C1 margin | difference > 0 | difference > 0.05 | step 2 passed C1 with 0.4 PER points, which says almost nothing |
| Guard rule | tau = the smallest dev risk with >= 20 % dev coverage | the same, plus "never commit at risk 1.0" and "commit nothing and report a floor failure if the floor needs risk 1.0" (section 3) | the step-2 rule was degenerate (tau = 1.0 committed 96 of 99 wrong test sentences; results.md, section 6). Decided by the orchestrator, 2026-12-11 |
