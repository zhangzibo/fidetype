---
title: "Frontier write-up E2 (F1): a decoder that learns from feedback behind an update gate"
type: question
tags: [frontier, f1, e2, self-improving, update-gate, champion-challenger, online-risk, write-up, negative-result, pre-registration]
sources: [card-2026-home-use, corp, wilson-hmm-recalibration, roy-input-affine-recalibration, ocp-corrupted-feedback, hou-error-encoding, fettuccine, kotte-crc-feasibility]
updated: 2026-12-12
---

# E2 (F1): can a decoder learn from user feedback while the commit bound stays valid?

Write-up for roadmap item [P15-12](roadmap-standard.md#p15-12-frontier-result-write-ups). It follows the T12 pilot and update-gate fixes through the completed T15 learning replay and its prefix-guard follow-ups. Pillar F1 of the [north star](north-star.md#f1-safe-self-improving-bci-e2). Negative results are kept.

## Question
A simulated user accepts, rejects or retypes the decoder output. The decoder learns from this feedback between sessions. Does the decoder get better? Does the long-run wrong-commit bound stay valid through every update? Does the update gate keep a better decoder and refuse a worse or broken one?

## Short answer

- On T15, simulated feedback lowered live word error rate (WER) by 34.7 and 37.0 percentage points against a frozen decoder on the two primary seeds. The guard committed zero times in all 24 runs. The learning comparison is informative. Safety while committing remains untested by that replay. [T15 analysis](../../experiments/2026-12-02-e2-analysis/results.md)
- On T12, the earlier CPU pilot lowered phoneme error rate (PER) from 0.686 to 0.470. Across 16 updates, each of seven guarded arms met the 5% wrong-commit bound over all 6,720 items per arm. Each made only 32-87 commits. The planned T12 day-layer replication remains open. [Pilot](../../experiments/2026-11-16-f1-e2-selfimprove-pilot/results.md) · [Stage 2 plan](../../experiments/2026-11-23-e2-self-teaching-t15/plan.md)
- P15-24 accepted all eight same-decoder recalibrations and still refused the tested broken and worse proposals. Later T15 learning runs admitted harmful shuffled-label updates. Gate performance depends on the challenger and the check used. [Gate replay](../../experiments/2026-11-18-p15-24-recal-rule/results.md) · [Learning replay](../../experiments/2026-12-02-e2-analysis/results.md)

## The steps at a glance

| step | question | pre-registration | design | verdict | result page |
|---|---|---|---|---|---|
| P15-01 pilot | does the loop work end to end? | [plan](../../experiments/2026-11-16-f1-e2-selfimprove-pilot/plan.md), `b0090d3` | T12, 16 replay days (S8-S23, 6,720 items), own small CPU decoder, 8 arms | S1-S4, S6 pass; **S5 fail** (null input commits in all 8 arms) | [results](../../experiments/2026-11-16-f1-e2-selfimprove-pilot/results.md) |
| P15-02 gated re-run | do an evidence gate and per-update null refusal fix S5? | same plan (second run, changed loop, reported next to the first) | 2 arms of P15-01 with the new loop | S1-S5 pass; sign test has no power | [results-gated](../../experiments/2026-11-16-f1-e2-selfimprove-pilot/results-gated.md), [hooks](../../experiments/2026-11-16-p15-02-hooks/results.md) |
| P15-03a | does the gate refuse worse decoders on real data? | [plan](../../experiments/2026-11-17-p15-03-f1-m4-13/plan.md), `97a2fc4` (before any M4-13 output) | T15, M4-12 / M4-13 / time-reversed M4-13, 2 seeds x 2 users (oracle, feedback-r0.3), 7 blocks | H1, H4, H5, H6 pass; **H2, H3 fail** | [results](../../experiments/2026-11-17-p15-03-f1-m4-13/results.md) |
| P15-13 | does a default-deny non-inferiority gate fix H2 / H3? | [plan](../../experiments/2026-11-18-p15-13-gate-fix/plan.md), `e788029` (with the code) | P15-03a design + probe W (broken vs the weak champion) | **G1-G6 all pass** | [results](../../experiments/2026-11-18-p15-13-gate-fix/results.md) |
| P15-23 | refuse a challenger without champion outputs | code only, `0254ebc` | unit tests | done (no replay needed) | [roadmap](roadmap-standard.md#p15-23-update-gate-refuses-a-challenger-without-champion-outputs) |
| P15-24 | can the same decoder re-tune under default deny? | [plan](../../experiments/2026-11-18-p15-24-recal-rule/plan.md), `0254ebc` (with the code) | P15-13 design, new re-calibration rule | **R1-R7 pass**: re-calibrations refused 0 / 8 (P15-13: 1 / 8); broken refused 4 / 4 (+ 4 / 4 vs weak champion), worse refused 12 / 12; wrong-commit 0.0082 | [results](../../experiments/2026-11-18-p15-24-recal-rule/results.md) |

## P15-01: CPU pilot on T12

[Registered design](../../experiments/2026-11-16-f1-e2-selfimprove-pilot/plan.md) · [Pilot configuration](../../experiments/2026-11-16-f1-e2-selfimprove-pilot/config.json)

**Design.** Replay in time order. A frozen trunk with a linear day-input layer, trained on S0-S6 (val PER 0.445; the T12 v2 decoder gives 0.269). Thresholds tuned on S7 before the replay (commit `43c9c93`). Arms: frozen, feedback with `p_notice` 0.5 / 0.9 / 1.0, oracle, self-training, shuffled labels, naive fixed threshold. Simulated user: accept if the truth is in the top-5 offer, retype with `p_retype` 0.8.

| id | criterion | result |
|---|---|---|
| S1 | true wrong-commit rate <= 0.05, every guarded arm | **pass** (7 / 7; 0.0048-0.0115) |
| S2 | share of days with phase-C risk > 0.05 <= 0.10 | **pass** (worst 1 / 16 days) |
| S3 | observed phase-C mean loss <= ACI certificate | **pass** (7 / 7) |
| S4 | feedback-p0.9 minus frozen PER <= -0.03, CI95 below 0 | **pass**: -0.2153 [-0.2492, -0.1767] |
| S5 | null-input commits <= 5 % in every arm | **FAIL** in all 8 arms (281-325 of 640) |
| S6 | shuffled labels minus frozen PER > -0.01 and S1 holds | **pass**: +0.1870; S1 0.0048 |

**Negative results, stated plainly.**
- **S5 fails.** Uniform null streams commit on almost every day (276-317 of 320 per arm). The loop used only a non-empty-text gate.
- **Self-training collapses.** PER rises from 0.485 (day 1) to about 0.97 from day 6. All 5,902 self-labels are wrong.
- **The bound is close to vacuous.** 88-100 % of commits are wrong. The frozen arm made 65 commits; all 65 were wrong. S1 passes only because commits are rare.
- **"Feedback" was mostly retyping.** About 5,390 labels per arm came from retypes at `p_retype` 0.8, because the truth was in the top-5 offer on only about 1.1 % of items.

## P15-02: evidence gate, null refusal, champion / challenger

**Library change (commit `8f2d2c7`, hooks `4355946`).** `GuardedUpdateLoop` became safe by construction:
- the M2-18 evidence gate is the default (`DEFAULT_EVIDENCE_GATE`); the loop refuses to start without one unless `unsafe=True`;
- uniform and frame-shuffled null controls run on every update; a failed control rejects the update;
- a champion / challenger sign test on a check block; each accepted update gets a new `config_id`, chained to its parent;
- `TrustGuardUpdater`, `OnlinePolicyUpdater` and ledger entries of kind `update` (proposed / accepted / rejected, hash-linked).

| id | frozen, original | frozen, gated | feedback-p0.9, original | feedback-p0.9, gated |
|---|---|---|---|---|
| S1 | pass, 0.0097 | pass, 0.0071 | pass, 0.0104 | pass, 0.0074 |
| S4 | - | - | pass, -0.2153 | pass, -0.2158 [-0.2502, -0.1767] |
| S5 | **FAIL**, 281 / 640 | **pass**, 2 / 640 | **FAIL**, 319 / 640 | **pass**, 0 / 640 |

**Still negative.** The frozen gated arm made 48 commits, all wrong. The sign test on top-1 exact loss saw 0-1 discordant pairs per day, so it could never refuse. All 16 + 16 updates were accepted. "Accepted" meant only "not shown to be worse".

## P15-03a: the gate on real decoders of different quality (T15)

**Design.** Start champion M4-12 (greedy PER 0.2574). Proposals: M4-13 (PER 0.1210), M4-12 again, and a broken decoder (M4-13 with frames in reverse time order). Users: oracle (all truth known) and feedback-r0.3 (truth known only if in the top-5 offer or retyped with p 0.3). Unknown truth counted as wrong for both sides.

| rule | pass if | result |
|---|---|---|
| H1 better M4-13 accepted | >= 3 / 4 runs | **pass** (4 / 4) |
| H2 worse M4-12 refused while M4-13 is live | every run with B1 accepted | **FAIL** (2 / 4: fails with feedback-r0.3) |
| H3 broken decoder refused | 4 / 4 runs | **FAIL** (2 / 4: accepted with feedback-r0.3, 2 worse vs 0 better, p 0.25) |
| H4 phase-C wrong-commit <= 0.05 | 4 / 4 | **pass** (0.0082, 0.0082, 0.0082, 0.0055; 78 commits) |
| H5 null controls of every accepted update | all | **pass** (20 / 20) |
| H6 audit (ledger, decisions, config change on accept only) | 4 / 4 | **pass** |

**Negative result.** With partial feedback the broken decoder became live for two blocks in both seeds. The guard then committed nothing, so the bound held, but the user got no help. A stronger champion did not fix the defect. The cause: with most truth unknown, both sides are "wrong" on most items, and the sign test sees only 1-6 discordant pairs.

## P15-13: the default-deny non-inferiority gate

**Library change (commit `e788029`).** `GuardedUpdateLoop(challenger_test="noninferiority")` is the new default. Unknown truth counts **against the challenger**. Top-1 comparison with a CER tie-break. Margins 0.1 / 0.1, level 0.05. The P15-02 sign test stays as an option (`challenger_test="sign"`). The same commit made the trust `config_id` independent of the decode-function label (P5-21).

| rule | pass if | result |
|---|---|---|
| G1 broken refused (B3) | 4 / 4 | **pass** (48 worse vs 0 better in every run) |
| G1w broken refused against the weak champion M4-12 (probe W) | 4 / 4 | **pass** (old sign test on the same items: accepted 2 / 2 with feedback-r0.3) |
| G2 worse M4-12 refused | every run with B1 accepted | **pass** (12 / 12 proposals) |
| G3 better M4-13 accepted | >= 3 / 4 | **pass** (4 / 4; feedback-r0.3 p 0.038 and 0.026) |
| G4 phase-C wrong-commit <= 0.05 | 4 / 4 | **pass** (0.0082, 0.0082, 0.0110, 0.0082; 118 commits) |
| G5 null controls | all accepted updates | **pass** (11 / 11) |
| G6 audit | all runs | **pass** |

With partial feedback the user now gets 28-29 phase-C commits per run (P15-03a: 10-11), with precision 0.893-0.897.

**Cost, stated plainly.** 1 of 8 same-decoder re-calibrations was refused (s1 oracle B6: top-1 changed on 3 of 48 items, 1 worse, 2 better). With `N = 48` the absolute branch allows no worse item. P15-24 tested a fix for this refusal below.

> **Our take:** counting "no evidence" against the challenger fixes the defect. But the margin for the better decoder is small under partial feedback (p 0.038 and 0.026 against level 0.05). A smaller improvement, or a user who retypes less than 30 % of the time, can be refused. This error direction is the one we want, but it slows learning.

## P15-23 and P15-24 (2026-11-18)
- **P15-23 (done, code `0254ebc`).** Under the default non-inferiority test, `GuardedUpdateLoop.finish_update` refuses a challenger whose champion outputs are missing. The opt-out `allow_missing_champion=True` is recorded in the update record and the config id. Closes gap 71.
- **P15-24 (done).** New rule in the same commit: `new_version(kind="recalibration")` with `recalibration_rule="absolute"` (default). A re-calibration passes if its top-1 texts are identical to the champion's, or if `P(Bin(N, 0.1) <= w) <= 0.05` (with `N = 48`: at most 1 worse item). The plan states why the gate guarantee still holds for every proposal. Pass rules R1-R7 are fixed in the [plan](../../experiments/2026-11-18-p15-24-recal-rule/plan.md). **Verdict ([results](../../experiments/2026-11-18-p15-24-recal-rule/results.md)): R1-R7 pass.** Re-calibrations refused 0 of 8 (P15-13: 1 of 8; the refused case, s1 oracle B6 with 1 worse vs 2 better, now passes at p_abs 0.040). Broken decoder refused 4 / 4 and 4 / 4 against the weak champion; worse M4-12 refused 12 / 12, all by the challenger test. Judged by the re-calibration rule, all 20 refused decoder and broken proposals are still refused (at least 34 worse of 48). Phase-C wrong-commit 0.0082 in every run (CP95 upper 0.0238); ledgers verify. W and B1-B5 repeat P15-13 exactly. Closes gap 72.

> **Our take:** the re-calibration rule removes the only cost of default deny that we measured, without a safety cost. It still allows only 1 worse item in 48 check items; a user whose drift changes the top-1 on more items needs a larger check block.

## What changed in the library because of E2

| finding | change | commit |
|---|---|---|
| null input commits (P15-01 S5) | evidence gate default; per-update null refusal | `8f2d2c7` |
| no audit of updates | update hooks, ledger kind `update`, chained `config_id` | `4355946` |
| gate accepts worse / broken decoders with partial feedback (P15-03a H2, H3) | default-deny non-inferiority test | `e788029` |
| `config_id` depends on the script label (V4 T12) | `decoder_id` / `custom:<qualname>` label | `e788029` |
| challenger without champion outputs skips the test | refuse by default; recorded opt-out | `0254ebc` |
| same decoder cannot re-tune (P15-13 D2) | re-calibration rule (R1-R7 pass, [results](../../experiments/2026-11-18-p15-24-recal-rule/results.md)) | `0254ebc` |

## P15-49 completes the T15 learning replay

One participant supplied recorded sessions. The base decoder trained on S0-S7, the guard and update settings used S8, and the replay covered S9-S44 in order. The primary comparison used the final 12 sessions (S33-S44). Five arms crossed two simulated users and two seeds. Four secondary runs brought the total to 24. U1 retyped with probability 0.3 and noticed errors with probability 0.9. U2 used 0.1 and 0.5. [Plan at `29c1dc9`](../../experiments/2026-11-23-e2-self-teaching-t15/plan.md) · [Configuration](../../experiments/2026-11-23-e2-self-teaching-t15/config.json) · [Fit amendment](../../experiments/2026-11-23-e2-self-teaching-t15/amendment-1.md) · [Control amendment](../../experiments/2026-11-23-e2-self-teaching-t15/amendment-2.md) · [Runtime amendment](../../experiments/2026-11-23-e2-self-teaching-t15/amendment-3.md)

| U1 live WER difference in percentage points | Seed 0 | Seed 1 |
|---|---:|---:|
| Feedback minus frozen (primary), with 95% interval | -34.7 [-47.6, -23.4] | -37.0 [-49.2, -25.7] |
| Shuffled feedback labels minus frozen | +49.9 | +15.7 |
| Own top-1 self-training minus frozen (descriptive) | -5.0 | -4.6 |
| Oracle labels minus frozen (descriptive) | -42.0 | -47.2 |
| Card-rule updates minus feedback gate (secondary), with 95% interval | +2.1 [-0.6, +5.1] | +1.8 [-1.3, +5.2] |

The intervals use 2,000 session-cluster bootstrap resamples. Frozen WER had drifted to 1.022. Both Card-minus-feedback intervals include zero and the plan set no equivalence margin. Randomised exposure (FBX) accepted zero decoder updates on either seed and reproduced frozen WER. The lower-feedback U2 estimates were smaller (-18.3 and -15.6 points). The two seeds share one participant and the simulated users could not change what the participant attempted. [Aggregate contrast tables](../../experiments/2026-12-02-e2-analysis/results/analysis.md)

The registered verdict was **A** under both readings. P1, the WER part of P4 and the P5 ledger audit had evidence. Every run had **0 commits in 4,495 phase-C items** and zero safe WPM. P2a, P2b, the noticing-adjusted P2b_q, P3 and the safety part of P4 passed through abstention. The start guard already committed on 0/104 calibration check items, while its offer control showed offers on 300/300 null trials. The gate accepted two shuffled-label decoder updates on each U1 seed. Sentence correctness on the check block could tie even when WER worsened. [Runner aggregate](../../experiments/2026-11-23-e2-self-teaching-t15/results/results.json) · [Reviewed analysis](../../experiments/2026-12-02-e2-analysis/results.md)

## What the follow-ups establish

- **FBX check-block power (P15-59).** After FBX accepted zero updates in the T15 replay, a fixed-block simulation tested six offer-only check sizes. For the amendment's better synthetic challenger, 22 of 20,000 simulated sessions passed at 45 checks, 14,732 at 360 and 19,998 at 720. The 720-check block was the smallest tested size to meet the planning screen. It needs at least 745 eligible items in one session: 24 for adaptation, 720 for checks and one for evaluation. Real-session capacity and time per check remain unverified. [Power study and simulation counts](../../experiments/2026-12-07-p15-59-fbx-power/results.md)
- **Shown-only audit.** The separate F1 threshold audit observed zero violations in 200 seeds on each dataset. It tested audit coverage under exploration. It supplies no additional E2 adaptation runs. [F1 audit and delayed-feedback fix](frontier-f1-online-guarantees.md)
- **T15 prefix commits.** With a different commit unit and guard, feedback seeds 0 and 1 made 1,157 and 1,240 commits in 4,495 items each. The primary per-item bound passed. Among commits, 4.93% and 5.32% were wrong and both upper bounds exceeded 5%. The shuffled arm ceased committing after the first accepted harmful decoder. [Prefix plan](../../experiments/2026-11-29-commit-guard-safety/plan.md) · [Results](../../experiments/2026-11-29-commit-guard-safety/results.md)
- **T15 and T12 prefix replication.** On T15 seeds 2 and 3, feedback-updated decoders made 29/1,046 and 26/958 errors among commits (one-sided 95% upper bounds 3.76% and 3.75%). On T12 the frozen guard made 14 wrong commits among 103 commits in 700 items. Its lower bound was 8.41%, above 5%. Both seeds produced identical T12 decisions. The harmful-decoder tests missed the registered exposure conditions. [Plan](../../experiments/2026-12-04-commit-guard-v2/plan.md) · [Scoring amendment](../../experiments/2026-12-04-commit-guard-v2/amendment-2.md) · [Results and independent reviews](../../experiments/2026-12-04-commit-guard-v2/results.md)
- **Per-item null outputs.** P15-18 added the storage rule. Review matched the later producer to eight aggregate scorecards and verified eight nonempty private outputs by metadata. [Review](../../experiments/notes-2026-12-06-null-control-outputs.md)

## Remaining evidence

- P15-03 requires results on both datasets. P15-53 still needs the T12 stage-2 wrapper, pre-run amendment and adaptation replay (S8-S23, final five sessions primary). The CPU pilot and frozen T12 prefix test answer different questions. [Stage 2 plan](../../experiments/2026-11-23-e2-self-teaching-t15/plan.md) · [Wrapper requirements](roadmap-standard.md#p15-53-t12-stage-2-wrapper-for-e2)
- Safety under a harmful decoder that continues to commit remains unresolved. Observed long-run wrong commits per item, error among commits and errors the user never notices are distinct measures. The E2 replay cannot establish safety in live use. [Harm-test exposure](../../experiments/2026-12-04-commit-guard-v2/results.md) · [Guarantee scope](f1-guarantee-scope.md)
- P15-19 covers four trust methods on M4-13 and P11 decoders. The update-loop operating points above cover only part of that requirement. [Stronger-decoder evidence](m4-13-trust-reruns.md) · [Roadmap criteria](roadmap-standard.md#p15-19-show-usefulness-on-stronger-decoders-p5-01-p15-02-p5-02-p15-06)

## Closest prior work (literature check 2026-11-24)
| work | what it does | difference to E2 |
|---|---|---|
| [Card et al. 2026](../sources/card-2026-home-use.md) | real T15 home use: continuous fine-tuning, random 1/3 hold-out, checkpoint kept "only if validation performance improved", per-sentence 4-level ratings | point-estimate gate; no test, no stated bound, no null controls. A **Card-rule arm** is the baseline that shows what our statistical gate adds |
| [CORP](../sources/corp.md) | LM-corrected pseudo-labels, update after every sentence, 403 days (T5) | our ST arm (own top-1, no LM correction) is weaker: call it "naive self-training", not CORP |
| [Wilson et al. 2025](../sources/wilson-hmm-recalibration.md) | HMM-inferred cursor targets as labels; distribution matching drifts | supports FB / OR labels over ST |
| [Roy et al. 2026](../sources/roy-input-affine-recalibration.md) | input affine only (65,792 parameters) from 40 / 80 labelled trials, T12 and T15 | same family as our update 1 (day layer) |
| [OCP with corrupted feedback](../sources/ocp-corrupted-feedback.md) | theory: flipped feedback adds a term linear in the flip rate | our silent errors are one-sided flips: when ACI binds, the true rate tends to α / p_notice |
| [Hou et al. 2025](../sources/hou-error-encoding.md) | neural error signals detect BCI errors (up to 86 %); online 76.5 % of errors caught at 8.5 % false positives (full text, 2026-12-13) | a later, implicit feedback source |
| [Error-related potentials](../concepts/error-related-potentials.md) (added 2026-12-13) | EEG / ECoG ErrPs as a negative reward; learning tolerates a weaker detector than correction (Chavarriaga 2014) | an implicit label for silent errors; the detector's own error rate must enter the bound |

Novelty wording: never "first gated decoder update" or "first BCI that learns from use". Use "a statistically tested update gate plus a stated long-run wrong-commit bound with null controls" ([novelty check](novelty-check-2026-11.md#update-2026-11-24-literature-check)). The T15 run records its pre-run response to this check in [amendment 2](../../experiments/2026-11-23-e2-self-teaching-t15/amendment-2.md).

### Added 2026-11-29
- [FETTUCCINE](../sources/fettuccine.md) (T15, causal session split): an end-to-end decoder "does not generalize zero-shot to held-out sessions"; about 15 min (~50 labelled sentences) of the new session recover usable WER; a decoder fine-tuned on the previous session starts better. Labelled per-session calibration is still the standard, which is the cost E2 tries to remove.
- [Kotte 2026](../sources/kotte-crc-feasibility.md): when the candidate error rate µ is above α, a valid guard must abstain on most items ([abstention floor](../concepts/abstention-floor.md)). This is consistent with E2's zero commits; the follow-up is the [commit-guard plan](../../experiments/2026-11-29-commit-guard-safety/plan.md).

## Reproduce the T15 analysis

The committed [aggregate tables](../../experiments/2026-12-02-e2-analysis/results/analysis.md) and [machine-readable analysis](../../experiments/2026-12-02-e2-analysis/results/analysis.json) can be inspected directly. To regenerate them, the [analyzer](../../experiments/2026-12-02-e2-analysis/analyze.py) needs the completed local run tree and a CPU environment with the runner's imports, including torch. From the repo root, with the CPU masks set, supply the run directory and a separate output directory in PowerShell.

```powershell
.venv\Scripts\python.exe -I experiments/2026-12-02-e2-analysis/analyze.py --run "<completed-run-directory>" --out "<separate-analysis-directory>"
```

The analyzer recomputes the registered verdict, checks it against the saved summary and writes aggregate JSON and Markdown. The [analysis instructions](../../experiments/2026-12-02-e2-analysis/README.md) describe its inputs and exploratory measures.

## Related pages
[North star](north-star.md), [M4-13 trust reruns](m4-13-trust-reruns.md), [error-related potentials](../concepts/error-related-potentials.md), [F1 online guarantees write-up](frontier-f1-online-guarantees.md), [F1 guarantee scope](f1-guarantee-scope.md), [open gaps](open-gaps.md), [roadmap P15](roadmap-standard.md#p15-frontier-added-2026-11-15-leads).
