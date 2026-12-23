# Card F5.2.1–F5.2.3: false vetoes per hour of the Iwane ErrP detector

Run always on over no-error time, the G1.1.10 ErrP detector raises **1,437 false "that was wrong" vetoes per hour** on S2 at its 5 % operating point (person bootstrap 95 % CI [1,128, 1,757]; 16 people, 7.07 h). The pre-registered limit was 0.95 per hour, the worst published smart-speaker misactivation rate (Dubois et al., PoPETs 2020). **Verdict: FAIL**, as expected in the prereg.
- S3: 1,506 per hour (FAIL). Eye-movement calibration files: 2,917 per hour (FAIL).
- One check per trial works much better. The marker-locked false-positive rate at the 5 % point is 5.3 % [2.6, 8.4] on S2, so the threshold transfers to a new day. That is about 3 false vetoes per 60 previews, and the detector still catches 60.6 % of errors.
- The strictest S1-calibrated threshold still gives 5.5 per hour and catches only 0.5 % of errors. A shuffled-label null gives about the same always-on rate (1,728 per hour). So off-marker windows are outside what the detector learned.

These are lab cursor trials, not agent previews. Public data, CC BY 4.0.

- Pre-registration: [prereg.md](prereg.md) ([freeze.json](freeze.json); no amendments)
- Counts before the freeze (labels and trigger channel only): [stretch_counts.py](stretch_counts.py)
- Run: [run.py](run.py); aggregate output in [results/](results/)
- Results: [firewall-errp-false-alarms-results](../../wiki/questions/firewall-errp-false-alarms-results.md)

Run from the repo root (about 4 min on CPU; checkpoints per person and set in `<bci-data>/derived/2026-12-23-firewall-errp-false-alarms/checkpoints/`; delete them to recompute the scores):

    OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 \
        .venv/Scripts/python.exe -I experiments/2026-12-23-firewall-errp-false-alarms/run.py

`results/run.log` holds aggregate lines only; per-person thresholds and rates are in `thresholds.json` and `per_person_rates.json` in the derived folder. The full run took 243 s; after a logging-only change to `run.py`, it was re-run from the checkpoints (30 s) and every value in `summary.json` except `run_py_sha256` and `runtime_s` stayed identical. The run needs the parent epoch cache in `<bci-data>/derived/2026-12-21-ghost-iwane-fresh/`.
