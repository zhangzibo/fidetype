> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Card F7.2.8: budget fixes on new draws + self-correction E2

A confirmatory replicate of the two report-only budget fixes of the [main replay](../2026-12-24-firewall-main-replay/README.md): D-OP1 (veto at the 99th percentile; primary H1), D-fp (T2 fast path) and both together. It also tests a redesigned self-correction arm, E2. After a refusal by the person, the refused option is removed from the agent menu and the agent proposes one option. A confidence gate holds back weak proposals. The person then gets one pre-selected confirm. E2 never commits without that confirm. The traces are new draws by the committed sampler (masters 2026122410–14) on the **same 16 Iwane ErrP people**; 83–96 % of the new test epochs were test epochs before. The intent side is a synthetic stand-in. Results: [firewall budget fix results](../../wiki/questions/firewall-budget-fix-results.md).

- Pre-registration: [prereg.md](prereg.md), [freeze.json](freeze.json); power [power.py](power.py) → [results/power.json](results/power.json); seed check [seed_check.py](seed_check.py) → [results/seed_check.json](results/seed_check.json) (labels only)
- Code (this folder only): [bf_common.py](bf_common.py), [build_traces.py](build_traces.py) (TB1–TB6: committed sampler imported by path, hash-checked, no change), [bf_intent.py](bf_intent.py) (main replay I-rules, new masters), [bf_fit.py](bf_fit.py) (operating points, calibration only), [bf_replay.py](bf_replay.py) (engine; the main replay `routers.py` imported by path, unchanged), [bf_score.py](bf_score.py) (bootstrap, p-values, Holm, rules), [run.py](run.py) (driver)
- Tests: [tests/test_firewall_budget_fix.py](../../tests/test_firewall_budget_fix.py) (synthetic only)
- Output: [results/summary.json](results/summary.json) (aggregates, hashes, code SHA-256), [results/run.log](results/run.log), [results/operating_points.json](results/operating_points.json)

Local files (never in git) in `<bci-data>/derived/2026-12-24-firewall-budget-fix/`: `traces/` (10 traces + `manifest.json`), the intent layer (`intent_<n>_<c>.json` + manifest), `operating_points_full.json`, the agent answer caches `agent_cache_t8.jsonl` and `agent_cache_t1.jsonl` (the checkpoints), `records.pkl`, `console.txt` / `console.err.txt` (initial run), `console2.txt` / `console2.err.txt` (rerun after D1), `console3.txt` / `console3.err.txt` (rescore after review), `run.pid`.

## Run, check, stop, resume

CPU only. One driver run does everything in order: traces → intent layer → operating points → hashes in `run.log` → test slots → arms → S4-replay → scoring. Start from the repo root (PowerShell, detached):

    $env:OMP_NUM_THREADS="1"; $env:HIP_VISIBLE_DEVICES="-1"; $env:CUDA_VISIBLE_DEVICES="-1"
    Start-Process .venv\Scripts\python.exe -ArgumentList "-I","experiments/2026-12-24-firewall-budget-fix/run.py" -WindowStyle Hidden `
        -RedirectStandardOutput D:\bci-data\derived\2026-12-24-firewall-budget-fix\console.txt `
        -RedirectStandardError D:\bci-data\derived\2026-12-24-firewall-budget-fix\console.err.txt

| Action | Command |
|---|---|
| Check | `Get-Content experiments/2026-12-24-firewall-budget-fix/results/run.log -Tail 5`; `(Get-Content D:\bci-data\derived\2026-12-24-firewall-budget-fix\agent_cache_t8.jsonl).Count` (one line per new agent answer) |
| Stop | `Stop-Process -Id (Get-Content D:\bci-data\derived\2026-12-24-firewall-budget-fix\run.pid)` |
| Resume | Start the same command again. The traces, the intent layer and the operating points are verified against their hashes and reused. Every cached agent answer is reused. |
| Rescore only | `.venv\Scripts\python.exe -I experiments/2026-12-24-firewall-budget-fix/run.py --rescore` re-scores from `records.pkl` and the previous `summary.json` (S4 and AG5 entries). No arm runs, no agent calls. |
| Stop rule | The driver stops itself after 3 h of wall-clock time (prereg 12). Nothing partial is scored. |

## Implementation notes (choices inside the prereg)

- Module names carry the prefix `bf_`. Prereg §14 lists `common.py`, `replay.py`, … . The prefix stops a clash with the main replay modules in one Python process (for example one pytest run).
- `bf_intent.py` and `bf_fit.py` copy the main replay functions (`build_slots`, `cal_wrong`, `check`, `pair_cal`, `ltt_lambda`). The only change is that they use the new masters. `routers.py` is imported from the main replay folder, and its SHA-256 is checked against `freeze.json`.
- λ₂ is fit at each arm's own λ_e: `cal_op5` (D, E2), `cal_op1` (D-OP1), `fp_op5` (D-fp), `fp_op1` (D-OP1+fp).
- E2 confirm models: K1p means K0 on every original confirm and Accept on every E2 offer. K3 history and K4 counts include E2 offers.
- E2 harm (ME7) compares E2 with its base arm under the same confirm model. E2-fix is compared with D-OP1+fp; every other E2 variant is compared with D.
- The recovery seconds (ME4) are computed from the per-slot flags: E2 − D = c · shown − (t_sel + c) · recovered, summed over the trigger slots and divided by the number of trigger slots. The t_sel, c and menu-by-decoder sensitivities use the same flags.
- `records.pkl` holds per-call rows and stays local (harness 1.6).

## Run record

- Run 2026-12-23 19:35–19:48 (CPU, 8 threads): 10 new traces (all sampler checks pass, G7-diff pass, no spare master needed); 1,821 distinct E2 prompts; AG5 thread check 0 / 100 disagreements.
- The initial run stopped at the privacy check before `summary.json` was written (a key named `slots`). The key was renamed and the driver was started again at 19:51 from the checkpoints, with 0 new agent calls. No result was read before the rerun. This is recorded as deviation D1 in `freeze.json`.
- After the independent review, a `--rescore` run (20:02) re-derived the S6 flag "operating points hashed before the test read" from the `run.log` line order and set E2 ME4 under K1 (no triggers) to null. No number changed. This and the file-name and bootstrap-rep choices are deviation D2.
- Verdicts (clean): G-S6, G-S4 (0 of 16,000 no-signal twins committed in each arm), G-K0, H1 and H2–H5 (Holm) pass. "E2 usable in this replay": yes. See the [results page](../../wiki/questions/firewall-budget-fix-results.md).
