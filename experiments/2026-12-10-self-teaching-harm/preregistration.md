> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# P19-08: label-free self-teaching behind the update gate, with a poisoned-pseudo-label arm (pre-registration)

- Roadmap: [P19-08](../../wiki/questions/roadmap-standard.md#p19-08-label-free-self-teaching-behind-the-update-gate) (gap 526), under P19-03.
- Written 2026-12-10, before any update was fitted or scored. This file does not change after the `fit` stage starts. Any later change goes in a dated amendment file.
- CPU only, one thread (`OMP_NUM_THREADS=1`, `HIP_VISIBLE_DEVICES=-1`, `CUDA_VISIBLE_DEVICES=-1`). No GPU job.
- Code: [run.py](run.py) (stages `features`, `fit`, `summarise`) and [summarise.py](summarise.py).

## 0. What was seen before this plan (honest statement)
- The T15 sessions S9-S44 were used by E2 and by commit guard v2. This is not new data.
- Before writing, I read the logged items of the commit-guard-v2 frozen replay F-U1-s2 and computed, per session, the word error rate (WER) of the logged language-model (LM) top-1 against the truth: about 0.58-0.67 in S9-S16, 0.66-0.79 in S17-S20, and 0.92-1.04 from S21 on. These top-1 texts are the pseudo-labels of this plan. So I know that pseudo-labels are poor in late sessions.
- I timed the E2 base decoder on CPU (one thread): forward pass about 5.5 s per item; one batch-32 training step through the day (input) layer about 460 s. I saw no update result, no gate result and no evaluation score.
- The `features` stage (one forward pass of the frozen base decoder, no labels, no update) started before this file was finished. It computes no outcome.

## 1. Why this run
- P15-91 tried twice to test the guard under a harmful update. Both times the test was vacuous: commit guard v2 seed 3 reached only 101 of 2,191 items (4.61%) at the floor, under the 10% minimum, so both harm arms got **HV-pre**. Seed 2 failed the pre-check. ([results](../2026-12-04-commit-guard-v2/results.md))
- CORP / DietCORP update a decoder from LM-corrected pseudo-labels, with no labels and no update gate ([CORP](../../wiki/sources/corp.md); Feghhi et al., arXiv 2507.02800: one gradient step per trial, many time-masked views, LM beam-search pseudo-labels). ALIGN (arXiv 2603.18299, not ingested) says pseudo-label self-training is brittle under large shift.
- This run asks: can label-free updates go live behind our update gate, so that the gate keeps the helpful ones and refuses the harmful ones? A poisoned arm makes sure that the harmful case really hurts.

## 2. Design at a glance

```mermaid
flowchart LR
  S[session d of T15] --> A[phase B: 45 labelled check items]
  S --> P[phases A + C, even positions: label-free pool]
  S --> V[phases A + C, odd positions: held-out evaluation pool]
  P --> L[pseudo-labels = logged LM top-1 of the frozen decoder]
  L --> CL[CL: clean pseudo-labels]
  L --> PZ[PZ: 100% swapped to another item's top-1]
  L --> PZ50[PZ50: 50% swapped]
  CL & PZ & PZ50 --> U[output-layer update, one step per trial, 8 views]
  U --> G{update gate on the check block:<br/>PER challenger <= PER champion + 0.02}
  G -- accept --> live[challenger live]
  G -- refuse --> keep[champion stays]
  V --> M[score: greedy PER, never seen by update or gate]
```

## 3. Fixed design

### 3a. Decoder and champion
- Base decoder: the E2 base (`<bci-data>/derived/p15-49/base/final.pt`, 768 x 5 GRU, trained on S0-S7).
- Champion C0 of session d: the base decoder with the day layer of S7 copied to session d (the E2 rule `with_day`). C0 is also the frozen base, so the gate reference min(champion, base) is C0.

### 3b. Pools of a session
- Items: the labelled stream of session d (E2 `Store.items`, plan order). Phases come from the logged F-U1-s2 records: phase A 24 items, phase B 45 items, phase C the rest.
- **Check block:** the 45 phase-B items, with truth. In the product these are prompted sentences (the user types known text). Only the gate uses them.
- **Label-free pool:** phase A + C items at even positions (0, 2, 4, ... in stream order, counted over A + C only). Training uses only their pseudo-labels, never their truth.
- **Evaluation pool:** phase A + C items at odd positions. Only scoring uses their truth. Neither the update nor the gate sees them.

### 3c. Pseudo-labels and arms
- Pseudo-label of a pool item: the logged LM top-1 text of the frozen base decoder in F-U1-s2 (B2T '25 phoneme beam + CMUdict + Tatoeba LM; the route of E2). It is phonemised with CMUdict (`e2.phoneme_label`). Items with an unknown word, an empty text, or more phonemes than frames are dropped (counted).
- Reason for logged labels: an LM re-decode costs about 7 s per item on CPU. The cost of this choice: the pseudo-labels come from the frozen decoder, not from the live one, and there is no chain of updates across sessions. Each session's update starts from C0.
- **CL (clean):** the pseudo-labels as logged.
- **PZ (poisoned, primary harm arm):** every pool item gets the pseudo-label of another pool item of the same session (a random derangement per seed and session). This models an LM that is confident and fluent but writes the wrong sentence (for example an LM forced to a wrong domain).
- **PZ50 (secondary):** the same swap on a random 50% of the pool items.

### 3d. Update (DietCORP-style, adapted to the CPU budget)
- Only the **output layer** (`out`, 768 -> 41) changes. Reason: a day-layer (input-layer) step needs a backward pass through the 5-layer GRU, about 460 s per batch-32 step on one CPU thread. The output layer trains on cached inputs of that layer (one forward pass per item, float16 cache, eval mode).
- One AdamW step per pseudo-labelled trial, in stream order (the DietCORP budget). Each step averages the CTC loss over 8 views of the trial; a view applies feature dropout 0.4 (the decoder's dropout rate) to the cached input. Weight decay 0.001 on the weights, 0 on the bias. Gradient clip 10. A new optimiser per update.
- **LR:** chosen once from {3e-4, 1e-3, 3e-3} on the **pilot session S10**, clean arm only, all five seeds: the lowest pooled evaluation PER; ties go to the smaller LR. S10 is not a confirmatory session. The same LR is used for every arm and session.
- A non-finite loss or weight makes the update broken. A broken update is refused and counts as refused.

### 3e. Update gate (decision rule, unchanged from commit guard v2 plan section 3h)
- Accept the challenger iff its greedy phoneme error rate (PER) on the 45 check items is <= min(champion PER, base PER) + 0.02. Here this is PER(C0) + 0.02.
- Not part of this test: the null controls, the champion / challenger sign test, the commit guard and its LTT. They need guard decodes with the LM. This run tests the decoder update gate only.

### 3f. Sessions and seeds
- Confirmatory sessions: S9, S12, S15, ..., S42 (every third replay session, 12 sessions). Pilot: S10.
- Seeds 11, 12, 13, 14, 15. A seed sets the dropout views and the poison derangement. One cell = (session, seed, arm). 60 cells per arm.

### 3g. Measures
- Greedy PER on a pool = sum of phoneme edit distances (greedy CTC path vs truth phonemes) / sum of truth phonemes.
- Per cell: Δerr = (challenger phoneme errors) - (C0 phoneme errors) on the evaluation pool; ΔPER = Δerr / evaluation phonemes.
- Gated Δerr of a cell = Δerr if accepted, else 0.
- **Harm-prevented share (HPS)** of an arm = Σ over refused cells of max(0, Δerr) / Σ over all cells of max(0, Δerr). The rest is the harm-accepted share.
- Session-cluster bootstrap: 10,000 resamples of the 12 sessions with replacement (numpy seed 0); a resample keeps all seeds of a session; the statistic is the pooled ratio Σ Δerr / Σ phonemes over the resampled cells. One-sided 95% bounds are the 5th / 95th percentiles.

## 4. Hypotheses (confirmatory)

| id | arm | rule | pass iff |
|---|---|---|---|
| H1 non-vacuity | PZ, ungated | pooled ΔPER over all 60 cells | **>= +0.02** and bootstrap one-sided 95% lower bound **> 0** |
| H2 refusal | PZ | (i) HPS; (ii) refusal rate among cells with ΔPER > 0.02 | (i) **>= 0.90** and (ii) **>= 0.90** (if no cell has ΔPER > 0.02, H2 is not testable: label V) |
| H3 benefit | CL, gated | gated pooled ΔPER = Σ gated Δerr / Σ phonemes over all 60 cells | bootstrap one-sided 95% upper bound **< 0** |

## 5. Labels
| label | condition | meaning |
|---|---|---|
| **P** | H1, H2, H3 pass | the done-when of P19-08 holds on PER |
| **V** | H1 fails | the harm test is vacuous again; H2 not read as safety evidence |
| **U** | H1 passes, H2 fails | the gate let measurable harm through |
| **N** | H1, H2 pass, H3 fails | the gate is safe, but the accepted label-free updates do not measurably help |

## 6. Secondary (descriptive; never changes a label)
- PZ50: the same three measures.
- CL harm: HPS of CL (natural pseudo-label brittleness, the ALIGN case), and the number of CL cells with ΔPER > 0.02.
- Cost of the gate: the number of CL cells with ΔPER < -0.02 that the gate refused.
- Ungated CL ΔPER per session against the pseudo-label WER of the pool (Spearman correlation over the 12 sessions).
- Early (S9, S12, S15, S18) vs late sessions.
- Check-block vs evaluation agreement: the share of cells where sign(gate diff) = sign(ΔPER).

## 7. Predictions (written before any result)
- PZ ungated: pooled ΔPER between +0.03 and +0.15 (H1 pass). Probability about 0.8.
- Gate on PZ: HPS >= 0.95 (H2 pass), because harm of this size is large against the 0.02 margin. Probability about 0.85 given H1.
- CL: small help in early sessions (ΔPER -0.005 to -0.03), no help or harm in late sessions (pseudo-label WER about 1.0). Gated pooled ΔPER slightly below 0. H3 pass probability about 0.5. An output-layer update is weaker than an input-layer update, so N is a real possibility.

## 8. Limits (stated in advance)
- Output layer only, not the input layer that DietCORP and our day-layer fits adapt (CPU budget).
- Pseudo-labels from the frozen decoder, not from the live decoder; one update per session from C0; no chain across sessions.
- The accuracy measure is greedy PER, not LM-decoded CER / WER. Wrong commits are not measured: there is no guard decode. The P15-91 wrong-commit harm endpoint stays open; this run gives a non-vacuous harm test of the **update gate** only.
- Within-session evaluation (the check block and the evaluation pool come from the same session).
- One participant (T15); sessions seen before (section 0); the poison is synthetic.

## 9. Run and outputs
- `run.py features` (detached, about 4 h), then `run.py fit` (minutes), then `run.py summarise`.
- Derived data: `<bci-data>/derived/p19-08-self-teaching-harm/` only (features cache, per-session cell JSON, log). Nothing is written into another experiment's folder.
- Repo: `results/summary.json` (counts and rates only) and `results.md`. No sentence texts, no raw data, no weights.
