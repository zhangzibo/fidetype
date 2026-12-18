> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# P19-22 results: word-surprise pilot on Podcast ECoG

Run 2026-12-18 under the frozen [prereg.md](prereg.md) with amendment A1 ([amendments.md](amendments.md)). Aggregates: [results/summary.json](results/summary.json). **Not independently reviewed yet.**

## Pre-registered result

| Test | Result |
|---|---|
| H1: mean held-out r over 9 participants, post-onset ridge on residual surprisal, vs 1,000 circular shifts | **pass**: r = 0.212; null mean −0.028, null 95th percentile −0.014; p = 0.001 (the smallest possible) |
| H2: per participant, Holm | **pass in 9 of 9**: r 0.111 to 0.281; every Holm p = 0.009 |
| S1: t-test of Fisher-z over participants | t = 12.5, p < 10⁻⁶ |
| S2: AUC, GPT-2 top-1 wrong vs right | mean 0.602 (range 0.545 to 0.631); every 95 % interval above 0.5 |
| S3: r per post-onset window (mean) | 0–200 ms 0.137; 200–400 ms 0.163; 400–600 ms 0.136 |
| S5: raw surprisal | mean r 0.236 |
| S4: **pre-onset** window (−400 to 0 ms) | residual surprisal: mean r **0.140** (0.078 to 0.190); entropy: mean r 0.063 |

By the pre-registered reading (section 7): "a word-surprise signal is decodable from single post-onset responses above a time-structure control, after removing duration and length."

## What limits the reading

| Finding | Meaning |
|---|---|
| S4 was expected near 0. It is 0.140, about two thirds of the post-onset value | the decoder reads something about word *n* **before** word *n* is heard |
| Words are close: median onset-to-onset 0.230 s; 76 % of gaps are under 0.4 s | each window holds 2 to 3 words. The pre-onset window holds the previous words; the post-onset window holds the next ones |
| The lag-1 autocorrelation of residual surprisal is only 0.077 | carry-over from the previous word's surprisal explains only a small part of S4 |
| The 0–200 ms window is nearly as strong as 200–400 ms | the published surprise response peaks near 400 ms (Goldstein 2022). An early effect suggests word-class or acoustic structure, not only surprise |

**Our reading.** The ECoG response carries word-level information that predicts LLM surprisal on held-out parts of the story, in all nine people. The pilot does **not** show that this is a surprise response to the heard word: a large part is readable before the word starts. A likely cause is sentence structure (for example, a short function word often comes before a high-surprisal content word), and the brain response to the neighbouring words carries it. So this is not yet an error signal.

## What it means for the error-signal idea (D-39 stage 2)

| Question | Answer from this pilot |
|---|---|
| Is there word-level information about predictability in single responses? | yes, robustly (9 of 9) |
| Is it a post-hearing surprise signal that could flag a wrong decoded word? | not shown; the pre-onset control fails to separate it |
| Is single-word detection good enough for a BCI flag? | no: AUC about 0.60 for a top-1 wrong word |

## Next (a new pre-registration, not a change of this one)

1. Add the surprisal of the previous and the next two words and a word-class code to the nuisance terms. Test post-onset minus pre-onset in one model.
2. Use a time-resolved decoder (50 ms steps) to find when the information appears relative to onset.
3. Keep the circular-shift null and the contiguous folds.
