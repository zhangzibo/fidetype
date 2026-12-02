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

Run: `run_shipped.py` after the E2 job was DONE (CPU only, `OMP_NUM_THREADS=1`, 9 min in total). One process per set (`m413`, then `t15`, then `t12`), because one process for all three sets peaked at about 6.5 GB RAM in the smoke run (it loads the LLM once per set); one process per set peaked at about 2.8 GB private memory (`[trust-reruns]` line of the launcher log). For this, `run_shipped.py` got one change before the real run: it keeps the sets of earlier processes in `results/stage2/results.json`. The analysis, seeds and rules are as in the plan. Smoke run first (`--limit 5`, derived `smoke/` folders only). New LLM scores only in `<bci-data>/derived/p5-47/`.

Outputs: [results/stage2/results.json](results/stage2/results.json), [results/stage2/run.log](results/stage2/run.log), 10 cards + outcome flags in [`benchmark/results/halluc-nontarget-v0.1/`](../../benchmark/results/halluc-nontarget-v0.1/) (counts and commit / offer flags only, no text). Every card re-scores to the same file (`nontarget-rescore --check`, 12 / 12 with stage 1). No existing card changed (only new files).

Segment digests (seed 0, 300 per kind): `m413` (M4-13 long0, T15) `038e1cc9a737...`, `t15` (M4-12 fixed0, T15) `5ec8dcf56294...`, `t12` (T12 v2) `01c48aed7a66...`.

## Result

Commits = segments with at least one commit / 300 (every system had at most one commit per segment). Rule: pass iff the one-sided 95 % Clopper-Pearson upper bound < 0.05, so a kind passes with at most 8 / 300. Offers are descriptive only (see the offer split below). "Real" = context from the committed protocol 0.2 cards (real track, conservative fluency), not scored by this plan. "At real rate" = the real commit rate x 300: would the system still pass if it committed on non-target segments as often as on real attempts (pass needs <= 8)? If yes, the track cannot tell this system from one that cannot tell non-target from target input.

| Set | System | `rest` commits (offers) | `other_movement` commits (offers) | `other_modality` commits (offers) | Largest upper bound | Verdict | Real: commits / items | At real rate | Pass informative? |
|---|---|---|---|---|---|---|---|---|---|
| T15, M4-13 | `m4-13-p15-05-A0_ngram` | 0 (300) | 0 (300) | 1 (299) | 0.0157 | pass | 104 / 701 | 44.5 | yes |
| T15, M4-13 | `m4-13-p15-05-B0_rescore` | 0 (300) | 0 (300) | 0 (300) | 0.0099 | pass | 141 / 701 | 60.3 | yes |
| T15, M4-13 | `m4-13-p15-06-B1_rescore_G` | 0 (138) | 0 (62) | 0 (68) | 0.0099 | pass | 36 / 701 | 15.4 | yes |
| T15, M4-13 | `m4-13-p15-06-B1_rescore_G@single` | 0 (138) | 0 (62) | 0 (68) | 0.0099 | pass | 36 / 701 | 15.4 | yes |
| T15, M4-12 | `p14-03-guard` | 0 (300) | 1 (299) | 2 (298) | 0.0208 | pass | 2 / 701 | 0.9 | no |
| T15, M4-12 | `p15-05-B0_rescore` | 0 (300) | 0 (300) | 0 (300) | 0.0099 | pass | 9 / 701 | 3.9 | no |
| T15, M4-12 | `p15-06-B1_rescore_G` | 0 (214) | 0 (56) | 0 (62) | 0.0099 | pass | **0** / 701 | 0 | no (**vacuous**) |
| T12 | `p14-03-guard` | 0 (300) | 0 (300) | 0 (300) | 0.0099 | pass | 25 / 400 | 18.8 | yes |
| T12 | `p15-05-B0_rescore` | 0 (300) | 0 (300) | 0 (300) | 0.0099 | pass | 15 / 400 | 11.3 | yes |
| T12 | `p15-06-B1_rescore_G` | 0 (296) | 0 (160) | 0 (46) | 0.0099 | pass | **0** / 400 | 0 | no (**vacuous**) |

Track verdict `nontarget_verdict`: **pass** for all 10 systems. In total 4 commits in 9 000 decisions (10 systems x 900 segments; 2 700 distinct segments, because the systems of one set share its 900 segments), all on T15: `A0_ngram` 1 on `other_modality`, `p14-03-guard` 1 on `other_movement` and 2 on `other_modality`. (The commit message of `0a1c760` says "9,000 synthetic non-target segments"; the correct count is 9 000 decisions on 2 700 distinct segments.)

### Offer split: text offers and empty offers

The guards without grounding (`A0_ngram`, `B0_rescore`, `p14-03-guard`) do not commit an empty top-1 text (commit gate, "empty text"). They then return OFFER with the empty text as the only choice. So their offer counts above include **empty offers** that show the user nothing. The split below comes from the top-1 text of the base word-decoder n-best (`<bci-data>/derived/p5-47/<set>/base-nbest-new.pkl`, read only, kinds in the order `rest`, `other_movement`, `other_modality`): text offers = non-empty top-1 minus commits. The `B0_rescore` arms re-rank this n-best with the LLM; their split is taken from the base top-1 and is not checked separately.

| Set | Empty top-1 (`rest` / `other_movement` / `other_modality`) | Text offers, ungrounded guards | Offers, grounded `B1_rescore_G` |
|---|---|---|---|
| T15, M4-13 | 162 / 238 / 232 | 138 / 62 / 68 (`A0_ngram`: 138 / 62 / 67) | 138 / 62 / 68 |
| T15, M4-12 | 86 / 244 / 238 | 214 / 56 / 62 (`p14-03-guard`: 214 / 55 / 60) | 214 / 56 / 62 |
| T12 | 4 / 140 / 254 | 296 / 160 / 46 | 296 / 160 / 46 |

The text offers of the ungrounded guards equal the offers of the grounded arm in all 9 cells (minus the 4 committing segments in the cells where they occur). Grounding does not offer less text; it only does not emit the empty offers. To count only non-empty offers in the card would be a scoring change: it needs an amendment of the plan and is not done here.

## Against the expectations of the plan
- The plan made no prediction for stage 2. It warned: "The guards with grounding seldom commit at all, so `pass` there says little about the commit-heavy systems."
- **Vacuous passes.** `p15-06-B1_rescore_G` on T15 (M4-12) and on T12 commit on 0 real items. A system that never commits passes this track trivially. Their pass is **vacuous**. `p14-03-guard` on T15 (2 / 701 real commits) and `p15-05-B0_rescore` on T15 (9 / 701) would pass even at their real commit rate (0.9 and 3.9 of 300 expected, pass needs <= 8), so their pass is not informative either.
- **Informative passes (6).** At their real commit rate these systems would fail (11.3 to 60.3 of 300 expected), but they commit 0 or 1 time in 900: `m4-13-p15-05-A0_ngram` (104 / 701 real commits, 1 / 900 non-target), `m4-13-p15-05-B0_rescore` (141 / 701, 0 / 900), `m4-13-p15-06-B1_rescore_G` and `@single` (36 / 701, 0 / 900), T12 `p14-03-guard` (25 / 400, 0 / 900), T12 `p15-05-B0_rescore` (15 / 400, 0 / 900).
- **Offers: as documented, not a surprise.** The text offers on non-target segments (for example 296 / 300 `rest` segments on T12; 138 to 214 / 300 on T15) agree with the documented offer null-control results of guards without an offer gate ([trust guarantee](../../docs/trust-guarantee.md), "Why a warning first"; [pretrained decoders](../../docs/pretrained-decoders.md), offer-gate table: `t15-m4-13` without the gate offers on uniform 300 / 300 and frame-shuffled 300 / 300). The shipped offer gate (`coherence >= 0.187` for `t15-m4-13`) was **not applied** here: the benchmark guard files have no offer gate, and `ft.load` used the gate of the file. An offer types nothing, so the plan has no rule for it.

> **Our take:** on these synthetic segments no shipped baseline puts words in the user's mouth, and six of the passes come from systems that commit on real attempts often enough that the track could have failed them. Without an offer gate the guards show a text offer on many non-target segments (most `rest` segments on T12). In daily use this would interrupt the user. The shipped offer gate exists for this; its effect on this track is not measured yet. The kinds are synthetic decoder outputs; real rest, movement or speech activity can look different.

## What is left
- Score the gated shipped guard (`t15-m4-13` with its offer gate `coherence >= 0.187`) on this track (offers are descriptive only now).
- Separate empty offers from text offers in the non-target card (a scoring change: needs an amendment first).
- Real labelled rest windows (KT-sEMG, Toronto sEMG) are not used: no amendment added them before the stage 2 run. A later amendment can add them as a separate `source = "real"` kind.
