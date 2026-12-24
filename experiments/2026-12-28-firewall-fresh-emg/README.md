> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Card F7.2.12: the frozen soft no-signal firewall on fresh EMG people

This card re-tests the frozen F7.2.10 stack on 20 fresh EMG people (GRABMyoFlow static part, people 44–63). The stack is the personal decoder P_w, the F6.2.10 rail rule and plausibility gate, and the M3b and C4 soft flags with τ_off. The calls go through the arms A, C10, D10, DH and DS of F7.2.10 in the F7.2.9 replay frame. The ErrP side is Iwane 2023, reused.

The prior decoder X_w, the gate, the floors, λ_p, T and τ_off are fitted on reused GRABMyo people (Tg, Kg), wrist channels W1–W12 only. Each fresh person's session 1 gives P_w and the λ calibration slots. Sessions 2–3 are the test. A report row refits the whole stack at 512 Hz and 204.8 Hz. Ozdemir 2022 gives label-free report rows. EMG-EPN-107 is blocked (no RAR5 decoder; prereg §0.4).

- Pre-registration: [prereg.md](prereg.md), [freeze.json](freeze.json) (process notes and N1 there). Power: [power.py](power.py) → [results/power.json](results/power.json).
- Code (this folder only; our own code, Apache-2.0):
  - [fe_core.py](fe_core.py): pure numpy / scipy logic. Masters and seeds, the rate mapping, decimation, the WFDB reader by channel name, the G-H header check, the Ozdemir reader, the two cluster bootstraps and the privacy check.
  - [fe_common.py](fe_common.py): paths, write-once logs, stages, hash pins (G-S6, with the raw archives) and the read-only imports.
    - It loads the F7.2.10 modules (`sn_*.py`) and the F6.2.8 `ei_grab.py` by path under unique names (`f710_*`, `f628_ei_grab`), after it checks their hashes. The bare names are aliases of the same objects. No earlier `run.py` is loaded by this card.
    - It blocks every earlier writer and routes every earlier logger to this card's log.
  - [fe_fit.py](fe_fit.py): the GRABMyo part. G-R5 (X_G weights, Kg T, the F6.2.12 floors and e_min, all reproduced with 28 channels) and the wrist stacks at 2,048, 512 and 204.8 Hz.
  - [fe_flow.py](fe_flow.py): P_w and the flags of each fresh person; the decode of one no-signal input at any rate.
  - [fe_replay.py](fe_replay.py): layers, traces, λ from calibration slots, G-I checks, arms on real slots, the no-signal pass.
  - [fe_score.py](fe_score.py): H1, Holm H2, G-S5 and the report rows (rate row, session rows, jackknifes).
  - [fe_oz.py](fe_oz.py): the Ozdemir rows (label-free; only the `data` and `fs` variables are read).
  - [run.py](run.py): driver and gates. [launch.sh](launch.sh): claim-first launcher.
- Tests: [tests/test_firewall_fresh_emg.py](../../tests/test_firewall_fresh_emg.py) (synthetic only).
- Outputs (write-once): `results/summary.json`, `results/operating_points.json` and `results/run.log`. A rerun writes `run_<n>.log`, `summary_<n>.json` and `operating_points_<n>.json`. Both JSON files hold aggregates only, with no person code (privacy check).

Gate order in `run.py`: G-S6 → G-R5 (stop before any Flow signal if it fails) → G-H (headers only) → Flow session 1 → λ → G-OP (`operating_points.json` hashed before any session-2 or session-3 record is read) → sessions 2–3 → layers and G-I → arms → no-signal pass → H1, H2, report rows.

Local files (never in git) are in `<bci-data>/derived/2026-12-28-firewall-fresh-emg/`:
- `grab/`: GRABMyo pass-1 features per variant and pass-2 span features.
- `fit_*.pkl`, `lam_p_*.pkl`, `grab_stack.pkl`: the GRABMyo fits.
- `flow/`: per Flow person, session 1 (P_w, calibration flags) and sessions 2–3 (test sets, flags).
- `ns/`: no-signal slots per virtual subject and rate. `oz_rows.pkl`.
- `run.pid`, `stdout.log`.
- `smoke/<tag>/`: smoke runs only.

The derived folders of F6.2.8, F6.2.10, F6.2.11, F7.2.9 and F7.2.10 are read only. The card reads GRABMyo and GRABMyoFlow records from inside the zips. It never opens `subject-info.csv`, `participant_info.csv`, images or PDFs. It checks the hash of the EMG-EPN-107 archive, but it does not open it.

## Run, check, stop, resume

CPU only, one thread. The launcher follows the shared-claims rule (AGENTS.md):
1. Claim first, and start only on exit 0.
2. Attach the Windows pid from `run.pid`.
3. On an attach failure, kill the job tree and release the claim.

A refusal (exit 3) is retried every 15 min until 2026-12-31 23:59 UTC.

    bash experiments/2026-12-28-firewall-fresh-emg/launch.sh

**RAM and time:** see freeze.json N1 for the smoke peak and timings. The claim asks max(2 GB, smoke peak + 0.5 GB) and 6 h. The stop rule is 5 h (prereg §11).

| Action | Command |
|---|---|
| Check | `tail -5 experiments/2026-12-28-firewall-fresh-emg/results/run.log` and `python tools/session/claims.py status` |
| Stop | `taskkill //T //F //PID $(cat <bci-data>/derived/2026-12-28-firewall-fresh-emg/run.pid)`, then release the claim |
| Resume | After a STOP RULE exit (code 4), write a dated amendment in `freeze.json` first (prereg §11). Then run `launch.sh` again. The stages are reused; a new `run_<n>.log` is written. |
