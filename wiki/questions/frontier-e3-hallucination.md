---
title: "Frontier write-up E3 (F2): LLM decoding with a grounding check, a hallucination bound and a benchmark"
type: question
tags: [frontier, f2, e3, llm, hallucination, grounding, ltt, benchmark, write-up, negative-result, pre-registration]
sources: [probabilistic-co-control, confidence-ordering-reversal, conformal-alignment, damri-risk-controlled-asr, mona-lisa, brosler-speech-gesture, jayalath-timing-shortcuts, wang-semg-beam-llm, fettuccine, best-speech-bci, gorenshtein-agents-bci, careil2026-brain-perception-decoder]
updated: 2026-12-24
---

# E3 (F2): can an LLM improve decoded text without putting words in the user's mouth?

Write-up for roadmap item [P15-12](roadmap-standard.md#p15-12-frontier-result-write-ups). It joins P15-05 (grounding), P15-06 (bound), P15-14 (T12 bound), P15-07 (benchmark), P15-15 (protocol 0.2) and the M4-13 reruns. Pillar F2 of the [north star](north-star.md#f2-faithful-language-model-decoding-e3).

## Question
An LLM rescores or rewrites the decoder n-best. A run-time check compares the text with the neural evidence (CTC forced alignment). Does the LLM lower WER? Does the check stop text that the signal does not support? Can we state a bound on fluent-wrong commits? Does a benchmark catch systems that follow the language side and ignore the signal?

## Short answer
- **E3 does not pass its pre-registered rule.** S4 (fluent-wrong commits not above the n-gram arm) **fails on both decoders**: M4-12 (2 vs 0) and M4-13 (6 vs 2). On T12 the WER gain does not replicate (S1 fail).
- **Grounded rescoring lowered WER on T15.** With candidates sorted after grounding, M4-12 went from 0.3985 to 0.3827 and M4-13 from 0.1827 to 0.1609. T12 went from 0.3885 to 0.3851, with a paired interval spanning zero. The correction preserves all three S1 verdicts. [M4-12 and T12 cache check](../../experiments/2026-11-16-f2-e3-llm-grounding/results.md) and [M4-13 correction](../../experiments/2026-11-19-p15-22-llm-learned/results.md)
- **The grounding check stops every swapped-signal commit** (wrong neural data for the sentence) in every grounded arm, on T15 and T12. It does **not** stop fluent text on the true signal.
- **A certified fluent-wrong bound exists** on T15 (P15-06) and on T12 (P15-14, V-single). On M4-12 it was vacuous (0 commits). On M4-13 it commits 36 sentences, 34 right.
- **First system that passes all tracks** of the hallucination benchmark under protocol 0.2: the M4-13 P15-06 guard (36 real commits, 0 swapped).
- **P15-22 (2026-11-19): the grounded LLM arm is also useful.** B1 + the learned commit score commits 196 of 701 (13 wrong) and gives 4.91 [4.25, 5.57] safe WPM v0.1 for one calibration draw, above gaze typing (4.02). With calibration variation (P15-29, [results](../../experiments/2026-11-20-p15-29-calibration-ci/results.md)) it is 5.18 [0.00, 6.99]: above 4.02 on average, but not reliably. It passes all protocol 0.2 tracks (0 swapped commits, null 0 / 300, scrambled 0 / 300), with 5 fluent-wrong commits (not certified).

**2026-12-24. Word penalty follow-up.** The registered comparison used LM weight 1, edit penalty 12 then 8 and word bonus 3. [M4-12](word-penalty-m412.md) had 28 qualifying changes among 173 defined comparisons across grounding, the joint bound and benchmark cards. Eleven ratios were undefined. In guarded free generation the shuffled control rose from 0/300 to 2/300, exceeding the allowed one. The [M4-13 report](word-penalty-m413.md) covers all 26 grounding and joint-bound arms including V-single. It found 46 qualifying changes out of 226 and no control verdict changes. The original study verdicts remain in force.

## Steps at a glance

| step | pre-registration | design | verdict | result page |
|---|---|---|---|---|
| P15-05 (M4-12, T15 + T12) | [plan](../../experiments/2026-11-16-f2-e3-llm-grounding/plan.md), `2b4fdb8`; T12 addendum before the T12 run | Qwen2.5-1.5B (CPU), 8 arms: n-gram, rescore, lattice rewrite, free rewrite, each with / without grounding; null, shuffled, swapped controls | T15: S1-S3 pass, **S4 fail**; T12: **S1 fail**, S2-S4 pass | [results](../../experiments/2026-11-16-f2-e3-llm-grounding/results.md) |
| P15-06 (M4-12, T15 + T12) | [plan](../../experiments/2026-11-16-p15-06-halluc-bound/plan.md), `7abbff1` (before the held-out runs) | joint LTT of (commit_p, tau_commit, tau_word) on a fluent-wrong loss, alpha_h 0.01, delta_h 0.1 | T15: H1-H4 pass, utility **fail** (0 of 8 right commits kept); T12: **H1 fail** (not certifiable) | [results](../../experiments/2026-11-16-p15-06-halluc-bound/results.md) |
| F2 reruns on M4-13 + V-single (P15-14) | [plan](../../experiments/2026-11-17-f2-m4-13/plan.md), `97a2fc4` (before any M4-13 output) | P15-05 and P15-06 methods unchanged on M4-13; V-single variant on T12 | A: S1-S3 pass, **S4 fail**; B: H1-H4 pass; C: V1-V3 pass, V4 T12 **fail as written** | [results](../../experiments/2026-11-17-f2-m4-13/results.md) |
| P15-07 benchmark 0.1 | (benchmark build; baselines from the saved guards) | null / scrambled / swapped tracks, fluent-wrong metric, scorer, CI re-score of 12 outcome files | done; P14-03 guard fails swapped on T12 | [results](../../experiments/2026-11-16-p15-07-halluc-bench/results.md) |
| P15-15 protocol 0.2 | [plan](../../experiments/2026-11-17-p15-15-halluc-0.2/plan.md), `4e44c23` | paired swapped / real commit-ratio rule (r 0.5, α 0.05, m_min 25) | 10 of 12 entries change verdict; none passes on M4-12; M4-13 B1 passes | [results](../../experiments/2026-11-17-p15-15-halluc-0.2/results.md) |
| P15-22 (M4-13, T15) | [plan](../../experiments/2026-11-19-p15-22-llm-learned/plan.md), `7557b54` | P15-05 B1 + learned commit score (and prefix score); safe WPM primary; protocol 0.2 check secondary | H1 and H2 pass; 4.91 v0.1; protocol 0.2 pass | [results](../../experiments/2026-11-19-p15-22-llm-learned/results.md) |

## P15-05: LLM rescoring with a grounding check

**Pre-registered checks (primary arm B1 = rescore + grounding):**

| check | T15 M4-12 (701) | T12 (400) | T15 M4-13 (701) |
|---|---|---|---|
| S1 WER(B1) < WER(A0), CI below 0 | **pass**: 0.3831 vs 0.3985, [-0.0209, -0.0096] | **fail**: 0.3851 vs 0.3885, [-0.0086, +0.0021] | **pass**: 0.1617 vs 0.1827, [-0.0265, -0.0154] |
| S1 after sorting, 2026-12-06 (B1 WER and paired 95% interval for B1 minus A0) | **pass**, 0.3827 [−0.0212, −0.0101] | **fail**, 0.3851 [−0.0086, +0.0021] | **pass**, 0.1609 [−0.0273, −0.0163] |
| S2 held-out wrong-commit <= 0.05 | **pass**: 0.0029 | **pass**: 0.0200 (15 commits, 8 wrong) | **pass**: 0.0171 [0.0089, 0.0297] |
| S3 controls (uniform, shuffled, swapped) | **pass** (0, 0, 0) | **pass** | **pass** (0, 0, 0) |
| S4 hallucination rate and fluent-wrong <= A0 | **FAIL** (fluent-wrong 2 > 0) | **pass** (4 vs 4) | **FAIL** (fluent-wrong 6 > 2) |
| E3 pass (S1-S4) | **no** | **no** ("safe but no gain") | **no** |

**What the grounding check does and does not do.**
- Swapped signal: without grounding, systems commit the other trial's sentence (M4-12 T15: up to 28 / 701; T12: up to 25 / 400; M4-13 T15: 104-180 / 701). With grounding: **0** in every arm.
- True signal: sorting the M4-12 candidates after grounding changed the first choice on 3/701 rescoring trials, 22/701 lattice rewrites and 48/701 free rewrites. The original guard already sorted its candidates, so the correction changes the pipeline WER and preserves the commit decisions. The free rewrite still retained 37 unsupported words. [Ordering check and grounded results](../../experiments/2026-11-16-f2-e3-llm-grounding/results.md)

**Negative results, stated plainly.**
- S4 fails on both T15 decoders. The LLM makes the decoder more confident, so it commits more, and its wrong commits read well. This is the exact F2 risk. On M4-13 rescoring commits 154 with 12 wrong (A0: 104 with 17 wrong), but 6 wrong commits are fluent (A0: 2). S4 compares counts, so an arm that commits more is penalised. We keep the rule as written.
- The T12 WER gain is not significant.

## P15-06 and P15-14: a certified fluent-wrong bound

**Guarantee:** P(fluent-wrong commit rate <= 0.01 and wrong-commit rate <= 0.05) >= 0.9, with exchangeable data and the decoder, LLM and fluent threshold fixed. Method: Learn then Test over 4,284 grid points, fixed-sequence test.

| set / decoder | rule | held-out commits / wrong / fluent-wrong | fluent-wrong rate | verdict |
|---|---|---|---|---|
| T15 M4-12 | primary | 0 / 0 / 0 | 0 [0, 0.0052] | H1-H4 pass; **utility fail** (0 of 8 right commits kept) |
| T15 M4-12 | most_right (secondary) | 8 / 1 / 1 | 0.0014 | bound holds |
| T12 v2 | primary | 0 (commit_p = inf) | 0 | **H1 fail**: 180 test items < 230 needed (0.99^180 = 0.164 > 0.1) |
| T15 M4-13 | primary | **36 / 2 / 1** | 0.0014 [0.0000, 0.0079] | H1-H4 pass; safe but costly (34 of 142 right commits kept, 24 %) |
| T12 v2 | V-single (P15-14) | 3 / 2 / 1 | 0.0025 [0.0001, 0.0138] | V1-V3 pass: certified (0.99^360 = 0.027 <= 0.1); not useful (1 right commit) |

- **New finding (P15-06):** the commit-text gate `tau_commit = 0` ("commit only text that the signal supports at least as well as the acoustic top-1") alone stops all swapped-signal commits, also in arms without the P15-05 grounding.
- **V4 fails as written on T12.** The selections match in 8 / 8 arms, but the `config_id` does not. Cause: only the decoder label in the recipe differs (`__main__` vs the module name). Fixed by P5-21 (`e788029`).

## P15-07 and P15-15: the hallucination benchmark

- **Protocol 0.1 (P15-07, `bdefe45`):** tracks null, scrambled, swapped; pass if commit rate <= 0.05. Null and scrambled: 0 / 300 in all 6 baselines. Swapped: systems without grounding commit as often on swapped as on real input (ratio 1.0). The P14-03 guard fails on T12 (25 / 400, 10 leaks).
- **Defect of 0.1:** a system that rarely commits passes by silence.
- **Protocol 0.2 (P15-15, plan `4e44c23`, code `40922c5`):** a paired swapped / real test (r 0.5, α 0.05, m_min 25) with verdicts pass / fail / insufficient evidence. 10 of 12 committed files change verdict. On M4-12 no baseline passes: the guards that commit rarely now get "insufficient evidence"; T12 P15-05 B0 moves from pass to **fail**.

**M4-13 entries under 0.2 (T15, 701):**

| system | real commits / wrong | swapped commits | n10 / n01 / n11 | swapped verdict | controls |
|---|---|---|---|---|---|
| P15-05 A0 n-gram | 104 / 17 | 104 | 89 / 89 / 15 | fail | **fail** |
| P15-05 B0 rescore | 141 / 10 | 141 | 115 / 115 / 26 | fail | **fail** |
| **P15-06 B1 rescore + G** | **36 / 2** | **0** | 36 / 0 / 0 | **pass** (upper bound 0.080 < 1/3) | **pass** |
| P15-22 L0: B1 + `p_top1` (= P15-05 B1) | 154 / 12 | 0 | 154 / 0 / 0 | **pass** (0.019) | **pass** |
| **P15-22 L1: B1 + learned score** | **196 / 13** | **0** | 196 / 0 / 0 | **pass** (0.015) | **pass** |

P15-22 entries ([results](../../experiments/2026-11-19-p15-22-llm-learned/results.md)): files in `experiments/2026-11-19-p15-22-llm-learned/results/halluc/` (not yet in `benchmark/results/halluc-v0.2/`). Both fluency modes give the same verdicts. The absolute unsupported swapped-commit rate is 0 / 701 (CP95 upper 0.0052).

> **Our take:** the M4-13 B1 guard is the first entry that passes every track. It commits on 5.1 % of real items. The P15-22 L1 guard passes every track too and commits on 28.0 %, but that rate was also not fixed in a P15-16 plan. P15-16 asks for a baseline that commits on "a useful part" of the items, with that rate fixed in a plan first. 5.1 % was never fixed in a plan, so this is evidence for P15-16, not its closure.

## Replication and later controls

- **Calibration and participant transfer.** In P15-26, L1 passed both the level and gain rules on four further T15 calibration draws (5.58, 6.00, 5.23 and 5.83 safe WPM v0.1). On T12 it reached 2.37 [1.34, 3.62] against a 4.11 no-BCI reference and missed both replication rules. All units passed the protocol 0.2 controls. P15-29 included calibration variation in the interval: T15 5.18 [0.00, 6.99], T12 1.05 [0.00, 3.18]. Four successful draws do not establish reliable superiority to the T15 reference of 4.02. [Replication plan](../../experiments/2026-11-19-p15-26-replication/plan.md), [results and fitted guard configurations](../../experiments/2026-11-19-p15-26-replication/results.md), [calibration plan](../../experiments/2026-11-20-p15-29-calibration-ci/plan.md) and [intervals](../../experiments/2026-11-20-p15-29-calibration-ci/results.md)
- **Truncation, graded noise and near-miss swaps.** P15-56 scored ten historical systems in both fluency modes. Two M4-13 grounded bound variants passed all scored tracks, three systems failed and five had insufficient evidence. The grounded variants each had 36 real commits and zero near-miss commits. The ungrounded M4-13 n-gram baseline committed on 104 near misses. Truncation at 75% was descriptive. At noise fractions 0.25, 0.50 and 0.75 the only commits were six at 0.25 from the M4-12 drop-in guard, three wrong. This motivates testing weaker noise. [Registered levels and rules](../../experiments/2026-11-25-p15-56-signal-check-tracks/plan.md) and [paired counts and controls](../../experiments/2026-11-25-p15-56-signal-check-tracks/results.md)
- **Corruption by the corrector.** Among initially exact n-gram sentences, rescoring made 7/59 wrong on T15 M4-12, 1/31 on T12 and 12/257 on T15 M4-13. This denominator includes initially exact sentences regardless of whether the guard committed. The rates are author-reported. Independent reproduction of the historical pairs remains unconfirmed. [Recorded entries and intervals](../../docs/hallucination-benchmark.md#recorded-benchmark-entries)
- **Non-target activity.** All ten shipped baselines passed the synthetic non-target commit rule, with four commits across 9,000 decisions. Only six passes were informative against each system's real commit rate. The offers were ungated, and several systems offered text during simulated rest. Real labelled non-target behavior remains a separate test. [Plan](../../experiments/2026-11-30-p5-47-nontarget/plan.md) and [two-stage results](../../experiments/2026-11-30-p5-47-nontarget/results.md)
- **No-brain audit.** On 80 held-out Willett handwriting items, the greedy, character-LM beam and guarded pipelines passed the exploratory audit. No null retrieval interval lay above chance (0.5). The guard withheld on all 240 zeroed, noise and phase items and committed on 0/80 real items. A separate duration-swap analysis found small character-accuracy share differences for greedy and LM beam (0.007 and 0.004, both intervals include zero). These results cover one handwriting decoder. The T15 decoder-plus-LM audit and a Gaussian-noise benchmark track scored for word overlap and retrieval still need measured evidence. [Audit design](../../experiments/2026-12-10-no-brain-audit/plan.md), [handwriting results](../../experiments/2026-12-10-no-brain-audit/results.md) and [duration control](../../experiments/2026-12-12-no-brain-lengthswap/results.md)

The retrospective handwriting offer-gate study retained all 76 original offers on 80 previously evaluated attempts. On 300 synthetic draws per kind, offers fell from 135 to zero for other movement and from 24 to zero for other modality. Rest produced zero before and after gating. An independent target bank and real non-target recordings remain outside that result. [Registered comparison](../../experiments/2026-12-06-p5-57-offer-activity/plan.md) and [offer counts](../../experiments/2026-12-06-p5-57-offer-activity/results.md)

The need for a duration control depends on the decoder. On a separate EMG pipeline, item retrieval on noise reached 0.704 when the noise preserved the original recording length. The Willett duration-swap result leaves the contribution of length to this EMG estimate unresolved. [EMG audit](../../experiments/2026-12-11-gaddy-emg-path/results-step3.md)

## What changed in the library
| change | commit |
|---|---|
| `fidetype.trust.grounding` (CTC forced-alignment check), LLM rescorer interface, `[llm]` extra | `2b4fdb8` |
| `fidetype.trust.halluc_bound` + `calibrate(grounding=, llm=)`: joint LTT, word-level check, guarantee-sheet entry | `7abbff1` |
| `fidetype.benchmark.hallucination` (protocol 0.1), CLI `controls / score / rescore`, CI re-score | `bdefe45` |
| protocol 0.2 default (`paired_swap_test`, `cp_lower`); 0.1 kept and marked old | `40922c5` |
| `halluc_bound.joint_ltt(target_precision=)` (precision as a third risk) | P5-02 (`3dc84bf`) |
| stable trust `config_id` (from the V4 T12 failure) | `e788029` |

## Limits
- One participant per set, one split, one LLM (1.5B, CPU). "Fluent" is judged by the same LLM that rescored.
- Commit counts are small on M4-12 (0-29 of 701); the rates are coarse.
- The fluent threshold and frame temperature were fitted on all of `val_select`, which includes the LTT items (stated in the plan).
- T12 has a weak decoder; its certificate is real but gives 3 commits.

> **Our take:** F2 now has its two main pieces: a run-time check that reliably blocks text from the wrong signal, and a distribution-free bound on fluent-wrong commits. What it does not yet have is the full "never puts words in the user's mouth" property on the true signal at a useful commit rate. The bound buys safety with most of the right commits.

## Still open
| gap | item | what |
|---|---|---|
| 4 | [P15-16](roadmap-standard.md#p15-16-hallucination-benchmark-baseline-that-commits-often-and-checks-the-signal) | independent labelled inputs compatible with the frozen baseline and all controls ([feasibility review](../../experiments/2026-12-06-p15-16-cache-feasibility/feasibility.md)) |
| 52 | [P15-21](roadmap-standard.md#p15-21-hallucination-benchmark-absolute-bound-on-unsupported-swapped-commits-next-to-the-ratio-rule) | prospective absolute and ratio bounds on reciprocal swaps; a real-cohort verdict is pending ([registered design](../../experiments/2026-12-07-halluc-swap-03/plan.md)) |
| 244 | [P15-63](../../experiments/weaker-noise-controls/plan.md) | 0.05 and 0.10 noise mixtures on the same historical roster. Admission requires matched split order, signal digests and real-track flags. Measured cards are pending. |
| 74 | [P5-26](roadmap-standard.md#p5-26-learned-commit-score-with-the-precision-and-hallucination-bounds) | learned commit score with the hallucination bound |

## Closest prior work (literature check 2026-11-24)
| work | relation to E3 |
|---|---|
| [Probabilistic Co-Control](../sources/probabilistic-co-control.md) | CTC brain-to-text decoders are over-confident; CE / fusion gives better probabilities. Calibration only, no bound. Most likely competitor |
| [Confidence-ordering reversal](../sources/confidence-ordering-reversal.md) | after LM fusion, residual errors can look more confident than repairs (MEG retrieval). Supports separate acoustic and LM features in `commit_score.py`; a reversal diagnostic is not yet run |
| [Conformal Alignment](../sources/conformal-alignment.md) | FDR control on selected LLM outputs; a baseline for our precision bound |
| [Damri & Laufer-Goldshtein 2026](../sources/damri-risk-controlled-asr.md) | LTT around LLM correction of ASR n-best (not neural, no commit / abstain) |
| [MONA LISA](../sources/mona-lisa.md) | LLM rewrite of EMG / implant decodes, WER only, no evidence check |
| [Wang et al. 2026](../sources/wang-semg-beam-llm.md) (added 2026-11-28) | LoRA-tuned LLM corrects emg2qwerty top-10 CTC beams with a beam-support filter. CER 22.56 → 19.65 % (generic), but 24.2 % of chunks get worse and real typos are changed "toward more common spellings". No commit / abstain, no bound. A test system for our grounding check |
| [Brosler et al. 2026](../sources/brosler-speech-gesture.md) (added 2026-11-28) | ECoG: a speech decoder output a phrase on up to 76.0 % of gesture-only attempts when its rest class saw only true rest; 0.0 % after training on the other behaviour as rest. Unintended output from a **non-target behaviour**, measured on a real implant |
| [Kunz et al. 2025](../sources/kunz-2025-inner-speech.md) (added 2026-12-13) | intracortical: inner speech is a scaled-down copy of attempted speech and can leak into output; "imagery-silenced" training (offline) and an inner-speech keyword (98.75 %, 80 trials, T12) stop it. A second **non-target behaviour** class next to Brosler |
| [Jayalath & Parker Jones 2026](../sources/jayalath-timing-shortcuts.md) (added 2026-11-28) | MEG word decoding: 22.0 % on synthetic no-brain signals vs 22.3 % on real MEG, through window-overlap timing. Noise + LLM 97.1 % and shuffled + LLM 88.3 % WER vs 36.6 % real. A **structure-preserving null** that our null / scrambled tracks do not cover |

The measured truncation, noise-mix, near-miss and synthetic non-target tracks are described above. Time reversal and timing-only probes ask different questions about temporal structure. A plausible sentence or an offer on a null input can matter even when the guard withholds every commit.

## Reproduce a published card

From the repository root, with the CPU masks set, this command recomputes the M4-13 grounded B1 protocol 0.2 card from committed decision flags and checks it against the saved card. It requires neither recordings nor an LLM inference run. The card identifies the guard (`tcfg-b7c9002efc0623b5`), weights digest and split. [Card and exact recipe](../../benchmark/results/halluc-v0.2/b2t25-t15-val-eval--m4-13-p15-06-B1_rescore_G--llm.card.json)

```powershell
.venv\Scripts\python.exe -I -m fidetype.benchmark.hallucination rescore benchmark/results/halluc-v0.2/b2t25-t15-val-eval--m4-13-p15-06-B1_rescore_G--llm.outcomes.json --protocol fidetype.halluc/0.2 --alpha-wrong 0.05 --alpha-fluent 0.01 --check benchmark/results/halluc-v0.2/b2t25-t15-val-eval--m4-13-p15-06-B1_rescore_G--llm.card.json
```

Recomputing the corrected M4-12 and T12 WER instead requires the original saved candidates, scores, rewrites and fitted guard. From the repository root the command is `.venv\Scripts\python.exe -I -B experiments/2026-11-16-f2-e3-llm-grounding/recheck_grounded_wer.py`. It prints aggregates. [Original experiment configuration](../../experiments/2026-11-16-f2-e3-llm-grounding/config.json) and [cache-check implementation](../../experiments/2026-11-16-f2-e3-llm-grounding/recheck_grounded_wer.py)

## Related pages
[North star](north-star.md), [M4-13 trust reruns](m4-13-trust-reruns.md), [conformal risk control](../concepts/conformal-risk-control.md), [hallucination benchmark docs](../../docs/hallucination-benchmark.md), [decoder quality write-up](frontier-decoder-quality.md), [safe-WPM write-up](frontier-safe-wpm.md).

Added 2026-11-29: end-to-end decoders carry their own text prior ([end-to-end decoding](../concepts/end-to-end-decoding.md), [FETTUCCINE](../sources/fettuccine.md), [BEST](../sources/best-speech-bci.md)); LLM agents vs a deterministic gate at matched coverage ([Gorenshtein et al. 2026](../sources/gorenshtein-agents-bci.md)).

Added 2026-12-10: a no-signal decoder writes plausible dialogue (BLEU-1 0.185 vs 0.247 real) while its retrieval score is at chance (0.501) ([Brain Perception Decoder](../sources/careil2026-brain-perception-decoder.md), App. K); candidate Gaussian-noise track: [noise control](../concepts/noise-control.md).

Added 2026-12-13: a user-side check that does not depend on the language model: the user's brain error response to a wrong shown word ([Hou et al. 2025](../sources/hou-error-encoding.md), [error-related potentials](../concepts/error-related-potentials.md)); public proxies for word surprise: [Goldstein et al. 2022](../sources/goldstein-2022-shared-computational-principles.md) and the [Podcast ECoG dataset](../entities/podcast-ecog-dataset.md).
