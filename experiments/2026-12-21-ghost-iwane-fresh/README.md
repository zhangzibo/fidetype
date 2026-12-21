# Cards G1.1.10 + G1.1.11: fresh test of the ErrP top-up on Iwane 2023

The adapted C2 detector passes the gate on new people and new days: S1→S2 AUC 0.898 [0.888, 0.907], and it beats all three nulls. The BNCI findings mostly do not replicate on this data:
- **Q1 (top-up fixes high-p overconfidence):** on S2 the session-1 map is already calibrated (G_0.3 −0.000), so Q1 is N/A. On S3, M0 is overconfident (G_0.3 +0.088), the 20 % top-up removes the overconfidence (G_0.3 −0.011, ECE 0.054 → 0.018), but it fails P1 (ΔHCE CI includes 0). By the rule this is NOT REPLICATED.
- **Q1b (overshoot):** NOT REPLICATED in S2 or S3.
- **Q2 (W 0.75, P 100 clean):** NOT REPLICATED in S2 or S3.

Public data, CC BY 4.0.

- Pre-registration: [prereg.md](prereg.md) ([freeze.json](freeze.json); amendments A1: units clarification, A2: P4 for the without-flagged subset)
- Label counts before the freeze: [label_counts.py](label_counts.py)
- Run: [run.py](run.py); aggregate output in [results/](results/)
- Results: [ghost-iwane-fresh-results](../../wiki/questions/ghost-iwane-fresh-results.md)

Environment and review notes:
- Run with MNE 1.13.2 (`.venv`). MNE warns that the montage name `standard_1005` (used for the channel-order data check) is deprecated and will be removed in MNE 1.14; a re-run needs MNE 1.13.x or a dated amendment.
- run.py does not assert that GDF channels 0–18 are named `eeg:1`…`eeg:19` (it checks only that channel 32 is `trigger:1`). The independent review checked this and re-ran the script, which reproduced summary.json. run.py is left unchanged so that its SHA-256 in summary.json stays valid.
