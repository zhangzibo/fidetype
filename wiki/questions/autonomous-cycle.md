---
title: Autonomous work cycle (rules)
type: question
tags: [planning, process, orchestration, gpu, safety, internal]
sources: []
updated: 2026-12-05
---

> **Internal working notes for the AI-assisted workflow. Not user documentation.**

# Autonomous work cycle (rules)

**Decision (user, 2026-11-30):** Fidetype runs a continuous work cycle that learns from its own results and critiques its own work. The user makes only the key decisions. Non-safety GPU runs that are pre-registered and pass the critique step may start without asking. The user's condition: "without taking up too much space where it causes my pc to die". So every automatic GPU run needs [resource guards](#resource-guards-for-automatic-gpu-runs).

Tracker item: R-59 (repeating, `in_progress`). Open key decisions: [decision queue](decision-queue.md). Direction: [north star](north-star.md). Work list: [roadmap](roadmap-standard.md), [open gaps](open-gaps.md).

## One round

```
 Sense ──> Pick ──> Do ──> Critique ──> Learn ──> Decide ──┐
   ^                         │ fail                         │
   │                         └──> back to Do, or log a gap   │
   └─────────────────────────────────────────────────────────┘
```

| Step | What the orchestrator does | Inputs and outputs |
|---|---|---|
| 1. Sense | Read the state. | `wiki/progress/tracker.json`, [open gaps](open-gaps.md), the GPU queue (`tools/gpu_queue/queue.json`), CI (`gh run list`), job logs (for example `run.log`), free disk on C: and D:, free RAM. |
| 2. Pick | Rank the unblocked items by north-star value. Then fit them to the free slots and the freeze constraints. | Up to 4 workers on independent tasks. Use one GPU job and preserve its imported files. See the [lean cycle](#lean-cycle-since-2026-12-01). |
| 3. Do | Brief the subagents fully. Start the approved GPU queue job when its turn comes. | Workers prepare code, results and docs. The orchestrator integrates their changes ([rules for parallel agents](#rules-for-parallel-agents)). |
| 4. Critique | An independent reviewer agent checks each result. | See [critique step](#critique-step). A failed critique sends the work back, or logs a new gap. |
| 5. Learn | Run a records pass. Compare the estimated time with the actual time. Tune the ranking. | HANDOFF, tracker, log, roadmap, open gaps. Literature check every week (P15-57). |
| 6. Decide | Put each key decision in the [decision queue](decision-queue.md). Continue the work that does not depend on it. | The user answers when they have time. The cycle never waits idle on one decision. |

During a live continuous-work session, select and start the next unblocked, authorized task after review and records. This follows the November 30 decision and needs no new owner prompt. End a one-round request after its records pass. Honor explicit pause and stop requests when they arrive.

### Critique step
- The reviewer is a separate agent. It gets the code, the data paths and the evidence. It does **not** get the orchestrator's conclusion.
- It checks:
  - each claim against the evidence (numbers, files, commit hashes);
  - adherence to the pre-registration (plan before results, no changed criteria, amendments dated before the run);
  - bugs (logic, leakage between splits, wrong seeds, wrong units).
- **Standing rule for group tests (since 2026-12-01):** a pre-registered plan that tests a group effect (per user, per day, per session) compares the real groups with **random groupings of the same sizes**, not with the pooled null (NP). Reason: the S-T15 and S-T12 "R2 FAIL" findings of `a8613ec` were withdrawn in `d6b93e4` (S-T15: 91 % of random groupings of the same sizes also fail R2; S-T12: p 0.068 against 500 random groupings). Gap 351 = [P13-25](roadmap-standard.md#p13-25-standing-rule-pre-registered-group-tests-compare-against-random-groupings-of-the-same-sizes).
- Result: `pass`, or `fail` with reasons. On `fail`, the work goes back to step 3, or a new open gap records the problem. A result that failed critique is never reported as done.

## Key decisions: the cycle asks the user

| Kind | Examples |
|---|---|
| Publishing | PyPI, npm and crates.io releases; weights; spec tags; public benchmark submissions |
| Money | Any spending (hardware, certificates, cloud) |
| Accounts | Creating accounts, repos, tokens or secrets on the user's account |
| Data deletion | Deleting data (raw or derived) |
| People | Outreach, ethics, partners |
| Direction | Changing the north star or a licence choice |
| Safety GPU runs | Runs that test a safety claim (for example the commit-guard follow-up `p15-cg`, P15-81) |
| Git history | Force-push or history rewrite |

## Automatic work: the cycle reports afterwards
- All CPU work.
- Non-safety GPU runs that are pre-registered **and** passed the critique step **and** run under the resource guards.

The records pass reports each automatic action in HANDOFF and the log.

## Resource guards for automatic GPU runs
**Status (2026-12-01): the guard code is committed** (`666df76`, gap 306 = [P2-34](roadmap-standard.md#p2-34-resource-guards-in-the-gpu-queue-for-automatic-gpu-runs), done for code). Thresholds live in `tools/gpu_queue/queue.json` ("resources"); [tools/gpu_queue/README.md](../../tools/gpu_queue/README.md) documents them. New code takes effect at the next queue tick.

**Before the first automatic GPU run:** each job must declare `output_dir`, `pause_file` and (where it writes checkpoints) `prune` (gap 324 = [P2-38](roadmap-standard.md#p2-38-each-gpu-queue-job-declares-output_dir-pause_file-and-its-prune-settings)). No job does this yet, so the watchdog pause and the pruning act on no job today. E2 is not watched, because the queue did not start it (gap 323 = P2-37). Other open points: no automatic resume after a watchdog pause (325 = P2-39), files that jobs write themselves are not rotated (326 = P2-40), RAM is unreadable on macOS (327 = P2-41), only one output disk per job is checked (328 = P2-42).

Final values (machine on 2026-12-01: RAM total 31.2 GB, about 5.2 GB available while E2 runs, so a start stays blocked until E2 ends; this is intended):

| Guard | Rule (in the code) |
|---|---|
| Free disk, start | Output disk >= **150 GB**; system disk (C:) >= **100 GB**. A failed check blocks the start, logs the reason once and writes a BLOCKED line to `status.log`. |
| Free disk, during the run | Output disk < **75 GB** or C: < **50 GB** on **3 checks in a row**: the watchdog writes the job's pause file once; the job pauses at its next checkpoint. It never kills a process. |
| RAM | Start only with available RAM >= **max(8 GB, 25 %)**. Pause (same rule as above) below **max(4 GB, 12.5 %)**. |
| Checkpoint pruning | Per job, **opt-in**: keep the newest **3** plus marked / selected files and young files; only regular files that match the declared pattern in the output folder; **dry run by default**. |
| GPU jobs | **1** GPU job at a time, at **Normal** priority. |
| Logs | `actions.log`, `status.log` and job logs rotate at **100 MB**, **5** files kept. |
| Crash or lost run | A killed job (no clean exit code, also after a PC restart) restarts **once** from its checkpoint. A second failure stops the queue and reports. |

Why C: also: Windows needs free space on C: for the page file and crash dumps (gap 295 = P2-32).

## Rules for parallel agents
- Each agent works in its own scratch subfolder.
- Each worker leaves its changes unstaged and reports the exact file list. It never stages, commits or pushes. A single CLI agent that works alone is its own publisher.
- **The orchestrator is the sole Git publisher.** Workers leave changes unstaged. The orchestrator commits the reported files with the commit helper (below), one commit at a time. The helper uses a fresh private index (`GIT_INDEX_FILE`) for each commit and never leaves files staged. Previously, shared staging mixed files in `a375ed0`, and two simultaneous pushes to `main` caused a ref-lock rejection. See [P2-36](roadmap-standard.md#p2-36-process-each-parallel-agent-commits-through-a-private-git-index).
- **Build the private index immediately before the commit** (rule since 2026-12-01): `git pull`; set `GIT_INDEX_FILE` to a fresh temp path; `git read-tree HEAD`; `git add <only your files>`; check `git diff --cached --stat HEAD` for unintended deletions or foreign paths; commit; delete the temp index. Reason: commit `65fb6ab` was made from a private index built before `c2750e0` landed, so it deleted the `fidetype.signal` package (restored in `1effcec`). The publisher's helper `node tools/session/commit.js -F <message-file> -- <paths>` does these steps. It refuses a deletion, a path that is not in the list, and a new file that only a listed folder covers. It moves the branch with a compare-and-swap, so a stale index cannot revert a commit that landed meanwhile. If it stops with exit 3 or 4, follow the recovery table in [AGENTS.md](../../AGENTS.md#repo-and-git) (gap 335 = [P2-49](roadmap-standard.md#p2-49-commit-helper-fresh-private-index-right-before-the-commit-and-a-deletion-check)).
- **Shared files** (docs index, glossary, README tables): stage only your own lines. Commit `c2750e0` carried another agent's docs-index line (gap 336 = P2-50).
- Only the records agent edits HANDOFF, the tracker, the log, the roadmap and the open-gap list.
- CPU-only agents set `HIP_VISIBLE_DEVICES=-1` and `CUDA_VISIBLE_DEVICES=-1`.
- Agents never run `uv run` or `uv sync`. Both can rewrite the shared `.venv` (on 2026-12-01 an agent ran `uv run` and broke the editable install for a short time; it restored it). Run Python with `.venv\Scripts\python.exe -I`.

## Lean cycle (since 2026-12-01)
**Decision (user, 2026-12-01):** the cycle uses fewer tokens, because of the usage limit.

| Rule | What it means |
|---|---|
| Up to 4 parallel agents | Owner update, 2026-12-05. Give workers disjoint paths. Stagger heavy CPU tests to fit available CPU and RAM. Keep one GPU job at most. |
| Short briefs | A brief names the goal, the files, the constraints and the report format. No copied background that the agent can read itself. |
| Background CI | Verify the roadmap outcome with focused checks. Let CI run the full suites after the push and take the next unblocked item. Spend more time on a failure when it affects the result or a registered gate. |
| No reviewer for docs-only work | The [critique step](#critique-step) is skipped for a change that touches only docs or wiki text. Code, data and safety work keep the reviewer. |
| Batched records | One handoff and log pass can cover several finished tasks. Update task progress after each addition or verified completion. |
| Long heartbeats | The orchestrator checks running jobs and agents at long intervals, not in short polling loops. |
| Roadmap artifact refresh | Rebuild the progress dashboard after each tracker update. Show overall progress and work added or finished in the last 24 hours. |

## Limits
- After a session exits, a human or a separately configured schedule starts a new session. Cloud agents cannot reach the local GPU or data.
- Usage limits pause the cycle. They stopped all agents twice so far: 2026-11-30 22:50 and 2026-12-01 03:50 (resets at 08:50). Plan agent work so that a stop loses little: commit in small steps, and keep long jobs detached. The next session resumes from HANDOFF (`node tools/session/start.js`).
- Long jobs run as detached processes with checkpoints, so a pause loses at most minutes of work.

## Related pages
- [Decision queue](decision-queue.md)
- [North star](north-star.md)
- [Roadmap](roadmap-standard.md)
- [Open gaps](open-gaps.md)
