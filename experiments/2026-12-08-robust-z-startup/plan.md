# Robust z-score startup sensitivity

P4-45, gap 430. Commit and independently review this design before examining any recording output. This is a descriptive CPU comparison of preprocessing choices. The production defaults stay fixed during the comparison.

## Inputs

Reuse the recording selection from the [earlier preset validation](../2026-12-01-p4-31-preset-validation/validate.py). Use its two local PhysioNet EEGMMIDB EDFs (ODC-By 1.0) and its Toronto sEMG typing selection (CC BY 4.0). For Toronto, take four participants at the earlier fixed stride through numerically ordered participants and the first two recordings at stride seven within each. Use every signal channel. Read from local storage only. Use no task labels, decoder, held-out scoring or model. Keep all recording paths, identifiers and individual measurements private.

Use exactly the first six seconds per selected recording. Report the number selected, the number with fewer than six seconds and the number analyzed in each dataset. Do not replace a short recording. A missing or malformed input stops the analysis. Each dataset must contribute a complete paired comparison.

## Processing and comparisons

Use the production `eeg-research` and `wrist-semg` presets with robust normalization, recorded units and a fixed 60 Hz notch for both North American datasets. Process samples in order, with fresh state per recording. Give each variant the identical output of the normal preset stages preceding its z-score. Keep the default warm-up, update interval, forgetting time, minimum scale and clipping. Cross start windows of 0.5, 1 and 2 seconds with multipliers of 0.5, 1 and 2 applied to all three shipped quartile gains. The reference cell is 1 second and multiplier 1. These nine cells include both one-factor comparisons and interactions. Use the production stage and verify reference-cell output against the ordinary preset.

Score two disjoint intervals on the z-score output clock, [2, 4) and [4, 6) seconds after start. All start windows have ended by then at the registered sample rates. Per channel and interval compute the absolute median output and the absolute departure of its interquartile range divided by 1.349 from one. Take the median across channels per recording, then the median across recordings within each dataset. For each metric also report the median of the paired per-recording differences from the reference. Lower means closer to the prescribed center or scale, respectively. The metric describes normalization during startup, not signal fidelity or decoding accuracy.

## Interpretation and output

Report all nine cells, both intervals and both metrics separately for each dataset. One recording contributes one observation regardless of length or channel count. The small fixed roster and repeated observations do not support independent participant inference. Flag a variant for separate replication only if both median paired departures improve strictly in both intervals and both datasets. Keep the shipped values in this comparison. Do not select a new default from a single recording or from a pooled ranking.

Publish the aggregate JSON, a short interpretation and the reproduction command. Use generated CPU signals to test the reference, chunking, short-input accounting and paired arithmetic before the real comparison. One CPU thread and both GPU masks set to -1. No acquisition, training or external downloads.
