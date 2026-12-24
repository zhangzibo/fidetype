> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Card F7.2.11: firewall on new ErrP people (Kueper 2024)

This card runs the frozen D-OP1 and DS (soft no-signal) firewall of F7.2.10 with ErrP epochs from the 8 Kueper 2024 people in place of the 16 Iwane people. The EMG intent stack is the real F7.2.10 stack (EMG-EPN-612, clean condition). Each virtual subject keeps its F7.2.10-style EMG side; its ErrP side comes from one Kueper person (2 Iwane people map to each Kueper person). An Iwane twin of every virtual subject runs on the same EMG side, so the transfer lines H3 and H4 are paired.

The Kueper people are new to the firewall, but the X-IK detector has scored them before (F5.4.3 to F5.4.6). So H1 and H2 are a transfer test of the firewall, not a test on unseen detector data (prereg §0).

- Pre-registration: [prereg.md](prereg.md), [freeze.json](freeze.json) (process notes and N1 there). Power: [power.py](power.py) → [results/power.json](results/power.json).
- Code (this folder only; our own code, Apache-2.0):
  - [kp_core.py](kp_core.py): pure numpy logic. Masters and seeds, the Kueper pairing map, the calibration and test pools, the draws (R0, R1, R3′, R7′), the trace check G-KP, the worst-case no-signal leak rule, the 8-cluster reduction and the transfer lines.
  - [kp_common.py](kp_common.py): paths, write-once logs, stages, hash pins (G-S6) and the read-only imports.
    - It loads the F7.2.10 modules (`sn_*.py` and its `run.py`) and the F5.4.3 `run.py` by path under unique names (`f710_*`, `f543_run`), after it checks their hashes.
    - The bare names `sn_common`, `sn_stack`, `sn_layer`, `sn_arms` and `sn_score` are aliases of the same objects, because the F7.2.10 modules import each other by those names. No earlier `run.py` is registered as `run`.
    - It blocks every earlier writer and routes every earlier logger to this card's log.
  - [kp_errp.py](kp_errp.py): the X-IK recipe (one detector fitted on the 16 Iwane people, Platt map M0) and G-R6 (ii), with a determinism check and a label-free check.
  - [kp_score.py](kp_score.py): H1 (DS on the Kueper side), Holm H2–H4, G-S5 and the report rows. The bootstrap has 8 Kueper clusters.
    - Read order (prereg §10.3): H1 and the Holm family H2–H4 are read only if every gate in `gates` passes and G-S5 passes. `summary.json` holds the H values in all cases; a value with a failed gate is not read.
  - [run.py](run.py): driver and gates. [launch.sh](launch.sh): claim-first launcher.
- Tests: [tests/test_firewall_kueper_pairing.py](../../tests/test_firewall_kueper_pairing.py) (synthetic only, 12 tests).
- Outputs (write-once): `results/summary.json`, `results/operating_points.json` and `results/run.log`. A rerun writes `run_<n>.log`, `summary_<n>.json` and `operating_points_<n>.json`. Both JSON files hold aggregates only, with no person code.

Local files (never in git) are in `<bci-data>/derived/2026-12-27-firewall-kueper-pairing/`:
- `xik.pkl`: X-IK scores of the Kueper cache rows and the label arrays.
- `stack_epn.pkl`: per-trial EMG flags, P models and DSa rules.
- `layers/`: intent layers and Kueper traces.
- `ns/`: no-signal slots per virtual subject.
- `run.pid`, `stdout.log`.
- `smoke/`: the smoke run only.

The derived folders of F5.4.3, F6.2.x, F7.2.9 and F7.2.10 are read only. The card reads the Kueper data only from the F5.4.3 cache (hash pinned). It checks the hash of EEG.zip, but it does not open the zip.

## Run, check, stop, resume

CPU only, one thread. The launcher follows the shared-claims rule (AGENTS.md):
1. Claim first, and start only on exit 0.
2. Attach the Windows pid from `run.pid`.
3. On an attach failure, kill the job tree and release the claim.

A refusal (exit 3) is retried every 15 min until 2026-12-31 23:59 UTC.

    bash experiments/2026-12-27-firewall-kueper-pairing/launch.sh

**RAM and time:**
- The smoke run peaked at 1.56 GB. The Iwane epoch cache read (1.2 GB array) sets the peak.
- The claim asks max(2 GB, 1.56 + 0.5 GB) = 2.06 GB, rounded up to 2.1 GB.
- The smoke run took 26 s. The prereg estimate for the full run is about 1.2 h. The stop rule is 3 h (prereg §13). The claim asks 4 h for margin.

| Action | Command |
|---|---|
| Check | `tail -5 experiments/2026-12-27-firewall-kueper-pairing/results/run.log` and `python tools/session/claims.py status` |
| Stop | `taskkill //T //F //PID $(cat <bci-data>/derived/2026-12-27-firewall-kueper-pairing/run.pid)`, then release the claim |
| Resume | After a STOP RULE exit (code 4), write a dated amendment in `freeze.json` first (prereg §13). Then run `launch.sh` again. The stages (`xik`, `stack_epn`, `ns/`) are reused; a new `run_<n>.log` is written. |
