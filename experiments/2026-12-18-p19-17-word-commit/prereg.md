> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# P19-17: word-level commit on the Gaddy path (pre-registration)

**FROZEN 2026-12-18.** `freeze.json` holds the SHA-256 of this file and of `run.py`. Not cold-reviewed before the freeze (owner: "just finish the remaining work"). Written 2026-12-18. Roadmap item [P19-17](../../wiki/questions/roadmap-standard.md#p19-17-word-level-or-phrase-level-commit-on-the-gaddy-path) (gap 538). Code: [run.py](run.py).

## 0. Exposure (honest statement)

| Data | Earlier use | Here |
|---|---|---|
| Gaddy `dev` split | P19-09 step 3 (guard fit, smoke), preprint 1 dev runs | threshold choice |
| Gaddy `test` split (98 items with text) | P19-09 step 3 test, preprint 1 audit (running) | **third use, disclosed**: descriptive language only. No fresh held-out set exists for this speaker ([P19-20](../../wiki/questions/roadmap-standard.md#p19-20-second-person-or-second-dataset-for-the-emg-path)) |

Before the freeze, one dev item (the first of one session) was decoded to check the interface. It showed that the 10-best scores give the top hypothesis most of the weight (gap 1.9 to the second), while the decoder's `char_confidences` spread from 0.02 to 1.0. So the primary rule was changed to the character rule; the 10-best rule stays as secondary. No correctness of any word was computed.

## 1. Question

At sentence level the step-3 guard committed 16 test sentences, 0 exact; committed-word precision 0.5263 ([results-step3.md](../2026-12-11-gaddy-emg-path/results-step3.md)). Can a word-level commit rule give committed words that are mostly right, and how many words does it cover?

## 2. Pipeline (frozen code, imported read only)

Signal → F1g front end → B0 phoneme-word decoder, tier L1 of the preprint 1 face-EMG adapter ([ge.py](../2026-12-13-preprint1-lm-share-audit/adapters/ge.py): lm_weight 2.0, 10-best with scores). No language-model rescoring. CPU, torch environment, 1 thread.

## 3. Word rule

| Item | Rule |
|---|---|
| Text form | lower case; keep a–z, digits, apostrophe and space |
| Hypothesis weights | softmax of the 10-best `score` values (temperature 1) |
| Word confidence (primary, "char") | for word *k* of the top hypothesis: the mean of the decoder's `char_confidences` over the characters of that word |
| Word confidence (secondary, "nbest") | for word *k* of the top hypothesis: the total weight of the hypotheses whose minimum word-edit alignment with the top hypothesis maps *k* to the same word (the top hypothesis counts) |
| Commit | word *k* is committed if its confidence ≥ τ |
| Correct | a committed word is correct if the minimum word-edit alignment of the top hypothesis with the reference maps it to the same word |
| τ grid | 0.50, 0.55, …, 0.95, 0.99 |
| τ choice (dev only) | **τ90**: the smallest τ with dev committed-word precision ≥ 0.90 and ≥ 20 committed dev words; if none, 0.99. **τ80**: the same with 0.80 (secondary) |

## 4. Measures (test, descriptive)

| # | Measure |
|---|---|
| M1 | Committed-word precision at τ90, with the one-sided 95 % Clopper–Pearson lower bound (words treated as independent) and a session-cluster bootstrap 95 % interval (10,000 draws) |
| M2 | Coverage: committed words / reference words |
| M3 | The same at τ80 |
| M4 | Null: committed words on `zeroed` input (zeros, own duration) at τ90; expected about 0 |
| M5 | Reference: the step-3 sentence guard (precision 0.5263; its coverage from the stored rows) |
| M6 | M1 to M4 for the secondary "nbest" rule |

## 5. Readings

| Result | Reading |
|---|---|
| M1 lower bound (CP) > 0.5263 | word-level commit beats the sentence guard on committed-word precision (descriptive, third use of the test split) |
| M1 lower bound ≥ 0.90 is not reached | the path is not yet usable for trusted commits; report precision and coverage |
| M4 above 5 % of the test reference words | the rule commits words without signal: not usable |

The roadmap done criterion is met by reporting M1 and M2 against the sentence guard, whatever the outcome.

## 6. Cost

About 300 front-end passes (dev, test, zeroed test). CPU, 1 thread, next to the preprint 1 audit. Output: `<bci-data>/derived/p19-17-word-commit/` (aggregates and per-item counts, no text). Committed: `results/summary.json`.
