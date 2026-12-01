---
title: Autonomous work cycle (rules)
type: question
tags: [planning, process, orchestration, gpu, safety, internal]
sources: []
updated: 2026-11-30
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
| 2. Pick | Rank the unblocked items by north-star value. Then fit them to the free slots and the freeze constraints. | Limits: at most 4 subagents at the same time; 1 GPU job; no change to a module that a running GPU job imports (now: E2, gap 209 = P15-49). |
| 3. Do | Brief the subagents fully. Start the approved GPU queue job when its turn comes. | Code, results, docs. Each agent commits only its own files ([rules for parallel agents](#rules-for-parallel-agents)). |
| 4. Critique | An independent reviewer agent checks each result. | See [critique step](#critique-step). A failed critique sends the work back, or logs a new gap. |
| 5. Learn | Run a records pass. Compare the estimated time with the actual time. Tune the ranking. | HANDOFF, tracker, log, roadmap, open gaps. Literature check every week (P15-57). |
| 6. Decide | Put each key decision in the [decision queue](decision-queue.md). Continue the work that does not depend on it. | The user answers when they have time. The cycle never waits idle on one decision. |

### Critique step
- The reviewer is a separate agent. It gets the code, the data paths and the evidence. It does **not** get the orchestrator's conclusion.
- It checks:
  - each claim against the evidence (numbers, files, commit hashes);
  - adherence to the pre-registration (plan before results, no changed criteria, amendments dated before the run);
  - bugs (logic, leakage between splits, wrong seeds, wrong units).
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
**Status: the guard code is not committed yet.** Open gap 306 = [P2-34](roadmap-standard.md#p2-34-resource-guards-in-the-gpu-queue-for-automatic-gpu-runs) builds it into `tools/gpu_queue` (a code agent started it on 2026-11-30; its draft uses 100 / 50 GB for the system disk and RAM floors of max(8 GB, 25 %) / max(4 GB, 12.5 %)). No automatic GPU run starts before P2-34 is done. The orchestrator sets the final values.

Proposed values (machine on 2026-11-30: C: 1,064 GB free, D: 961 GB free, 32 GB RAM):

| Guard | Rule (proposed) |
|---|---|
| Free disk, start | Do not start a run below **150 GB** free on C: or on the target disk. |
| Free disk, during the run | Below **75 GB** free on C: or the target disk, stop cleanly at the next checkpoint and report. |
| Checkpoint pruning | Keep only the **last 3** checkpoints plus the selected (best) one. |
| RAM headroom | Do not start below **8 GB** available RAM. Stop cleanly at the next checkpoint below **4 GB** available. |
| GPU jobs | **1** GPU job at a time, at **Normal** priority. |
| Logs | Rotate each log at **100 MB**, keep **5** files. |
| Crash or lost run | Restart automatically **at most once**. After a second failure, stop and write a report. |

Why C: also: Windows needs free space on C: for the page file and crash dumps (gap 295 = P2-32).

## Rules for parallel agents
- Each agent works in its own scratch subfolder.
- Each agent stages and commits only its own files, by explicit path. It never leaves files staged.
- **Each agent commits through a private git index** (`GIT_INDEX_FILE`), so two agents cannot mix their staged files. Reason: commit `a375ed0` (trust core) also contains the spec-docs work of another agent, because both agents staged in the shared index. A helper and the briefs are open gap 322 = [P2-36](roadmap-standard.md#p2-36-process-each-parallel-agent-commits-through-a-private-git-index).
- Only the records agent edits HANDOFF, the tracker, the log, the roadmap and the open-gap list.
- CPU-only agents set `HIP_VISIBLE_DEVICES=-1` and `CUDA_VISIBLE_DEVICES=-1`.

## Limits
- The cycle runs only while a Claude Code session is open on this PC. Cloud agents cannot reach the GPU or the local data.
- Usage limits pause the cycle. The next session resumes from HANDOFF (`node tools/session/start.js`).
- Long jobs run as detached processes with checkpoints, so a pause loses at most minutes of work.

## Related pages
- [Decision queue](decision-queue.md)
- [North star](north-star.md)
- [Roadmap](roadmap-standard.md)
- [Open gaps](open-gaps.md)
