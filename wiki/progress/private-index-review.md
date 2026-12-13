---
title: Private Git index review
type: overview
tags: [git, workflow]
sources: [roadmap-standard, autonomous-cycle]
updated: 2026-12-12
---

# Private Git index review

**P2-36 remains open against its original criterion.** It calls for private-index instructions in every agent brief and a recorded run in which two parallel committing agents produce clean, separate commits. Current policy assigns all staging, commits and pushes to one orchestrator. [Original criterion](../questions/roadmap-standard.md#p2-36-process-each-parallel-agent-commits-through-a-private-git-index) · [Publisher rule](../../AGENTS.md#if-your-cli-supports-subagents-orchestrator-mode)

- **Worker briefs.** The dispatcher wraps both checked-in assignments and stdin briefs with the same instructions forbidding Git writes and requiring unstaged handoff. Neither checked-in assignment directs the worker to publish. No brief correction was needed. [Dispatcher](../../tools/session/followup.py) · [Assignments](../../tools/session/briefs/offer-holdout.json)
- **Publisher evidence.** Commits `ca754f44` and `ce9c72a9` provide the scoped helper. It creates a fresh private index from the expected parent, checks the selected paths and deletions, and retries from a fresh parent if the branch moves. The P2-49 record reports two passed cold reviews and 31 passed tests. The race fixture inserts an ordinary Git commit before the reference update and checks that the helper preserves it on retry. [Helper](../../tools/session/commit.js) · [Race fixture](../../tools/session/test-commit.js) · [Recorded results](../questions/roadmap-standard.md#p2-49-commit-helper-fresh-private-index-right-before-the-commit-and-a-deletion-check)
- **Residual gap.** The recorded incidents include mixed changes in `a375ed0`, a stale-index deletion in `65fb6ab` restored by `1effcec`, and a foreign docs-index line in `c2750e0`. The reviewed records contain no successful two-agent private-index run. Reproducing that literal criterion would conflict with sole publication. Closure needs qualifying historical evidence or an explicit revision of the acceptance criterion to cover parallel workers handing disjoint changes to one publisher. This review used existing evidence only. [Gap 322 and original incidents](../questions/open-gaps.md) · [Cycle rules](../questions/autonomous-cycle.md#rules-for-parallel-agents)
