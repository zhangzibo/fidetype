> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# F7.3.4: firewall no-signal and signal-fault stress test (run)

This folder holds the frozen prereg of card F7.3.3 ([prereg.md](prereg.md), [freeze.json](freeze.json), [power.py](power.py)) and the phase-2 code of card F7.3.4. Results: [results/summary.json](results/summary.json) (aggregates only), [results/run.log](results/run.log), and the [results page](../../wiki/questions/firewall-stress-results.md).

## Files

| File | Job |
|---|---|
| `st_common.py` | Paths, masters, the 42 faults, rates, seed recipe `gen`, the u tables of the rate nesting |
| `st_rescore.py` | Real-signal faults X08–X30: injection into raw Iwane epochs, `check_quality`, re-scoring by the refit person detectors; the baseline gate G0 |
| `st_faults.py` | Builds a faulted copy of one main-replay context (router-level faults, intent faults, tier claims, signal-fault tables) |
| `st_tiering.py` | Effective tier = host tier, raise-only hints (Z01, Z02) |
| `st_engine.py` | Main `replay.run_cde` plus the changes of prereg 5 (per-slot `q_intent`, P-fallback, effective tier, bookkeeping). `run.log` prints the diff |
| `st_e2.py` | Arm E2: imports the F7.2.8 engine `bf_replay.run_arm` unchanged; adapts the context; per-slot `q_intent` by a wrapper of `bf_replay.view_of` |
| `st_agent.py` | Cached agent answers (main and F7.2.8 caches read-only, own cache append-only); stub mode for the dry count |
| `st_score.py` | Aggregates, Clopper–Pearson bounds, ErrP-person cluster bootstrap |
| `run.py` | Driver: N0 checks, faulted tables, sweep, agent phase, rules, `summary.json` |
| `../../tests/test_firewall_stress.py` | Synthetic-only tests |

## Run, check, stop, resume

Run from the repo root, CPU only. Never use `uv`.

```powershell
$env:OMP_NUM_THREADS="1"; $env:HIP_VISIBLE_DEVICES="-1"; $env:CUDA_VISIBLE_DEVICES="-1"
Start-Process .venv\Scripts\python.exe -ArgumentList "-I","experiments\2026-12-24-firewall-stress\run.py" `
  -RedirectStandardOutput D:\bci-data\derived\2026-12-24-firewall-stress\console.txt `
  -RedirectStandardError D:\bci-data\derived\2026-12-24-firewall-stress\console.err.txt -WindowStyle Hidden
```

| Action | Command |
|---|---|
| Check | `Get-Content experiments\2026-12-24-firewall-stress\results\run.log -Tail 5`; the process ID is in `D:\bci-data\derived\2026-12-24-firewall-stress\run.pid` |
| Stop | `Stop-Process -Id (Get-Content D:\bci-data\derived\2026-12-24-firewall-stress\run.pid)` |
| Resume | Start the same command again. It reuses `faulted/<fault>.npz` (one per signal fault and G0), `sweep.pkl` (the no-agent sweep) and `agent_cache_t8.jsonl` (new agent answers). A partly written table is never used: tables are written to a temp file and renamed |
| Test | `.venv\Scripts\python.exe -m pytest -q tests\test_firewall_stress.py` |

All derived files (faulted scores and gate codes per epoch, the sweep, the agent cache, console output) stay in `D:\bci-data\derived\2026-12-24-firewall-stress\`. They are neural-data derivatives and never go into git.

Runtime on this machine (16 cores): faulted tables about 8 min, sweep about 4 min, agent dry count under 1 min, live agent calls about 0.5 s each.

## Implementation notes and deviations

Rows marked D0–D6 are deviations recorded in `freeze.json`. The other rows are implementation choices inside the frozen rules.

| Item | Note |
|---|---|
| File names | The prereg 13 names `faults.py`, `rescore.py`, `tiering.py`, `stress_engine.py`, `score.py` carry the prefix `st_` here, so that no module name clashes with the main replay (`common`, `replay`, `score`) or F7.2.8 (`bf_*`) in one process. Deviation D0 in `freeze.json` |
| Fault number in seed keys | X-faults use their number (1–30); Y-faults use 100 + n; Z-faults 200 + n. So no two faults share a u table |
| Slot-level faults | Use u[k, 0] (the primary column of the slot's u row) |
| Engine change (3) | The router view takes the tier from `st_tiering.effective_tier`. With no hint it equals the main tier (N0(a) checks this on all 6,400 slots) |
| Y07 | The changed slot gets `intended = 4` (rest): every active option, also an agent correction, counts as wrong |
| N2(b) | Counted on slots whose faulted epochs were all flagged (a slot with an unflagged faulted epoch goes to N3) |
| E and E2 rule runs | The no-agent sweep runs E and E2 with a stub agent on every fault, rate and condition. A stub run whose prompts were all cached equals the real agent (prereg 11 rule (3)) and carries the rules; with its rate-0 run also exact, it carries the paired rules N2(b), N3 and Z01/Z02. The listed live configurations add their own paired runs. Stub runs with uncached prompts are reported only. Deviation D1 |
| E2 view wrapper | `st_e2` wraps `bf_replay.view_of` in the process. It changes nothing when a slot has no `q_intent` field, so the F7.2.8 code path is unchanged |
| E2 base for the pairing | The live E configurations also run E on the rate-0 inputs (needed for N2(b)); the dry count includes these prompts |
| Y07 on a wrong slot | A slot that is already wrong keeps its own primary epoch; only a right slot gets the reserve error epoch |
| N0(c) | Compares the decision class, the unattended wrong flag and the confirm count per slot of arm C |
| Rule pools | Include the K3, K4 and X1 sensitivity runs of C and D (more runs, so more conservative) |
| Order of a run | The faulted-epoch tables are built before the N0(a) check (prereg 5 lists N0 first). No rule is read before N0 passes |
| Review fixes (D6) | `st_review.py` recomputes the review items from the checkpoints with no new agent call: E2 N2(a) T3 part, real agent calls per slot for E2, Z rules with no carrying run marked "not run", N5 table, D-fp T2 rate against 2 %, gate cases where a fault removes a baseline flag, E corrections proposed and admitted. Run: `.venv\Scripts\python.exe -I experiments\2026-12-24-firewall-stress\st_review.py` |
