# Training-speed bench (M4-13 trainer)

A short GPU benchmark for the training-speed audit ([audit.md](audit.md)). It measures the top speed-up candidates on the real M4-13 trainer (look-ahead GRU, 5 x 768, 45 day layers, T15 features) for a few hundred steps each. It also checks the numerics of each candidate against the unchanged M4-13 step.

**Status: not run on the GPU.** Only the CPU dry run ran. The user approves the GPU run. This job is not in `tools/gpu_queue/queue.json`.

## What it measures

| Variant | GRU | Feed | Steps | Check | Question |
|---|---|---|---|---|---|
| `A_base` | native (MIOpen off) | M4-13 `train_step` | 300 | reference | What is the s/step now? |
| `A_repeat` | native | M4-13 | 60 | noise floor | How much do two equal runs differ (GPU atomics)? |
| `B_nosync` | native | prefetch thread, float16 pinned buffers, no host sync | 200 | loss curve | How much does the data feed cost? |
| `C_miopen` | MIOpen | M4-13 | 200 | grads + loss curve | Does the MIOpen GRU work now, and how fast is it? |
| `D_miopen_nosync` | MIOpen | prefetch | 300 | grads + loss curve | C and B together |
| `H_hybrid_nosync` | one input GEMM per layer + fused GRU cell per step | prefetch | 300 | grads + loss curve | The fallback if MIOpen fails |
| `E_best_b96` | fastest passing of B / D / H | prefetch | 100 | none (a recipe change) | Trials per second and peak memory at batch 96 |
| `F_best_bf16` | fastest passing | prefetch, bf16 autocast | 100 | loose loss curve | Does bf16 help now? |
| `P_base_load_below` | native | M4-13, 8 busy CPU processes, trainer below-normal | 80 | none | How much does CPU load slow the trainer now? |
| `P_base_load_normal` | native | the same load, trainer normal priority | 80 | none | Does a higher priority remove the slow-down? |
| `P_best_load_below` | fastest passing | the same load, below-normal | 80 | none | Is the fast variant less sensitive to CPU load? |

Numerics checks:

- **Grad check** (before C, D, H): one fixed batch of 8 real trials, dropout off. Output, loss and all gradients of the variant GRU vs the native GRU. Pass: output relative L2 error <= 1e-4 and every gradient relative L2 error <= 1e-3. A variant that fails (or raises a MIOpen error) is skipped. That is a result, not an error.
- **Loss-curve check** (B, C, D, H): the same seed and the same batch sequence as `A_base`. Pass: each of the first 10 step losses within 1 % of A, and each 25-step window mean within max(3 %, 3 x the A vs `A_repeat` floor).

The time of a variant is the median s/step over 25-step windows (GPU synchronised only at the window ends). The first window is warm-up (MIOpen kernel compile, allocator) and is reported apart.

## GPU time

- Worst case (every variant as slow as now, about 1.3-1.4 s/step): 1,800 steps, about 45 min, plus about 3 min for the data load and the grad checks.
- Hard cap: 55 min of wall time over all launches (`gpu_clock.json`). A variant that would pass the cap is skipped and recorded as skipped.
- So the job uses at most about **0.92 GPU-h**. If MIOpen or the hybrid GRU is faster, it uses less.
- It needs about 2 GB of RAM for the data (every 4th train trial of each session) and the same GPU memory as M4-13 at batch 64 (batch 96 for E).

## Run (after the user approves; no other GPU job may run)

```
C:\venvs\fidetype-rocm\Scripts\python.exe -I experiments\2026-11-28-training-speed-bench\launch.py
```

The launcher starts `bench.py` detached with no visible window (`CREATE_NO_WINDOW`, new process group, breakaway from the job when Windows allows it). `bench.py` refuses to start (exit code 2) if a pid in `tools/gpu_queue/queue.json` (guard files or job pid files) is alive, for example the E2 job.

Output folder: `C:\Users\zhang\bci-data\derived\speed-bench\`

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

```
Get-Content C:\Users\zhang\bci-data\derived\speed-bench\run.log -Tail 20
New-Item C:\Users\zhang\bci-data\derived\speed-bench\pause -ItemType File    # stop at the next window end (exit 3)
Remove-Item C:\Users\zhang\bci-data\derived\speed-bench\pause; <launch again>  # finished variants are skipped
```

A pause loses at most the current variant (at most about 7 min). The variant runs again from its start at the next launch.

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
C:\venvs\fidetype-rocm\Scripts\python.exe -I experiments\2026-11-28-training-speed-bench\bench.py --dry-run --out <scratch folder>
C:\venvs\fidetype-rocm\Scripts\python.exe -m pytest -q -p no:cacheprovider experiments\2026-11-28-training-speed-bench\test_bench.py
```

The dry run hides the GPU (`HIP_VISIBLE_DEVICES=-1`; an empty string does not hide it on this build). It uses a tiny model (hidden 32, 2 layers), 12 short real trials, batch 8, 6 steps per variant, 1 CPU thread and 1 load process. Result: all 11 variants ran, exit code 0. On the CPU, B, C and D gave the same step losses as A to the last bit, and H differed by at most 1e-7 (relative). The pause file gave exit code 3, and the next launch skipped the finished variants. The 5 unit tests pass. The dry-run speeds are CPU speeds and say nothing about the GPU.

## Rules

- `bench.py` imports `experiments/2026-11-15-m4-13-long-train/train.py` and `t15.py` unchanged. It reads `derived/m4-01-02-lookahead` only. It writes only to `derived/speed-bench` and refuses any path with `p15-49` or `e2-self-teaching` in it.
- It trains no model for use and writes no checkpoint.
- A result of this bench changes no running or pre-registered experiment. A faster setting applies only to new runs, and a pre-registered plan needs an amendment before its run starts.
