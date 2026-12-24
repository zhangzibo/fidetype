# Cards F5.4.2 + F5.4.3: pooled cross-person ErrP detector, leave-one-person-out

A detector fitted only on other people works for a new person on both licence-clean displays. It is not calibrated well enough by the pre-registered rule.
- **Iwane cursor (primary, held-out S2):** mean per-person AUC 0.887 [0.850, 0.922] (person-level CI). It passes "usable" (lower bound > 0.70) and "real" (above all nulls). The within-person detector reaches 0.898; the gap is −0.011 [−0.018, −0.003], class "close to within-person".
- **Kueper orthosis (felt error, window 0–0.50 s):** 0.818 [0.776, 0.860]. Usable and real. The squeeze control does not mark it. Al Kork's 0.934 is outside our CI.
- **Calibration on new people:** NOT calibrated on either display. ECE 0.035 / 0.028 and HCE 0.071 / 0.083 are below the limits, but the HCE upper bound (0.163 / 0.188) is above 0.15.
- **Cross-display (reported only):** Iwane → Kueper 0.837, Kueper → Iwane 0.750 (S1) / 0.815 (S2), both sets pooled 0.851.

Public data, CC BY 4.0 (Iwane 2023, Zenodo 6415455; Kueper 2024, Zenodo 8345429). No weights are saved.

- Pre-registration: [prereg.md](prereg.md) ([freeze.json](freeze.json); amendments A1–A5: clarifications made before any Kueper EEG was read (Iwane EEG was read in the parent card); A6: eye-null feature count 13, not 15, made after a crash and before any score was seen)
- Label counts before the freeze: [label_counts.py](label_counts.py)
- Run: [run.py](run.py) (detached, about 6 min on CPU); aggregate output in [results/](results/)
- Results: [firewall-pooled-errp-results](../../wiki/questions/firewall-pooled-errp-results.md)

Environment notes:
- Run with the `.venv` MNE (1.13.x). MNE warns that the montage name `standard_1005` is deprecated (removed in MNE 1.14); a re-run needs MNE 1.13.x or a dated amendment.
- `results/run.log` holds only the second start. The log of the A6 crash was overwritten; A6 in `freeze.json` records it.
- Map B (reported only) uses `c2b.fit_beta` from the C2b run, not the beta map inside `ErrPDetector`.
- run.py reuses the parent G1.1.10 epoch cache in `<bci-data>/derived/2026-12-21-ghost-iwane-fresh/`. Per-person values, per-trial scores, fold lists and caches are in `<bci-data>/derived/2026-12-23-firewall-pooled-errp/` (`checkpoint.json` lets a restart skip finished arms).
