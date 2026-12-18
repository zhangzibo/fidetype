> **Internal working notes for the AI-assisted workflow. Not user documentation.** To use Fidetype, start at the [README](../../README.md).

# P19-22: word-surprise signal pilot on Podcast ECoG (pre-registration)

**FROZEN 2026-12-18** before any neural signal of this data set was read by us. `freeze.json` holds the SHA-256 of this file and of `run.py`. A change needs a dated amendment. Not cold-reviewed before the freeze (owner: "just finish the remaining work"); the review runs on the results. Self-test on synthetic data passed (planted r 0.607, p 0.005; noise p 0.542). Written 2026-12-18. Roadmap item [P19-22](../../wiki/questions/roadmap-standard.md#p19-22-errorsurprise-signal-pilot-on-podcast-ecog) (gap 543). Code: [run.py](run.py).

## 0. What was seen before this draft

| Data | Seen | Effect |
|---|---|---|
| Stimulus files (`podcast_transcript.csv`, `stimuli/gpt2-xl/transcript.tsv` header and first rows, `performance.json`: GPT-2 XL top-1 accuracy 0.309) | yes | no neural data; the targets are fixed from these files |
| `participants.tsv`; the header and row count of `sub-01` `channels.tsv` (124 channels, a `status` column) | yes | channel selection rule only |
| Any neural signal of this data set | **no**, by us | Goldstein et al. 2022 and Zada et al. 2025 published results on these recordings: the effect direction is known from the literature (section 7) |

## 1. Question

Is there a single-word "surprise" signal in the ECoG response after a heard word, that a decoder could read on held-out words? This is the cheapest public proxy for an error signal: a brain response that says "that was not the expected word". For a BCI, such a signal could later flag a decoded word that the user did not expect.

## 2. Hypotheses

**H1 (primary).** Across the 9 participants, a ridge decoder on post-onset high-gamma predicts the **residual surprisal** of held-out words better than the same decoder on circularly shifted targets. Test: the mean over participants of the held-out Pearson r, against the null of 1,000 circular shifts (section 5). Pass: permutation p < 0.05 (one-sided).

**H2 (per participant).** The same test per participant; Holm over the participants that enter H1.

**Secondary (descriptive, unadjusted).**

| # | Quantity |
|---|---|
| S1 | One-sample t-test of the Fisher-z of r over participants (one-sided) |
| S2 | AUC of the held-out predicted surprisal for "GPT-2 top-1 wrong" vs "right" (first token, rank > 0 vs 0) |
| S3 | The same decoder per post-onset window (0–200, 200–400, 400–600 ms) |
| S4 | Pre-onset window (−400 to 0 ms) on residual surprisal (expected near 0: the word is not yet heard) and on the entropy of the next-token distribution (Goldstein: pre-onset activity relates to entropy) |
| S5 | Raw (not residual) surprisal |

## 3. Data

OpenNeuro ds005574 1.0.3 (CC0), local copy `<bci-data>/raw/podcast-ecog-ds005574/`. Nine participants listen to one 30-min story. Signal: `derivatives/ecogprep/sub-XX/.../*_desc-highgamma_ieeg.fif`. Channels: `status == good` in the participant's `channels.tsv`, and present in the file.

## 4. Targets and features

| Item | Rule |
|---|---|
| Words | one row per `word_idx` of `stimuli/gpt2-xl/transcript.tsv`; onset `start`, offset `end` |
| Surprisal | sum over the word's tokens of −log2(`true_prob`) |
| Top-1 wrong | the first token's `rank` > 0 |
| Entropy | the first token's `entropy` |
| Nuisance | word duration (`end − start`), number of letters and digits, gap from the previous word's offset, log2(1 + token count) |
| Residual surprisal | surprisal minus its OLS fit on the nuisance and an intercept (stimulus only; no neural data) |
| Word exclusion | onset within 1 s of the start or end of the recording; a non-finite target |
| Neural feature | per channel, z-score over the whole recording; per word, the mean in each window; post-onset feature = the three windows 0–200, 200–400, 400–600 ms stacked (3 × channels) |

## 5. Decoder and statistics

| Item | Rule |
|---|---|
| Decoder | ridge regression (numpy), features z-scored on the training fold |
| Folds | 10 contiguous blocks of words in time order (the story is one recording; no random split) |
| Ridge α | chosen per outer fold by 5 inner contiguous folds from {10¹, 10², 10³, 10⁴, 10⁵}, lowest inner MSE |
| Score | Pearson r between the held-out predictions (all 10 folds concatenated) and the target |
| Null | the target circularly shifted by k words, k drawn uniformly from [100, n − 100], 1,000 shifts (seed 0). The whole pipeline (inner α choice included) reruns per shift. This keeps the time structure of the target and of the signal |
| H1 group statistic | mean r over participants; null = mean over participants of the r for shift index j (j = 1..1,000; each participant has its own shift values) |
| p-value | (1 + #{null ≥ observed}) / 1,001 |
| AUC (S2) | Mann–Whitney AUC of held-out predictions; 95 % interval by 2,000 bootstrap draws over the 10 blocks |

## 6. Exclusions

| Rule | Level |
|---|---|
| Fewer than 20 good channels, or the file fails to load | participant: excluded from H1, reported |
| Fewer than 2,000 words after the word exclusion | participant: excluded, reported |

No exclusion depends on a score.

## 7. Readings

| Result | Reading |
|---|---|
| H1 passes | a word-surprise signal is decodable from single post-onset responses above a time-structure control, after removing duration and length. A perception result: it is not yet an error signal during BCI use |
| H1 fails, S5 passes | the decodable part is explained by duration and length |
| H1 fails, S5 fails | no single-word surprise signal at this resolution; numbers say why (r, AUC, the number of good channels) |

Prior evidence: Goldstein et al. 2022 report post-onset activity that rises for wrongly predicted words, peaking about 400 ms after onset (encoding analyses, electrode level). This pilot asks a different, harder question: **decoding** per held-out word. A pass is a replication-plus. A fail does not contradict them.

## 8. Cost and run

CPU only, 1 thread (`OMP_NUM_THREADS=1`, `HIP_VISIBLE_DEVICES=-1`, `CUDA_VISIBLE_DEVICES=-1`). It runs next to the preprint 1 audit. Output: `<bci-data>/derived/p19-22-podcast-surprise/` (per-participant JSON, no signal). Committed: `results.json` with aggregates only.

## 9. Threats

| Threat | Handling |
|---|---|
| Acoustic onset strength differs with surprisal | the nuisance terms remove duration and length; a full acoustic control is not in this pilot (stated) |
| Nine people, one story | per-participant H2; no claim beyond this story |
| Overlap of windows between close words | stated; the circular-shift null keeps the same overlap |
