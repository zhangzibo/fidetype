---
title: E2 self-teaching on T15 - plan amendment 3 (hybrid GRU for the replay fits)
type: experiment-plan-amendment
status: in force from the replay relaunch of 2026-11-29
task: P15-49
amends: plan.md (29c1dc9), amendment-1.md, amendment-2.md; none of them is changed
updated: 2026-11-29
---

# Amendment 3 to the E2 T15 pre-registration: hybrid GRU for the replay fits

**Date:** 2026-11-29. **In force:** from the replay relaunch of 2026-11-29 on. This file and the `config.json` change (`"speed": {"gru_backend": "hybrid", "feed": "sync"}`) are in one commit. The commit is pushed before the relaunch.

**State of the run when this file was written.**

- The base stage (30,000 steps), the start guard and the grid are finished. They used the native GRU. The grid choice (LR 3e-4, 150 nightly steps) is committed (`27ee808`).
- The replay stage started on 2026-11-28 at 23:35 with the native GRU. A stop file paused it at 23:40 (exit at a safe point). At the pause, the first run (`F-U1-s0`) had 4 finished sessions in its checkpoint (`ckpt-004`). No other replay run had started.
- We did not analyse any replay result for this amendment. The decision below uses only the speed bench.

## 1. What changes

Only **how** the replay-stage fits run on the GPU. Not **what** they compute.

| item | before (plan + amendments 1-2) | with amendment 3 |
|---|---|---|
| GRU kernels in the fits (update 1, nightly fit) | `nn.GRU`, native ATen loop, MIOpen off | **hybrid**: one input GEMM per GRU layer for all time steps, then per step one hidden GEMM and the native fused GRU cell kernel (`_thnn_fused_gru_cell`). Same parameters, same gate order, same output memory layout |
| data feed in the fits | M4-13 `collate`, main thread, blocking copies | **unchanged** (`feed` = `sync`: the exact code path of before) |
| base stage, start guard, grid | native | **unchanged: native** (finished before this amendment) |
| forward passes (log-probs for offers, checks, phase C, CR buffer) | native | **unchanged: native** |
| arms, users, seeds, windows, steps, LR, batch, optimiser, augmentation, rules, thresholds, stop rules, cap | - | **unchanged** |
| result and record files | - | **unchanged format**. A new file `speed.json` in the output folder logs the switch per launch (requested, in use, pre-flight check, fallbacks) |

The code is `e2.py` (`Speed`, `gru_backend`, `fit` / `_fit`, `backend_check`, `speed_preflight`). The hybrid GRU is imported unchanged from the speed bench (`experiments/2026-11-28-training-speed-bench/bench.py`: `set_gru_mode`, `hybrid_gru_forward`). With `feed` `sync`, `_fit` runs the old feed code line by line; the bench `Prefetch`, `host_collate` and `device_collate` are not used. The M4-13 files `train.py` and `t15.py` are not changed.

**Scope in time.** The switch applies to the replay fits from this relaunch on. The 4 finished sessions of `F-U1-s0` used the native GRU. That run continues from its checkpoint with the hybrid GRU. All other runs use the hybrid GRU from their start. `speed.json` and `run.log` record the launch at which the switch came on.

## 2. Why

Speed only. The training-speed audit (`experiments/2026-11-28-training-speed-bench/audit.md`) found that the M4-13 step is partly bound by CPU kernel launches. The native GRU path runs the input projection once per time step. The hybrid GRU does it in one GEMM per layer. The README estimate for the fits is about 20 h of the about 54 h job.

## 3. The speed bench (2026-11-28, RX 7800 XT, torch 2.9.1+rocm7.2.1)

Two GPU runs of `experiments/2026-11-28-training-speed-bench/bench.py`. Both use the real model (5 x 768 GRU, 45 day layers), every 4th T15 train trial (2,034 trials), batch 64, seed 0. s/step = median over 25-step windows (first window excluded).

### 3a. Run 1 (22:20-22:40, all variants, `derived/speed-bench/`)

| variant | GRU | feed | s/step | speed-up vs A | loss-curve check | non-finite losses |
|---|---|---|---|---|---|---|
| `A_base` | native | M4-13 | 1.287 | 1.00 | reference | 0 |
| `A_repeat` | native | M4-13 | 1.307 | 0.98 | ok (floor 9.4e-8) | 0 |
| `B_nosync` | native | nosync | 1.208 | 1.06 | **fail** | 199 / 200 |
| `C_miopen`, `D_miopen_nosync` | MIOpen | - | - | - | skipped: grad check raised `miopenStatusUnknownError` | - |
| `H_hybrid_nosync` | hybrid | nosync | 0.704 | 1.83 | **fail** | 298 / 300 |
| `E_best_b96` | native | nosync, batch 96 | 1.311 | 0.98 | none | 98 / 100 |
| `F_best_bf16` | native | nosync, bf16 | - | - | error: HIP out of memory (reported 26.42 GiB allocated on a 16 GiB card) | - |
| `P_base_load_below`, `P_base_load_normal` | native | M4-13 | - | - | error: `target_lengths` value -3061038224957440 in `ctc_loss` | - |

Grad check `hybrid` (8 fixed trials, dropout off): output relative L2 error 0.0, loss relative error 0.0, max gradient relative L2 error **6.8e-7** (`grus.4.weight_ih_l0`), 29 gradients, none missing: **ok**. Grad check `miopen`: `RuntimeError: miopenStatusUnknownError`: **fail**.

Every variant with the nosync feed gave non-finite losses. The native GRU with the nosync feed (`B_nosync`) failed too, so the cause is the feed, not the hybrid GRU. So run 1 did not measure the hybrid GRU alone.

### 3b. Run 2 (23:43-00:00, `derived/speed-bench/runs/g-hybrid-sync/`)

Only `A_base`, `A_repeat` and a new variant `G_hybrid_sync` (the hybrid GRU with the M4-13 feed; otherwise equal to `A_base`, 300 steps). Hard cap 30 min. GPU clock 0.283 h.

| variant | s/step | speed-up vs A | first 10 step losses vs A (max rel. diff.) | 25-step windows vs A (max rel. diff.) | non-finite |
|---|---|---|---|---|---|
| `A_base` | 1.244 | 1.00 | reference | reference | 0 |
| `A_repeat` | 1.236 | 1.01 | 0.0 | 9.4e-9 (the noise floor) | 0 |
| `G_hybrid_sync` | **1.012** | **1.23** | 0.0 | **6.6e-7** (limit 0.03) | **0** |

Grad check `hybrid` (run 2): the same as run 1 (output 0.0, max gradient 6.8e-7): ok.

**Timing note.** From step 75 to step 200 of `G_hybrid_sync`, a CPU-heavy job of another task ran on the same machine (CPU only; the GPU was not shared). Those windows took 1.5-5.3 s/step. The windows before and after it took 0.71-0.80 s/step (about 1.6-1.75x vs A). The median 1.012 s/step includes the slow windows. So 1.23x is a lower value. We do not use the higher value for the decision.

### 3c. Likely cause of the nosync failure (not fixed here)

The nosync feed builds pinned host buffers in a prefetch thread (`bench.py` line 356, `pin_memory()`, called from the thread at line 398). The main thread copies them to the GPU with `non_blocking=True` (lines 366-372). After `step_nosync` returns (line 436), its host buffers are freed while the copies can still be queued (the loop syncs only at the window end, line 579). If the pinned-memory allocator of this ROCm build does not hold a freed block until its copy is done, the prefetch thread reuses the block and writes the next batch into it before the copy reads it. The GPU then gets wrong features and lengths. This fits: non-finite losses from the first window, with the native GRU too. Later, in the same process, the M4-13 feed got a garbage `target_lengths` value and the allocator reported more memory than the card has, so the process state was broken after the nosync variants. A fix (for example: keep the host buffers alive until an event after the copy, or sync before reuse) needs its own bench run. Until then, the nosync feed is not used.

### 3d. MIOpen probe (separate, information only)

After run 2, a 3-minute probe ran in a separate ROCm nightly venv (torch 2.16.0a0+rocm10.3.0a20261128, MIOpen 3.6.3, gfx1101): `nn.GRU` 5 layers with MIOpen on. It failed in the first forward/backward pass (`HIPRTC_ERROR_COMPILATION`, code object build failed for `gridwise_generic_reduction_first_call_multiblock_reduce_partial_dims.cpp`; `miopenStatusUnknownError`). MIOpen is not an option for this run.

## 4. Acceptance condition and decision

The hybrid GRU with the sync feed is accepted if all of these hold:

1. **Grad check** `hybrid`: `ok` true (output relative L2 error <= 1e-4, every gradient relative L2 error <= 1e-3, no missing gradient).
2. **Loss curve** of `G_hybrid_sync`: `status` "done", `curve_check.ok` true (each of the first 10 step losses within 1 % of `A_base`; each 25-step window mean within max(3 %, 3 x the `A_repeat` floor)), and 0 non-finite losses.
3. **Worth it:** `speedup_vs_A` >= 1.15.

| condition | value | holds |
|---|---|---|
| 1 | output 0.0, max gradient 6.8e-7 | yes |
| 2 | done, curve ok, max window diff. 6.6e-7, 0 non-finite | yes |
| 3 | 1.23 (with CPU interference; 1.6-1.75 without) | yes |

**Decision:** `"speed": {"gru_backend": "hybrid", "feed": "sync"}`. MIOpen: not in use (it fails). Feed nosync: not in use (it gives wrong data).

## 5. Guards in the run

- **Pre-flight on the job's own model and GPU.** At the start of each replay launch with the switch on, `speed_preflight` runs `backend_check` on 8 mid-length S8 items (the tuning session; no replay session): native vs hybrid, with the fit's frozen-weight set ("day": all GRU weights frozen) and the nightly set (the last GRU layer trains). Limits: output 1e-4, gradients 1e-3 (the bench limits). **If it fails, the GRU falls back to native** for that launch (the plan maths). `run.log` and `speed.json` record the result.
- **Runtime fallback.** If the hybrid GRU raises during a fit, the switch falls back to native for the rest of the launch, and that fit runs again from its start. A fit is a pure function of its inputs and seeds, so the result is then the native fit.
- **Tests (CPU).** `test_e2.py`: hybrid fits match native fits (loss within 1e-5 relative, weights within 1e-4 relative L2); a backend that raises falls back to the native fit; the switch OFF runs the code of before. `test_bench.py`: the hybrid GRU equals `nn.GRU` (forward, backward, output layout).

## 6. Effect on the results

- The hybrid fits use other GPU kernels. Their float results differ from native fits by rounding (limits above; measured 6.6e-7 on the loss curve over 300 steps). GPU atomics already make two native runs differ (the `A_repeat` floor). Over 100-150 fit steps, such differences can change a gate decision in a borderline session. This is the same kind of noise as a re-run of the native job. It is not a bias toward any arm: every arm, user and seed from this relaunch on uses the same switch.
- One run (`F-U1-s0`) has 4 sessions with native fits and the rest with hybrid fits. The results page reports this.
- No plan rule, threshold or reading depends on the kernel choice. P1-P5, the outcome table and both readings (plan, amendment 2) stay as they are.
- The results page reports: the switch in force (`speed.json`), every pre-flight check, every fallback, and the measured s/step of the fits.
