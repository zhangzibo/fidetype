> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Cards F2.2.2 + F2.2.3: epoch sampler of the replay harness (Iwane 2023)

The sampler gives each proposed call of the [replay harness](../../wiki/questions/firewall-replay-harness.md) one ErrP epoch: a wrong call gets an error epoch, a right call gets a correct epoch, without replacement within a virtual subject, plus two reserve epochs per slot. It built 10 frozen traces (replicates r0–r4 × conditions clean and drift), each with 16 virtual subjects × 40 slots. **All 13 generated checks (G0–G12) pass.** Epoch counts match the [entity page](../../wiki/entities/iwane-2023-errp-multisession.md). The detector scores equal the parent G1.1.10 output (max |Δp| 0 on S2, 2.2e-16 on S3; mean per-person AUC S2 0.8978, S3 0.9202).

Public data, CC BY 4.0. No weights are saved. Traces and scores stay in `<bci-data>/derived/2026-12-23-firewall-replay-pairing/`.

- Pre-registration: [prereg.md](prereg.md) ([freeze.json](freeze.json)); label counts before the freeze: [label_counts.py](label_counts.py)
- Sampler: [sampler.py](sampler.py) (draw part numpy only; scoring step uses the existing `ErrPDetector`); tests: [test_firewall_replay_sampler.py](../../tests/test_firewall_replay_sampler.py) (synthetic labels only)
- Output: [results/summary.json](results/summary.json) (counts, hashes, check flags), [results/run.log](results/run.log)

| Condition | Calibration pool (all 16) | Test pool (all 16) | Drawn per trace |
|---|---|---|---|
| clean (S2 half A / half B, 5 + 5 runs) | 3,200 trials per replicate | 3,200 trials per replicate | 64 error + 576 correct primary; 640 + 640 reserve |
| drift (S2 / S3 ≥ 20°) | 6,400 (1,915 errors) | 5,816 (1,392 errors) | same |

Notes:
- The truth key is a **stand-in** (4 of 40 slots wrong, prereg 4.3). When the EMG decoder exists, the same rule rebuilds the trace; the new trace gets a new hash.
- Reserve order (prereg 4.4 step 4): after the primary draws, the leftover error rows and the leftover correct rows are each sorted by cache row (canonical order) before the `reserve` permutation.
- The sampler builds and checks all 10 traces in memory. It writes the trace files and `manifest.json` only if every build succeeds and every check passes. An empty pool (G9 or a build) writes a `summary.json` with `stopped: true` and the failing replicate and condition, and no trace.
- `manifest.json` and `summary.json` also hold the SHA-256 of the parent epoch cache and of `scores.npz`.
- The cross-person condition is defined in the prereg but not built. It needs the F5.4.3 pooled-detector scores.
- The run went twice. The initial run failed only G12, because the privacy check rejected three of its own count keys (`reserve_error`, `reserve_correct`; a name clash with ref fields). The keys were renamed to `*_n`. The second run wrote byte-identical traces (same 10 SHA-256) and passed all checks. After the independent review (all 10 traces rebuilt from the prereg alone, byte-identical), the build-and-write step, the stop paths and the checks were hardened (half-A rule coded again inside the G5 check). The third run wrote the same 10 trace SHA-256 again. `sampler_py_sha256` in summary.json (`058d1d38…54f8c3`) is the hash of the final file.

Run from the repo root:

    OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 \
        .venv/Scripts/python.exe -I experiments/2026-12-23-firewall-replay-pairing/sampler.py
