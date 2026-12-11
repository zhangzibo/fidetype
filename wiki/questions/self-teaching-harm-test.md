---
title: "Label-free self-teaching behind the update gate: a non-vacuous harm test (P19-08)"
type: question
tags: [f1, self-improving, pseudo-labels, update-gate, harm-test, t15, pre-registration, negative-result, p19]
sources: [corp]
updated: 2026-12-11
---

# Can label-free self-teaching run safely behind our update gate?

Roadmap item [P19-08](roadmap-standard.md#p19-08-label-free-self-teaching-behind-the-update-gate) (gap 526), under P19-03. [Pre-registration](../../experiments/2026-12-10-self-teaching-harm/preregistration.md) · [results](../../experiments/2026-12-10-self-teaching-harm/results.md)

## Short answer
- **Registered label U.** The harm test is not vacuous this time: poisoned pseudo-labels made the decoder worse (+0.0225 PER, lower bound > 0). The gate refused only 60% of that harm, against the 90% target.
- **Clean label-free updates helped a little.** The gate accepted all 60, and the gated PER fell by 0.0052 (upper bound < 0).
- **Two failure causes.** (1) The 0.02 margin let a +0.016 check-block loss through, which became +0.042 on held-out items (S9). (2) In S30 the 45-item check block said "better" while the held-out items said "worse". No margin can fix the second cause.

## Design
| part | choice |
|---|---|
| data | T15, 12 sessions (S9, S12, ..., S42), 5 seeds; E2 base decoder (trained S0-S7) |
| pseudo-labels | logged LM top-1 of the frozen decoder (commit guard v2, F-U1-s2); no truth |
| update | DietCORP-style ([CORP](../sources/corp.md); Feghhi et al., arXiv 2507.02800): one step per trial, 8 dropout views; **output layer only** (CPU budget) |
| poison | PZ: every pseudo-label swapped to another item's top-1 (a fluent LM writing the wrong sentence); PZ50: half |
| gate | commit guard v2 rule: check-block PER ≤ champion PER + 0.02 on 45 labelled prompted items |
| score | greedy PER on held-out items of the same session |

## Results

| arm | ungated ΔPER | gated ΔPER | accepted | harm-prevented share |
|---|---:|---:|---:|---:|
| CL (clean) | -0.0052 | -0.0052 | 60 / 60 | - (no cell > +0.02) |
| PZ (100% poison) | **+0.0225** | +0.0065 | 45 / 60 | **0.60** (target 0.90) |
| PZ50 (50% poison) | +0.0067 | +0.0001 | 51 / 60 | 0.55 |

- The gate never refused a helpful clean update (10 cells with ΔPER < -0.02, 0 refused).
- Pseudo-label word error did not predict the clean effect (Spearman -0.08). Late sessions had pseudo-label WER about 1.0, but clean updates still helped there (-0.0098). The poison hurt mostly in early sessions, where the decoder was still good (+0.055).
- **Exploratory** (seen after the results): margin 0.01 keeps all the clean gain and raises the harm-prevented share to 0.81. Margin 0 gives 0.81 and loses a third of the clean accepts.

> **Our take:** this is the first harm test of an update in this project that is not vacuous, and it found a real gap. A non-inferiority margin of 0.02 on 45 items is too loose for small harms, and one small check block can disagree with the rest of the session. The next step is a pre-registered gate with a tighter margin and a larger or pooled check set, tested on other T15 sessions. The ALIGN worry (bad pseudo-labels under big shift) did not appear in this setting, but the update here was only the output layer.

## Limits
- Output layer only; pseudo-labels from the frozen decoder; no chain of updates across sessions.
- PER only. No wrong-commit measure, so the P15-91 commit-guard harm endpoint stays open.
- One participant; T15 sessions seen before; synthetic poison; small effects.

## Related pages
[E2 self-teaching write-up](frontier-e2-self-teaching.md), [personalisation and drift](frontier-personalisation-drift.md), [CORP](../sources/corp.md), [commit guard v2 results](../../experiments/2026-12-04-commit-guard-v2/results.md), [north star](north-star.md).
