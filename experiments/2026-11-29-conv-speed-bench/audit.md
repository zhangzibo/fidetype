---
title: Training-speed audit of the F3 causal-conv trainer (RX 7800 XT, ROCm on Windows)
type: audit
updated: 2026-11-29
---

# Training-speed audit: the F3 conv trainer

**Short answer:** almost all of the time is in the training steps (99.1 %). Run start-up (0.0 %) and evaluation (0.9 %) do not matter. Two changes keep the maths and can go into Plans A and B through their amendment 1: a prefetch feed (estimate 5-8 %) and a depthwise conv in the (B, T, d) layout with a hand-written backward (estimate 5-25 %; the range is wide because one kernel was never timed). A GPU bench of at most 30 min decides both. It has not run on the GPU.

Scope: the target-run step of `experiments/2026-11-25-f3-small-data-falcon/f3s.py` (`target_run.step_fn` + `train_loop`), with the trunk of `e1.py` / `emgdec.py` (`CausalBlock`, `conv_impl="torch"`). Plan B (`emgseeds.py`) and Plan A (`f3su.py`) call the same `f3s.slot_run` / `target_run` / `train_loop`. Plan A's pretraining has its own `step_fn` with the same model blocks.

In this page, **Fact** = measured or read from a file. **Estimate** = our reasoning, not measured.

## 1. Facts

### 1.1 Where the P15-54 GPU time went (`derived/p15-54/run.log`, `gpu_clock.json`)

| Part | Runs | Steps per run | s/step (mean of runs) | Wall s per run | GPU-h |
|---|---|---|---|---|---|
| pretrain-I (T15, 512 ch) | 1 | 10,000 | 0.531 | 5,386 | 1.50 |
| pretrain-M | 1 | 10,000 | 0.314 | 3,143 | 0.87 |
| pretrain-P | 1 | 10,000 | 0.366 | 3,712 | 1.03 |
| stage 1 (budget 12) | 8 | 800 | 0.310 | 250 | 0.56 |
| stage 2, budget 3 | 36 | 500 | 0.321 | 164 | 1.64 |
| stage 2, budget 6 | 12 | 650 | 0.327 | 216 | 0.72 |
| stage 2, budget 12 | 47 | 800 | 0.325 | 263 | 3.43 |
| stage 2, budget 24 | 43 | 1,100 | 0.324 | 360 | 4.30 |
| **Sum** | 149 | | | | **14.05** (clock: 50,588 s) |

The pilot (20 runs, 0.72 h) has its own clock and is not in the sum.

Split over all finished runs (incl. the pilot; 53,173 s of wall time):

| Part | Seconds | Share | How we measured it |
|---|---|---|---|
| Training steps | 52,685 | **99.1 %** | sum of (steps x logged s/step) |
| Start-up (run start to the first step) | about 1 in total | 0.0 % | first log time - start time - 100 x s/step |
| Final save + 'trained' rule + eval (+ C1 eval) | 477 | 0.9 % | last step log to DONE: 1.2-3.6 s per run |
| Checkpoints (`latest.pt`, every 4 min) | not separate (in the steps) | < 0.1 % | model about 8.8 M weights: about 0.1 GB with AdamW state |

So 138 short runs are **not** dominated by start-up. The process starts once per launch. A run builds its model and data in about 1 s.

The s/step does not depend on the budget (0.31-0.33 s for 15 to 120 train trials). The packer fills each batch to `max_frames` = 24,000 padded frames, so each step has about the same work.

### 1.2 The step, piece by piece

`target_run.step_fn` + `train_loop` (per step):

1. NumPy RNG, `torch.manual_seed`, `pack_batch` (trials until n x max length > 24,000), `collate` (float32 padded array, `np.repeat` of the 20 ms bins).
2. Pageable host-to-device copy of x (about 15 MB), `normalise` on the GPU.
3. `augment_w`: CPU `torch.randn` of the offset (B, 1, 192) and the white noise (B, T, 192); time masks in a Python loop; three pageable copies (noise about 15 MB).
4. Forward: per-session layer (einsum 192 x 192), P_in, 8 x (LayerNorm, transpose, `F.pad`, depthwise `nn.Conv1d`, transpose, GELU, Linear 512 -> 1024, GELU, dropout, Linear 1024 -> 512, dropout, add), LayerNorm, head, log-softmax.
5. CTC loss (host length tensors, no sync).
6. `torch.isfinite(loss)` in an `if`: a **host sync** after the forward.
7. backward, `clip_grad_norm_`, AdamW (foreach).
8. `float(loss.detach())`: a **full host sync** after the optimiser step. So steps 1-3 of the next step run while the GPU is idle.

### 1.3 Measured host cost (CPU, 1 thread, below-normal priority, 30 real batches, 2026-11-29)

| Budget | Batch (trials) | Max T (frames) | Padded frames | Real frames | pack | collate | augment CPU part (randn + masks) |
|---|---|---|---|---|---|---|---|
| 3 | 3.5 | 5,828 | 20,292 | 16,165 | 0.2 ms | 2.2 ms | 15.0 ms (randn 10.1) |
| 12 | 3.7 | 5,589 | 20,264 | 15,423 | 0.3 ms | 2.3 ms | 17.6 ms (randn 14.3) |
| 24 | 3.8 | 5,372 | 19,863 | 14,305 | 0.3 ms | 2.5 ms | 18.5 ms (randn 13.1) |

So the host part is about 18-21 ms per step (about 6 % of 0.32 s). It runs in series with the GPU (sync in step 8). 20-28 % of the padded frames are padding.

### 1.4 The depthwise conv on this ROCm build

- PyTorch sends a conv to MIOpen only if it is **not** grouped and dilated at the same time ("MIOpen currently does not support dilation with groups > 1", `ConvParams::use_miopen`). So the 2 blocks with dilation 1 use MIOpen. The 6 blocks with dilations 2, 4, 8 use PyTorch's own depthwise kernel. Fact (consistent with the find-db below: 25,609 grouped entries, all with dilation 1).
- MIOpen user find-db (`%USERPROFILE%\.miopen\db\gfx1101_30...ufdb.txt`, last write 2026-11-28 07:42, during P15-54). Depthwise k = 5, d = 512, batch 2-8, T 3,000-8,000 (about 3,100 shapes per direction):

| Direction | Fastest solver | Median time of the fastest | Sum of all solvers tried (find cost) |
|---|---|---|---|
| forward | ConvDirectNaiveConvFwd | 0.78 ms | 13.6 ms |
| backward data | ConvDirectNaiveConvBwd | 1.00 ms | 12.1 ms |
| backward weights | ConvBinWinogradRxSf2x3 | **6.91 ms** | 49.5 ms |

  So the 2 dilation-1 blocks cost about 2 x 8.7 = 17 ms per step (about 5 %). The time of PyTorch's depthwise kernel for the 6 dilated blocks is **not known**. The bench `parts` measures it.
- The F3 runs do not set `MIOPEN_FIND_MODE`. Every new (batch, T) shape runs a full find (about 75 ms of solver time, plus kernel compiles). The find-db caches the shapes across runs, and a pool repeats its shapes. The first pilot run showed 0.551, 0.420, 0.391, 0.351 s/step in its first 400 steps; later runs 0.31-0.33. Estimate: < 1 % of the total.
- `conv_impl="shift"` (emgdec) exists. P11-01 measured it slower: 0.435 vs 0.364 s/step ([P11-01 results](../2026-11-16-p11-01-emg-decoder/results.md)).

### 1.5 Compute floor (estimate)

Per frame, forward: 8 x (2 x 512 x 1,024) + 192 x 192 + 192 x 512 + 512 x 98 = about 8.6 M multiply-adds. 20,000 padded frames: forward + backward = about 1.0 TFLOP per step. At the measured fp32 rate (9.6 TFLOPS, compute-setup.md): about 0.11 s. The elementwise layers (LayerNorm, GELU x 2, dropout x 2, transposes, pad, add) move about 30 GB per step: about 0.05 s at 600 GB/s. So about 0.16 s is the floor of this recipe; 0.32 s is about 2x above it.

## 2. Where the time goes (estimate, per 0.32 s step)

| Part | ms | Basis |
|---|---|---|
| GEMMs (feed-forward, P_in, head, per-session layer), fwd + bwd | 110-150 | estimate §1.5 |
| Elementwise layers and copies | 50-70 | estimate §1.5 |
| Depthwise conv: 2 MIOpen blocks | about 17 | fact §1.4 (find-db timings) |
| Depthwise conv: 6 PyTorch-kernel blocks | unknown (0-100) | the rest of the step; `parts` measures it |
| Host feed in series (sampler, collate, CPU randn, copies) | 18-25 | fact §1.3 + copies |
| CTC, clip, AdamW, launch gaps | 10-20 | estimate |

## 3. Ranked changes

"Keeps results" = the same function, the same parameters and init, the same random numbers. Only the float summation order can change (as `conv_impl` torch vs shift in P11-01). "Changes results" = other random numbers, other batches or lower precision.

| # | Change | Kind | Expected gain | Effort | Risk | Plans A/B (not started) |
|---|---|---|---|---|---|---|
| 1 | **Depthwise conv in (B, T, d) layout** (`fastconv.set_dw_mode(model, "fast")` after the model build): 5 shifted multiply-adds, a hand-written backward (weight gradient = 5 reductions), no transposes, no MIOpen / PyTorch depthwise kernels. | keeps results (float order only; CPU: loss 1.3e-7, grads <= 3e-6 relative) | 5-25 % (estimate; at least the 17 ms of MIOpen weight gradients + transposes; more if the PyTorch depthwise kernel is slow) | Low: one call per model build | Low: grad check + curve check in the bench; same dropout masks (tested) | **Yes**, via amendment 1, if the bench passes and is >= 1.05x |
| 2 | **Prefetch feed**: host part of the step (sampler, collate, the CPU draws of `augment_w` in the same order) in a thread, pinned buffers kept alive until a CUDA event after their copies, non-blocking copies, loss read once per log window. The finite check (one sync per step) stays. | keeps results (bitwise equal on the CPU, and equal to `f3s.target_run`; tested) | 5-8 % (fact: 18-25 ms in series per step) | Medium: a copy of `target_run` with the split step (`bench.Job` shows it, tested against `f3s.target_run`) | Low | **Yes**, via amendment 1, if the bench passes and is >= 1.03x |
| 3 | **AdamW(fused=True)** | keeps results (float order only) | 1-3 % | Low | Low | Yes, with #1 or #2, only if the bench shows a gain |
| 4 | **CPU rule** (GRU audit #1): no CPU-heavy agent work while a GPU job runs. The F3 runners already run at normal priority with 3 threads. | no numerics change | 0 % quiet; avoids slow-downs under load (host part is in series) | None | None | Yes (process rule, no amendment) |
| 5 | Fewer evals / checkpoints / faster start-up | keeps results | < 1 % together (fact §1.1) | — | — | Not worth it |
| 6 | `MIOPEN_FIND_MODE=FAST` | keeps results (other solvers) | none expected; find cost < 1 % | Low | Medium: the immediate-mode pick for the weight gradient can be the naive solver (23-30 ms vs 7 ms Winograd, find-db) | No. Not needed after #1 (no MIOpen conv left) |
| 7 | **bf16 autocast** | changes results (precision) | unknown; maybe 1.3-2x on the GEMM part (RDNA3 WMMA) | Low | Needs a validation run | **No** (new plans only). The bench (`F`) gives a number |
| 8 | Length-bucketed batches (less padding) | changes results (other batches, other random numbers) | up to 15-20 % (fact: 20-28 % padding) | Medium | Needs validation | **No** (new plans only) |
| 9 | Noise on the GPU (`torch.randn` on the device) | changes results (other random numbers) | about 4 % alone; 0 after #2 | Low | — | **No**; #2 gives the same gain without a change |
| 10 | Fewer steps or larger `max_frames` | changes results | proportional | Config | Needs validation | **No** |
| 11 | `torch.compile`, HIP graphs | keeps results | — | — | — | Not feasible now (no triton; variable shapes every step) |

### Which changes are safe for Plans A and B

- **Safe through amendment 1 (before the run starts):** #1 (if the grad check and the curve check pass on the GPU), #2, #3 (only with a bench gain), #4. Each keeps the parameters, the init, the batches and the random numbers. The amendment must say: "speed-only change; same function and random numbers; float summation order differs; CPU equivalence tests in `experiments/2026-11-29-conv-speed-bench/test_bench.py`; GPU checks in `derived/conv-speed-bench/results.json`".
- **Not safe (they change results):** #7, #8, #9, #10. Use them only in new plans, after a validation run.
- How to apply #1 without editing f3s.py: call `fastconv.set_dw_mode(model, "fast")` on the model that `f3s.init_target` (or the runner's own `init_target` / pretraining `Net`) returns, before the optimiser is built. The state_dict does not change, so checkpoints stay compatible both ways.
- How to apply #2: a copy of `target_run` in the runner folder whose `step_fn` uses `fastconv.host_batch` (in a `Prefetch` thread) and `fastconv.device_batch`; the loop keeps the losses as GPU tensors and reads them at the 100-step log and at each `latest.pt` save. `bench.Job.step_fn` / `Job.split_loss` and `test_bench_steps_equal_f3s_target_run` show and test the split.
- Expected effect if #1 + #2 pass at the middle of the ranges: about 1.2x. Plan B (7.6 GPU-h expected) would save about 1.3 h; Plan A (14.4 GPU-h) about 2.4 h. These numbers are estimates until the bench runs.

## 4. The benchmark job

[bench.py](bench.py), [fastconv.py](fastconv.py), [config.json](config.json), [launch.py](launch.py), [test_bench.py](test_bench.py). Details in the [README](README.md).

- Variants: `A_base`, `A_repeat` (noise floor), `B_prefetch`, `C_dwfast`, `D_dwfast_prefetch`, `S_shift`, `E_best_fusedadam`, `F_best_bf16`, plus `parts` (time of each piece of a step).
- Numerics: grad check (output <= 1e-4, every gradient <= 1e-3 relative L2) before C, D, S; loss-curve check against `A_base` (first 10 steps within 1 %, 25-step window means within max(3 %, 3 x floor)).
- GPU time: hard cap 30 min over all launches; worst case about 12 min.
- Refusal: exit 2 while a pid of `tools/gpu_queue/queue.json` or of `refuse_if_alive` (E2 `p15-49/run.pid`, Plan B, Plan A, GRU bench) is alive.
- Lesson of the GRU bench "no-sync" race: `HostHold` keeps each host batch (pinned tensors) alive until a CUDA event recorded after its copies has completed; the window end waits for all of them.
- CPU: 16 tests pass; dry run done (all 8 variants; `B_prefetch` = `A_base` bitwise; `C`, `D`, `S` within 1.3e-7).

## 5. Decisions the bench gives

| Bench result | Next step |
|---|---|
| `C_dwfast` passes both checks and is >= 1.05x faster | Amendment 1 of Plans A and B: `set_dw_mode(model, "fast")` on every model build (target runs and Plan A pretraining). |
| `B_prefetch` passes and is >= 1.03x faster | Amendment 1: the split step in a runner-local copy of `target_run`. |
| `D` is the fastest passing variant | Both of the above. |
| `E_best_fusedadam` faster by >= 2 % and passes | Add `fused=True` to the same amendment. |
| `F_best_bf16` >= 1.3x and within the loose check | A validation plan for bf16 in new F3 plans (not A/B). |
| `parts` shows the PyTorch depthwise kernel is the largest piece and `C` still slow | Look at a GEMM form of the conv (unfold + bmm) next. |
