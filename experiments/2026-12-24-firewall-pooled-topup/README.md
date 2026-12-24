# Cards F5.4.4 + F5.4.5 + F5.4.6: pooled ErrP detector with a personal top-up, conformal check and stronger nulls

A detector fitted only on other people, plus a Platt map refitted on 80 labelled trials of the new person, is calibrated on the Iwane cursor task. On the Kueper orthosis the simple top-up misses the rule by a small amount, and the blended maps W 0.75 and P 100 pass.
- **Iwane (primary, last 60 % of S2):** U20 ECE 0.016, HCE 0.042 [0.027, 0.072]: **calibrated**. AUC kept (0.892). The day-one conformal guard (cutoff from other people) **holds per person**: mean coverage 93.0 %, 0 of 16 people significantly below 90 %.
- **Kueper (second display, sets 5–10):** U20 HCE upper CI 0.156 > 0.15: **not calibrated**. W 0.75 and P 100 pass. The day-one guard **fails** (87.0 %, error-class coverage 43.8 %). The guard with a personal cutoff holds (91.5 %).
- **Nulls (F5.4.6):** the detector is above all 10 shuffle seeds on both displays. It beats the best label-free baseline (grand-average projection) by +0.087 [+0.051, +0.128] on Iwane (**real**). On Kueper the gain is +0.090 [+0.033, +0.151]: the CI lower bound (+0.033) is below the 0.05 margin (**not real by the strict rule**).

Public data, CC BY 4.0 (Iwane 2023, Zenodo 6415455; Kueper 2024, Zenodo 8345429). No weights are saved.

**Deviation (noted after the run, no rerun):** prereg §3d asks for the nulls and baselines on R and also reported on all test trials. N1 was computed on both. The label-free baselines (LF-var, LF-ga, LF-p2p) were computed on R only. Every pass line uses R, so no line is affected.

- Pre-registration: [prereg.md](prereg.md) ([freeze.json](freeze.json), no amendments)
- Run: [run.py](run.py) (about 7.5 min on CPU); aggregate output in [results/](results/)
- Results: [firewall-pooled-topup-results](../../wiki/questions/firewall-pooled-topup-results.md)

Environment notes:
- Run with the `.venv` (MNE 1.13.x). run.py imports the F5.4.3 `run.py` and the G1.1.10 `run.py` for the caches and helpers. It reads the epoch caches in `<bci-data>/derived/2026-12-21-ghost-iwane-fresh/` and `<bci-data>/derived/2026-12-23-firewall-pooled-errp/`.
- Per-trial scores, maps, cutoffs, per-person values and fold checkpoints (`folds_*.npz`; a restart skips them) are in `<bci-data>/derived/2026-12-24-firewall-pooled-topup/`.
