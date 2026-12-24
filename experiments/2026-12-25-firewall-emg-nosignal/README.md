> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Card F6.2.11: decoder-side no-signal detector for 200 Hz EMG

The card adds a no-signal detector to the inputs of the F6.2.8 EMG intent decoders. The decoders do not change. The detector is picked from a fixed menu of 10 candidates on the calibration people K, then tested on E-QB. The card also fixes the coupling between the gate and the rest gate (τ_off) and adds an energy check of a call (C4). Data: EMG-EPN-612 v2 (Zenodo 4243260, CC BY 4.0) and GRABMyo v1.1.0 (PhysioNet, CC BY 4.0). **Every Myo line is a reuse test** (prereg §0.1).

- Pre-registration: [prereg.md](prereg.md), [freeze.json](freeze.json) (process notes there). Power: [power.py](power.py) → [results/power.json](results/power.json).
- Code (this folder only; our own code, Apache-2.0):
  - [ns_common.py](ns_common.py): paths, seeds (M11 = 2026122560), write-once logs and results, gate helpers, peak-RAM probe. It imports the F6.2.10 and F6.2.8 modules read-only, routes their loggers to this card's log and blocks their writers.
  - [ns_feat.py](ns_feat.py): features g1–g8, the menu, floors and ceilings, the pick, C4, τ_off and the adversarial kinds. Pure functions.
  - [ns_epn.py](ns_epn.py): EMG-EPN-612 raw pass, the K P refit, the G-R3 no-signal reproduction, the K no-signal set, and the test no-signal and adversarial sets.
  - [ns_grab.py](ns_grab.py): the GRABMyo part (Tg / Kg fit, G-F day 8, G-F29 day 29).
  - [ns_score.py](ns_score.py): operating points, the pick table, the lines, Holm, the report rows and `summary.json`.
  - [run.py](run.py): driver and gates. [launch.sh](launch.sh): claim-first launcher.
- Tests: [tests/test_firewall_emg_nosignal.py](../../tests/test_firewall_emg_nosignal.py) (synthetic only).
- Outputs (write-once): `results/summary.json`, `results/operating_points.json`, `results/operating_points_grab.json`, `results/run.log`. A rerun writes `run_<n>.log` and `summary_<n>.json`.

Local files (never in git) are in `<bci-data>/derived/2026-12-25-firewall-emg-nosignal/`:
- `epn/`, `grab/`: per-person features.
- `repro/`: the G-R3 reproduction.
- `ns_k/`, `ns_q/`: no-signal rows.
- `ops_*.pkl`: stages.
- `run.pid`, `stdout.log`.
- `smoke/`: the smoke run only.

The F6.2.8 and F6.2.10 derived folders are read only.

Privacy: the reader drops the user information block unread and opens only `.json` members. It never reads the armband's own gesture output. Participant photos are never opened, extracted or copied. `summary.json` has no person number and no per-person row. The F6.2.8 privacy check stops the run otherwise.

## Run, check, stop, resume

CPU only, one thread. The launcher follows the shared-claims rule (AGENTS.md): claim first, start only on exit 0, attach the Windows pid from `run.pid`, and on an attach failure kill the job tree and release the claim. A refusal (exit 3) is retried every 15 min until 2026-12-29 00:00 UTC.

    bash experiments/2026-12-25-firewall-emg-nosignal/launch.sh 1.5

RAM: the smoke run peaked at 1.07 GB (GRABMyo reader, 28 channels × 3 sessions). A synthetic scale-up of the score stage (the smoke person's rows pooled 304 times; no new data read) peaked at 0.41 GB. The claim asks 1.5 GB. Wall clock from the smoke timings: about 1.6 h; the claim asks 4 h. Measured in the real run (2026-12-24): peak RAM 1.36 GB, in the GRABMyo Rg and G-F29 pass, not the score stage; wall clock 5,436 s (freeze.json N5).

| Action | Command |
|---|---|
| Check | `tail -5 experiments/2026-12-25-firewall-emg-nosignal/results/run.log` (or the newest `run_<n>.log`) |
| Stop | `taskkill //T //F //PID $(cat <bci-data>/derived/2026-12-25-firewall-emg-nosignal/run.pid)`, then `claims.py release <id> --owner claude` |
| Resume | Start the launcher again. Person files and stages are reused. The new process writes `run_<n>.log`. |
| Smoke | `run.py --smoke` (one person per role, derived `smoke/` folder, no result file, no metric printed) |
| Tests | `.venv/Scripts/python.exe -I -m pytest -q tests/test_firewall_emg_nosignal.py` |

Gate order in each run:
1. G-S: script hashes.
2. G-E0: frozen files, dependencies, F6.2.8 stage files and zips; a record of the F6.2.10 derived folder.
3. Raw pass.
4. G-R3: the reader (F6.2.10 rf / pf bitwise, K P refit), the counts (85 / 6,992 and 144 / 38,464) and the no-signal reproduction (all F6.2.10 set-kinds).
5. G-I.
6. K no-signal set and operating points.
7. G-OP.
8. Test no-signal sets.
9. GRABMyo: Tg / Kg reader → GRABMyo G-OP → Rg day 8 and G-F29.
10. Scoring.

## Seed index map (`gen("nsd_boot", M11, (h, j))`)

The prereg fixes h by line and j = 0 rate, 1 accuracy, 2 calibration, 9 paired. The code also uses the indices below. The prereg does not name them, so freeze note N1 lists them.

| Use | (h, j) |
|---|---|
| E-Q card block: rate, accuracy, calibration, M-CRA | (2, 0), (1, 1), (3, 2), (2, 3) |
| F6.2.10 reference block (report) | (2, 4), (1, 4), (3, 4), M-CRA (2, 5) |
| H1c paired | (1, 9) |
| H5 | (4, 0) |
| S1, S2 | (5, 0), (6, 0) |
| S3 paired, S4 share CI, S4 p | (7, 9), (8, 0), (8, 1) |
| P block (report) | (7, 0), (7, 1), (7, 2), M-CRA (7, 3) |
| G2, G-F X_G block (rate, accuracy, calibration, M-CRA), G-F29 block share | (9, 0); (9, 2), (9, 3), (9, 4), (9, 6); (9, 5) |
| Report rows | candidates (10, 0); coupled τ (11, 0–3); no C4 (12, 0–3); single features (13, i); R block B X (14, 0–3), P (15, 0–3); Rg day 1 (16, 0, 1, 2, 7), day 29 (16, 4, 5, 6, 8) |
| V1 on the τ_off loss (prereg 6, report) | (19, 0) X, (19, 1) P |

Other choices that the prereg leaves open:
- The Tg people have no menu. G-F29 rows for Tg use the full 6-gesture posterior.
- GRABMyo NS5q / NS6q round the raw ADC values and clip them at ±32,767. They are the analogue of the Myo ±127 rule.
