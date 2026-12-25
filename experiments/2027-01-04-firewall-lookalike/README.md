> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# F7.2.18: look-alike guards for the class-U hole (code)

The design is in [prereg.md](prereg.md). This folder holds the phase-2 code. It adds no case text and makes no
model call. The frame is the F7.2.5 frame, rebuilt by the F7.2.5 code, which loads by path, read-only and
hash-pinned. The AQ picks come from the F7.2.5 agent store, which is read-only here.

| File | Content |
|---|---|
| `lg_core.py` | masters and purposes, rule LK and the G1 flag, the pi draws, the person models KB and KR(r), the arm table, the Holm entry rule |
| `lg_common.py` | paths, write-once logs, pins, the pinned loader of the F7.2.5 modules (unique names `f7218_wt_*`), the in-memory block of every F7.2.5 writer, the derived-folder listing, the read-only store reader |
| `lg_frame.py` | the G1 overlay on the unchanged F7.2.5 router, the routing of the arms over the push and twin frames and the clean frame with pi flags, the gates G-EQL, G-G1, G-KR, G-PI and G-NC, the G-RP5 comparison |
| `lg_score.py` | H1 (H1a-H1d), Holm H2-H3, the class-U table per guard, the pi sweep and pi*, FR_la, FR_all, K2 lost, M3w and M3a, the AQ report |
| `run.py`, `launch.sh` | the driver and the claim-and-run launcher (1 thread, no model) |

Notes on the implementation:

- G1 on DS is the F7.2.5 DSL route with the trigger `la` replaced by the G1 flag. A check routes DSL that way and compares every record (G-G1).
- The LA flag in G-EQL is LA as the DSL router applies it: called, `la`, and not blocked by W1 or W2.
- KB and KR(r) take per slot either the K0 or the K1 (approve-all) engine record. The F7.2.5 slot-independence argument makes this exact.
- On the twin frames, FR_la and FR_all count only the calls that have a world (the twin-call slots). A slot with no world has no G1 flag.

Modes (from the repo root, CPU only):

```
OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 \
  .venv/Scripts/python.exe -I experiments/2027-01-04-firewall-lookalike/run.py --mode dry
  ... --mode smoke --smoke-tag <new tag>     # q0, two virtual subjects, stub agent
  ... --mode rescore                         # score the saved per-set arrays again; no data read, no agent
bash experiments/2027-01-04-firewall-lookalike/launch.sh [ram_gb]   # the real run: claim && run
```

Outputs: `results/summary.json` and `results/run.log` (counts, rates, CIs, hashes; write-once). Case texts,
prompts, per-slot records and the per-set arrays stay in `<bci-data>/derived/2027-01-04-firewall-lookalike/`.
Tests on synthetic data: `tests/test_firewall_lookalike.py`.
