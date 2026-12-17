# P14-12 · Published RNN with a frozen word unigram [partial: 81/254]

2026-12-16. Prospective correction on a previously reported subset.
Freeze this plan before scoring. Review and commit the implementation
before the coordinated CPU run. No new outcome was computed for this plan.
The [P6-02 report](../2026-11-16-p6-02-scorer/results.md) already gives
3/81 exact greedy sentences, a vacuous word-list guard and 59/81 beam
fallbacks. This is a descriptive entry, with no leaderboard change,
population claim, comparison of groups or success-dependent rerun.

## Inputs and checks

Use the [original producer](../2026-11-16-p6-02-scorer/run.py)
at 2b6a5177 as the specification. Do not invoke its writers.
Use the v0.2 willett-hw track split, adapter and benchmark normalization.
Require all split fingerprints, 254 test trials and the same 81 with
published closed-loop probabilities. Take the 195 closed-loop train
and validation trials in local unit order for calibration only. Exclude
the track cal split and all other trials. No neural refit, substitute
decoder or imputation for the missing 173. Labels in MAT and truth files
are unavoidable during roster verification. No reference, unit ID or
session feature enters the word model or candidate scoring.

Read-only pins (SHA-256), checked from file bytes before analysis

| Input | Digest |
|---|---|
| Ten original Datasets/*/sentences.mat files, hash of concatenated binary SHA-256 digests in sorted path order | bdff15e69f4a610c9377446e99ae97bc75e21620a58666898824922866e14161 |
| P6-02 derived truth, willett-hw.jsonl | 4053c5930a80ba27ad6ad49395cc78255844d29b233ad470ed020f05d709e01c |
| English Tatoeba export from the original trust config | 1a2d75ac07aa5d035bff4e2bf053139dfd3b1f1645f6fd3d76fc852cc9ef6020 |

## Fixed correction

Use P6-02's English export parser (Tatoeba contributors, CC BY 2.0 FR
default). Count whitespace tokens in lowercased third TSV fields containing
only the 31 adapter characters. Keep the 50,000 most frequent tokens
with first occurrence breaking ties. Discard lower ranked counts.
Let N be the sum of the retained counts. Give one unknown category
a count of one before add-one smoothing over 50,001 classes. The
denominator D is N + 1 + 50,001 = N + 50,002.
No study words are added. External text may overlap prompts as the
[earlier audit](../2026-11-20-p15-38-e1-lm-willett-blocked/results.md)
warns. Only token frequencies survive here, with no stored sentences or
cross-word context. No claim of an unseen vocabulary or corpus.

Use the P6-02 float32 CTC input. Score the final n-best emitted by
the guard's decoder after its default frame calibration, before action
selection, including withheld items. The custom decoder reads nonblank
columns of even rows only, the original character slots. Form greedy
tokens using first-maximum ties and fixed greedy spaces, collapsing
whitespace. Keep every greedy token even if unknown. Also consider
in-vocabulary tokens obtained by replacing exactly one character with
one of the next two highest nonspace characters there (adapter order
breaks ties). Include punctuation as typed. No length or boundary repair.

Rank by sum of character log probabilities plus 0.4 times the sum of
natural log unigram scores. A known token of count c scores (c + 1)/D.
Every unknown spelling maps to the same unknown category and receives
2/D, the singleton score. This is a ranking convention. It defines
no probability distribution over unknown spellings. Ignore constant space scores. This
subunit weight tempers the prior on common words. Return the ten best
distinct sentences or all if fewer, highest score first, lexical ties.
Keep the best ten partial combinations at each token. No tokens gives
empty top text and no candidates. No parameter selection.

## Guard and paired evaluation

Use fidetype.trust.calibrate with the custom decoder on the 195 earlier
streams, intended texts, CTC vocabulary, blank zero, log probabilities,
0.1 s frame period, seed 0, alpha 0.05, delta 0.1, all other policy
defaults. Require the 49/73/73 fit, policy and learn-then-test split.
If calibration returns a guard, freeze it before test decisions.
Report feasibility, threshold,
calibration commits and errors on the last 73 and built-in control counts.
An infinite threshold or infeasibility means a vacuous guard. A finite
feasible threshold with no test commits has zero observed coverage.
This targets marginal wrong commits under assumptions including
exchangeability, uncertain across sessions. It gives no precision claim.

If calibration raises NullControlError, report **refused** with the
cause, control counts, denominators and allowed counts from the exception.
Report the attached sheet's split, threshold, feasibility and calibration
counts only as diagnostics on the rejected candidate. Stop if the sheet
is missing or the split differs. No guard exists in this branch. Never
retry, relax controls or use the rejected candidate. Report decoder-only
metrics for all three conditions via the same frozen callback on the
float32 CTC frames promoted to float64 (temperature 1, no stream_texts).
Use its first text or empty text for an empty list. All test actions,
coverage and commit errors are unavailable, including on controls.
Refusal is distinct from a returned guard with zero commits.

Replay the same 81 items in track order, real then both P6-02 controls
per item. Before CTC conversion shuffle the 31-column probability rows
with NumPy default_rng seeded by the first eight hex digits of SHA-256
of the UTF-8 track unit hash, or replace them with uniform 1/31 rows.
Use the same frozen decoder and, if returned, guard for all three. Both controls retain
length and operate on decoder output. Neither tests a neural-input null.

For each condition report greedy and corrected exact sentence counts
and rates, pooled character edits / reference characters, gains and
losses in exact matches. Only for a returned guard report actions,
wrong commits / 81 and errors
among commits (undefined at zero). Compare actual committed text.
Require greedy exact 3/81 on real and all three greedy CERs within
1e-10 of the [published card](../../benchmark/results/v0.2/willett-hw__rnn-published__always-commit.json).
Report all directions including worse performance. Stop on any mismatch.

Use one isolated CPU thread with both GPU masks −1, no bytecode writes,
one session at a time and in-memory processing only. No private caches,
trial exports or console text from recordings. Only aggregate results
and file digests may leave memory. No benchmark writes. Any change
requires a dated amendment before the affected analysis.
