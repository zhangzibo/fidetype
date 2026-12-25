> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Card F7.2.16: the frozen within-session firewall stack on 107 fresh EMG-EPN-107 people

The stack is the frozen EMG-EPN-612 branch: prior X, personal recipe P, T_P, τ_R,P, λ_p, the F6.2.10 rail rule and gate, and the F6.2.12 soft flags with τ_off. The arms are A, C10, D10, DH and DS in the F7.2.9 / F7.2.10 replay frame. The primary λ is cross-fit (CF); the in-sample λ (P0) is a report row. Myo people (38) carry H1 and H2. G-Force people (69, resampled to 200 Hz) carry H3. There is one session per person, so no session shift is tested.

- Pre-registration: [prereg.md](prereg.md), [freeze.json](freeze.json) (code pins, amendments A1–A3, notes N1–N3). Power: [power.py](power.py) → [results/power.json](results/power.json). Structure counts: [results/structure.json](results/structure.json).
- Code (this folder only; our own code, Apache-2.0):
  - [e7_core.py](e7_core.py): pure numpy. Masters, seeds, menus, picks, the repetition plan and folds, the rail rule G-E2, the cluster bootstrap, the two-way parts, IUT, Holm, the privacy check and the reader code check.
  - [e7_common.py](e7_common.py): paths, write-once logs, stages and hash pins (G-S6), raw-file checks.
    - It loads F7.2.10 (`f710_sn_*`) by path, after it checks each file against `code_pins`; F7.2.10 then loads F7.2.9, F6.2.11, F6.2.10 and F6.2.8 by its own rule.
    - It blocks every earlier writer and routes every earlier logger to this card's log.
  - [e7_read.py](e7_read.py): the whitelist reader of one `userData.mat` (training part only; never person metadata, the device name, the second part of the file or an image). scipy parses the whole file; the whitelist is enforced on access and checked in code.
  - [e7_fit.py](e7_fit.py): resampling, rail, baseline, P and P_−f, the decode and flags of one input (equal to `sn_stack.evaluate_p5` at rail 127 and to `ns_epn.evaluate` at any rail).
  - [e7_replay.py](e7_replay.py): G-R9, layers, λ per cell, traces and G-I, the five arms, the no-signal pass, and the per-cluster count sums.
  - [e7_score.py](e7_score.py): the five parts with both cluster bootstraps, H1–H3, Holm, G-N and the report rows, from the persisted sums.
  - [run.py](run.py): driver and gates. [launch.sh](launch.sh): claim-first launcher.
- Tests: [tests/test_firewall_epn107.py](../../tests/test_firewall_epn107.py) (synthetic only).
- Outputs (write-once): `results/summary.json`, `results/operating_points.json` and `results/run.log`. A rerun writes `_<n>` files. The privacy check allows only counts, rates, bounds and booleans, a few named text fields and SHA-256 digests.
- Local derived files: `<bci-data>/derived/2027-01-01-firewall-epn107/` (stage pickles, the 200 Hz signal cache `sig/`, the count sums `sets/` and `top.pkl`).

Gate order in `run.py` (freeze.json N2):
1. G-S6: pins, module hashes, the RAR, the manifest and each `.mat`.
2. G-E file part: 107 files, no image, the reader code check.
3. G-R9: the F7.2.10 clean layers byte-equal to their pins; C10 T1 23 / 796 and DS T1 12 / 796. This runs before any EMG-EPN-107 value is read.
4. G-E structure part and G-E2 (rail per person on the stored signal, A1–A2) in one whitelisted read per file. A3: a G-Force person with no rail is excluded and logged per set; a Myo person with no rail stops the run. Then the fits and G-F.
5. G-OP: λ per cell and `results/operating_points.json`, before any test repetition is decoded.
6. Test decode, layers, G-I, the arms (G-NC, G-SF, G-S4) and the no-signal pass.
7. The count sums are saved under `sets/`. Then the parts, H1–H3 and Holm are computed, the privacy check runs and `summary.json` is written.

Commands (repo root, Git Bash):
- Smoke (at most 2 training-group people, gates and counts only): `OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 .venv/Scripts/python.exe -I experiments/2027-01-01-firewall-epn107/run.py --smoke --smoke-tag <tag>` under a chained CPU claim.
- Run: `bash experiments/2027-01-01-firewall-epn107/launch.sh 2.0`.
- Check: `tail -5 experiments/2027-01-01-firewall-epn107/results/run.log`. Stop: `taskkill //T //F //PID $(cat <bci-data>/derived/2027-01-01-firewall-epn107/run.pid)`, then release the claim. Resume: launch again; the stage pickles are reused. A resume after G-OP writes a new `results/operating_points_1.json` (write-once); its bytes should equal the first file.
- Rescore after a summary failure (no data read): `bash experiments/2027-01-01-firewall-epn107/launch.sh 2.0 --rescore`.
