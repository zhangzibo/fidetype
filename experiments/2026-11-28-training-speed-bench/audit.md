---
title: Training-speed audit of the M4-13 trainer (RX 7800 XT, ROCm on Windows)
type: audit
updated: 2026-11-28
---

# Training-speed audit: can we train faster?

**Short answer:** probably yes, by about 2-3x on the main T15 trainer, but only after one short GPU benchmark. The biggest unknown is the MIOpen GRU. We last tested it on the same ROCm build. It failed then, but in a different model setup (multi-layer, with dropout). The current model setup (single-layer GRUs, no dropout inside) has no test record. One rule change (CPU load and process priority during GPU jobs) costs nothing and removes the 1.5-3.8x slow-downs that we saw when agents ran CPU tests.

The benchmark is [bench.py](bench.py) ([README](README.md)). It takes at most 0.92 GPU-h. It has not run on the GPU. The user approves GPU runs.

Scope: `experiments/2026-11-15-m4-13-long-train/train.py` + `t15.py` (the trainer of M4-13, the E2 base and E2 fits, the calibration hold-out plan). The F3 runners use a different causal-conv model (about 0.31-0.33 s/step). Only items 1 and 4 below apply to them. We did not benchmark them.

In this page, **Fact** = measured or read from a file. **Estimate** = our reasoning, not measured.

## 1. Facts

### 1.1 Environment

| Item | Value | Source |
|---|---|---|
| torch / HIP | 2.9.1+rocm7.2.1 / 7.2.53211-158bd99533 | `torch.__version__`, `torch.version.hip` (2026-11-28) |
| Install date of torch and the ROCm SDK wheels | 2026-11-08 00:39-00:40 | `dist-info` folder times in `C:\venvs\fidetype-rocm` |
| ROCm at M3-28 (2026-11-13) | the same install (no change since 2026-11-08) | above; [compute-setup](../../wiki/questions/compute-setup.md) |
| M3-28 MIOpen note | "MIOpen GRU backward fails on this ROCm build (`miopenStatusUnknownError`; the MIOpen dropout kernel does not compile)". The model then became 5 separate single-layer GRUs with MIOpen off. | [M3-28 results.md](../2026-11-13-confirmatory-t12-v2/results.md), deviation 2 |
| Test record of a single-layer MIOpen GRU with dropout 0 | none found | grep of the repo |
| triton in the venv | not installed | `importlib.util.find_spec("triton")` is None |
| MIOpen available to torch | yes (`torch.backends.cudnn.is_available()`) | 2026-11-28 |
| `HIP_VISIBLE_DEVICES=""` | does **not** hide the GPU (`torch.cuda.is_available()` stays True). `-1` hides it. | 2026-11-28 |
| CPU | Ryzen 7 9800X3D, 8 cores / 16 logical CPUs | `Win32_Processor` |
| M4-13 process | isolation class "background": logical CPUs 0-7, below-normal priority, 4 threads | `runs/m4-13-long0/stderr.log`, `train.py` lines 36-37 |

### 1.2 The trainer, step by step

`train.py` `train_step` (per step, batch 64, bucket sampler, one micro-chunk in most steps):

1. `bucket_batch`: a list lookup (the epoch lists are built once).
2. `micro_chunks`: sort and cut. 0.05 ms.
3. `collate`: random cuts (NumPy), a float32 padded array (64 x up to 2,500 bins x 512), a blocking host-to-device copy, 4 more small blocking copies, noise on the GPU.
4. Forward: smoothing conv, day layer (einsum), 5 `nn.GRU` layers (MIOpen off, so the native ATen loop), the look-ahead branch.
5. `ctc_loss` with **host** length tensors: `model.n_frames(lens).cpu()` waits for the forward to end (a full sync).
6. `backward()`, then `float(loss)`: a second full sync (it waits for the full backward).
7. `clip_grad_norm_`, `AdamW.step()`.
8. Every 4 min: `latest.pt` (547 MB). Every 5 % of the budget: an eval on `val_select`.

### 1.3 Speeds

| Run | Batch | s/step | Source |
|---|---|---|---|
| M4-13 long run, 115,000 steps | 64 | mean 1.27; p10 1.236, p50 1.265, p90 1.331, max 1.589 (1,150 log windows of 100 steps) | `runs/m4-13-long0/train.log` |
| M4-13 smoke test | 64 | 1.33-1.42 | M4-13 plan.md |
| M4-12 smoke, fixed 900 bins | 64 | 1.04 (native GRU), 2.00 (hand-written Python GRU loop), 7.38 (bf16 autocast) | M4-12 plan.md |
| M4-12 | 96 | about 1.5 | M4-12 plan.md |
| M4-12 | 128 | 5.66 (GPU memory spills to shared memory) | M4-12 plan.md |
| M4-13 "days" sampler | 64 | 5.4-6.0 | M4-13 plan.md |
| E2 fits (task brief) | 32 | 1.03-1.15; 1.8-4.35 while other agents ran CPU tests | task brief |

### 1.4 Data and cost of the host-side feed

| Item | Value |
|---|---|
| Train trials | 8,072 arrays (float16, 512 channels) |
| Bins per trial | mean 875, median 836, p90 1,275, max 2,475 |
| GRU steps per trial (patch 14, stride 4) | mean 216 |
| Serial GRU cell steps per forward | about 5 x 216 = 1,080 (the same again in the backward) |
| Host collate (NumPy part), 1 thread, 20 real batches of 64 | mean 46.9 ms, max 82.8 ms |
| Size of the padded float32 batch | mean 99.9 MB, max 175 MB |
| `micro_chunks` / `batches()` | 0.05 ms / 1 ms per epoch |
| `torch.save` of a 547 MB `latest.pt` (CPU, same size) | 0.28 s |
| Evals in M4-13 | 20 x 11.0-14.3 s = about 4 min of 40.56 h (0.16 %) |
| Checkpoints in M4-13 | about 600 x 0.28 s = about 3 min (0.12 %) |

So the host-side feed costs about 50-100 ms per step **without** contention (about 4-8 % of 1.27 s). It runs in series with the GPU work, because the syncs in steps 5 and 6 block the overlap. It cannot reach 1 s per step alone. Under CPU contention at below-normal priority it can grow.

### 1.5 Does a long run keep improving? (M4-13, `metrics.jsonl`)

| Fraction of 115,000 steps | 5 % | 20 % | 35 % | 50 % | 65 % | 75 % | 90 % | 100 % |
|---|---|---|---|---|---|---|---|---|
| val_select PER | 0.2548 | 0.1471 | 0.1300 | 0.1252 | 0.1229 | 0.1211 | 0.1209 | 0.1204 |
| val_select loss | 24.29 | 16.85 | 17.54 | 18.82 | 19.29 | 19.71 | 19.74 | 19.73 |

The best PER is at the last step (cosine LR down to 1e-4). The second half (57,500 steps, about 20 h) gave 0.0048 PER. The val loss is lowest at 20 % and then goes up while the PER goes down.

### 1.6 CPU dry run of the bench (2026-11-28)

On the CPU, the split feed (`B_nosync`) and the MIOpen code path (`C`, `D`) gave the same step losses as `A_base` to the last bit. The hybrid GRU (`H`) differed by at most 1e-7 (relative). A first version of the hybrid GRU gave a 0.15 % different first-step loss: its output had a different memory layout, so the dropout mask after the GRU was different for the same random numbers. We fixed the layout. The lesson: a GRU replacement must keep the output strides of `nn.GRU` if the runs must match.

## 2. Where the time goes (estimate)

- **Compute floor.** About 34 M weights see about 64 x 216 = 13,800 GRU steps per batch. Forward + backward is about 6 x 34 M x 13,800 = 2.8 TFLOP per step. At the measured fp32 rate (9.6 TFLOPS, 4096 matmul, compute-setup.md), this is about 0.3 s.
- **Latency floor.** 2 x 1,080 dependent cell steps, each with at least 3 kernels of about 10 µs: about 0.07 s.
- **What the native path adds (our reading of the PyTorch source; not verified on this build).** With MIOpen off, the native loop computes the input projection once per time step, not once per sequence. For layer 0 this is a skinny 64 x 7,168 x 2,304 GEMM, 216 times, and 216 weight-gradient GEMMs of 66 MB each that add into one gradient. Each cell step also launches about 15 kernels in total (forward + backward). That is about 16,000 kernel launches and autograd nodes per step. At 20-50 µs host time each, that is 0.3-0.8 s of CPU work per step.
- **Conclusion.** The step is partly CPU-bound (kernel launches) and partly GPU-bound on small GEMMs. This matches three facts: batch 32 (E2 fits) costs almost as much per step as batch 64; CPU load from other agents slows the trainer by 1.5-3.8x; a Python GRU loop (more launches) was 2x slower. A realistic best is about 0.35-0.5 s/step: **about 2.5-3.5x headroom**.

## 3. Ranked speed-ups

Gain = expected change of the s/step of the M4-13 recipe (batch 64). "New runs only" = no change to a running job or to a pre-registered plan without an amendment before its run starts.

| # | Change | Expected gain | Basis | Risk to results | Effort |
|---|---|---|---|---|---|
| 1 | **CPU rule for GPU jobs.** No CPU-heavy agent work on the trainer's CPUs while a GPU job runs. Run the GPU trainer at normal priority on its own physical core (a new "gpu" isolation class); run agent CPU tests in "background" on the other cores. | No gain in a quiet machine. Removes the 1.5-3.8x slow-downs under contention (1.03-1.15 -> 1.8-4.35 s/step seen). | Fact (task brief) + estimate (CPU-bound step, §2). The bench (`P_*`) measures it. | None (no numerics change). Can apply to a running job (priority / affinity are process settings). | Low |
| 2 | **MIOpen GRU** (cudnn flag on around the 5 single-layer GRUs only; `flatten_parameters`). | 2-4x if it works (one fused sequence call per layer; the input GEMM runs once). Unknown if it fails. | Estimate. M3-28 failed with another setup on the same build. The bench (`C`, `D`) tests it with a grad check. | Different kernels: small float differences (the bench requires gradients within 1e-3 relative). New runs only. | Low |
| 3 | **Hybrid GRU** (fallback if #2 fails): one input GEMM per layer for all steps, then per step one hidden GEMM + the native fused GRU cell kernel. Same parameters, same output strides. | 1.2-1.6x. | Estimate: removes the 216 skinny 7,168-wide GEMMs of layer 0 and their gradient adds. It keeps about 3 Python ops per step (the old Python loop had about 10 and was 2x slower). The bench (`H`) measures it. | Float differences only (about 1e-7 on the CPU). New runs only. | Low-medium |
| 4 | **No-sync feed:** host collate in a prefetch thread, float16 pinned buffers (half the bytes), non-blocking copies, length tensors from the host, loss read once per log window. | 5-15 %. | Fact: host feed 50-100 ms/step in series (§1.4) + 2 full syncs per step. Estimate for the overlap. The bench (`B`) measures it. | None: the same maths and the same random numbers (bitwise equal on the CPU). Still log it. Applies to new runs. | Low |
| 5 | **Shorter cosine budget** for long T15 trainings (for example 57,500 instead of 115,000 steps). | 2x fewer steps (about 20 h per full training now). | Fact: PER 0.1252 at 50 % vs 0.1204 at 100 % of the same run, with the LR still at 2.6e-3 at 50 %. Estimate: a full anneal in 57,500 steps gives about 0.121-0.125. | Changes results. Needs one validation run. Not for pre-registered plans that fix 115,000 steps, unless amended before the start. | Config only; validation costs GPU time |
| 6 | **Batch 96** (with LR scaling and a matched step budget). | About +25 % trials/s (M4-12: about 64 vs 50 trials/s). Maybe more after #2 (less memory). | Fact (M4-12) + estimate. The bench (`E`) measures it with the fastest variant. | Changes the optimisation. Needs validation. Batch 128 did not fit with the native GRU. | Low; validation costs GPU time |
| 7 | **bf16 autocast.** | Unknown with MIOpen. 7x **slower** with the native GRU (M4-12). | Fact (M4-12). The bench (`F`) tests it with the fastest variant. | Lower precision; needs validation. | Low |
| 8 | **HIP graphs** for the GRU stack per padded shape. | Maybe 1.5-2.5x (removes most launch cost). | Estimate only. | Same maths. | High: about 20 padded lengths x batch sizes, the CTC host sync, unknown ROCm-on-Windows support. Only if #2 and #3 fail. |
| 9 | **torch.compile.** | None now. | Fact: no triton in the venv, so inductor cannot make GPU kernels. | n/a | Not feasible. Check again when AMD ships triton for Windows. |
| 10 | Fewer or shorter evals; fewer checkpoints. | < 0.3 % together. | Fact (§1.4). | None. | Keep as is. Optional: `checkpoint_minutes` 10 instead of 4 cuts SSD writes (about 8 GB/h now). |
| 11 | DataLoader worker processes; all features in GPU memory. | No more than #4. | Estimate: Windows spawn copies the 7 GB dataset per worker; the features (about 7 GB float16) do not fit next to the model and activations in 16 GB. | — | Not needed if #4 works. |

### What applies to which job

- **E2 (running, pre-registered):** no code change. Only #1 (priority, affinity, CPU rule) can help it now. E2 still has about 232,000 fit steps planned (`tools/rental/speed_test.py`), about 70 h at 1.1 s/step, so #1 matters most there.
- **T15 calibration hold-out (pre-registered, not started; one 115,000-step retrain):** #2/#3 + #4 could cut it from about 40 h to about 15-20 h. This needs an amendment before the run starts (backend change; same recipe).
- **New T15 trainings:** all of #1-#4 after the bench; #5 and #6 only after a validation run.
- **F3 runners (conv model):** #1 and #4 only.

## 4. The benchmark job

[bench.py](bench.py), [config.json](config.json), [launch.py](launch.py), [test_bench.py](test_bench.py). Details in the [README](README.md).

- It imports the M4-13 `train.py` and `t15.py` unchanged. It uses every 4th train trial of each session (about 2,000 trials; all 45 day layers stay).
- 11 variants: `A_base` (reference), `A_repeat` (noise floor), `B_nosync`, `C_miopen`, `D_miopen_nosync`, `H_hybrid_nosync`, `E_best_b96`, `F_best_bf16`, and three CPU-load variants (`P_*`).
- Numerics: a grad check (output <= 1e-4, every gradient <= 1e-3 relative L2) before each MIOpen or hybrid variant; a loss-curve check against `A_base` with the same seed and batches (first 10 steps within 1 %, 25-step window means within max(3 %, 3 x the A vs A_repeat floor)).
- GPU time: at most 55 min of wall time over all launches (a hard cap), so at most about 0.92 GPU-h. Worst case without any speed-up: about 48 min.
- Conventions: detached launcher with no window, `run.log`, `run.pid`, `DONE` / `FAILED` / `STOPPED`, exit codes 0/2/3/4/5, outputs only in `C:\Users\zhang\bci-data\derived\speed-bench\`, `viewer.json` written once at start. It refuses to start while a pid of `tools/gpu_queue/queue.json` is alive (the E2 job now).
- CPU dry run: done (§1.6). Not launched on the GPU. Not in the GPU queue.

## 5. Decisions the bench gives

| Bench result | Next step |
|---|---|
| `C`/`D` pass the grad and curve checks and are >= 1.5x faster | Add an opt-in `gru_backend = "miopen"` to a **new** copy of the trainer (not the M4-13 files), with a CPU-side equivalence test. Use it for new runs. Write an amendment for the calibration hold-out plan before its start. |
| MIOpen fails, `H` passes and is >= 1.15x faster | The same with `gru_backend = "hybrid"`. Then consider HIP graphs (#8). |
| `B` >= 1.05x faster | Use the no-sync feed in new runs (same maths). |
| `P_base_load_normal` much faster than `P_base_load_below` | Make normal priority + a reserved core the rule for GPU trainers. Add a "gpu" class to `fidetype.utils.isolation`. |
| `E` > +20 % trials/s | Plan one validation run of batch 96 with a scaled LR. |
| `F` faster than its parent and within the loose curve check | Plan one validation run with bf16. |
