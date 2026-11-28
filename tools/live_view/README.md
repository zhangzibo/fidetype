# Live training viewer

A local web page that shows a GPU training job while it runs: the stage it is in, step / total and time left, the loss and validation curves, learning rate, seconds per step, GPU clock hours, recent log lines, a table of finished runs (F3-style jobs), the model's layers, and the activations of each layer for one validation sentence, with a history over training time.

**Local only.** The server listens on 127.0.0.1 only. Activations and decoded sentences come from participant recordings. They are written to `~/bci-data/derived/live-view/` only and are never committed. Do not share screenshots of them.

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
| `logparse.py` | Parsers for the M4-13 `train.log`, the E2 `run.log` and F3-style `run.log` files; incremental readers. Tests: `tests/test_live_view.py`. |
| `jobs.py` | Finds jobs (known folders, `tools/gpu_queue/queue.json` folders, recent `run.log` files, `~/bci-data/runs/m4-13-*`) and the live one. Holds the safety rule (below). |
| `worker.py` | Loop: every 15 min it starts `snapshot.py` for the live job in a child process at IDLE priority and waits for it (no overlap). |
| `snapshot.py` | CPU only, 1 thread, IDLE priority, no GPU (`CUDA_VISIBLE_DEVICES` and `HIP_VISIBLE_DEVICES` empty). Copies the checkpoint, builds the layer diagram, runs one validation sentence with forward hooks, saves heat maps and the decoded output. |
| `start.py`, `stop.py` | Start hidden and detached with `pythonw.exe`; stop by pid after a check of the command line. |
| `web/` | The page (no external loads). |

## Safety rule: what the viewer opens while a job runs

On Windows, `os.replace(tmp, target)` fails ("Access is denied") while any other process has `target` open, even with FILE_SHARE_DELETE (measured on this machine: 16,054 of 23,564 replaces failed under a read loop). `train.py` writes `latest.pt` that way, and the E2 runner writes all its JSON files that way. A read at the wrong moment would crash the job. So while a job is live the viewer opens only append-only logs, files written in place (`status.json`, `metrics.jsonl`, `best.pt`) and the `final.pt` of finished runs. Other files are only `stat()`-ed (this does not block a rename: 0 failures measured). GPU clock hours of a live job come from the launch times in `run.log`, not from `gpu_clock.json`.

Effect: for an M4-13 / E2 base run, the activations use `best.pt`. It changes at each validation (every 5 % of the steps) when the validation error improves, so a new snapshot comes about every 30-45 min, not every 15 min. A snapshot of an unchanged checkpoint is skipped.

## Snapshot output (`~/bci-data/derived/live-view/<job>/`)
`model.json` (layer diagram), `sentence.json` (the fixed validation item), `snapshots/NNNN-stepS.json` (heat maps as 8-bit grids, decoded phonemes, layer statistics, cost) and `snapshots/index.json`. `worker_status.json`, `serve.pid`, `worker.pid` and the logs are in the folder root. Activations work for the look-ahead GRU decoder (M4-13, E2). Other models get the layer diagram only.
