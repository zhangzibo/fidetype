> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Card F7.2.21: loosen-only person floors for the soft no-signal flag

Each line reads "fresh repetitions, seen people, same session". It is not a fresh-device result.

The F7.2.16 stack is unchanged, except for the soft no-signal flag. The pooled M3b rule gets a loosen-only person floor (PF): each floor is min(pooled, own q 0.5 %) and the g3 ceiling is max(pooled, own q 99.5 %). The own floors come from the person's `training`-part spans. A person keeps PF only if the admission battery (500 tier-A inputs on `training` repetitions) loses no flag; otherwise PF falls back to the pooled rule. The test repetitions are the unread `testing` part of the 54 training-group people. G-Force (34 eligible) carries H1 and H2; Myo (19) carries H3. The comparison arms are DS_G1 (a leave-one-out group refit) and DS_R3 (g5, g6 and g7 floors only).

- Pre-registration: [prereg.md](prereg.md), [freeze.json](freeze.json) (pins, amendments, notes N1 and later). Power: [power.py](power.py) → [results/power.json](results/power.json). Structure counts: [structure/testing_shape.py](structure/testing_shape.py) → [results/structure.json](results/structure.json).
- Code (this folder only; our own code, Apache-2.0):
  - [pfl_core.py](pfl_core.py): pure numpy. Masters and seeds, picks, the repetition sets, the rules (PF, G1, R3, OWN), lost flags, G-SUB, the count rules and the reader code check for the `testing` part.
  - [pfl_common.py](pfl_common.py): paths, write-once logs, stages and pins (G-S6).
    - It loads the six F7.2.16 modules and `structure/meta.py` by path, after it checks each file against `reused_pins`. F7.2.16 then loads F7.2.10, F7.2.9, F6.2.11, F6.2.10 and F6.2.8 by its own rule.
    - It blocks every earlier writer and routes every earlier logger to this card's log.
    - G-R10 reads the F7.2.16 fit files, each checked against `derived_pins`.
  - [pfl_read.py](pfl_read.py): the whitelist reader of the `testing` part. It opens only training-group files, and only after G-OP.
  - [pfl_fit.py](pfl_fit.py): the `training`-part read and fit (F7.2.16 code), G-R10, the span pools, the rules, the batteries and admission, and the test decode with the flags of every rule.
  - [pfl_replay.py](pfl_replay.py): layers (15 × 5 slots), λ per cell (CF), traces and G-I, the eight arms, G-SUB, the no-signal pass and the per-cluster count sums.
  - [pfl_score.py](pfl_score.py): the parts with both cluster bootstraps, the count rules, H1–H3, Holm, G-N and the report rows, from the persisted sums.
  - [run.py](run.py): driver and gates. [launch.sh](launch.sh): claim-first launcher (retries until 2027-01-08 23:59 UTC).
- Tests: [tests/test_firewall_person_floors.py](../../tests/test_firewall_person_floors.py) (synthetic only).
- Outputs (write-once): `results/summary.json`, `results/operating_points.json` and `results/run.log`. A rerun writes `_<n>` files. The privacy check allows only counts, rates, bounds and booleans, a few named text fields and SHA-256 digests.
- Local derived files: `<bci-data>/derived/2027-01-07-firewall-person-floors/` (stage pickles, the count sums `sets/`, `top.pkl` and `run.pid`).

Gate order in `run.py` (prereg 7):
1. G-S6: pins, module hashes, the RAR, the manifest and each `.mat`.
2. G-E file part: 107 files, no image, both reader code checks.
3. G-R9: the F7.2.10 clean reproduction, before any EMG-EPN-107 value is read.
4. G-E `training` part and G-E2 (F7.2.16 A1–A3) on the 54 training-group files.
5. G-R10: each fit byte-equal to its F7.2.16 file. Then G-F.
6. Span pools, rules and G-BAT: the admission battery and the fallback, logged before G-OP.
7. G-OP: λ per cell and `results/operating_points.json`. Only then does the `testing` part open.
8. `testing`-part read and decode, the held-out battery, layers, G-I, the arms (G-NC, G-SF, G-S4, G-SUB) and the no-signal pass.
9. The count sums are saved under `sets/`. Then the parts, H1–H3 and Holm are computed, the privacy check runs and `summary.json` is written.

Commands (repo root, Git Bash):
- Smoke (3 training-group people; no `testing`-part value is decoded, the `training` part stands in): `OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 .venv/Scripts/python.exe -I experiments/2027-01-07-firewall-person-floors/run.py --smoke --smoke-tag <tag>` under a chained CPU claim.
- Run: `bash experiments/2027-01-07-firewall-person-floors/launch.sh 2.0`.
- Check: `tail -5 experiments/2027-01-07-firewall-person-floors/results/run.log`. Stop: `taskkill //T //F //PID $(cat <bci-data>/derived/2027-01-07-firewall-person-floors/run.pid)`, then release the claim. Resume: launch again; the stage pickles are reused. A resume after G-OP writes a new `results/operating_points_1.json` (write-once); its bytes should equal the first file.
- Rescore after a summary failure (no data read): `bash experiments/2027-01-07-firewall-person-floors/launch.sh 2.0 --rescore`.
