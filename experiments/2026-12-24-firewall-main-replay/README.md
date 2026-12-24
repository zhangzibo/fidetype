> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Cards F7.2.1–F7.2.3: main firewall replay (clean and drift)

The main replay of the [firewall evaluation design](../../wiki/questions/firewall-evaluation-design.md). Five arms (A top-1 acts, B advisory language model, C firewall without ErrP, D firewall + ErrP veto and undo, E hybrid with one correction) read the same frozen traces: 5 replicates × {clean, drift}, 16 virtual subjects × 40 slots each. The ErrP side is real ([Iwane 2023](../../wiki/entities/iwane-2023-errp-multisession.md), CC BY 4.0, [frozen traces](../2026-12-23-firewall-replay-pairing/README.md)). The intent side is a **synthetic stand-in** (prereg §3). Results: [firewall main replay results](../../wiki/questions/firewall-main-replay-results.md).

- Pre-registration: [prereg.md](prereg.md), [freeze.json](freeze.json) (amendment A1: agent threads 1 → 8, with a 200-prompt agreement check); power: [power.py](power.py), [results/power.json](results/power.json)
- Code (all in this folder): [common.py](common.py), [intent_standin.py](intent_standin.py) (I-rules), [fit.py](fit.py) (operating points, calibration only), [routers.py](routers.py) (decision code; sees a `SlotView` without truth), [replay.py](replay.py) (engine, human models, agent), [score.py](score.py) (metrics, matched coverage, cluster bootstrap, rules), [run.py](run.py) (driver)
- Tests: [tests/test_firewall_main_replay.py](../../tests/test_firewall_main_replay.py) (synthetic only)
- Output: [results/summary.json](results/summary.json) (aggregates, hashes, code SHA-256), [results/run.log](results/run.log) (aggregate lines), [results/operating_points.json](results/operating_points.json)

Local files (never in git) in `<bci-data>/derived/2026-12-24-firewall-main-replay/`: the intent layer (`intent_<r>_<c>.json` + manifest), `operating_points_full.json` (per virtual subject), the agent answer caches `agent_cache_t8.jsonl` and `agent_cache_t1.jsonl` (the checkpoints), `records.pkl` (per-call log), `console.txt`, `run.pid`.

## Run, check, stop, resume

CPU only. The pinned Qwen2.5 1.5B Q4_K_M runs with `n_gpu_layers=0` and 8 threads (A1). Start from the repo root (PowerShell, detached):

    $env:OMP_NUM_THREADS="1"; $env:HIP_VISIBLE_DEVICES="-1"; $env:CUDA_VISIBLE_DEVICES="-1"
    Start-Process .venv\Scripts\python.exe -ArgumentList "-I","experiments/2026-12-24-firewall-main-replay/run.py" -WindowStyle Hidden `
        -RedirectStandardOutput D:\bci-data\derived\2026-12-24-firewall-main-replay\console.txt `
        -RedirectStandardError D:\bci-data\derived\2026-12-24-firewall-main-replay\console.err.txt

| Action | Command |
|---|---|
| Check | `tail results/run.log`; `wc -l <derived>/agent_cache_t8.jsonl` (one line per new agent answer; about 15,000 in all) |
| Stop | `Stop-Process -Id (Get-Content <derived>\run.pid)` |
| Resume | Start the same command again. The intent layer and the operating points are reused; every cached agent answer is reused, so only missing answers cost time. |

## Implementation notes (choices inside the prereg)

- I4: one `integers(3)` draw per slot in order k from `option_standin`; only wrong slots use it. I5: the full 5-class vector is redrawn until the argmax equals the actual option.
- Operating points: λ₀ = 0 on all 10 traces (stand-in T0 wrong share below α_T0), λ₁ 0.40–0.51, λ₂ infeasible on all traces (n ≈ 160 T2 items < 575), D-fp λ₂ feasible on all traces. These were fit before any test slot was opened; hashes in `results/run.log`.
- B's earlier-step tokens are its own `ok` / `stopped` / `parse_error`. E's are the tokens of its own route (`ok`, `held_for_confirmation`, `held`, `undone`, `blocked`), joined per step.
- X1 cancels only the original T1 call of C, D, E. B is reported under X0.
- The stub tools are not called. The ledger counts commits directly; this gives the same counts as receipts.
- Report metrics use the same 10,000 bootstrap reps as the ruled ones.
- `records.pkl` holds per-call rows and stays local (harness 1.6).

## Run record

- Run 2026-12-23 16:36–18:33 (CPU, 8 threads): 14,559 distinct agent prompts; A1 thread check 0 / 200 disagreements.
- Post-run scoring fix: S2 now leaves a not-evaluable MC contrast out of the rule, as the prereg text says ("every evaluable MC contrast"), and a direct "D = C at T0" check was added. Rerun from the cache at 18:34 (0 new agent calls); the rule flags in run.log show only S2 changed. Recorded as correction C1 in freeze.json. A second rerun from the cache (C2, 0 new agent calls) added the review fixes (E no-signal correction guard and engine twin check, further sensitivities, S5-form D-fp loss, computed S6 flags); no reported number changed. D1 and D2 in freeze.json record the run-order and smoke-test deviations. Both runs are in `results/run.log`.
- Verdicts (clean): S6, S4-replay, S5, S1, S2 pass; S3 fails on the confirmation budget (M3 ratio 1.103 [1.081, 1.126]), as the prereg expected. Composite: not reached. Details: [results page](../../wiki/questions/firewall-main-replay-results.md).
