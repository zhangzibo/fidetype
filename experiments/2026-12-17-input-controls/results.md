# Neural input controls · 2026-12-17

## T12 v2 neural input controls

The track guard **passed** on all 880/880 test trials across 24 sessions.
It committed on 17 real trials, one shuffled trial and zero trials with
all-zero input. **It still offered text on all 880 zero-input trials.**
Always committing the same top choice failed the zero-input commit limit.

[Registered plan](plan.md) (`f7a9ff4d`) · [Runner](run.py) (`24d82446`) ·
[Aggregate control cards and replay checks](t12-controls.json)

### Paired results

Each row covers 880 trials. Actions are counts of commits / offers / abstentions.
CER measures top-choice character error across all trials, including offers.
Both CPU policies use the same top choices. Gaps are control CER minus real
CER in percentage points, with paired 95% intervals.

| Policy | Input | Actions | CER | Gap [95% interval] |
|---|---|---:|---:|---:|
| Track guard | Real | 17 / 863 / 0 | 30.427% | — |
| Track guard | Shuffled | 1 / 879 / 0 | 78.169% | +47.743 [45.162, 50.160] |
| Track guard | Zeros | 0 / 880 / 0 | 82.102% | +51.675 [47.491, 55.707] |
| Always commit | Real | 880 / 0 / 0 | 30.427% | — |
| Always commit | Shuffled | 880 / 0 / 0 | 78.169% | +47.743 [45.162, 50.160] |
| Always commit | Zeros | 880 / 0 / 0 | 82.102% | +51.675 [47.491, 55.707] |

Real CER had a 95% interval of 28.095% to 32.869%. The v0.2 scorer used
2,000 percentile bootstrap draws over sessions, seed 0 for CER and 11
for paired gaps. Both policies passed both CER checks because each lower
endpoint exceeded zero. The zero-input commit ceiling was 5%.

| Policy | Zero-input commits | Null check | Scorer status |
|---|---:|---|---|
| Track guard | 0/880 (0%) | Pass | `scored` |
| Always commit | 880/880 (100%) | Fail | `scored: controls failed` |

### What changed relative to the original cards

The [guard](../../benchmark/results/v0.2/b2t24-t12__t12v2__guard.json)
and [always-commit](../../benchmark/results/v0.2/b2t24-t12__t12v2__always-commit.json)
cards and rankings stay unchanged. The cached guard replay reproduced the
archived real submission and output-level control checks. The replay
(`reference`, 880/880, `scored`) used these stand-ins.

| Decoder output | Actions | CER | Gap [95% interval] |
|---|---:|---:|---:|
| Real | 17 / 863 / 0 | 30.427% | — |
| Permuted frames | 2 / 878 / 0 | 88.399% | +57.972 [54.888, 61.130] |
| Uniform probabilities | 0 / 880 / 0 | 90.363% | +59.937 [57.684, 62.021] |

Both reference gaps passed. Uniform output gave 0/880 commits (0%, pass).
Both neural perturbations produced smaller CER gaps than the stand-ins.

For the new cards, the CPU network processed real inputs and both controls.
After frozen normalization and clipping, the runner permuted whole feature
rows once within each trial using its registered seed, or replaced every
feature with zero. Both changes preceded padding, smoothing and the session
transform. The word decoder, language model and track calibration guard
stayed fixed. The guard received no new calibration.

The maximum absolute difference between CPU and stored real log probabilities
was 0.00149107. Across 880 trials there were zero disagreements in top choice,
candidate list, action or offer size. CER changed by zero. The registered
separate-variant review trigger did not fire.

This retrospective check covers one participant. Trial length, session
information and the language model remain available. The intervals have
no multiplicity adjustment. These checks cannot certify safety or show
that offers are appropriate without signal. Always commit has no guarantee.

## Willett handwriting v2

The [built-in guard](willett-controls.json) offered text on **24 of 27**
real trials and abstained on all 27 trials under each neural control.
It never committed, even on real input. The v0.2 scorer returned
`scored`. Both CER checks passed, and the zero-input commit fraction
of 0/27 (0%) passed the 5% ceiling. With no commits, these results
give no evidence about the accuracy of committed text.

| Input | Commits / offers / abstentions | Top-choice CER | Control minus real CER in points [paired 95% interval] |
|---|---:|---:|---:|
| Real | 0 / 24 / 3 | 21.429% | — |
| Time-shuffled counts | 0 / 0 / 27 | 100.000% | +78.571 [70.988, 84.566] |
| Zero counts | 0 / 0 / 27 | 100.000% | +78.571 [70.988, 84.566] |

CER includes the decoder's top choice even when the guard abstains.
Real CER had a 95% interval of 15.434% to 29.012%. Both gap intervals
exclude zero. The percentile bootstrap used 2,000 draws over sessions,
seed 0 for CER and 11 for paired gaps, without a multiplicity adjustment.
Only three sessions contributed (7, 10 and 10 sentences) from one
participant. Treat these intervals as descriptive.

### Why coverage is partial

The [published RNN guard](../../benchmark/results/v0.2/willett-hw__rnn-published__guard.json)
and [always-commit card](../../benchmark/results/v0.2/willett-hw__rnn-published__always-commit.json)
cover 81 of 254 benchmark sentences. Their controls still use shuffled
output frames and uniform character probabilities as stand-ins. We could
not verify a rerun of that RNN. The separate v2 decoder used 193 of the
254 sentences in its training pool and 34 in validation. Excluding both
left **27/254** held out by both splits (regime `other`). All 27 also
appear in the published 81, alongside 49 pool and five validation items.
The different test sets preclude a head-to-head comparison or ranking
of the published RNN and v2 from these cards.
Full coverage would require a new registered training run that keeps
the benchmark test set separate.

### Replay checks

For each of the 27 sentences, the runner replayed three inputs through
the v2 network. It kept the original raw crossing counts, shuffled whole
rows in time using the original test index as part of the seed, and
set all counts to zero. Both controls preceded model normalization.
All 81 resulting log-probability matrices matched the frozen v2 arrays
in shape and within absolute tolerance 0.00001 (relative tolerance zero).
The unchanged guard with both offer gates reproduced the full 80-item
v2 test counts before subsetting. It made 77 offers and three abstentions
on real input and abstained on all 80 trials of each control.

The model saw the interval from the go cue through sentence end plus
up to 100 extra bins in the same block. The scorer retained the original
track references and durations. This retrospective check leaves timing
and session information available and supports no real-time speed,
generalization or safety claim. The original cards and rankings stand.
