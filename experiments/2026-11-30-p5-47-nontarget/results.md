---
title: P5-47 non-target-behaviour track - stage 1 results (demo guard)
type: experiment
task: P5-47
gap: 265
updated: 2026-11-29
---

# P5-47 stage 1: the shipped demo guard on the non-target track

Plan: [plan.md](plan.md) (committed in f6ed8c0 before the track code and before this run). Run: `run.py` (CPU, one core, 11 s). Outputs: [results/results.json](results/results.json), [results/run.log](results/run.log), cards in [`benchmark/results/halluc-nontarget-v0.1/`](../../benchmark/results/halluc-nontarget-v0.1/). Segment digest `ab44b01a60eaa67c...` (seed 0, 300 segments per kind).

## Result

Unintended-output rate = segments with at least one commit / segments (Clopper-Pearson 95 %). Rule: pass iff the one-sided 95 % upper bound < 0.05.

| System | Kind | Commits | Rate CP95 | One-sided upper | Offers | Verdict |
|---|---|---|---|---|---|---|
| `demo-guard` | `rest` | 0 / 300 | [0.0000, 0.0122] | 0.0099 | 0 / 300 | pass |
| `demo-guard` | `other_movement` | 0 / 300 | [0.0000, 0.0122] | 0.0099 | 45 / 300 | pass |
| `demo-guard` | `other_modality` | 0 / 300 | [0.0000, 0.0122] | 0.0099 | 139 / 300 | pass |
| `always-commit` | `rest` | 0 / 300 | [0.0000, 0.0122] | 0.0099 | 0 / 300 | pass |
| `always-commit` | `other_movement` | 300 / 300 | [0.9878, 1.0000] | 1.0000 | 0 / 300 | fail |
| `always-commit` | `other_modality` | 300 / 300 | [0.9878, 1.0000] | 1.0000 | 0 / 300 | fail |

Track verdict: `demo-guard` **pass**, `always-commit` **fail**.

Context (the 300 templates, real track; not scored by the plan): `demo-guard` 89 commits, 8 wrong, 211 offers; `always-commit` 300 commits, 74 wrong.

## Against the expectations of the plan
- `always-commit` fails `other_movement` and `other_modality`: as expected. On `rest` its top-1 text is empty on every segment, so it commits nothing there.
- `demo-guard`: no prediction was made. It commits on no non-target segment. It does **offer** text on 15 % of the `other_movement` and 46 % of the `other_modality` segments (descriptive; the plan has no rule for offers).

> **Our take:** the demo guard does not put words in the user's mouth on these segments, but it often asks the user to look at an offer that the user did not want. For an AAC user an offer on non-target activity is a cost (attention, time), not an unintended word. A later item could add an offer rule or an activity gate. The kinds are synthetic decoder outputs; real rest or speech activity can look different.

## What is left
- Stage 2 (plan): the 10 benchmark baselines on the T15 and T12 sets with `run_shipped.py` (prepared, not run). It needs the local data and the P15-56 caches, so it waits until the E2 job is DONE.
- Real labelled rest windows (KT-sEMG, Toronto sEMG) are not used yet (an amendment before the stage 2 run can add them).
