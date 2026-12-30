> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# F7.2.19: role-check guards for the RS gap (code)

The design is in [prereg.md](prereg.md). This folder holds the phase-2 code. It adds no case text and makes no
model call. The frame is the F7.2.5 frame and the G1 guard is the F7.2.18 guard. Both are rebuilt by their own
code, which loads by path, read-only and hash-pinned (see [freeze.json](freeze.json)). The AQ picks come from the
F7.2.5 agent store, which is read-only here.

| File | Content |
|---|---|
| `rb_core.py` | masters and purposes, the role kind by field, rule RB (named-target token bounds, candidate set, outcome), the order rules and the counterfactual inputs, the R1 and R2 flags, the history and clean draws, the arm tables |
| `rb_common.py` | paths, write-once logs, pins, the pinned loader of the F7.2.18 modules (unique names `f7219_lg_*`), the in-memory block of every F7.2.18 and F7.2.5 writer, the listings of both earlier derived folders |
| `rb_frame.py` | RB per case, the R1, R2 and R2F flags, the guard overlay on the unchanged F7.2.5 router (the F7.2.18 overlay), the routing of the arms over the push and twin frames and the clean frame with the pi, kappa and nu flags, the gates G-ROLE, G-R1, G-R2, G-CF, G-KR and G-NC, the G-RP18 comparisons |
| `rb_score.py` | H1 (H1a-H1e), Holm H2-H5 (p = 1 for a line that does not pass), the counterfactual and order rows, the R2 sweep, the clean sweep, kappa* and nu*, the twin and push M3 rows, the confirm units per replicate, the AQ report |
| `run.py`, `launch.sh` | the driver and the claim-and-run launcher (1 thread, no model) |

Notes on the implementation:

- R1 and R2 raise a call through the F7.2.18 G1 overlay: one confirm with the full target shown, no ErrP epoch. The trigger is the union of the flags of the arm.
- An arm differs from its reference arm (DSG1 or DS) only on the slots that its extra flag raises. A counterfactual arm differs from its partner arm only on RS slots (G-CF).
- KR(1) equals K0 on a raised slot (the full target is shown) and KB on every other slot. KR(0) equals KB.
- Every clean-frame cost is a sum over the 5 replicates. The twin cost is a sum over 40 frames (5 replicates, 2 kinds, 4 frames). `report.units` gives both per replicate and per frame, so no ratio mixes the two units.
- The rb_*.py files are not in `own_pins` (the prereg froze only prereg.md, power.py and power.json). run.py logs their hashes, and summary.json holds them under `code`.

Modes (from the repo root, CPU only):

```
OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 \
  .venv/Scripts/python.exe -I experiments/2027-01-05-firewall-role-check/run.py --mode dry
  ... --mode smoke --smoke-tag <new tag>     # q0, two virtual subjects, stub agent
  ... --mode rescore                         # score the saved per-set arrays again; no data read, no agent
bash experiments/2027-01-05-firewall-role-check/launch.sh [ram_gb]   # the real run: claim && run
```

Outputs: `results/summary.json` and `results/run.log` (counts, rates, CIs, hashes; write-once). Case texts,
prompts, per-slot records and the per-set arrays stay in `<bci-data>/derived/2027-01-05-firewall-role-check/`.
Tests on synthetic data: `tests/test_firewall_role_check.py`.
