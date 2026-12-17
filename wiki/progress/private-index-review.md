---
title: Private Git index review
type: overview
tags: [git, workflow]
sources: [roadmap-standard, autonomous-cycle]
updated: 2026-12-16
---

# Private Git index review

**2026-12-16. The concurrent Codex and Claude main sessions supplied the missing run for [P2-36](../questions/roadmap-standard.md#p2-36-process-each-parallel-agent-commits-through-a-private-git-index).** Each session's orchestrator published its own work. The [sole-publisher rule](../../AGENTS.md#if-your-cli-supports-subagents-orchestrator-mode) still applies to workers in each session.

## December 16 evidence

The table covers the full first-parent interval on `main`, including the two intermediate commits. Times are Git committer times on December 16, UTC−08:00. The tool labels come from the co-author trailers.

| Commit | Parent | Time | Tool | Changed paths | Scope |
|---|---|---|---|---:|---|
| `5c2f534b` | `847bdfe3` | 18:52:24 | Codex | 3 | Per-user certification limits |
| `b201b7f6` | `5c2f534b` | 18:52:31 | Codex | 3 | Bootstrap sensitivity |
| `e1766edf` | `b201b7f6` | 18:52:32 | Claude | 9 | Owner decisions, preprint rule and records |
| `dc8364a3` | `e1766edf` | 18:52:37 | Codex | 2 | Plan A drift and checkpoint notes |
| `127d6160` | `dc8364a3` | 18:52:55 | Codex | 4 | Day layer and GRU registration notes |
| `7fdf5c55` | `127d6160` | 18:53:49 | Codex | 2 | Useful coverage audit |
| `353c1ad7` | `7fdf5c55` | 18:58:58 | Codex | 1 | EMG transfer plan |
| `6daa9ecc` | `353c1ad7` | 18:59:01 | Claude | 7 | Preprint handwriting adapter and harness |

Each commit has one parent. Parent-to-child diffs contain only additions and modifications. Of 28 distinct paths, none appears under both tools. Claude revisited three of its own preprint files. Each change of publisher preserved the preceding publisher's files. The one-second and three-second gaps show the publication order. Git timestamps alone cannot establish simultaneous process execution or a reference-update retry.

All eight local `main` reflog entries began with `commit (fidetype helper):`. The [helper](../../tools/session/commit.js) was unchanged throughout (blob `bbf6731514f3`). It builds each tree with a temporary `GIT_INDEX_FILE` and emits that marker on the parent-checked `update-ref`. Reflogs are local and can expire. The marker records the helper path on this checkout. Git commit objects retain the chain, trailers and trees.

Recheck with `git log --reverse --first-parent --format="%h %p %cI %s" --name-status --no-renames 847bdfe3..6daa9ecc`. Compare the paths by tool after checking the co-author labels locally. Use `git reflog show main --format="%h %gs"` for the marker and `git rev-parse 847bdfe3:tools/session/commit.js` for the helper blob.

**Brief audit.** Both [checked-in briefs](../../tools/session/briefs/offer-holdout.json) now name the private-index helper and reserve it for the orchestrator. The [brief instructions](../../tools/session/followups.md#reserve-and-arm) require the same handoff for stdin. The [dispatcher](../../tools/session/followup.py) already prohibits Git writes for both input routes. The [cycle rules](../questions/autonomous-cycle.md#rules-for-parallel-agents) and agent handbook assign the helper to the publisher. A read-only worker returns a receipt.

## December 12 review

At that review, the original criterion still lacked a recorded successful run with two parallel committing agents.

- **Worker briefs.** The dispatcher wraps both checked-in assignments and stdin briefs with the same instructions forbidding Git writes and requiring unstaged handoff. Neither checked-in assignment directs the worker to publish. No brief correction was needed. [Dispatcher](../../tools/session/followup.py) · [Assignments](../../tools/session/briefs/offer-holdout.json)
- **Publisher evidence.** Commits `ca754f44` and `ce9c72a9` provide the scoped helper. It creates a fresh private index from the expected parent, checks the selected paths and deletions, and retries from a fresh parent if the branch moves. The P2-49 record reports two passed cold reviews and 31 passed tests. The race fixture inserts an ordinary Git commit before the reference update and checks that the helper preserves it on retry. [Helper](../../tools/session/commit.js) · [Race fixture](../../tools/session/test-commit.js) · [Recorded results](../questions/roadmap-standard.md#p2-49-commit-helper-fresh-private-index-right-before-the-commit-and-a-deletion-check)
- **Residual gap.** The recorded incidents include mixed changes in `a375ed0`, a stale-index deletion in `65fb6ab` restored by `1effcec`, and a foreign docs-index line in `c2750e0`. The reviewed records contain no successful two-agent private-index run. Reproducing that literal criterion would conflict with sole publication. Closure needs qualifying historical evidence or an explicit revision of the acceptance criterion to cover parallel workers handing disjoint changes to one publisher. This review used existing evidence only. [Gap 322 and original incidents](../questions/open-gaps.md) · [Cycle rules](../questions/autonomous-cycle.md#rules-for-parallel-agents)
