# P5-29 · T12 replication of streaming and hybrid prefix commits

2026-12-17. **Fix hybrid λ_mid = 0.99.** There is no search over this
value. This plan precedes any T12 checkpoint decode, timing probe or
new analysis for this replication. Only prior reports, producer code,
cache availability, metadata and file hashes were inspected. Require
independent review and commit before running. Amend before any affected
work. No change to the release, metric or benchmark.

## Question and prior evidence

Does the [P5-28 hybrid](../2026-11-19-p5-28-hybrid-prefix/plan.md)
improve reading-adjusted safe WPM over a single end decision on T12?
How early are its words, and how does the [P5-27 stream](../2026-11-18-p5-27-streaming-prefix/plan.md)
compare? On T15 the midpoint came from the same certification items.
Here it transfers unchanged across participants. The T12 comparator
and split were already studied in [P5-24](../2026-11-18-p5-24-prefix-commits/results.md).
This is a prospective policy replay on a reused benchmark. One
participant, repeated sessions, prior model selection and possible
drift limit inference. No group-effect test, new dataset, downstream
deployment claim or joint guarantee over arms.

## Frozen inputs and timing

Use the SDK and historical helpers at `9ad24b81`. Reuse the
[T12 v2 prep](../2026-11-13-confirmatory-t12-v2/prep.py),
[causal GRU](../2026-11-13-confirmatory-t12-v2/train_decoder.py)
and [cached output](../2026-11-13-confirmatory-t12-v2/decode.py).
Only read existing derived files and decoder assets. Confirm the
checkpoint digest and configuration in cache metadata. Verify the
file pins in [run.py](run.py) before opening the model cache. No
torch, model inference, corpus rebuild or raw neural reads.
The metadata pins attest to the cached producer, not a fresh proof
of bitwise equivalence to online inference.

Use only the pool part. Keep preparation order and original within-session
order. Require 480 calibration items from fit_a and calibration sessions
and 400 evaluation items from test sessions. Validate the session files,
counts, phoneme symbols, normalized finite 41-column log probabilities
and frame lengths against the original bin counts. Read test scores
only after fitting and null checks. Joint metadata and text containers
exist, but no evaluation reference or historical decision enters fitting.

Pool trials use rolling normalization from earlier trials. Smoothing is
left-padded and the recurrent layers are unidirectional. The first n
output frames consume 32 + 4(n−1) bins of 20 ms, unlike the T15 patch
of 14. Require floor((bins−32)/4)+1 frames and at least one full patch.
Truncate after every six frames (0.48 s steps, first at 1.04 s) and at
the last frame count, once. Assign the final decision to measured trial
end, including bins beyond the last full patch. The replay knows the
end marker. Re-decode each truncated distribution as a whole utterance.
Report compute separately. Neither compute nor a forecast of the end
time enters the neural clock.

Use the [P14-03](../2026-11-16-p14-03-replay-validation/run.py)
T12 decoder recipe. Phoneme beam and lexicon defaults from the original
trust config, LM weight 1, edit penalty 12, word bonus 3, character
6-gram plus twice the Tatoeba word trigram. Use the existing word
counts, dictionary and LMs. No carry-over of a later prefix into an
earlier checkpoint. Clear the decoder's per-stream cache before calling
it, and bound memoization by exact input bytes.

## Three arms and two controls

- Single. Refit the P5-24 learned prefix guard with the SDK defaults,
  phoneme targets, 0.08 s frame period, seed 0, α = 0.05, δ = 0.10.
  One decision at trial end. Compare held-out actions and normalized
  committed texts to the frozen P5-24 decisions after evaluation.
- Stream. Fit the P5-27 19-feature sign-constrained model, L2 = 1,
  on all checkpoints and prefix lengths of fit plus policy items.
  Include stability, end and open-word features. Use the running
  minimum over prefix lengths. Certify one threshold across all times.
- Hybrid. Use the same fitted stream score before the end at 0.99
  and the single guard's 16-feature prefix score at the end.
  Certify λ_end **jointly** on the whole trajectory at that fixed
  midpoint. Never select the midpoint using T12's stream threshold.
  As a reference only, disable mid commits and check the resulting
  end threshold and decisions against single. Report reference
  discrepancies without changing any arm.

Use NumPy default_rng(0) permutation of calibration trials only.
The SDK split is 120 fit, 180 policy and 180 Learn then Test (LTT).
Learn scores on the first 300. For each streaming policy certify on
the same final 180 under the SDK fixed sequence 1.00 through 0.00
by −0.01, exact one-sided binomial LTT, α = 0.05 and δ = 0.10.
These are separate marginal assessments under exchangeability.
An infeasible hybrid disables both thresholds. Keep infeasible arms
in the report. No alternative settings or best-arm selection.

Commits only append. A conflicting decode cannot revise prior words.
Check event chains. A trial is wrong if any prefix does not equal the
corresponding initial truth words, or a complete commit differs from
the entire truth. Verify against final committed text. Offers and
withholds incur zero loss. Report wrong trials / all and / committing
trials (undefined if none), thresholds, calibration counts and status.
Report two-sided exact Clopper–Pearson 95% intervals on the marginal
rate. Mark a clear violation when the lower endpoint exceeds 0.05.

Keep the base guard's SDK control checks. For both stream and hybrid
use the same 300 near-uniform and 300 frame-permuted inputs from
stream_commit.null_control_inputs on calibration streams, seed (0,527).
Decode the full checkpoint schedule, using the specified scale. Count
trials with any commit. Allow at most 15 per control. Report both
counts. A failed control refuses that arm, with no test metrics or
retry. A base refusal blocks both dependents. On stream refusal the
hybrid can still use the identical training-only score, reconstructed
from the first 300 without the refused policy. No tuning against controls.

## Outcomes and rule

Use P5-27 score and paired functions with the originally proposed,
now adopted v0.2 multiple-commit
trial accounting. Credit only correct final committed words. Use the SDK
prefix correction rule and measured whole-trial durations. Charge
0.5 s per commit event and 0.3 s per word committed once. Report safe
WPM, status, commit events, conflicts and frequency of mid and end
commits. Repeat without reading cost as a descriptive sensitivity.

Primary contrast hybrid minus single. Secondary stream minus single
and hybrid minus stream. Paired percentile trial bootstrap with 2,000
resamples, seed 0, fixed decisions. Report differences and 95% intervals.
Use the P5-28 rule for each contrast only when both controls and safety
criteria pass for each arm (certified SDK status and observed wrong
trials / all ≤0.05). Above the interval half-width favors the first
arm, below its negative favors the second, otherwise unclear. Otherwise
report the failed criterion or unavailable comparison. For hybrid vs
single additionally report whether the lower endpoint exceeds −0.25 WPM.
Intervals are conditional descriptions. No independence claim or pooled
winner across comparisons.

Compute latency in seconds with P5-27 forced alignment of true phonemes
to full cached frames, SIL boundaries and the T12 patch clock. Alignment
is for measurement only. Keep failed alignments in all non-latency
metrics and report their number. Skip unmatched word positions. Report
mean, median, p10, p90 and counts for all timed words, words with a
correct prefix through that position and first right words. Report the
share committed before trial end. Earlier means smaller median for
right committed words. Missing comparisons are undefined. These are
model-derived word ends, not audio timestamps. Arms can commit different
words.

## Cost and stopping

The [T15 run](../2026-11-18-p5-27-streaming-prefix/results.md) spent
5,788 s on the view stage. T12 needs a new decode and a larger LM.
[P5-24](../2026-11-18-p5-24-prefix-commits/results.md) reached about
2,340 MB on T12. Budget several hours, maximum 10 CPU hours, one
process, one thread, 4 GiB peak working set. Require ≥6 GiB available
before admission, stop below 2 GiB free. No GPU. Check at stage and
trial boundaries. Treat any data, budget or integrity failure as
incomplete. No unapproved retry.

Use the isolated repository Python with -I -B, both GPU masks −1 and
OMP, MKL and OpenBLAS threads 1. Require explicit coordination before
launch. No input, derived, model or per-trial writes. Only aggregate
progress and aggregate final JSON on stdout. The data-write restriction
precludes persistent private checkpoints. Interruption requires an
identical restart with coordination. Keep progress separate from final
results and never treat partial counts as a completed study.

After review, commit and admission, from the repository root with
the environment above, the foreground command for the coordinator's
detached wrapper is

```powershell
.venv\Scripts\python.exe -I -B experiments/2026-12-17-t12-prefix/run.py --reviewed
```

Check stderr for stage, completed trial count in that stage, CPU seconds
and peak bytes. Confirm exit zero and a complete stdout JSON document.
Stop only the verified child owned by this launch. No resume from partial
stdout. A coordinated restart uses the identical command.
