# Collector reference recovery · 2026-12-16

**The M4-13 reference reproduced 16 COMMIT, 104 OFFER and 3 wrong commits.**
Edit 8 gave two more commits and one more wrong commit. None of the five
comparable changes reached the [registered R6 threshold](../2026-11-17-p14-21-edit8-rows/plan.md).
This is “no effect” under that rule. It does not establish equivalence.

## Reference check

The [earlier attempt](../2026-11-17-p14-21-edit8-rows/results.md) ended after
27 decisions. We replayed its complete saved input from the beginning with
the saved edit-12 profile over a loopback WebSocket. Windows keep-awake was
held for the replay. The collector stopped at `max_streams` after 2,171.02 s
with 26,394 frames, 120 segments, 120 ordered decisions and no producer
errors. The captured stream matched the input byte for byte. The typed
decisions matched the commits. The wrong count was checked against derived
labels in memory. No raw recordings, new decoding or profile changes were needed.

We reused the [recorded prep checks](../2026-11-17-p14-21-edit8-rows/results/p14-21.json)
for both models. The reference lists matched exactly for 722 selection,
701 evaluation and 200 shuffled inputs per model. Guard thresholds and
control outcomes matched. Preflight checked capture completeness before
the replay. Only after the reference passed did we score and compare the
two saved edit-8 captures. Both passed the same stream and decision checks.
R6 uses the committed M4-12 baseline without a second reference replay.

## Comparison on 120 trials per model

The [M4-13](../2026-11-17-p3-08-b2t25-collector-replay/results/m4-13-summary.json)
and [M4-12](../2026-11-17-p3-08-b2t25-collector-replay/results/m4-12-summary.json)
edit-12 baselines define the Wilson 95% half-widths. An absolute change
at least that large counts as an effect. Changes and widths are in
percentage points. We compared unrounded values.

| Model | Metric | Edit 12 | Edit 8 | Change | Half-width |
|---|---|---:|---:|---:|---:|
| M4-13 | Commit | 16/120 | 18/120 | +1.67 | 6.09 |
| M4-13 | Wrong commit | 3/120 | 4/120 | +0.83 | 3.12 |
| M4-13 | Error among commits | 3/16 | 4/18 | +3.47 | 18.21 |
| M4-12 | Commit | 0/120 | 0/120 | 0 | 1.55 |
| M4-12 | Wrong commit | 0/120 | 0/120 | 0 | 1.55 |

M4-13 made 102 offers at edit 8. M4-12 made 120 offers at both settings,
so error among commits is undefined and excluded. Added latency p95 in ms
was 1.971 (historical), 2.759 (reference replay) and 2.230 (edit 8) for
M4-13, and 2.427 (historical) and 2.563 (edit 8) for M4-12. Latency is
descriptive only. These comparisons cover the saved streams only.

## Verification

The [runner](reference.py) emitted its full aggregate after all checks and
scratch cleanup. The [PowerShell wrapper](README.md) left an empty
`exit.txt`. The child exit code was unavailable. The
terminal collector record, complete aggregate and absence of a traceback
confirm completion independently of that file. Five generated tests passed.
A separate SciPy Wilson calculation matched all five widths and decisions.
