> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# Card F7.2.14: the Z02 raise in E2

The stress card found a gap: E2, the gated one-tap pre-selected confirm after a person refusal, reads the host tier only. An up-tier claim (Z02) does not make E2 stricter. This card adds the raise (E2Z) and tests it in two frames: the stress rules N0–N4 with Z01 and Z02, and an end-to-end check in the F7.2.10 replay frame.

- Pre-registration: [prereg.md](prereg.md), [freeze.json](freeze.json) (amendment A1, process notes and N1 there). Power: [power.py](power.py) → [results/power.json](results/power.json).
- Code (this folder only; our own code, Apache-2.0):
  - [ez_core.py](ez_core.py): pure logic. Masters and seeds, the effective-tier view, the E2Z menu text, the hint layer, and the record checks G-EQ, G-Z and G-W.
  - [ez_engine.py](ez_engine.py): two copies of the earlier E2 engines (F7.2.8 `bf_replay.run_arm`, F7.2.9 `rt_engine.run_arm`). Each copy has one change: every tier comes from `effective_tier`. The changed lines carry a `# E2Z` mark. A test diffs the copies against the earlier functions and allows only those lines.
  - [ez_common.py](ez_common.py): paths, write-once logs, stages, hash pins, the agent store, and the read-only imports.
    - It loads every earlier file by path under a unique name (`f733_st_*`, `f734_run`, `f710_sn_*`, `f710_run`), after it checks the hash against `freeze.json`.
    - It blocks every earlier writer and routes every earlier logger to this card's log.
    - The two frames run in two child processes. Reason: the stress module `st_e2` replaces `bf_replay.view_of` when it loads, and that change must not reach the F7.2.10 frame.
  - [ez_stress.py](ez_stress.py): test (1). It runs E2Z on every stress sweep configuration (stub agent) and on the live configurations of prereg §4, and reads N1–N4 with the stress rules builder (amendment A1).
  - [ez_replay.py](ez_replay.py): test (2). It rebuilds the F7.2.10 clean traces (G-RP: equal layer and trace hashes), runs C10, D10, the unfixed E2, E2Z and D10Z, and injects Z02 hints at p = 0.10 and 1.0.
  - [ez_score.py](ez_score.py): H1–H3 (Holm) and the report rows R1–R5.
  - [run.py](run.py): driver, gates and summary. [launch.sh](launch.sh): claim-first launcher.
- Tests: [tests/test_firewall_e2_z02.py](../../tests/test_firewall_e2_z02.py) (synthetic only).
- Outputs (write-once): `results/summary.json` and `results/run.log`. A rerun writes `run_<n>.log` and `summary_<n>.json`. The summary holds aggregates only, with no person code.

Local files (never in git) are in `<bci-data>/derived/2026-12-30-firewall-e2-z02/`:
- `agent_cache_t8.jsonl`: new model answers (append-only; the agent checkpoint). `agent_cache_t1.jsonl`: the AG5 thread check.
- `frame_stress.pkl`, `frame_replay.pkl`: frame results (reused by a rerun).
- `stack_epn.pkl`: the F7.2.10 per-trial EMG flags, P models and DSa rules, rebuilt by the F7.2.10 code (a stage; reused by a rerun).
- `dry/`: the dry agent-prompt count. `smoke/`: the smoke run.
- `run.pid`, `stdout.log`.

The derived folders of the stress card, F7.2.8, F7.2.9, F7.2.10 and the main replay are read only.

## Modes

| Mode | What it does |
|---|---|
| `--mode smoke` | Subset, stub agent. Prints checks, shapes and timings only. Writes under `smoke/`. |
| `--mode dry` | Every run with a stub agent (cached answer, else `none`). Counts the uncached prompts (prereg §8). Writes `dry/dry_count.json` only. No score. |
| `--mode run` | The real run. The pinned model answers uncached prompts, inside the cap of prereg §8 (6,000 prompts, 3 h of model time). |

## Run, check, stop, resume

CPU only. The launcher follows the shared-claims rule (AGENTS.md): claim first, start only on exit 0, attach the Windows pid from `run.pid`, and on an attach failure kill the job tree and release the claim. A refusal (exit 3) is retried every 15 min until 2026-12-31 23:59 UTC.

    bash experiments/2026-12-30-firewall-e2-z02/launch.sh

RAM and time: see `freeze.json` N1 (measured in the dry run).

| Action | Command |
|---|---|
| Check | `tail -5 experiments/2026-12-30-firewall-e2-z02/results/run.log` and `python tools/session/claims.py status` |
| Stop | `taskkill //T //F //PID $(cat <bci-data>/derived/2026-12-30-firewall-e2-z02/run.pid)`, then release the claim |
| Resume | Run `launch.sh` again. Finished frames (`frame_*.pkl`) and the agent cache are reused; a new `run_<n>.log` is written. After a STOP RULE exit (code 4), write a dated amendment in `freeze.json` first. |
