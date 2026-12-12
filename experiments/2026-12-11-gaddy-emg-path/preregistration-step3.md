# P19-09 step 3 pre-registration (DRAFT): GPU front end F1g on Gaddy silent EMG

Status: **draft, not frozen.** Written 2026-12-11, after the step-2 test run and after the [stall check](stall-check.md), **before** any F1g training on the GPU. Freeze = commit this file with `preregistration-step3.md.sha256` (SHA-256 of the file with LF line ends) before the queue job `p19-09-gaddy-f1g` is approved. Plan: [plan.md](plan.md) (F1 on GPU, section 3). Owner budget: [D-37](../../wiki/questions/decision-queue.md) (about 5 GPU h, 2026-12-11).

The step-2 pre-registration ([preregistration.md](preregistration.md)) is closed and stays unchanged. This file is a new pre-registration for a new run. The differences from step 2 are listed in section 6 as disclosed changes.

One speaker. Every claim is "for this one speaker, on this split". No cross-person claim.

## 1. Data and split

The same as step 2, section 1: train 8,038 recordings with a target (silent + voiced), dev 199, test 98 (PER) / 99 (WER). Features `feat-v1` (112 columns, 100 Hz), normalised per (group, session) with training recordings only. Targets `targets-v2.jsonl`.

## 2. Front end F1g (fixed before training)

| Item | Value |
|---|---|
| Code | [gpu_frontend.py](gpu_frontend.py), [config-gpu.json](config-gpu.json), launcher [launch_gpu.py](launch_gpu.py), tests [test_gpu_frontend.py](test_gpu_frontend.py) |
| Architecture | per-session affine 112 -> 112 (identity start); linear 112 -> 384 + mode embedding; padded frames set to 0; 2 convs k=5 stride 2 (100 -> 25 Hz, as F1c); 4 residual dilated conv blocks (dilations 1, 2, 4, 8); 6 pre-norm Transformer encoder layers (6 heads, feed-forward 1536, key padding mask); LayerNorm; linear -> 41 |
| Loss | CTC, blank 0, `zero_infinity=True`; infeasible items logged (0 in step 2 at 25 Hz) |
| Optimiser | AdamW, lr 5e-4, weight decay 1e-2, warm-up 3 epochs, cosine decay over the planned steps of 150 epochs, gradient clip 1.0, batches of at most 32,000 padded frames, seed 0 |
| Length curriculum | epochs 1-10: only training recordings with at most 800 frames (8 s; 5,024 of 8,038); from epoch 11: all recordings |
| Regularisation | dropout 0.1; time masking (2 spans, each up to 10 % of the length) from epoch 5 on |
| Compute | one GPU job through `tools/gpu_queue` (RX 7800 XT, ROCm); detached; checkpoint at an epoch end every 4 min or more; exact resume |
| **Budget cap** | **5.5 h wall clock**, summed over restarts, checked after every batch. At the cap the job writes DONE with `capped: true`; the best dev epoch so far is the selected model |
| Selection | the epoch with the lowest **dev** greedy PER (199 items). No other front-end selection. The job never loads the test split |

## 3. After the GPU job (CPU, later stage)

The back end B0, the commit guard, the test decode and the no-brain audit run on the CPU in a later stage, with the step-2 code paths and the step-2 B0 grid (dev selection only). That stage needs a small adapter that loads `best.pt` of F1g in the pipeline. It is **not written yet**; it gets its own review before it runs. The test split is scored once, after `frozen.json` of this step exists.

## 4. Pre-registered criteria (test, scored once)

| ID | Criterion | Pass if |
|---|---|---|
| C1 | front end reads the time course | test PER (real) below the time-shuffled control, bootstrap 95 % interval of (shuffled - real) above **0.05** |
| C2 | end-to-end text better than nothing | test WER < 1.0 with the bootstrap 95 % upper bound < 1.0 |
| C3 | language model alone | audit `lm_share` < 0.25 |
| C4 | guard on signal-free input | WITHHOLD rate >= 95 % on each of `zeroed` and `noise` |
| C5 | commit precision | reported with its one-sided 95 % bound; no pass threshold |

## 5. Expectations (not criteria)

Our guess: dev PER 0.40-0.60 (in the stall check, the CPU model F1c without dropout, trained on the 5,024 recordings of at most 8 s, reached dev PER 0.59 after 7 epochs against 0.74 time-shuffled). Test WER 0.75-1.0 with B0.

## 6. Disclosed changes against step 2

| Part | Step 2 (F1c) | Step 3 (F1g) | Why |
|---|---|---|---|
| Training lengths | all recordings (up to 54 s) from epoch 1 | length curriculum: recordings of at most 8 s in epochs 1-10, then all | **Main stall cause** ([stall-check.md](stall-check.md)): with long recordings in the batches, the model stays on the phoneme-prior plateau; with recordings of at most 8 s it leaves the plateau within 5-6 epochs |
| Regularisation | dropout 0.2 at the input, in each of 8 blocks and before the output; time masking from epoch 1 | dropout 0.1; masking from epoch 5 | Stall check: the step-2 regularisation delays the escape from the plateau (about 2x more epochs on 1,500 short recordings) |
| Model | conv only, 4.15 M parameters | conv + 6 Transformer layers, 16.03 M parameters (24 sessions) | GPU budget (D-37) |
| Padding | padded frames leak into the last valid frames through the strided convs | padded frames set to 0 before the strided conv | the valid output no longer depends on the batch padding (test) |
| C1 margin | difference > 0 | difference > 0.05 | step 2 passed C1 with 0.4 PER points, which says almost nothing |
| Guard rule | tau = the smallest dev risk with >= 20 % dev coverage | **open: to be fixed in this file before the freeze.** Proposal: the same rule, plus "never commit at risk 1.0" and "commit nothing if the floor needs risk 1.0" (results.md, section 6) | the step-2 rule was degenerate (tau = 1.0) |
