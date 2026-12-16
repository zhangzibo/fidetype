# Training-speed bench (F3 causal-conv trainer)

**PowerShell paths**

Set `$BciData` to the data folder used by the runner. This setting only affects the examples in this guide.

```powershell
$BciData = Join-Path $HOME 'bci-data'
$Scratch = Join-Path $env:TEMP ([guid]::NewGuid().ToString())
```

A short GPU benchmark for the conv training-speed audit ([audit.md](audit.md)). It measures the top speed-up candidates on the real F3 target-run step (`f3s.py`: per-session input layers, P_in, 8 causal blocks with d 512, head, CTC) for a few hundred steps each. It also checks the numerics of each candidate against the unchanged step.

**Status: written and CPU-tested on 2026-11-29. GPU run on 2026-12-02 (results below).** This job is not in `tools/gpu_queue/queue.json`. The user approves GPU runs.

The GRU bench ([../2026-11-28-training-speed-bench](../2026-11-28-training-speed-bench/README.md)) is the model for this bench. It covers the M4-13 / E2 GRU trainer.

## What it measures

| Variant | Depthwise conv | Feed | Steps | Check | Question |
|---|---|---|---|---|---|
| `A_base` | `nn.Conv1d` (as now) | f3s step as it is | 300 | reference | What is the s/step now? |
| `A_repeat` | as A | as A | 100 | noise floor | How much do two equal runs differ (GPU atomics)? |
| `B_prefetch` | as A | host part in a thread, pinned buffers, loss read once per window | 300 | loss curve | How much does the serial host feed cost? |
| `C_dwfast` | (B, T, d) layout, own backward ([fastconv.py](fastconv.py)) | as A | 300 | grads + loss curve | Is the conv slow (MIOpen Winograd weight gradient; PyTorch depthwise kernel for dilations 2, 4, 8)? |
| `D_dwfast_prefetch` | as C | as B | 300 | grads + loss curve | C and B together |
| `S_shift` | emgdec `conv_impl="shift"` | as A | 150 | grads + loss curve | Reference (P11-01 found it slower) |
| `E_best_fusedadam` | fastest passing of A-D | fastest | 200 | loss curve | Does `AdamW(fused=True)` help? |
| `F_best_bf16` | fastest passing of A-D | fastest, bf16 autocast | 200 | loose loss curve | Does bf16 help? (changes results: new plans only) |

Before the variants, `parts` times the pieces of one step with GPU syncs: host prep, model forward + backward (torch / fast / shift conv), the depthwise conv per dilation in both layouts, one feed-forward, CTC, clip + AdamW. Result: `parts.json`.

Numerics checks (as the GRU bench):

- **Grad check** (before C, D, S): one fixed batch, dropout off. Output, loss and all gradients of the variant vs the `nn.Conv1d` path. Pass: output relative L2 error <= 1e-4 and every gradient <= 1e-3. It also reports the train-mode output with the same random numbers (equal only if the dropout masks are the same).
- **Loss-curve check**: the same seed and batch sequence as `A_base`. Pass: each of the first 10 step losses within 1 % of A, and each 25-step window mean within max(3 %, 3 x the A vs `A_repeat` floor). `F` uses a 3x looser window rule and no first-step rule.

The time of a variant is the median s/step over 25-step windows. The first window is warm-up (MIOpen find for new shapes, allocator) and is reported apart.

Data and model: the P15-54 H2 cache (read only). The train pool of a stage-2 run at budget 12 (Plan B's budget): the first 12 trials of each of the 5 P15-54 test sessions. The eval trials are never read. Arm R, built by `f3s.init_target`. `f3s.py`, `e1.py` and `emgdec.py` are imported unchanged.

## GPU time

- Worst case (every variant as slow as now, about 0.33 s/step): 1,850 steps, about 10 min, plus about 2 min for `parts` and the grad checks.
- Hard cap: **30 min** of wall time over all launches (`gpu_clock.json`). A variant that would pass the cap is skipped and recorded as skipped.
- So the job uses at most **0.5 GPU-h**, expected about 0.2 GPU-h.

## Manual guard for the conv benchmark

**Hold by default.** This guide authorizes no GPU work. Only the GPU queue
(`tools/gpu_queue/`) may start or resume a job. Never invoke the GPU launcher
or worker by hand.

1. Confirm owner approval for the run, reviewed pre-registration and a
   matching queue job with `approved: true`. Require an idle GPU, one job
   at Normal priority and a monitor that follows the actual worker.
   [launch.py](launch.py) returns after starting a detached child. Its
   success does not mean the benchmark finished. Block admission if the
   queue cannot hold the slot for the lifetime of that child.
2. Identify the exact output directory from the launcher and run name.
   Use `derived/conv-speed-bench` for the default run or
   `derived/conv-speed-bench/runs/<name>` for a named run. Verify that
   `output_dir`, `run.pid` and `pause_file` refer to that same run.
   Resolve any junction before checking the output volume. Do not use
   the parent folder's pause file for a named run.
3. Before each start or resume, check free space on the output volume
   (at least **150 GB**) and C: (at least **100 GB**) and available RAM
   (at least **max(8 GB, 25% of total)**). Apply both disk checks even on
   one volume. Record the time, directory, readings and decision in the
   operator log. Hold if any check fails or cannot be verified.
4. During the run, check these resources every minute and at variant
   boundaries. A low reading is output space below **75 GB**, C: below
   **50 GB**, or available RAM below **max(4 GB, 12.5% of total)**.
   After three consecutive low checks, make sure the run's `pause` file
   exists and record the reason. If monitoring fails, request a pause
   immediately. Keep the slot reserved until the child exits. Never kill
   the worker. [bench.py](bench.py) checks flags at training window ends,
   so setup and gradient checks can delay the response.
5. Check the child PID, `run.log`, `gpu_clock.json` and terminal markers.
   A handled window pause saves the clock and returns 3. A marker present
   at startup causes refusal (2). If the expected exit cannot be confirmed,
   block further work and report it. Leave markers in place pending review.
   Resume only through the approved queue after the cause clears and all
   start checks pass. Keep the same output directory, variant selection
   and cumulative cap. The interrupted variant starts over. Check for
   cap-skipped variants even when `DONE` exists.
6. No model checkpoints need pruning. Preserve variant JSON and the clock.
   Verify queue log rotation at 100 MB with five files kept. Monitor
   `run.log`, `run.out`, `launcher.log` and `curve.jsonl` separately.
   Report excess growth without deleting files. Allow at most one automatic
   queue retry after a crash or lost worker, subject to the same checks.
   On a second failure, stop and report. Never retry a data stop as a crash.

[Resource rules](../../wiki/questions/autonomous-cycle.md#resource-guards-for-automatic-gpu-runs)

## Historical GPU arguments (queue only)

```
C:\venvs\fidetype-rocm\Scripts\python.exe -I experiments\2026-11-29-conv-speed-bench\launch.py
```

The launcher starts `bench.py` detached with no visible window. `bench.py` refuses to start (exit code 2) while a pid of `tools/gpu_queue/queue.json` (guard files and job pid files) or of `config.json["refuse_if_alive"]` (E2 `derived/p15-49/run.pid`, Plan B, Plan A, the GRU bench) is alive. A pid file that exists but cannot be read also refuses.

A named run keeps earlier results (`conv-speed-bench\runs\<name>\`):

```
C:\venvs\fidetype-rocm\Scripts\python.exe -I experiments\2026-11-29-conv-speed-bench\launch.py --run dw-only --only A_base,A_repeat,C_dwfast --cap-min 15
```

Output folder: `$BciData\derived\conv-speed-bench\`

| File | Content |
|---|---|
| `viewer.json` | written once at start (`tools/live_view/register.py`) |
| `run.log`, `curve.jsonl` | the text log; one line per 25-step window |
| `parts.json` | where the time of one step goes |
| `grad_checks.json` | the fast and shift grad checks |
| `variants/<name>.json` | the full record of each variant (with all step losses) |
| `results.json` | the summary: s/step, speed-up vs A, peak memory, checks |
| `gpu_clock.json` | wall time over all launches |
| `run.pid`, `run.out`, `launcher.log` | from the launcher |
| `DONE` / `FAILED` / `STOPPED` | status markers |

## Check and request a pause

Set `$RunDir` to the verified output directory. This example uses the default
run. For a named run, append `runs\<name>` before checking or pausing it.

```powershell
$RunDir = Join-Path $BciData 'derived\conv-speed-bench'
Get-Content -LiteralPath (Join-Path $RunDir 'run.log') -Tail 20
```

Only when a pause is required and the marker is absent, request it once.

```powershell
New-Item -Path (Join-Path $RunDir 'pause') -ItemType File
```

A pause loses at most the current variant (at most about 2 min).

## Exit codes

0 done; 2 refused (usage, `DONE` exists, pause/stop file at start, another GPU job alive); 3 paused; 4 no GPU visible; 5 data stop (`A_base` loss not finite, `STOPPED`); 1 any other error (`FAILED` with the traceback).

## CPU tests and dry run

```
$env:HIP_VISIBLE_DEVICES="-1"; $env:CUDA_VISIBLE_DEVICES="-1"
C:\venvs\fidetype-rocm\Scripts\python.exe -m pytest -q experiments\2026-11-29-conv-speed-bench\test_bench.py
C:\venvs\fidetype-rocm\Scripts\python.exe -I experiments\2026-11-29-conv-speed-bench\bench.py --dry-run --out "$Scratch"
```

16 tests. The key ones: the (B, T, d) conv equals `nn.Conv1d` for dilations 1-8 (float64, plus `gradcheck`); the bench's `A_base` and `B_prefetch` steps give the same final train loss and the same final weights as `f3s.target_run` to the last bit on the CPU; the fast conv keeps the dropout masks. The dry run (tiny model, cropped trials) ran all 8 variants: `B_prefetch` losses equal `A_base` bitwise; `C`, `D`, `S` differ by at most 1.3e-7 (relative).

## Results (GPU, 2026-12-02, RX 7800 XT, torch 2.9.1+rocm7.2.1)

Run 14:43-14:54 after E2 ended, default launch (all variants), GPU clock 0.175 h (cap 0.5 h). The bench process was pinned to cores 8-15; a CPU test suite of another task ran on cores 0-7. The aggregates are in [results/](results/) (`results.json`, `parts.json`, `grad_checks.json`, `gpu_clock.json`, `variants/*.json` with all step losses).

| variant | steps | s/step | speed-up vs A | non-finite | loss curve (max window rel. diff. / limit) | peak GPU memory |
|---|---|---|---|---|---|---|
| `A_base` | 300 | 0.346 | 1.00 | 0 | reference | 3.98 GB |
| `A_repeat` | 100 | 0.324 | 1.07 | 0 | ok (1.5e-4 / 0.03) | 3.98 GB |
| `B_prefetch` | 300 | 0.296 | **1.17** | 0 | ok (0.015 / 0.03) | 3.91 GB |
| `C_dwfast` | 300 | 0.338 | 1.02 | 0 | ok (0.018 / 0.03) | 3.91 GB |
| `D_dwfast_prefetch` | 300 | 0.311 | 1.11 | 0 | ok (0.0017 / 0.03) | 3.98 GB |
| `S_shift` | 150 | 0.425 | 0.81 | 0 | ok (7.9e-4 / 0.03) | 4.05 GB |
| `E_best_fusedadam` (B + fused AdamW) | 200 | 0.299 | 1.16 | 0 | ok (0.0018 / 0.03) | 3.91 GB |
| `F_best_bf16` (B + bf16) | 200 | 0.222 | 1.56 | 0 | ok, loose (0.015 / 0.09) | 2.58 GB |

Every variant has 0 non-finite losses and no NaN window. Grad checks: `fast` output error 8.3e-8, max gradient error 1.1e-5; `shift` 7.5e-8 and 1.2e-5: ok.

`parts` (one step, batch of 3.6 trials, 20,336 padded frames): model forward + backward 347 ms (torch conv), 365 ms (fast), 465 ms (shift); host prep 12 ms; CTC 10 ms; clip + AdamW 3 ms. Depthwise conv forward + backward, torch vs fast: dilation 1 15.7 vs 5.9 ms; dilations 2, 4, 8 about 5.6-6.6 ms for both.

Findings (P2-23 done-when needs a roadmap item or a recorded "no" for each):

- `B_prefetch` is the fastest exact-maths change (1.17x). `A_repeat` was 1.07x faster than `A_base`, so the timing noise is of the same size; the gain is real but small.
- `C_dwfast` gains little (1.02x): the fast conv helps only dilation 1, and the full step does not get faster. `D` is slower than `B`.
- Fused AdamW adds nothing over `B` (1.16x vs 1.17x).
- `S_shift` is slower (0.81x), as P11-01 found.
- bf16 gives 1.56x and 35 % less memory, but it changes the results: new plans only.
- A result of this bench changes no pre-registered plan. A faster setting applies to Plans A and B only through an amendment before their start.

## Files

| File | Role |
|---|---|
| [audit.md](audit.md) | where the time goes, the ranked changes, what is safe for Plans A and B |
| [bench.py](bench.py) | the bench |
| [fastconv.py](fastconv.py) | the candidates: `set_dw_mode(model, "fast")`, the split feed (`host_batch`, `device_batch`, `Prefetch`, `HostHold`) |
| [config.json](config.json) | variants, steps, cap, checks, data |
| [launch.py](launch.py) | detached launcher |
| [test_bench.py](test_bench.py) | CPU tests |
