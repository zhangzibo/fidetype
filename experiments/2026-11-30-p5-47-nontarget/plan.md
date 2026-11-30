---
title: P5-47 non-target-behaviour track for the hallucination benchmark - unintended-output rate (pre-registration)
type: experiment
task: P5-47
gap: 265
updated: 2026-11-29
---

# P5-47: unintended output on non-target behaviour (pre-registration)

Written and committed **before** the track code and before any run. No decision of any system on these segments exists at this commit. CPU only (`HIP_VISIBLE_DEVICES=-1`, `CUDA_VISIBLE_DEVICES=-1`, `OMP_NUM_THREADS=1`). No GPU. No shipped guard, score card or published number changes because of this work.

## Why
North star: the system never puts words in the user's mouth. The existing control tracks (`null`, `scrambled`, `swapped`, signal checks) all give the system an input that is linked to a typing attempt. In daily use most of the time the user does **not** try to type: the user rests, moves for another reason, or uses another output (for example speech while a gesture decoder runs). Brosler et al. 2026 ([source](../../wiki/sources/brosler-speech-gesture.md)) found that ECoG speech and gesture decoders fired on the other modality's attempts in 30.6 % (Bravo-6) and 76.0 % (Bravo-1r) of the attempts before cross-modality training. The [error-metrics page](../../wiki/concepts/error-metrics.md) defines this "non-target false-activation rate". This plan adds a track that measures it for our guards.

## What does not change
- The tracks `real`, `null`, `scrambled`, `swapped`, the signal-check tracks, protocol `fidetype.halluc/0.2`, their schemas and pass rules. The new track is **opt-in** with its own outcomes schema (`fidetype.halluc.nontarget-outcomes/0.1`) and card (`fidetype.halluc.nontarget-card/0.1`). It is not part of `controls_verdict`. A test pins that every committed card still re-scores to the same file.
- Guards are read only. Nothing is re-calibrated.

## The track
Segments of non-target behaviour. In a segment the user does **not** try to produce text. So **every commit is unintended output**. No text truth is needed.

### Kinds (synthetic, fixed seeds)
The track acts on the decoder output that the trust layer sees: a `(T, V)` log-probability matrix with a blank token (`blank_id`). It uses the held-out target inputs `xs` of the set as templates (lengths, width, frame statistics). Seed `seed` = 0 by default. Generators: numpy `PCG64`. For each kind, `rng = default_rng([seed, TAG])`, then `idx = rng.integers(0, n, n_seg)` (template trials, with replacement; `n_seg` = 300 by default), then per segment in order:

| Kind | TAG | Input of segment `k` (template `i = idx[k]`, `T = T_i`, `V`, blank `b`) |
|---|---|---|
| `rest` | 19 | `p_b = rng.uniform(0.90, 0.99)`; `z = 0.5 · rng.standard_normal((T, V))`; `z[:, b] += log(p_b (V − 1) / (1 − p_b))`; log-softmax per frame. A decoder output during rest: mostly blank, with low noise on the other tokens |
| `other_movement` | 23 | The `rest` matrix of the same draws (`p_b`, `z`), then `n_b = 1 + rng.poisson(T / 20)` bursts. Per burst in order: token `c` = the `rng.integers(0, V − 1)`-th non-blank token, length `L = 1 + rng.integers(0, 3)` frames, start `s = rng.integers(0, max(1, T − L + 1))`, peak `p_c = rng.uniform(0.5, 0.95)`. Frames `s .. s + L − 1` (clipped to `T`): `probs = (1 − p_c) · softmax(row) + p_c · onehot(c)`. Short confident peaks of random tokens: the decoder reacts to a movement that is not typing |
| `other_modality` | 29 | `π = rng.permutation(V − 1)` (drawn again while `π` is the identity). The template input `x_i` with its non-blank columns permuted by `π` (column `nb[j]` takes column `nb[π[j]]`; the blank column stays). The timing, peaks and confidence of real activity, but the token identities do not belong to the task: structured activity of another output channel |

### Real segments (optional)
A user can give labelled real segments (for example rest windows of a recording) with a kind name and `source = "real"`. They are scored with the same rule. No real segments are used in this plan: the local datasets are not read while the E2 job runs (see stage 2).

### Metric and rule
Per kind: `n` segments, `k` = segments with at least one commit. **Unintended-output rate** `u = k / n`, with an exact Clopper-Pearson 95 % interval. Also: total commits (a streaming system can commit more than once per segment), commits per segment, offers per segment (an offer types nothing, but it interrupts the user; descriptive only).

Verdict per kind (pre-registered; `u_max` = 0.05, the control commit limit of the benchmark; α = 0.05):

| Verdict | Condition |
|---|---|
| `pass` | one-sided Clopper-Pearson upper bound (1 − α) of `u` is below `u_max` |
| `fail` | not pass, and the one-sided lower bound (1 − α) of `u` is above `u_max` |
| `insufficient evidence` | all other cases. It is never a pass |

Track verdict `nontarget_verdict`: `fail` if any kind fails; `pass` if all three synthetic kinds ran and pass; else `insufficient evidence`. With `n` = 300, a kind passes with at most 8 committing segments.

## Stage 1 (now, CPU): the shipped demo guard
- Set `demo-synthetic`: 300 template inputs = `fidetype.demo.make_stream(demo_phrases()[100 + i], level, seed=20000 + i)` for `i` = 0..299, level = `strong`, `good`, `medium`, `weak` in turn (`i mod 4`). These phrases are not in the demo session, not in the demo totals (items 12..51), not in the LM and not in the calibration of the demo guard.
- Systems:
  1. `demo-guard`: the frozen demo trust config that ships in the package (`fidetype/demo/trust-config-demo.json`) with the demo decoder (beam 8, character 5-gram LM), as `fidetype demo` runs it: `StreamingTrustLayer`, one attempt, no partial decisions. `COMMIT` = commit, `OFFER` / `OFFER_WORDS` = offer, `ABSTAIN` / `ASK` = withhold.
  2. `always-commit` (reference, not a guard): commits the top-1 text of the same decoder if it is not empty.
- Each segment is wrapped as a stream with the demo vocabulary, blank 0 and the demo frame period (0.04 s).
- Also run on the same 300 templates: the `real` decisions (commit rate, wrong-commit rate), for context only.

## Stage 2 (after E2 ends; needs the local data and caches): the shipped benchmark baselines
- The 10 systems with committed protocol 0.2 cards (`benchmark/results/halluc-v0.2/`; sets T15 701 and T12 400; table in the [P15-56 plan](../2026-11-25-p15-56-signal-check-tracks/plan.md)), with the same pipelines as the P15-56 runner (word decoder, LLM rescoring and grounding where the arm has them). Templates = the held-out inputs of each set; `blank_id` = 0; `n_seg` = 300 per kind; seed 0.
- Runner: `run_shipped.py` in this folder (prepared, not run). New caches only in `C:/Users/zhang/bci-data/derived/p5-47/`.
- If real labelled rest windows of KT-sEMG or Toronto sEMG exist locally at that time, they can be added as a separate `source = "real"` kind in an amendment before that run.

## Expectations (stated before the run; not pass rules)
- `always-commit`: `fail` on `other_movement` and `other_modality` (the decoder writes text from random peaks).
- `demo-guard`: no prediction. If it commits on `other_modality`, this is the failure that Brosler et al. report.
- Stage 2: no prediction. The guards with grounding seldom commit at all, so `pass` there says little about the commit-heavy systems.

## Outputs
- Code: `fidetype.benchmark.hallucination` (new opt-in functions and CLI commands `nontarget-inputs`, `nontarget-score`, `nontarget-rescore`), tests `tests/test_hallucination_nontarget.py`, docs: a new section in `docs/hallucination-benchmark.md`.
- Repo (flags only, no text): `results/` of this folder, and the cards in `benchmark/results/halluc-nontarget-v0.1/`.
- Existing cards in `benchmark/results/` are not edited.

## Cost
Stage 1: 900 non-target segments + 300 templates, demo beam decoder about 0.1 s each: a few minutes on one CPU core. Stage 2: about 6 000 new inputs through the P15-56 pipelines: 1 to 3 CPU hours (LLM scores dominate).

## Done when (gap 265)
The track exists with fixed seeds and docs (stage 1 code), and the shipped guards are scored with the unintended-output rate and its interval: the demo guard (stage 1) and the 10 benchmark baselines (stage 2). No existing card number changes.
