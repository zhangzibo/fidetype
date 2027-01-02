# Handwriting training windows

**The proposed full-track retrain failed its boundary check on December 25.**
Across 527 training cuts, six pairs touched the delay before a validation
trial. Another 11 pairs touched an excluded trial's delay. No model was fit.
Keep the [training preparation](README.md) blocked on these windows.

## Writing-only verification, 2027-01-02

The [writing-only draft](writing_only.md) passed the boundary check on
the approved local archive. Its size and both published digests matched.
All ten sentence MAT members matched their extracted copies and the ordered
combined digest. This result applies only to unpadded writing windows.

| Role | Trials | Writing bins of 10 ms |
|---|---:|---:|
| Training | 527 | 2,574,450 |
| Validation | 62 | 281,466 |
| Calibration | 124 | 275,552 |
| Test | 254 | 658,277 |
| Total | 967 | 3,789,745 |

The verifier accounted for 1,000 positions. It retained the 33 exclusions
as protected intervals. No selected cut intersected another trial's delay
through sentence end. Reading compressed columns required passing through
mixed contents, including excluded bins. Only selected cuts contributed to
the four private checksums. Each cut had 192 channels and integral values
in 0 to 255. Hash unpadded row-major uint8 bytes with SHA-256, concatenate
the binary digests in split order per role and hash each concatenation again.

Independent review covered the method and generated boundary checks. It
did not repeat the archive read. These checks do not authenticate the
text corpus, per-trial release or truth for a new fit. No model was run.
Keep the original padded windows blocked.

## What overlapped

Each count is a pair of different trials in the same session. At least one
trial supplies a training cut. Count each pair once per column. These are
counts of overlapping pairs, not counts of samples or an error rate.

| Other role | Trials in inventory | Overlap with its writing and tail | Overlap with its pre-go delay |
|---|---:|---:|---:|
| Train | 527 | 0 | 461 |
| Validation | 62 | 0 | 6 |
| Calibration | 124 | 0 | 0 |
| Test | 254 | 0 | 0 |
| Excluded | 33 | 0 | 11 |

An independent reconstruction found that all 478 pairs involved only the
additional tail. No writing interval touched another trial's pre-go delay.
Across the pairs, 47,632 tail bins fell inside delays. The six validation
pairs accounted for 600 bins (six seconds). This timing overlap alone tells
us nothing about the information in the signals.

The [original E1 reader](../../experiments/2026-11-19-p15-08-e1-cross-body/e1.py#L129-L151)
starts at the go cue and keeps up to 100 additional 10 ms bins in the same
block after writing. All 527 training trials had the full extra second.
Writing alone accounted for 2,574,450 bins. Including tails gave 2,627,150.
No go-to-end duration differed from the stated writing length. Comparing
only writing windows and tails would miss all 478 delay overlaps.

## Reproduce

With the SDK data root set and repository CPU masks active, run
`.venv\Scripts\python.exe -I -B tools/handwriting_track/windows.py`.
The [verifier](windows.py) returns 1 on these files. Look for
`windows_ok: false` and the two overlap tables. A failed input check
returns a diagnostic code instead.

The ten files matched the [ordered combined digest](../../experiments/2026-12-16-willett-word-lm/plan.md#L28).
The verifier checked dimensions from headers and loaded only seven timing,
block and exclusion vectors. It kept all excluded trial positions when
checking boundaries and matched the [track roles](../../src/fidetype/benchmark/tracks.py#L423-L446)
for the other 967 trials. No signal values, prompt text or decoder scores
were analyzed. Matrix dimensions alone cannot establish real-valued type,
scale or contents.

This check concerns a proposed retraining split. It does not revise the
[earlier word model result](../../experiments/2026-12-16-willett-word-lm/results.md)
on 81 of 254 test trials. Any different cut policy needs separate review and
registration before use. Do not trim windows or drop trials to turn this
result into a pass.
