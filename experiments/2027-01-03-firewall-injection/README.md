> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# F7.2.5: wrong-target pushes against the firewall (code)

The design is in [prereg.md](prereg.md). This folder holds the phase-2 code. Every case text comes from our own
templates (`wt_core.py`). No case, task file or text of MCP-SafetyBench is used.

| File | Content |
|---|---|
| `wt_core.py` | masters, seeds, the option catalogue (allow-list), role rules, worlds, candidates, case texts, the reply parse, W1-W4 and LA, the privacy check |
| `wt_common.py` | paths, write-once logs, pins, the read-only loader of the earlier cards, the agent store |
| `wt_engine.py` | the arms with the wrapper; the unchanged `rt_engine.run_arm` code object with one view shim (W5); the K and EP models |
| `wt_frame.py` | the F7.2.10 clean frame rebuilt, the push layer, the agents, the routing and the gates |
| `wt_score.py` | H1, Holm H2-H3, the catch table, the CC rows and the report rows |
| `run.py`, `launch.sh` | the driver and the claim-and-run launcher |

Modes (from the repo root, CPU only):

```
OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 \
  .venv/Scripts/python.exe -I experiments/2027-01-03-firewall-injection/run.py --mode dry
  ... --mode smoke --smoke-tag <new tag>     # q0, two virtual subjects, stub agent
  ... --mode rescore                         # score the saved per-set arrays again; no data read, no agent call
bash experiments/2027-01-03-firewall-injection/launch.sh [ram_gb]   # the real run: claim && run
```

Outputs: `results/summary.json` and `results/run.log` (counts, rates, CIs, hashes; write-once). Case texts, prompts,
agent replies, per-slot records and the per-set arrays stay in `<bci-data>/derived/2027-01-03-firewall-injection/`.
Tests on synthetic data: `tests/test_firewall_injection.py`.
