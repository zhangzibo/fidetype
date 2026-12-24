> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Card F6.2.7 / F6.2.8: real EMG intent decoder for the firewall replay

A cross-person EMG intent decoder with a rest (no-intent) gate. It is meant to replace the synthetic intent stand-in of the firewall replays. Clean condition and cross-person: EMG-EPN-612 v2 (Zenodo 4243260, CC BY 4.0). Drift day 1 → day 29: GRABMyo v1.1.0 (PhysioNet, CC BY 4.0). Results: [firewall EMG intent results](../../wiki/questions/firewall-emg-intent-results.md).

- Pre-registration: [prereg.md](prereg.md), [freeze.json](freeze.json) (deviations D1–D11 and exploratory E1 are recorded there); power [power.py](power.py) → [results/power.json](results/power.json); zip gate [zip_listing.py](zip_listing.py) → [results/zip_listing.json](results/zip_listing.json)
- Gate G-E1 (labels only): [label_counts.py](label_counts.py) → [results/label_counts.json](results/label_counts.json)
- Code (this folder only, our own, Apache-2.0): [ei_common.py](ei_common.py) (paths, seeds, zip readers), [ei_core.py](ei_core.py) (filters, block sums, window features, decision span, flags, CRC, temperature, metrics), [ei_data.py](ei_data.py) (person caches from inside the zips), [ei_eval.py](ei_eval.py) (scoring, calibration, per-person sums), [ei_grab.py](ei_grab.py) (GRABMyo gates and part), [ei_score.py](ei_score.py) (rules, Holm, summary, privacy check), [run.py](run.py) (driver). It imports `LogRegDecoder` / `_lbfgs` (`src/fidetype/decoders/keystroke.py`) and `shift_features` (`src/fidetype/ghost/detectors/emg_confirm.py`). No Meta code.
- Tests: [tests/test_firewall_emg_intent.py](../../tests/test_firewall_emg_intent.py) (synthetic only)
- Output: [results/summary.json](results/summary.json) (aggregates only), [results/run.log](results/run.log), [results/operating_points.json](results/operating_points.json) (X only, hashed in `run.log` before any Q or R score), [results/operating_points_all.json](results/operating_points_all.json) (all EMG-EPN-612 operating points), [results/operating_points_grab.json](results/operating_points_grab.json)

Local files (never in git) in `<bci-data>/derived/2026-12-24-firewall-emg-intent/`: `label_counts.json` (per-person counts), `epn/*.pkl` and `grab/*.pkl` (person feature caches), `model_*.pkl`, `op_*.pkl`, `scored_*.pkl` (stage checkpoints), `no_signal.pkl`, `console_*.txt`, `run.pid`.

Privacy: the reader drops the `userInfo` block of each EMG-EPN-612 file unread. The participant photo files in the zip are never opened, extracted or copied. `summary.json` has no user number, no participant number and no per-person row; `ei_score.privacy_ok` stops the run otherwise.

## Run, check, stop, resume

CPU only. Start from the repo root (PowerShell, detached). `--part all` runs: gates G-E0, G-E1 → EMG-EPN-612 part → wait for the line `grab done 0` in `D:\bci-data\raw\grabmyo\download.log` → G-G0, G-G1 → GRABMyo part → scoring.

    $env:OMP_NUM_THREADS="1"; $env:HIP_VISIBLE_DEVICES="-1"; $env:CUDA_VISIBLE_DEVICES="-1"
    .venv\Scripts\python.exe -I experiments/2026-12-24-firewall-emg-intent/label_counts.py
    Start-Process .venv\Scripts\python.exe -ArgumentList "-I","experiments/2026-12-24-firewall-emg-intent/run.py","--part","all" -WindowStyle Hidden `
        -RedirectStandardOutput D:\bci-data\derived\2026-12-24-firewall-emg-intent\console.txt `
        -RedirectStandardError D:\bci-data\derived\2026-12-24-firewall-emg-intent\console.err.txt

| Action | Command |
|---|---|
| Check | Each run logs the SHA-256 of every phase-2 script first. `Get-Content experiments/2026-12-24-firewall-emg-intent/results/run.log -Tail 5` |
| Stop | `Stop-Process -Id (Get-Content D:\bci-data\derived\2026-12-24-firewall-emg-intent\run.pid)` |
| Resume | Start the same command again. Each finished stage (`<derived>/<stage>.pkl`) and each person cache is reused. |
| One part | `--part epn`, `--part grab` (no wait) or `--part score` (rules and `summary.json` from the stage files only) |
| Tests | `$env:OMP_NUM_THREADS="1"; $env:HIP_VISIBLE_DEVICES="-1"; $env:CUDA_VISIBLE_DEVICES="-1"; .venv\Scripts\python.exe -I -m pytest -q tests/test_firewall_emg_intent.py` |

Runtime of the 2026-12-23 run: about 15 min wall clock in all (EMG-EPN-612 cache 3 min, X fits 6 min, null 2 min, no-signal set 3 min; GRABMyo gates 36 s, cache 46 s, fits 80 s); every stage time is in `results/run.log`.
