# Training-speed bench (F3 causal-conv trainer)

A short GPU benchmark for the conv training-speed audit ([audit.md](audit.md)). It measures the top speed-up candidates on the real F3 target-run step (`f3s.py`: per-session input layers, P_in, 8 causal blocks with d 512, head, CTC) for a few hundred steps each. It also checks the numerics of each candidate against the unchanged step.

**Status: written and CPU-tested on 2026-11-29. Not run on the GPU.** This job is not in `tools/gpu_queue/queue.json`. The user approves GPU runs.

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

## Run (after the user approves; no other GPU job may run)

```
C:\venvs\fidetype-rocm\Scripts\python.exe -I experiments\2026-11-29-conv-speed-bench\launch.py
```

The launcher starts `bench.py` detached with no visible window. `bench.py` refuses to start (exit code 2) while a pid of `tools/gpu_queue/queue.json` (guard files and job pid files) or of `config.json["refuse_if_alive"]` (E2 `derived/p15-49/run.pid`, Plan B, Plan A, the GRU bench) is alive. A pid file that exists but cannot be read also refuses.

A named run keeps earlier results (`conv-speed-bench\runs\<name>\`):

```
C:\venvs\fidetype-rocm\Scripts\python.exe -I experiments\2026-11-29-conv-speed-bench\launch.py --run dw-only --only A_base,A_repeat,C_dwfast --cap-min 15
```

Output folder: `C:\Users\zhang\bci-data\derived\conv-speed-bench\`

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

## Check, stop, resume

```
Get-Content C:\Users\zhang\bci-data\derived\conv-speed-bench\run.log -Tail 20
New-Item C:\Users\zhang\bci-data\derived\conv-speed-bench\pause -ItemType File    # stop at the next window end (exit 3)
Remove-Item C:\Users\zhang\bci-data\derived\conv-speed-bench\pause; <launch again>  # finished variants are skipped
```

A pause loses at most the current variant (at most about 2 min).

## Exit codes

0 done; 2 refused (usage, `DONE` exists, pause/stop file at start, another GPU job alive); 3 paused; 4 no GPU visible; 5 data stop (`A_base` loss not finite, `STOPPED`); 1 any other error (`FAILED` with the traceback).

## CPU tests and dry run

```
$env:HIP_VISIBLE_DEVICES="-1"; $env:CUDA_VISIBLE_DEVICES="-1"
C:\venvs\fidetype-rocm\Scripts\python.exe -m pytest -q experiments\2026-11-29-conv-speed-bench\test_bench.py
C:\venvs\fidetype-rocm\Scripts\python.exe -I experiments\2026-11-29-conv-speed-bench\bench.py --dry-run --out <scratch folder>
```

16 tests. The key ones: the (B, T, d) conv equals `nn.Conv1d` for dilations 1-8 (float64, plus `gradcheck`); the bench's `A_base` and `B_prefetch` steps give the same final train loss and the same final weights as `f3s.target_run` to the last bit on the CPU; the fast conv keeps the dropout masks. The dry run (tiny model, cropped trials) ran all 8 variants: `B_prefetch` losses equal `A_base` bitwise; `C`, `D`, `S` differ by at most 1.3e-7 (relative).

## Files

| File | Role |
|---|---|
| [audit.md](audit.md) | where the time goes, the ranked changes, what is safe for Plans A and B |
| [bench.py](bench.py) | the bench |
| [fastconv.py](fastconv.py) | the candidates: `set_dw_mode(model, "fast")`, the split feed (`host_batch`, `device_batch`, `Prefetch`, `HostHold`) |
| [config.json](config.json) | variants, steps, cap, checks, data |
| [launch.py](launch.py) | detached launcher |
| [test_bench.py](test_bench.py) | CPU tests |
