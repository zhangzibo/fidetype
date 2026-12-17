# MEG prefix regression · 2026-12-17

**Pass.** Replacing the fourth second of input with zeros left all earlier
output rows and completed flag reports exactly unchanged across three
SpanishBCBL recordings. The single CPU run followed the [protocol](meg-prefix-protocol.md)
and [runner](meg_prefix.py) committed in `c6040053`. It exited 0 with all
three preselected pairs and no substitutions.

| Interval within excerpt | Output rows changed | Flag reports changed |
|---|---:|---:|
| First three seconds, identical input | 0/900 | 0/9 |
| Fourth second, input replaced by zeros | 300/300 | 3/3 |

Each pair used seconds [30, 34) of a public research-only FIF recording,
all 306 MEG channels and two fresh causal presets. Each preset processed
two consecutive two-second chunks. The input changed halfway through
the second call. We compared entire 100 Hz rows and every field of each
one-second report, including array shapes, dtypes and bytes. Only the
shared prefix counted toward the verdict.

This check covers startup at these fixed chunk boundaries. It does not
establish causality for other inputs, steady-state behavior, noise removal
quality or equivalence to offline tSSS. See the [earlier validation](results.md)
for units, scaling and filter response.
