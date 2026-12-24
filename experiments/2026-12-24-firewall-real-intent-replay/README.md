# F7.2.9: firewall replay with real EMG intent

This card replays the firewall arms with the real EMG intent decoder P of
[F6.2.8](../2026-12-24-firewall-emg-intent/) in place of the synthetic intent stand-in. The plan is fixed in
[prereg.md](prereg.md) and [freeze.json](freeze.json). The results page is
[firewall-real-intent-results](../../wiki/questions/firewall-real-intent-results.md).

## Files

| File | Role |
|---|---|
| `prereg.md`, `freeze.json`, `power.py`, `results/power.json` | phase 1 (frozen) |
| `rt_common.py` | paths, constants, seeds, hash checks, write-once helper |
| `rt_layer.py` | real-intent layer (RI rules), calibration slots, D-fp items |
| `rt_trace.py` | ErrP traces with the real truth key and the reserve rule R0 / R3′ / R7′ |
| `rt_fit.py` | operating points from calibration data only |
| `rt_engine.py` | arms A, B, C, D, D-OP1, D-fp, E2 with the no-call path |
| `rt_score.py` | metrics, cluster bootstrap, Holm |
| `rt_ns.py` | report row E-NS (no-signal inputs end to end) |
| `run.py` | the one driver |
| `launch.sh` | claim, then start, then attach the pid |
| `results/operating_points.json`, `results/summary.json`, `results/run[_n].log` | outputs (aggregates only) |

Per-slot data (intent layer, traces, records, prompts, agent cache) stay in
`<bci-data>/derived/2026-12-24-firewall-real-intent-replay/`. They are never committed.

## Run

CPU only. Use the launcher from the repo root (Git Bash):

```bash
bash experiments/2026-12-24-firewall-real-intent-replay/launch.sh          # optional argument: RAM GB (default 2.5)
```

The launcher follows the shared-claims rule (AGENTS.md). It asks for 8 threads, 4 h and 2.5 GB (the
measured peak is 1.97 GB). On exit 3 (refused) it waits 15 min and tries again, until 2026-12-28.
It starts `run.py` only on exit 0. Then it attaches the Windows pid that `run.py` writes to
`<bci-data>/derived/2026-12-24-firewall-real-intent-replay/run.pid` and exits. Console output goes to
`stdout.log` in the same folder.

The agent (pinned Qwen2.5 1.5B Q4_K_M, llama.cpp) alone uses 8 CPU threads, `n_gpu_layers=0`. Only one model is in
memory at a time: the AG5 check reads the 8-thread answers from the cache, closes the 8-thread model, then
loads the 1-thread model.

Run order (one process):
1. Script hashes, imported-file hashes and the masters search are logged at start.
2. The RS6 decision is taken at start (amendment A1 pins).
3. Intent layer, then traces, then operating points. `results/operating_points.json` is written and hashed
   before any test slot is routed.
4. All arms, with G-NC per arm. Then G-S4, AG5, scoring, RS1–RS6 and E-NS.

Notes:
- **λ₂ (D) and D-fp share one K-person → v map.** The calibration T2 items of arm D (λ₂ by LTT without
  replacement) and the D-fp items (λ₂^fp, with replacement) both take their ErrP pool from the same map
  `gen("cal_fp_v", master, (c,))` (`rt_fit.cal_v_map`). The epoch draws use different purposes (`cal_pair`,
  `cal_pair_fp`).
- **RS6 changes only the R flags and the rest gate.** It applies the emg-gates input checks to P on the R people
  (amendment A1). The calibration slots keep the F6.2.8 flags.

## Check

```bash
tail -5 experiments/2026-12-24-firewall-real-intent-replay/results/run.log
wc -l D:/bci-data/derived/2026-12-24-firewall-real-intent-replay/agent_cache_t8.jsonl
OMP_NUM_THREADS=1 .venv/Scripts/python.exe -I -m pytest -q tests/test_firewall_real_intent_replay.py
```

## Stop

Stop the process by its pid (`taskkill /PID $(cat D:/bci-data/derived/2026-12-24-firewall-real-intent-replay/run.pid) /F`), then release the claim:
`claims.py release <claim id> --owner claude`. The run also stops itself at 4 h of wall clock (prereg 13). No
partial result is scored.

## Resume

Run `launch.sh` again (it claims first). Each process writes a new `results/run_<n>.log`, never an append. It rebuilds the layers and traces and checks them against the stored hashes (write-once).
The agent cache is the checkpoint: no answered prompt is asked again. A rerun after the 4 h stop needs a dated
amendment in `freeze.json` first. Result files are never overwritten: a second write goes to `summary_<n>.json`.
