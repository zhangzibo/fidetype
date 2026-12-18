> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# P19-17 results: word-level commit on the Gaddy path

Run 2026-12-18 under the frozen [prereg.md](prereg.md) with amendment A1 ([amendments.md](amendments.md)). Aggregates: [results/summary.json](results/summary.json). Test split: **third use, disclosed**; descriptive language only. **Not independently reviewed yet.**

## Threshold choice (dev, 199 items)

No τ on the grid reached a dev committed-word precision of 0.80 (or 0.90) for either rule. So both τ90 and τ80 fell back to **0.99** (prereg section 3). Dev at τ 0.99, char rule: precision 0.709, coverage 0.260.

## Test (98 items, 1,646 reference words)

| Rule | Committed words | Correct | Precision | CP one-sided 95 % lower bound | Session-cluster 95 % interval | Coverage | Commits on `zeroed` |
|---|---:|---:|---:|---:|---|---:|---:|
| **Char (primary), τ 0.99** | 431 | 317 | **0.735** | **0.698** | [0.698, 0.764] | 0.262 | 0 |
| N-best agreement (secondary), τ 0.99 | 1,437 | 583 | 0.406 | 0.384 | [0.367, 0.446] | 0.873 | 0 |
| Step-3 sentence guard (reference, M5) | 152 | 80 (0.5263) | 0.526 | — | — | 0.092 | 0 |

## Readings (prereg section 5)

| Rule | Result |
|---|---|
| CP lower bound 0.698 > 0.5263 | **word-level commit beats the sentence guard** on committed-word precision, and covers about 2.8 times more words (0.262 against 0.092). Descriptive: third use of the test split, one speaker |
| Lower bound ≥ 0.90 not reached | the path is **not yet usable for trusted commits**: about 1 committed word in 4 is wrong |
| `zeroed` commits 0 of 1,646 | the rule does not commit words without signal |

The n-best agreement rule is not useful here: the 10-best lists share most words, so agreement says little about correctness (the reason for the pre-freeze change to the char rule).

## What this means

The commit unit was the main defect of the step-3 guard (P19-18): with words instead of sentences, the same decoder gives committed text that is mostly right (0.735) at a quarter of the words. To reach a trusted level (0.90), the decoder must improve ([P19-19](../../wiki/questions/roadmap-standard.md#p19-19-stronger-gaddy-front-end-under-a-new-pre-registration)) or the confidence must be calibrated on more data. A new speaker ([P19-20](../../wiki/questions/roadmap-standard.md#p19-20-second-person-or-second-dataset-for-the-emg-path)) is needed for a non-disclosed test.
