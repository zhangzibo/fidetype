> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Card F7.2.13: the held-out cause test of the F7.2.12 G-S5 failure

F7.2.12 failed G-S5: C10 at T1 gave 105 unattended wrong commits in 807 T1 slots on Flow sessions 2–3 (α 0.05). This card separates three candidate causes with a 5-fold rotation over the session-1 runs 3–7:
- (a) in-sample optimism of λ (H2, Δ_O);
- (b) the change from 28 to 12 wrist channels (H3, Δ_C, on GRABMyo Rg);
- (c) session shift (H1, Δ_S, with the within-session check W).

C10 only is ruled. Every signal is reused. The estimand is R_t = WU_t / N_t, with N_t all slots at tier t (amendment A1).

- Pre-registration: [prereg.md](prereg.md), [freeze.json](freeze.json) (amendments A1–A4, derived pins N0, smoke note N1). Power: [power.py](power.py) → [results/power.json](results/power.json).
- Code (this folder only; our own code, Apache-2.0):
  - [ho_core.py](ho_core.py): pure numpy. Masters, seeds, folds, the person sums, the paired cluster bootstrap, Holm and the readings table.
  - [ho_common.py](ho_common.py): paths, write-once logs, stages and hash pins (G-S6).
    - It loads the F7.2.12 modules by path under unique names (`f712_fe_*`), after it checks their hashes against this card's freeze. The bare names are aliases. F7.2.12 then loads F7.2.10, F7.2.9 and F6.2.x by its own pinned rule.
    - It blocks every earlier writer and routes every earlier logger to this card's log.
  - [ho_fit.py](ho_fit.py): the fold models (the frozen P recipe on F_j only), the X_w and 28-channel stacks (A2), the scored and flagged sets, and G-F on the fit trials.
  - [ho_replay.py](ho_replay.py): calibration and test layers with the F7.2.9 builder, λ with the F7.2.9 CRC, G-I, arms A and C10, G-F on drawn slots, and C0 (G-R7).
  - [ho_score.py](ho_score.py): G-N, H1–H3 with Holm, W, the report rows and the readings.
  - [run.py](run.py): driver and gates. [launch.sh](launch.sh): claim-first launcher.
- Tests: [tests/test_firewall_heldout_cause.py](../../tests/test_firewall_heldout_cause.py) (synthetic only).
- Outputs (write-once): `results/summary.json`, `results/operating_points.json`, `results/run.log`. A rerun writes `_<n>` files. Aggregates only, with no person code (privacy check).

Gate order in `run.py`: G-S6 (code, earlier pins, raw archives, derived pins) → G-R7 (C0 must reproduce F7.2.12; a miss stops) → A2 stack checks → session 1 of Flow and Rg (fold models, G-F) → λ per replicate, condition and fold → G-OP (`operating_points.json` hashed before any slot is replayed and before this card decodes any session-2 / 3 trial) → sessions 2–3 → replays (IC1–IC4, trace checks, G-I, G-NC, G-SF, G-F on test slots) → FX2 (λ on session 2, logged before the FX2 session-3 replay) → G-N, H1–H3, Holm, W (gated on the held-out G-N), report rows.

Order notes (freeze.json N2):
- G-R7 reads the F7.2.12 sessions 2–3 stage sets before G-OP. They are read only and come from the F7.2.12 decoder, not a fold model.
- H_j trials are decoded in the session-1 stage before G-OP. Only their replay comes after G-OP.
- Session-3 slots are replayed in the pooled sessions 2–3 replays before FX2. FX2 λ is fixed before the FX2 replay only.

The soft flags do not enter C10 or A, so the fold sets use the frozen rule (no per-person DSa rule).

Local files (never in git) are in `<bci-data>/derived/2026-12-29-firewall-heldout-cause/`:
- `flow/`, `rg/`: per person, session 1 (fold models, scored runs 3–7) and sessions 2–3 (scored by every model).
- `run.pid`, `stdout_<time>.log`; `smoke/<tag>/` for smoke runs.

The F7.2.12, F6.2.8 and other earlier derived folders are read only; each file read is SHA-256 pinned. Records are read from inside the zips. The card never opens participant-info files, images or PDFs.

## Run, check, stop, resume

CPU only, one thread. The launcher follows the shared-claims rule (AGENTS.md): claim first, start only on exit 0, attach the Windows pid from `run.pid`, and on an attach failure kill the job tree and release the claim. A refusal (exit 3) is retried every 15 min until 2026-12-31 23:59 UTC.

    bash experiments/2026-12-29-firewall-heldout-cause/launch.sh 2.0

**RAM and time:** freeze.json N1 gives the smoke peak. The claim asks max(2 GB, smoke peak + 0.5 GB) and 4 h. The stop rule is 3 h.

| Action | Command |
|---|---|
| Check | `tail -5 experiments/2026-12-29-firewall-heldout-cause/results/run.log` and `python tools/session/claims.py status` |
| Stop | `taskkill //T //F //PID $(cat <bci-data>/derived/2026-12-29-firewall-heldout-cause/run.pid)`, then release the claim |
| Resume | After a STOP RULE exit (code 4), write a dated amendment in `freeze.json` first. Then run `launch.sh` again. The stages are reused; a new `run_<n>.log` is written. |
