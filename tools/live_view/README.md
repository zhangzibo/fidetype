# Live training viewer

A local web page that shows a GPU training job while it runs: the stage it is in, step / total and time left, the loss and validation curves, learning rate, seconds per step, GPU clock hours, recent log lines, a table of finished runs (F3-style jobs), the model's layers, and the activations of each layer for one validation sentence, with a history over training time.

**Local only.** The server listens on 127.0.0.1 only. Activations and decoded sentences come from participant recordings. They are written to `~/bci-data/derived/live-view/` only and are never committed. Do not share screenshots of them.

## Rule for every GPU runner: write `viewer.json` at start

Every GPU runner (an experiment `launch.py`, a runner script, a job started by hand) writes `viewer.json` once in its own output folder in `~/bci-data/derived/<name>/`, BEFORE the training starts. Then the viewer shows the job with no per-job code.

```python
import importlib.util
spec = importlib.util.spec_from_file_location("lv_register", ROOT / "tools" / "live_view" / "register.py")
reg = importlib.util.module_from_spec(spec); spec.loader.exec_module(reg)
reg.register(OUT, "My experiment (P15-xx)", kind="f3", run_log="run.log", pid_file="run.pid",
             total_runs=40, stages=[("prep", "Prepare the data", "Read the recordings.")])
```
By hand: `python tools\live_view\register.py <job folder> --name "My job" --curve-log metrics.jsonl --total-steps 30000`.

- The file is written once and never replaced (a resume keeps it). So a read by the viewer never blocks a save of the job.
- Every log that it names must be append-only. `kind` is `e2`, `f3`, `m413` or `generic`. A `generic` job gets its loss curve from `curve_log` (or `metrics.jsonl`, `train.log`, `run.log`): JSON lines with `step` and `train_loss` / `loss` (validation: `val_per` / `val_cer` / `val_wer` / `val_loss`), or text lines like `step 120/800 loss 2.31`.
- A registration error never stops the job (`register()` returns None). Example: `experiments/2026-11-28-f3-emg-vs-scratch-seeds/launch.py`.

## How the viewer finds jobs

| source | what the viewer reads |
|---|---|
| `viewer.json` in `~/bci-data/derived/<name>/` | name, kind, logs, pid file, total steps / runs, stage plan |
| GPU queue: `~/bci-data/derived/gpu-queue/runs/<run>/viewer.json` | written once by `tools/gpu_queue/gpu_queue.py` at each start: job id, queue log, supervisor pid and its process start time, job folder. The queue `state.json` is never read. |
| fallback: a folder in `~/bci-data/derived/` with a live `run.pid` / `pid.txt`, or a `run.log` / `train.log` / `metrics.jsonl` of the last 14 days | an unregistered job: loss curve from the generic parser, recent log lines |
| known folders (E2 `p15-49`, F3 `p15-54`), `pid_file` folders of `tools/gpu_queue/queue.json`, `~/bci-data/runs/m4-13-*` | as before |

A pid counts only if the process runs, is Python, and started before the pid file was written (no pid reuse). The alive GPU job whose log changed last is "on the GPU now": the page marks it, and the "All jobs" table lists it first, then other running jobs, then finished and stopped jobs.

## Start and stop (PowerShell, repo root)

```powershell
C:\venvs\fidetype-rocm\Scripts\python.exe tools\live_view\start.py     # server + snapshot worker, hidden
C:\venvs\fidetype-rocm\Scripts\python.exe tools\live_view\stop.py      # stops only the viewer's own processes
```
Then open http://127.0.0.1:8765. Options of `start.py`: `--port 8765`, `--every 15` (minutes between snapshot checks), `--no-worker`.

## Files

| file | what it does |
|---|---|
| `serve.py` | HTTP server (standard library). Tails the job logs (new bytes only) and serves the page and JSON. Never opens a checkpoint. |
| `logparse.py` | Parsers for the M4-13 `train.log`, the E2 `run.log`, F3-style `run.log` files and generic step / loss logs; incremental readers. Tests: `tests/test_live_view.py`. |

E2 replay stage: the job page shows the runs done / planned (the planned run list comes from the committed `experiments/*/config.json` whose `out` folder has the job folder name), the current run and session, an ETA estimate, the WER by session (one line per run: colour = arm, line style = seed) and a table per run. All numbers come from the `[RUN Snn] live ...` lines of `run.log` (API field `replay`). The base-stage loss chart stays below it.
| `jobs.py` | Finds jobs (see "How the viewer finds jobs") and the one on the GPU now. Holds the safety rule (below). |
| `register.py` | Writes `viewer.json` once for a job (Python helper and command line). |
| `worker.py` | Loop: every 15 min it starts `snapshot.py` for the live job in a child process at IDLE priority and waits for it (no overlap). |
| `snapshot.py` | CPU only, 1 thread, IDLE priority, no GPU (`CUDA_VISIBLE_DEVICES` and `HIP_VISIBLE_DEVICES` set to `-1`). Copies the checkpoint, builds the layer diagram, runs one validation sentence with forward hooks, saves heat maps and the decoded output. |
| `start.py`, `stop.py` | Start hidden and detached with `pythonw.exe`; stop by pid after a check of the command line. |
| `web/` | The page (no external loads). |

## Safety rule: what the viewer opens while a job runs

On Windows, `os.replace(tmp, target)` fails ("Access is denied") while any other process has `target` open, even with FILE_SHARE_DELETE (measured on this machine: 16,054 of 23,564 replaces failed under a read loop). `train.py` writes `latest.pt` that way, and the E2 runner writes all its JSON files that way. A read at the wrong moment would crash the job. So while a job is live the viewer opens only append-only logs (also the logs that a `viewer.json` names), files written once (`viewer.json`), files written in place (`status.json`, `metrics.jsonl`, `best.pt`) and the `final.pt` of finished runs. Other files are only `stat()`-ed (this does not block a rename: 0 failures measured). GPU clock hours of a live job come from the launch times in `run.log`, not from `gpu_clock.json`.

Effect: for an M4-13 / E2 base run, the activations use `best.pt`. It changes at each validation (every 5 % of the steps) when the validation error improves, so a new snapshot comes about every 30-45 min, not every 15 min. A snapshot of an unchanged checkpoint is skipped.

## Snapshot output (`~/bci-data/derived/live-view/<job>/`)
`model.json` (layer diagram), `sentence.json` (the fixed validation item), `snapshots/NNNN-stepS.json` (heat maps as 8-bit grids, decoded phonemes, layer statistics, cost) and `snapshots/index.json`. `worker_status.json`, `serve.pid`, `worker.pid` and the logs are in the folder root. Activations work for the look-ahead GRU decoder (M4-13, E2). Other models get the layer diagram only.
