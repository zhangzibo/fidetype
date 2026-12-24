> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Card F6.2.9 / F6.2.10: input checks of the EMG intent decoder

Two new input checks for the F6.2.8 EMG intent decoders (decoders unchanged): a **rail rule** that tells 8-bit Myo clipping from a railed or stuck sensor, and a **plausibility gate** that blocks noise and time-shuffled EMG. Also a conservative person-level rest gate (V1) next to the CRC rule (V0). Data: EMG-EPN-612 v2 (Zenodo 4243260, CC BY 4.0) and GRABMyo v1.1.0 (PhysioNet, CC BY 4.0). Results: [firewall EMG input checks results](../../wiki/questions/firewall-emg-gates-results.md).

- Pre-registration: [prereg.md](prereg.md), [freeze.json](freeze.json) (process notes N1, N2 and gate records there); power [power.py](power.py) → [results/power.json](results/power.json)
- Code (this folder only, our own, Apache-2.0): [eg_common.py](eg_common.py) (paths, seeds, log, write-once output; imports the F6.2.8 modules read-only and blocks their writers), [eg_feat.py](eg_feat.py) (rail rule, plausibility features, one-class score, flags, CRC V0 / V1 / V2, new no-signal kinds), [eg_epn.py](eg_epn.py) (EMG-EPN-612 raw pass, P refit, E-QB scoring, no-signal sets), [eg_grab.py](eg_grab.py) (GRABMyo part), [eg_score.py](eg_score.py) (operating points, rules, summary, privacy check), [eg_run.py](eg_run.py) (driver and gates). It imports `ledoit_wolf` (`src/fidetype/ghost/detectors/p300.py`) and, through the F6.2.8 modules, `LogRegDecoder` / `_lbfgs` and `shift_features`. No third-party model code.
- Tests: [tests/test_firewall_emg_gates.py](../../tests/test_firewall_emg_gates.py) (synthetic only)
- Output: [results/summary.json](results/summary.json) (aggregates only), [results/run.log](results/run.log) (script hashes at each process start, gates, operating-point hashes), [results/operating_points.json](results/operating_points.json), [results/operating_points_grab.json](results/operating_points_grab.json). All result files are write-once; a second scoring run writes `summary_<n>.json`.

Local files (never in git) in `<bci-data>/derived/2026-12-24-firewall-emg-gates/`: `epn/*.pkl`, `grab/*.pkl` (per-person span features, refit P models), `ns/*.pkl` (no-signal counts per person), stage files (`checks_epn`, `ops_epn`, `ops_grab`, `ns_epn_sum`, `ns_grab`), `console*.txt`, `run.pid`. The F6.2.8 derived folder is read only (hashes checked by gate G-E0).

Privacy: the reader drops the `userInfo` block unread, opens only `.json` members, and never reads the armband's own gesture output. Participant photos are never opened, extracted or copied. `summary.json` has no user or participant number and no per-person row; the F6.2.8 privacy check stops the run otherwise.

## Run, check, stop, resume

CPU only, one thread. Follow the shared-claims rule (AGENTS.md) in this order. The 2026-12-23 run did not; see process note N2.

1. Claim first: `.venv\Scripts\python.exe -I tools/session/claims.py cpu --owner claude --threads 1 --hours 4 --ram-gb 1 --note "F6.2.10"`. Note the claim id. On exit 3 (refused), wait and do not start the job.
2. Only on exit 0, start the job from the repo root (PowerShell, detached):

       $env:OMP_NUM_THREADS="1"; $env:HIP_VISIBLE_DEVICES="-1"; $env:CUDA_VISIBLE_DEVICES="-1"
       Start-Process .venv\Scripts\python.exe -ArgumentList "-I","experiments/2026-12-24-firewall-emg-gates/eg_run.py","--part","all" `
           -WindowStyle Hidden `
           -RedirectStandardOutput D:\bci-data\derived\2026-12-24-firewall-emg-gates\console.txt `
           -RedirectStandardError D:\bci-data\derived\2026-12-24-firewall-emg-gates\console.err.txt

3. Attach the job pid: `claims.py attach <id> --owner claude --pid (Get-Content D:\bci-data\derived\2026-12-24-firewall-emg-gates\run.pid)`. The pid in `run.pid` is the Python process, not the venv launcher.
4. When the job ends: `claims.py release <id> --owner claude` (a claim with a pid also ends when the process exits).

| Action | Command |
|---|---|
| Check | `Get-Content experiments/2026-12-24-firewall-emg-gates/results/run.log -Tail 5` |
| Stop | `Stop-Process -Id (Get-Content D:\bci-data\derived\2026-12-24-firewall-emg-gates\run.pid)`, then `claims.py release <id> --owner claude` |
| Resume | Start the same command again. Person files and stage files are reused. |
| One part | `--part epn`, `--part grab` or `--part score` (rules and a new `summary_<n>.json` from the stage files) |
| Tests | `.venv\Scripts\python.exe -I -m pytest -q tests/test_firewall_emg_gates.py` |

Gate order in each run: G-S (script hashes) → G-E0 (frozen files, F6.2.8 stage files, zips) → raw pass → G-R1 (reader: features, span starts, span statistics equal F6.2.8) and G-R2 (P refit equals the cached logits) → operating points (temperatures checked, G-OP hash) → no-signal set → G-R1 (old-flag no-signal counts equal F6.2.8) → GRABMyo part → scoring (G-I code checks, G-R1 counts against the F6.2.8 summary).
