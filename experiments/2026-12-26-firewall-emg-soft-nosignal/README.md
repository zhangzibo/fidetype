> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Card F7.2.10: soft no-signal flag in the firewall replay

The F6.2.12 no-signal flag (M3b) and energy check (C4) stop blocking the decoder output in this card. Instead they go to the firewall as evidence:
- A flagged T0 or T1 call gets one confirm.
- T2 and T3 calls already confirm.
- Unflagged calls follow D-OP1 as before.

The card runs end to end in the F7.2.9 replay frame. Data: EMG-EPN-612 v2 (Zenodo 4243260, CC BY 4.0), GRABMyo v1.1.0 (PhysioNet, CC BY 4.0) and Iwane 2023 (Zenodo 6415455, CC BY 4.0). **No fresh set remains, so every line is a reuse test** (prereg §0.1).

- Pre-registration: [prereg.md](prereg.md), [freeze.json](freeze.json) (process notes there). Power: [power.py](power.py) → [results/power.json](results/power.json).
- Code (this folder only; our own code, Apache-2.0):
  - [sn_common.py](sn_common.py): paths, masters, seeds, write-once logs, hash pins (G-S6), the bootstrap seed.
    - It imports these modules read-only by path: the F6.2.11 modules (`ns_*.py`, which load F6.2.10 and F6.2.8) and the F7.2.9 engine (`rt_*.py`).
    - It routes their loggers to this card's log and blocks their writers.
    - No earlier `run.py` is imported under its own name: the module name `run` stays the F6.2.8 driver, as in F6.2.11.
  - [sn_stack.py](sn_stack.py): hard and soft flags per trial, the DSb hard level, the DSa person floors, the P refit check, G-R4 (ii), and the decoding of one input.
  - [sn_layer.py](sn_layer.py): layers with the unchanged F7.2.9 builder functions and this card's masters, traces and operating points, G-R4 (i), and the no-signal slots.
  - [sn_arms.py](sn_arms.py): the arms as a wrapper around `rt_engine.run_arm` (SR1–SR5), and G-NC, G-SF and G-S4.
  - [sn_score.py](sn_score.py): H1, Holm H2–H3, G-S5 and the report rows.
  - [run.py](run.py): driver and gates. [launch.sh](launch.sh): claim-first launcher.
- Tests: [tests/test_firewall_emg_soft_nosignal.py](../../tests/test_firewall_emg_soft_nosignal.py) (synthetic only, 10 tests).
- Outputs (write-once): `results/summary.json`, `results/operating_points.json` and `results/run.log`. A rerun writes `run_<n>.log`, `summary_<n>.json` and `operating_points_<n>.json`.

Local files (never in git) are in `<bci-data>/derived/2026-12-26-firewall-emg-soft-nosignal/`:
- `stack_epn.pkl` and `stack_grab.pkl`: per-trial flags, P models and DSa rules.
- `layers/`: intent layers.
- `ns/`: no-signal slots per virtual subject.
- `run.pid`, `stdout.log`.
- `smoke/`: the smoke run only.

The derived folders of F6.2.8, F6.2.10, F6.2.12 and F7.2.9 are read only.

Privacy:
- The EMG-EPN-612 reader drops the user information block unread and opens only `.json` members.
- The GRABMyo reader opens WFDB members inside the zip. Nothing is extracted.
- Participant photos are never opened, extracted or copied.
- `summary.json` has no person, ErrP-person or virtual-subject key, no trial reference, no posterior and no per-person floor. The privacy check stops the run otherwise.

## Run, check, stop, resume

CPU only, one thread. The launcher follows the shared-claims rule (AGENTS.md):
1. Claim first, and start only on exit 0.
2. Attach the Windows pid from `run.pid`.
3. On an attach failure, kill the job tree and release the claim.

A refusal (exit 3) is retried every 15 min until 2026-12-30 00:00 UTC.

    bash experiments/2026-12-26-firewall-emg-soft-nosignal/launch.sh 2

**RAM and time:**
- The smoke run peaked at 0.62 GB (GRABMyo reader for one Rg person, sessions 1 and 3).
- The timing probe peaked at 0.61 GB. It ran one full virtual subject per condition with all 16 kinds; no value was printed.
- The claim asks 2 GB. That is the floor that the F6.2.12 record N6 sets, and it is above peak + 0.5 GB.
- Wall clock from the probe: clean no-signal decode about 1.1 s per virtual subject; drift about 8.5 s. With 80 subjects per condition that is about 13 min. The stack, G-R4 and bootstraps add about 10–20 min.
- The stop rule is 3 h (prereg §11); it is checked in every stage, scoring included. The claim asks 4 h for margin.

| Action | Command |
|---|---|
| Check | `tail -5 experiments/2026-12-26-firewall-emg-soft-nosignal/results/run.log` (or the newest `run_<n>.log`) |
| Stop | `taskkill //T //F //PID $(cat <bci-data>/derived/2026-12-26-firewall-emg-soft-nosignal/run.pid)`, then `claims.py release <id> --owner claude` |
| Resume | Start the launcher again. Stages, layers and no-signal slots are reused. The new process writes `run_<n>.log`. |
| Smoke | `run.py --smoke` (replicate q0, two virtual subjects, NS7 and NS15 on three slots, derived `smoke/` folder, no result file, no metric printed) |
| Tests | `.venv/Scripts/python.exe -I -m pytest -q tests/test_firewall_emg_soft_nosignal.py` |

Gate order in each run:
1. G-S6: script and module hashes, then the pins of this card and the code and data pins of the F7.2.9 and F6.2.11 freeze files. Changed wiki pages there are a record.
2. G-R4 (i): the F7.2.9 builder and engine on the F7.2.9 masters reproduce the RS6 counts and the H1a point. This card's builder in RS6 mode gives the same layer bytes.
3. G-R4 (ii): R block B under P with M3b reproduces F6.2.12 `report_R_blockB_P`.
4. G-R4 (iii): the P refit reproduces `scored_p_R`. The T fit set, the M3b floors and e_min are reproduced.
5. Layers, traces and operating points. Then G-OP: `operating_points.json` is hashed before any test slot is routed.
6. G-I.
7. Arms on real slots, with G-NC, G-SF and G-S4.
8. No-signal inputs, with G-NC and G-SF per batch. The first input of every (subject, kind) must decode bitwise as `ns_epn.evaluate`.
9. Scoring: G-S5, H1, Holm H2–H3 and the report rows.

## Seeds

- Replicate masters 2026122601–05; card master M = 2026122600.
- The F7.2.9 builder purposes are used unchanged, with these masters.
- New purposes:
  - `sns_ns` (clean no-signal inputs, key (kind_index, replicate, v));
  - `sns_ns_drift` (drift no-signal inputs, same key);
  - `sns_boot` (10,000-rep bootstrap, key (c,));
  - `sns_boot_report` (2,000-rep report bootstrap; not named in the prereg, N1);
  - `sns_pow` (power).
- Kind index is the position in (NS1 … NS9, NSr, NS13, NS14, NS15, NS16, NS5q, NS6q). The purpose `sns_adv` that freeze.json lists is not used: the prereg §5 draws every kind with `sns_ns` (N1).
- G-R4 (ii) uses the F6.2.11 seeds `gen("nsd_boot", 2026122560, (15, j))`, as F6.2.12 did.
