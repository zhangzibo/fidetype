> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Card F7.2.15: a deployable λ recalibration protocol for new sessions

The decoder is always the frozen F7.2.12 P_w. Only the λ calibration set changes:
- **P0:** the F7.2.12 rule (reference);
- **R1:** leave-one-run-out cross-fit λ in session 1;
- **R2(k):** a session-start block of k trials per class, with λ refit per session;
- **R3(k):** the larger λ of R1 and R2(k).

The protocol is chosen on Flow half A (10 people) and tested on half B (10). Rg (16 people) gives report rows. Every signal is reused, and F7.2.13 shaped the design.

- Pre-registration: [prereg.md](prereg.md), [freeze.json](freeze.json) (amendments, notes N0–N1). Power: [power.py](power.py) → [results/power.json](results/power.json).
- Code (this folder only; our own code, Apache-2.0):
  - [rc_core.py](rc_core.py): pure numpy. Masters, seeds, the split, candidates and cost, the R3 rule, the selection rule, Holm, readings and the summary privacy check.
  - [rc_common.py](rc_common.py): paths, write-once logs, stages and hash pins (G-S6).
    - It loads F7.2.12 (`f712_fe_*`) and F7.2.13 (`f713_ho_core`, `f713_ho_common`, `f713_ho_replay`) by path, after it checks their hashes against this card's freeze.
    - It fills the F7.2.13 handles with the F7.2.12 modules and never calls the F7.2.13 loader.
    - It blocks every earlier writer and routes every earlier logger to this card's log.
  - [rc_fit.py](rc_fit.py): session 1 by the F7.2.12 rule (menu as an argument), the R1 leave-one-run-out models, and subsets.
  - [rc_replay.py](rc_replay.py): layers, λ, G-I, the five arms through `fe_replay.run_real`, and the no-signal inputs through `fe_flow.ns_subject`.
  - [rc_score.py](rc_score.py): the five H1 parts with both cluster bootstraps, the cost rows and G-N.
  - [run.py](run.py): driver and gates. [launch.sh](launch.sh): claim-first launcher.
- Tests: [tests/test_firewall_recalibration.py](../../tests/test_firewall_recalibration.py) (synthetic only).
- Outputs (write-once): `results/summary.json`, `results/operating_points.json`, `results/selection.json` and `results/run.log`. A rerun writes `_<n>` files. The privacy check allows only counts, rates, bounds and booleans, plus a few named text fields.

Gate order in `run.py`:
1. G-S6.
2. G-R8 (a): the F7.2.12 layers and 105 / 807.
3. Session 1 and R1. G-R8 (b): session 1 equals the F7.2.12 stage for Flow. G-F.
4. P0 / R1 λ, then G-OP.
5. Sessions 2–3. G-R8 (c): equal to the F7.2.12 stage for Flow.
6. R2 λ.
7. Half A: all candidates, then the selection, then **G-SEL** (`selection.json` hashed before any half-B slot is replayed).
8. Half B, then Rg.
9. H1, H2 and Holm.

Local files (never in git) are in `<bci-data>/derived/2026-12-31-firewall-recalibration/` (`A/`, `B/`, `Rg/` stages; `run.pid`; `stdout_<time>.log`; `smoke/<tag>/`). Earlier derived files are read only and pinned. The card never opens participant-info files, images or PDFs.

## Run, check, stop, resume

CPU only, one thread. The launcher claims first and starts only on exit 0 (`claim && run`). It attaches the Windows pid, and on an attach failure it kills the job tree and releases the claim. A refusal (exit 3) is retried every 15 min until 2026-12-31 23:59 UTC.

    bash experiments/2026-12-31-firewall-recalibration/launch.sh 2.0

| Action | Command |
|---|---|
| Check | `tail -5 experiments/2026-12-31-firewall-recalibration/results/run.log`; `python tools/session/claims.py status` |
| Stop | `taskkill //T //F //PID $(cat <bci-data>/derived/2026-12-31-firewall-recalibration/run.pid)`, then release the claim |
| Resume | A resume needs a dated amendment in `freeze.json` first (any stop: STOP RULE exit, crash, kill). Then run `launch.sh` again. The stages are reused, and a new `run_<n>.log` and `_<n>` result files are written |
