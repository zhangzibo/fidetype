# P14-14 | How much does the rescored T12 result depend on short prefixes?

**One-word prefixes are necessary for the observed speed advantage.** On the
400-trial P15-26 evaluation, keeping every longer decision and dropping
one-word prefixes leaves at most 143 credited words. Even with free reading
and correction, that gives at most **3.914 WPM** against **4.114** modeled
gaze WPM. This post-hoc measurement holds decoder outputs and neural time
fixed. It gives no new certificate, user timing or benchmark entry.

Run `.venv\Scripts\python.exe -I -B tools/t12_speed/sensitivity.py` at the
repository root. It reads three committed aggregate reports at `2e1e598b`
with local Git. The grid columns are seconds per commit, seconds per word,
n-gram prefix WPM and rescored prefix WPM. Tests compare the bounds with
the [v0.2 scorer](../../src/fidetype/benchmark/safe_wpm.py) on generated decisions.

## Same 400 trials, different decisions

[P15-26](../../experiments/2026-11-19-p15-26-replication/results.md) added
LLM rescoring to the v2 GRU. Its learned sentence guard L1 missed the
registered target (2.37 v0.1, 2.305 with v0.2 reading). The secondary prefix
guard L2 reached **4.949** [4.042, 5.918] with reading. Its trial bootstrap
interval includes the reference. The paired gain over the
[P5-24 n-gram prefix guard](../../experiments/2026-11-18-p5-24-prefix-commits/results/results.json)
was +0.442 [0.193, 0.742]. L2 had an LTT certificate for wrong prefix
commits at alpha 0.05, delta 0.1. Errors were 18/400 (4.50%, CP95
2.69-7.02%) and 18/138 among commits (13.04%).

**New cost comparison.** Apply the [P14-28 grid](../../experiments/2026-11-18-p14-28-reading-cost/results/results.json)
to the [L2 aggregates](../../experiments/2026-11-19-p15-26-replication/results/results.json).
With costs c per event and w per emitted word in seconds, WPM is
`60 * 205 / (2192.22 + 60 * 2.534211 + 138*c + 240*w)` (correction minutes
rounded here). Both published cost anchors reproduce. L2 exceeds the
reference at all eight grid points. Only at (3, 0) do they straddle it,
4.066 for n-gram versus 4.459 for L2. L2 breaks even at 4.677 seconds
per commit with free words or 4.156 with 0.3 seconds per word.

**Which decisions matter?** The histogram for lengths 1 through 6 is
(76, 37, 15, 6, 3, 1). Enumerate error counts within those cells summing
to 18 and accounting for 240 - 205 = 35 emitted words. Both complete
commits were wrong and always stay. The compatible allocations imply
62-75 correct singleton words. No trial assignments are needed.

| Minimum prefix words | N-gram observed | L2 credited words | L2 WPM bounds | L2 free upper |
|---|---:|---:|---:|---:|
| 1 | 4.507 | 205 | 4.949 | 5.611 |
| 2 | 2.970 | 130-143 | 3.215-3.776 | 3.914 |
| 3 | 1.635 | 65-90 | 1.635-2.420 | 2.463 |

At (0.5, 0.3) the lower bound charges all original corrections and maximum
reading for any retained short complete errors. The upper charges only
mandatory longer reads and no corrections. These ranges describe missing error
allocations. Sampling uncertainty is separate. With every longer commit
retained, restoring only correct singletons requires at least **14** of
them to win (13 gives at most 4.100 WPM before corrections). This is a sensitivity
analysis of the fixed policy. A refitted policy could change the decisions.

## What the stronger decoder still needs

* **Whole sentences on 400.** [Grounding](../../experiments/2026-11-16-f2-e3-llm-grounding/results/results-t12.json)
  found 31, 35, 39 and 35 exact top choices for n-gram, rescoring, rewrite
  and free generation. The original unsorted WERs were 38.85%, 38.51%,
  38.98% and 38.85%. The [December 6 correction](../../experiments/2026-11-16-f2-e3-llm-grounding/results.md#L131)
  gives 38.85%, 38.51%, 38.85% and 38.77% after sorting.
  The [rescoring WER interval](../../experiments/2026-11-16-p15-06-halluc-bound/results.md)
  includes zero change. Perfect selection of the 35 rescored matches needs
  151 words free or 155 with reading to beat 4.114. L1 accepted 19 correct
  sentences worth 97 words. The other 16 exact matches must therefore
  contain at least **58 words** with reading. Their total is unpublished.
* **Later runs.** [Packaged guard](../../experiments/2026-11-29-p14-31-t12-guard/results/results.json)
  parity includes fresh NumPy decoding. The stored-score branch and
  [online replay](../../experiments/frozen-score-online-replay/t12-results.md)
  reuse scores. [Streaming](../../experiments/2026-12-17-t12-prefix/results.md)
  reached 4.739 versus 4.507 single and 4.499 hybrid on 400. The
  [LM audit](../../experiments/2026-12-13-preprint1-lm-share-audit/results/t12-report.json)
  reported 72.66% and 72.74% character accuracy at its two highest tiers,
  without a speed certificate. The [update pilot](../../experiments/2026-11-16-f1-e2-selfimprove-pilot/results.md)
  reduced phoneme error but failed nulls. [Stage 2](../../experiments/2026-12-02-e2-analysis/results.md)
  did not run on T12. The [first-word replay](../../experiments/2026-12-04-commit-guard-v2/results/notes-2026-12-06-t12-error-analysis.md)
  had 14 errors in 103 commits per 700 items. On different splits,
  [transfer](../../experiments/2026-12-11-multi-person-decoder/results.md)
  had WER 0.914/0.908 versus own 0.620 and zero commits across 22 conditions.
  The [input layer](../../experiments/2026-12-11-per-person-input-layer/results.md)
  still gave about 0.98 WER.
* **Official 880.** The [two v0.2 cards and bound](../../experiments/2026-12-17-input-controls/t12-speed-bound.md)
  still give 0.4724 certified WPM (17 commits, nine wrong) versus 4.0031.
  Always-commit failed the zero-input check. Its 61 exact matches supply
  317 of 5,502 words (free ceiling 3.5904). Beating the reference requires
  at least 354 words with free reading or at least 361 with reading costs.
  The [480 fit and certification items](../../experiments/2026-11-18-p5-23-learned-confidence/plan.md)
  belong to the official test set. Appending them to the 400 would leak
  calibration. Refit selection and guards using the [track calibration
  blocks](../../docs/benchmark-tracks.md), disclose prior exposure and score
  all 880. L2's two 0/300 frame nulls cannot establish the [required
  input checks](../../docs/benchmark-submission.md). Rerun the same decoder
  and policy on shuffled and zero neural inputs, requiring both paired CER
  gap lower bounds above zero and at most 5% zero-input commits. P14-14 stays open.
