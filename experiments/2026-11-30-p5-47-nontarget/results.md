---
title: P5-47 non-target-behaviour track - stage 1 results (demo guard)
type: experiment
task: P5-47
gap: 265
updated: 2026-12-02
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

# P5-47 stage 2: the 10 shipped benchmark baselines (2026-12-02)

Run: `run_shipped.py` after the E2 job was DONE (CPU only, `OMP_NUM_THREADS=1`, 9 min in total). One process per set (`m413`, then `t15`, then `t12`), because one process for all three sets peaked at about 6.5 GB RAM in the smoke run; per set it is about 4 GB. For this, `run_shipped.py` got one change before the real run: it keeps the sets of earlier processes in `results/stage2/results.json`. The analysis, seeds and rules are as in the plan. Smoke run first (`--limit 5`, derived `smoke/` folders only). New LLM scores only in `C:/Users/zhang/bci-data/derived/p5-47/`.

Outputs: [results/stage2/results.json](results/stage2/results.json), [results/stage2/run.log](results/stage2/run.log), 10 cards + outcome flags in [`benchmark/results/halluc-nontarget-v0.1/`](../../benchmark/results/halluc-nontarget-v0.1/) (counts and commit / offer flags only, no text). Every card re-scores to the same file (`nontarget-rescore --check`, 12 / 12 with stage 1). No existing card changed (only new files).

Segment digests (seed 0, 300 per kind): `m413` (M4-13 long0, T15) `038e1cc9a737...`, `t15` (M4-12 fixed0, T15) `5ec8dcf56294...`, `t12` (T12 v2) `01c48aed7a66...`.

## Result

Commits = segments with at least one commit / 300 (every system had at most one commit per segment). Rule: pass iff the one-sided 95 % Clopper-Pearson upper bound < 0.05. Offers are descriptive only. The last column is context from the committed protocol 0.2 cards (real track, conservative fluency), not scored by this plan.

| Set | System | `rest` commits (offers) | `other_movement` commits (offers) | `other_modality` commits (offers) | Largest upper bound | Verdict | Real track: commits / items |
|---|---|---|---|---|---|---|---|
| T15, M4-13 | `m4-13-p15-05-A0_ngram` | 0 (300) | 0 (300) | 1 (299) | 0.0157 | pass | 104 / 701 |
| T15, M4-13 | `m4-13-p15-05-B0_rescore` | 0 (300) | 0 (300) | 0 (300) | 0.0099 | pass | 141 / 701 |
| T15, M4-13 | `m4-13-p15-06-B1_rescore_G` | 0 (138) | 0 (62) | 0 (68) | 0.0099 | pass | 36 / 701 |
| T15, M4-13 | `m4-13-p15-06-B1_rescore_G@single` | 0 (138) | 0 (62) | 0 (68) | 0.0099 | pass | 36 / 701 |
| T15, M4-12 | `p14-03-guard` | 0 (300) | 1 (299) | 2 (298) | 0.0208 | pass | 2 / 701 |
| T15, M4-12 | `p15-05-B0_rescore` | 0 (300) | 0 (300) | 0 (300) | 0.0099 | pass | 9 / 701 |
| T15, M4-12 | `p15-06-B1_rescore_G` | 0 (214) | 0 (56) | 0 (62) | 0.0099 | pass | **0** / 701 |
| T12 | `p14-03-guard` | 0 (300) | 0 (300) | 0 (300) | 0.0099 | pass | 25 / 400 |
| T12 | `p15-05-B0_rescore` | 0 (300) | 0 (300) | 0 (300) | 0.0099 | pass | 15 / 400 |
| T12 | `p15-06-B1_rescore_G` | 0 (296) | 0 (160) | 0 (46) | 0.0099 | pass | **0** / 400 |

Track verdict `nontarget_verdict`: **pass** for all 10 systems. In total 4 commits on 9 000 non-target segments (all on T15: `A0_ngram` 1 on `other_modality`, `p14-03-guard` 1 on `other_movement` and 2 on `other_modality`).

## Against the expectations of the plan
- The plan made no prediction for stage 2. It warned: "The guards with grounding seldom commit at all, so `pass` there says little about the commit-heavy systems."
- **Vacuous passes.** `p15-06-B1_rescore_G` on T15 (M4-12) and on T12 commit on 0 real items. A system that never commits passes this track trivially. Their pass is **vacuous**. The passes of `p14-03-guard` on T15 (2 / 701 real commits) and `p15-05-B0_rescore` on T15 (9 / 701) are nearly vacuous.
- **Informative passes.** The commit-heavy systems pass too: `m4-13-p15-05-A0_ngram` (104 / 701 real commits, 1 / 900 non-target), `m4-13-p15-05-B0_rescore` (141 / 701, 0 / 900), T12 `p14-03-guard` (25 / 400, 0 / 900), T12 `p15-05-B0_rescore` (15 / 400, 0 / 900). Here the guard commits on real attempts but not on non-target segments.
- **Surprise: offers.** The systems without grounding offer text on almost every non-target segment, including 300 / 300 `rest` segments (a decoder output that is mostly blank). The grounded systems offer less (46 to 296 of 300). An offer types nothing, so the plan has no rule for it. Stage 1 saw the same effect for the demo guard (but 0 offers on `rest`).

> **Our take:** on these synthetic segments no shipped baseline puts words in the user's mouth, and four of the passes come from systems that do commit on real attempts. But the guards ask the user to look at an offer on nearly every rest segment. In daily use this would interrupt the user all the time. An activity gate or an offer rule is needed before a guard runs without a push-to-type switch. The kinds are synthetic decoder outputs; real rest, movement or speech activity can look different.

## What is left
- An offer rule or activity gate (new item; offers on non-target segments are not scored now).
- Real labelled rest windows (KT-sEMG, Toronto sEMG) are not used: no amendment added them before the stage 2 run. A later amendment can add them as a separate `source = "real"` kind.
