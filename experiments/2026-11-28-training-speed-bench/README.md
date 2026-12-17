# Training-speed bench (M4-13 trainer)

**PowerShell paths**

Set `$BciData` to the data folder used by the runner. This setting only affects the examples in this guide.

```powershell
$BciData = Join-Path $HOME 'bci-data'
$Scratch = Join-Path $env:TEMP ([guid]::NewGuid().ToString())
```

A short GPU benchmark for the training-speed audit ([audit.md](audit.md)). It measures the top speed-up candidates on the real M4-13 trainer (look-ahead GRU, 5 x 768, 45 day layers, T15 features) for a few hundred steps each. It also checks the numerics of each candidate against the unchanged M4-13 step.

**Status: three GPU runs on 2026-11-28/29 (results below).** This job is not in `tools/gpu_queue/queue.json`.

## What it measures

| Variant | GRU | Feed | Steps | Check | Question |
|---|---|---|---|---|---|
| `A_base` | native (MIOpen off) | M4-13 `train_step` | 300 | reference | What is the s/step now? |
| `A_repeat` | native | M4-13 | 60 | noise floor | How much do two equal runs differ (GPU atomics)? |
| `B_nosync` | native | prefetch thread, float16 pinned buffers, no host sync | 200 | loss curve | How much does the data feed cost? |
| `C_miopen` | MIOpen | M4-13 | 200 | grads + loss curve | Does the MIOpen GRU work now, and how fast is it? |
| `D_miopen_nosync` | MIOpen | prefetch | 300 | grads + loss curve | C and B together |
| `H_hybrid_nosync` | one input GEMM per layer + fused GRU cell per step | prefetch | 300 | grads + loss curve | The fallback if MIOpen fails |
| `G_hybrid_sync` | hybrid (as H) | M4-13 (as A) | 300 | grads + loss curve | The hybrid GRU alone, without the nosync feed |
| `I_fused_sync` | fused: hybrid forward + custom backward ([fused_gru.py](fused_gru.py)) | M4-13 (as A) | 300 | grads + loss curve | Does a custom backward make G faster? |
| `E_best_b96` | fastest passing of B / D / H | prefetch | 100 | none (a recipe change) | Trials per second and peak memory at batch 96 |
| `F_best_bf16` | fastest passing | prefetch, bf16 autocast | 100 | loose loss curve | Does bf16 help now? |
| `P_base_load_below` | native | M4-13, 8 busy CPU processes, trainer below-normal | 80 | none | How much does CPU load slow the trainer now? |
| `P_base_load_normal` | native | the same load, trainer normal priority | 80 | none | Does a higher priority remove the slow-down? |
| `P_best_load_below` | fastest passing | the same load, below-normal | 80 | none | Is the fast variant less sensitive to CPU load? |
| `B2_nosync_fixed` | native | fixed feed `nosync2` (see below) | 200 | loss curve | Does the fixed feed give finite losses equal to A? |
| `H2_hybrid_nosync_fixed` | hybrid | `nosync2` | 300 | grads + loss curve | The feed change alone, vs `G_hybrid_sync` |
| `I2_fused_nosync_fixed` | fused | `nosync2` | 300 | grads + loss curve | The feed change alone, vs `I_fused_sync` |

The three `*_fixed` variants are at the end of the list, so a full run keeps the old order. Run them with `--run` and `--only`. `E_best_*` / `F_best_*` / `P_best_*` still pick from B / D / H only.

Numerics checks:

- **Grad check** (before C, D, H): one fixed batch of 8 real trials, dropout off. Output, loss and all gradients of the variant GRU vs the native GRU. Pass: output relative L2 error <= 1e-4 and every gradient relative L2 error <= 1e-3. A variant that fails (or raises a MIOpen error) is skipped. That is a result, not an error.
- **Loss-curve check** (B, C, D, H): the same seed and the same batch sequence as `A_base`. Pass: each of the first 10 step losses within 1 % of A, and each 25-step window mean within max(3 %, 3 x the A vs `A_repeat` floor).

The time of a variant is the median s/step over 25-step windows (GPU synchronised only at the window ends). The first window is warm-up (MIOpen kernel compile, allocator) and is reported apart.

## GPU time

- Worst case (every variant as slow as now, about 1.3-1.4 s/step): 1,800 steps, about 45 min, plus about 3 min for the data load and the grad checks.
- Hard cap: 55 min of wall time over all launches (`gpu_clock.json`). A variant that would pass the cap is skipped and recorded as skipped.
- So the job uses at most about **0.92 GPU-h**. If MIOpen or the hybrid GRU is faster, it uses less.
- It needs about 2 GB of RAM for the data (every 4th train trial of each session) and the same GPU memory as M4-13 at batch 64 (batch 96 for E).

## Manual guard for the nosync2 stress test

**Hold by default.** This runbook grants no permission to start or resume.
The operator checks the following conditions before any proposed run and
records the readings and decision in the operator log. Only the GPU queue
(`tools/gpu_queue/`) may start a GPU process. Never run GPU commands by hand.

1. Require the owner's approval for this rerun, a reviewed pre-registration
   and a matching queue job with `approved: true`. Verify that no other GPU
   job is running and the worker will run at Normal priority. A PID check
   in [stress_nosync2.py](stress_nosync2.py) alone cannot reserve the GPU.
2. Verify the exact `--out` folder or the default
   `derived/speed-bench/runs/nosync2-stress` under the configured data root.
   Protect earlier outputs. Resolve any junction to identify the volume
   that receives the writes. Check free space on that volume and C: and
   available physical RAM in Windows. Apply both limits on a shared volume.

   | Resource | Minimum to start or resume | Low reading during a run |
   |---|---|---|
   | Output volume | 150 GB free | below 75 GB free |
   | C: | 100 GB free | below 50 GB free |
   | Available RAM | greater of 8 GB and 25% of total | below the greater of 4 GB and 12.5% of total |

3. Block admission if any check fails, a reading is unknown, or the
   operator cannot monitor the job through worker exit. Check the same
   resources every minute and at each phase change. Record the time,
   readings and phase. After three consecutive low checks, request a
   cooperative pause via `<out>/pause`, block further starts and report
   the condition. Do the same immediately if monitoring fails.
   Never kill the process or assume a pause request means it has stopped.
4. **The current stress entry lacks a reliable pause across all phases.**
   Only the training comparison calls [run_variant](bench.py), which checks
   `<out>/pause` or `<out>/stop` at window boundaries. The synthetic feed
   loop and optional old-feed control ignore both files. The script does
   not handle `Paused` as a resumable exit. Keep GPU admission blocked
   until the approved queue path can stop cooperatively in every phase.
   If pressure occurs during an existing run, alert the owner immediately,
   keep monitoring and hold the GPU slot until the worker exits.
5. Check `run.log`, the worker exit status and the final `ok` in
   `stress.json`. The script writes intermediate JSON too. A partial file
   cannot establish success or resume a run. There are no model checkpoints
   to prune. Preserve the files and report a failure or lost worker.
   Disable automatic retries for this non-resumable job. A fresh run needs
   a new admission check and owner approval.

For the stress test, verify queue log rotation at 100 MB with five files
kept. Monitor worker-owned logs separately, including `run.log` and
`curve.jsonl`. Hold the next run and report uncontrolled growth. Never
truncate an active log or delete data to clear a guard.
See the [resource rules](../../wiki/questions/autonomous-cycle.md#resource-guards-for-automatic-gpu-runs).

## Historical GPU arguments (queue only)

```
C:\venvs\fidetype-rocm\Scripts\python.exe -I experiments\2026-11-28-training-speed-bench\launch.py
```

The launcher starts `bench.py` detached with no visible window (`CREATE_NO_WINDOW`, new process group, breakaway from the job when Windows allows it). `bench.py` refuses to start (exit code 2) if a pid in `tools/gpu_queue/queue.json` (guard files or job pid files) is alive, for example the E2 job. It checks only that the pid is alive (`tasklist`). It does not need a `DONE` marker of E2, so it starts when E2 waits at its grid gate (exit code 4, no live pid). The E2 replay uses the hybrid GRU with the sync feed through its speed switch (`../2026-11-23-e2-self-teaching-t15/amendment-3.md`).

A named run keeps earlier results. It writes to `speed-bench\runs\<name>\` (pid file, markers and logs too):

```
C:\venvs\fidetype-rocm\Scripts\python.exe -I experiments\2026-11-28-training-speed-bench\launch.py --run g-hybrid-sync --only A_base,A_repeat,G_hybrid_sync --cap-min 30
```

`--only` runs only the named variants (in config order). `--cap-min` sets a lower GPU cap for the run.

Output folder: `$BciData\derived\speed-bench\`

| File | Content |
|---|---|
| `viewer.json` | written once at start (live training viewer, `tools/live_view/register.py`) |
| `run.log` | the text log |
| `curve.jsonl` | one line per 25-step window: variant, step, train_loss, s_per_step, total_steps |
| `grad_checks.json` | the MIOpen and hybrid grad checks |
| `variants/<name>.json` | the full record of each variant (with all step losses) |
| `results.json` | the summary: s/step, speed-up vs A, trials/s, peak memory, checks |
| `gpu_clock.json` | wall time over all launches |
| `run.pid`, `run.out`, `launcher.log` | from the launcher |
| `DONE` / `FAILED` / `STOPPED` | status markers |

## Check, stop, resume

These paths apply only to the default timing bench. They do not control
the stress test or a named run.

```
Get-Content "$BciData\derived\speed-bench\run.log" -Tail 20
New-Item "$BciData\derived\speed-bench\pause" -ItemType File    # stop at the next window end (exit 3)
```

For the timing bench only, a pause loses at most the current variant (at most about 7 min). Leave the marker in place for the operator to review. Only an approved queue resume after the start checks may repeat the interrupted variant. Finished variants are skipped.

## Exit codes

| Code | Meaning | Marker |
|---|---|---|
| 0 | done (a skipped or failed variant is a result) | `DONE` |
| 2 | refused: usage, `DONE` exists, a pause/stop file at start, another GPU job alive | none |
| 3 | paused: pause/stop file during the run | none |
| 4 | no GPU visible (`torch.cuda.is_available()` is False): check the ROCm venv | none |
| 5 | data stop: the `A_base` loss is not finite (the setup is broken) | `STOPPED` |
| 1 | any other error | `FAILED` (traceback) |

## CPU dry run (done 2026-11-28)

```
C:\venvs\fidetype-rocm\Scripts\python.exe -I experiments\2026-11-28-training-speed-bench\bench.py --dry-run --out "$Scratch"
C:\venvs\fidetype-rocm\Scripts\python.exe -m pytest -q -p no:cacheprovider experiments\2026-11-28-training-speed-bench\test_bench.py
```

The dry run hides the GPU (`HIP_VISIBLE_DEVICES=-1`; an empty string does not hide it on this build). It uses a tiny model (hidden 32, 2 layers), 12 short real trials, batch 8, 6 steps per variant, 1 CPU thread and 1 load process. Result: all 11 variants ran, exit code 0. On the CPU, B, C and D gave the same step losses as A to the last bit, and H differed by at most 1e-7 (relative). The pause file gave exit code 3, and the next launch skipped the finished variants. The unit tests pass (8 since the `G_hybrid_sync` change). The dry-run speeds are CPU speeds and say nothing about the GPU.

## Results (GPU, 2026-11-28, RX 7800 XT, torch 2.9.1+rocm7.2.1)

Follow-up decision on the [grouped day layer](results/notes-2026-12-16-grouped-day-layer.md). The note separates the generated CPU timing from these GPU results.

s/step = median over 25-step windows, first window excluded. Batch 64, 2,034 trials.

**Run 1** (22:20-22:40, all variants, `derived/speed-bench/`):

| variant | s/step | speed-up | loss curve | non-finite | note |
|---|---|---|---|---|---|
| `A_base` | 1.287 | 1.00 | reference | 0 | |
| `A_repeat` | 1.307 | 0.98 | ok (floor 9.4e-8) | 0 | |
| `B_nosync` | 1.208 | 1.06 | fail | 199 / 200 | |
| `C_miopen`, `D_miopen_nosync` | - | - | - | - | skipped: MIOpen grad check raised `miopenStatusUnknownError` |
| `H_hybrid_nosync` | 0.704 | 1.83 | fail | 298 / 300 | |
| `E_best_b96` | 1.311 | 0.98 | none | 98 / 100 | native + nosync (no variant passed) |
| `F_best_bf16` | - | - | - | - | HIP out of memory (26.42 GiB reported allocated on a 16 GiB card) |
| `P_base_load_*` | - | - | - | - | `target_lengths` value -3061038224957440 in `ctc_loss` |
| `P_best_load_below` | 0.260 | - | none | 80 / 80 | non-finite: not a valid time |

Hybrid grad check: output error 0.0, max gradient error 6.8e-7: ok.

Every nosync variant gave non-finite losses, also with the native GRU. The likely cause is a race in the nosync feed: pinned host buffers made in the prefetch thread (`bench.py`, `host_collate`, `pin_memory()`) are freed after `step_nosync` while their non-blocking copies (`device_collate`) can still be queued, so the next batch can overwrite them before the copy. After the nosync variants, the process state was broken (the garbage `target_lengths` and the impossible memory figure come from variants that ran later in the same process). The old nosync feed stays as it was (history reproducible). The fix is the new feed `nosync2` (next section); it is not run on the GPU yet.

**Run 2** (23:43-00:00, `derived/speed-bench/runs/g-hybrid-sync/`, `--only A_base,A_repeat,G_hybrid_sync --cap-min 30`, GPU clock 0.283 h):

| variant | s/step | speed-up | first 10 steps (max rel. diff.) | 25-step windows (max rel. diff.) | non-finite |
|---|---|---|---|---|---|
| `A_base` | 1.244 | 1.00 | reference | reference | 0 |
| `A_repeat` | 1.236 | 1.01 | 0.0 | 9.4e-9 | 0 |
| `G_hybrid_sync` | 1.012 | **1.23** | 0.0 | 6.6e-7 (limit 0.03): ok | 0 |

A CPU-heavy job of another task ran during steps 75-200 of `G_hybrid_sync` (1.5-5.3 s/step in those windows). The other windows took 0.71-0.80 s/step (about 1.6-1.75x). So 1.23x is a lower value. `G_hybrid_sync` passes; E2 uses it for its replay fits (amendment 3).

**Run 3** (2026-11-29 00:16-00:32, `derived/speed-bench/runs/i-fused-sync/`, `--only A_base,A_repeat,G_hybrid_sync,I_fused_sync --cap-min 30`, GPU clock 0.256 h; E2 was paused, no other job used the CPU):

The GRU backend `fused` ([fused_gru.py](fused_gru.py), tests in [test_fused_gru.py](test_fused_gru.py)) has the hybrid forward. Its backward is a custom autograd function: per step the fused cell backward kernel (`_thnn_fused_gru_cell_backward`) and one `addmm`; the `W_hh` and bias gradients are one GEMM / reduction over all steps.

| variant | s/step | speed-up vs A | speed-up vs G | loss curve (max window rel. diff.) | non-finite | peak GPU memory |
|---|---|---|---|---|---|---|
| `A_base` | 1.248 | 1.00 | - | reference | 0 | 7.34 GB |
| `A_repeat` | 1.209 | 1.03 | - | ok (1.1e-7) | 0 | 7.63 GB |
| `G_hybrid_sync` | 0.734 | 1.70 | 1.00 | ok (1.6e-6) | 0 | 7.86 GB |
| `I_fused_sync` | 0.674 | 1.85 | **1.09** | ok (1.7e-6) | 0 | 5.55 GB |

Grad checks (8 fixed trials, dropout off): `hybrid` max gradient error 6.8e-7, `fused` 6.9e-7, output error 0.0 for both: ok. A separate GPU probe (`FusedGRULayer` vs `nn.GRU` with cudnn off, fp32, 6 layer shapes up to B 32, K 150, I 7168, H 768, also with frozen weights) gave output error 0.0 and max gradient error 1.3e-6. The kernel workspace (B, 5H) matched the reference layout (r, z, n, hx, hn) to 1.7e-8.

`G_hybrid_sync` had 4 slow windows (0.90-1.10 s/step) in this run; its fast windows took 0.69-0.74 s/step. `I_fused_sync` was steady (0.64-0.70 s/step). Window against window, the gain of `fused` over `hybrid` is about 1.05-1.09x.

**Decision:** `fused` does not pass the E2 rule (speed-up vs `G_hybrid_sync` >= 1.15). The E2 replay fits stay on `hybrid`. The backend `fused` is available in `bench.py` and in the E2 speed switch, but it is not in use. It uses about 30 % less GPU memory; this can matter for a larger batch later.

## Feed `nosync2`: the fix of the nosync race (2026-11-29; CPU-tested; GPU result 2026-12-02: fail, see below)

Cause, from the code (`bench.py`):

1. `host_collate` calls `pin_memory()` in the prefetch thread (`Prefetch.run` calls `host_collate(..., pin)`).
2. `device_collate` queues non-blocking copies from these pinned tensors.
3. `step_nosync` returns, and the loop in `run_variant` drops the batch (`hosts` is bound to the next batch). The GPU is synchronised only at the window end (25 steps). So copies can still wait in the GPU queue when their pinned host buffers are freed. The thread then pins the next batches.

The old feed is safe only if this ROCm build's pinned allocator holds each freed block until an event after its copy, and if `pin_memory()` off the main thread is safe. The GPU results (non-finite losses with every GRU, then garbage `target_lengths` and a 26.42 GiB allocation in later variants) agree with a failure of one of the two. The CPU cannot show which one: the stress script below has a control for it.

The fix (`PinnedRing`, `step_nosync2`):

| | old `nosync` | `nosync2` |
|---|---|---|
| prefetch thread | pins each batch (`pin_memory()`) | pageable tensors only: no HIP call in the thread |
| pinned memory | new per batch, freed when the step returns | a ring of 8 slots (`config.json` `nosync2_ring_slots`), made on the main thread |
| reuse | the allocator decides | a slot is reused (or grown) only after `event.synchronize()` of the event recorded after its last copy |
| loss read | once per 25-step window | once per step, before clip / `opt.step` (as the E2 speed switch) |
| maths | - | the same bytes and the same ops as the sync feed |

The main thread copies each chunk into its slot (one host `memcpy` of the float16 batch). CTC lengths stay on the host. A variant record has `ring_waits` (reuses that had to wait), `ring_allocs` and `ring_stages`. The E2 speed switch has `nosync2` as an extra feed name (not in use; E2 `config.json` is unchanged).

CPU tests (`test_bench.py`): slot reuse order and that each reuse waits on the event of that slot (mock event), growth only after the wait, the staged batch equals the sync collate, `step_nosync2` equals `step_base` bit for bit, the feed part of the stress script. The CPU dry run gave the same step losses as `A_base` to the last bit for `B2` (and `H2` within 1e-7).

Historical stress arguments (`stress_nosync2.py`, about 5-10 min). See the [manual guard](#manual-guard-for-the-nosync2-stress-test) before considering a rerun.

```
C:\venvs\fidetype-rocm\Scripts\python.exe -I experiments\2026-11-28-training-speed-bench\stress_nosync2.py --with-old-feed
```

- Part 1: 300 steps of feed-only copies of synthetic float16 batches (real thread, `micro_chunks`, `host_collate`), with GPU busy work so the host runs ahead. Exact checksums (raw bits) on the host before the copy and on the GPU after it. Pass: 0 mismatches.
- Part 2: 50 steps M4-13 step vs `nosync2`, native GRU, fp32, real data. Pass: no non-finite loss, every step loss within 1e-3 of the base, and the bench curve check.
- `--with-old-feed` runs part 1 with the old feed last, as a control. Mismatches there confirm the race. No mismatches there point to another cause.
- Output: `derived\speed-bench\runs\nosync2-stress\stress.json` and `run.log`. Exit code 0 = pass, 1 = fail, 2 = refused.

Historical timing arguments. A stress pass does not authorize this separate GPU job.

```
C:\venvs\fidetype-rocm\Scripts\python.exe -I experiments\2026-11-28-training-speed-bench\launch.py --run nosync2 --only A_base,A_repeat,G_hybrid_sync,B2_nosync_fixed,H2_hybrid_nosync_fixed --cap-min 30
```

## Results: `nosync2` on the GPU (2026-12-02, after E2 ended)

The aggregates are in [results/](results/) (`nosync2-stress/stress.json`; `nosync2/results.json`, `grad_checks.json`, `gpu_clock.json`, `variants/*.json` with all step losses). The bench process was pinned to cores 8-15; a CPU test suite of another task ran on cores 0-7.

**Stress script** (14:18-14:24, `--with-old-feed`): exit code 0.

| Part | Result |
|---|---|
| 1: feed `nosync2`, 300 steps, 600 chunks | 0 mismatches; ring waits 0, allocs 38 |
| 2: 50 steps M4-13 step vs `nosync2` (native GRU) | 0 non-finite; max step-loss rel. diff. 1.3e-6; curve check ok (window max 3.1e-7) |
| control: old feed `nosync`, 300 steps | **0 mismatches** |

The old feed gave no mismatches in part 1. By the rule above, this points to a cause other than the pinned-buffer copy race.

**Bench run** (14:24-14:43, `runs/nosync2/`, `--only A_base,A_repeat,G_hybrid_sync,B2_nosync_fixed,H2_hybrid_nosync_fixed --cap-min 30`, GPU clock 0.318 h):

| variant | steps | s/step | speed-up vs A | non-finite | first non-finite step | loss curve | peak GPU memory |
|---|---|---|---|---|---|---|---|
| `A_base` | 300 | 1.281 | 1.00 | 0 | - | reference | 7.34 GB |
| `A_repeat` | 100 | 1.293 | 0.99 | 0 | - | ok | 7.25 GB |
| `G_hybrid_sync` | 300 | 0.781 | 1.64 | 0 | - | ok | 7.86 GB |
| `B2_nosync_fixed` | 200 | 1.159 | 1.11 | **129 / 200** | 71 | reported ok, **actually fail** | 6.96 GB |
| `H2_hybrid_nosync_fixed` | 300 | 0.664 | 1.93 | **287 / 300** | 13 | fail | 7.49 GB |

**Verdict: `nosync2` fails.** Both `nosync2` variants give non-finite losses on the GPU, with the native GRU and with the hybrid GRU. The steps before the first non-finite loss equal `A_base` (first 10 steps: max rel. diff. 7.7e-8). The stress script did not see this because its part 2 has only 50 steps (`B2` became non-finite at step 71). The fix of the feed is not confirmed, and the P2-19 done-when is not met. `G_hybrid_sync` (sync feed) stays the fast setting.

**Bench bug found:** `curve_check` in `bench.py` uses Python `max()` over the window list. When a window mean is NaN and the first window is finite, `max()` returns the finite value, so `B2` was reported as `curve ok`. Its `window_rel` has NaN from window 3. A NaN window must count as a fail. So the earlier `curve ok` of `B2` was false. **Fixed 2026-12-02:** `curve_check` now fails on any non-finite loss, window or first-step value (`finite` key; `np.max` keeps the NaN in `window_rel_max`), and the stress script's `rel_max` uses `np.max` and must be finite. Test: `test_curve_check` in `test_bench.py`.

## Rules

- `bench.py` imports `experiments/2026-11-15-m4-13-long-train/train.py` and `t15.py` unchanged. It reads `derived/m4-01-02-lookahead` only. It writes only to `derived/speed-bench` and refuses any path with `p15-49` or `e2-self-teaching` in it.
- It trains no model for use and writes no checkpoint.
- A result of this bench changes no running or pre-registered experiment. A faster setting applies only to new runs, and a pre-registered plan needs an amendment before its run starts.
