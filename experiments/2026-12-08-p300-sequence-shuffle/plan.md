# Why does the P300 sequence-shuffle control change between two and three sequences?

December 8, 2026. This is a retrospective diagnostic of the published Study A demonstration. The original outcomes are known. Freeze this plan and obtain an independent design review before computing any new Study A results.

## Inputs and pairing

Use only the 65 row-column calibration recordings from bigP3BCI 1.0.0, five per participant. Select the Train entries from the committed Study A manifest, verify their SHA-256 digests, and traverse participants, runs and trials in the original demo order. Require 13 participants and 36 eligible calibration characters per person (468 in total). Never load a feedback recording. The dataset uses CC BY 4.0. [Dataset attribution](https://physionet.org/content/bigp3bci/1.0.0/) · [Historical demo](../../docs/p300-speller.md)

Use the demo's leave-one-calibration-run-out decoder, inner score fits, five ranked hypotheses, and unchanged no-selection prior. Decode each trial twice, using its first two or first three sequences. Reset the demo's random generators at the start of each traversal: seed 0 for calibration and the original ten sequence-shuffle streams indexed 0 through 9. Each stream shuffles flash ratios within each full sequence before truncation. Require equal ordered trial membership, labels and fold-model digests across traversals. Stop on any mismatch.

## Measurements fixed before replay

For each shuffle seed, measure four counts C(r,s). Fit the ordinary guard on the real calibration hypotheses from r sequences. Supply the sequence-shuffled hypotheses from s sequences as its null inputs, with r and s each taking values 2 and 3. Use the participant grouping, calibration seed 0, alpha 0.05, delta 0.1, 300 automatic null trials and decoder metadata from the demo. Read the caller-supplied control row from the returned sheet or from the ordinary null refusal report. Require one such row with all 468 inputs and its original limit of 23. Record any failed automatic control and stop interpretation if the supplied row is missing, ambiguous, or another automatic control fails. A refused guard supplies only diagnostic counts. Never use it for decisions.

First compare the two diagonal cells with the published result. For two sequences the median is 11.5, range 5–15, and all ten seeds pass. For three the median is 31.5, range 27–36, and zero pass. The preset rule requires at least nine passing seeds plus the lag and automatic controls. If the diagonal summaries differ, report the discrepancy and withhold a historical explanation. Do not change the rule, fit, seeds or roster. The crossed cells have no deployment interpretation.

Report all four counts for each seed. Compare C(r,3) minus C(r,2) at each fixed calibration and C(3,s) minus C(2,s) at each fixed null input. Report the median and range of the ten paired differences for each contrast. Their difference across the two fixed settings measures interaction. A calibration contrast includes the full fitted decision rule. It cannot isolate a single threshold.

To describe the inputs, compute the first quartile, median and third quartile (linear interpolation) of the top-ranked decoder posterior and the top-two log-posterior margin. Use the full-vocabulary normalization already in the decoder. Count trials where no selection ranks first. Report the summaries on the 468 real calibration characters once per sequence count and on each of the ten shuffled streams separately. Preserve the common denominator. The ten streams reuse the same characters, people and fitted models. They give a sensitivity analysis across permutations, with no independent-replication interval.

## Release boundary

Exercise the runner on generated data first, including control refusal and paired-count arithmetic. Keep recordings, targets, hypotheses, individual measurements, paths and fitted weights private. Publish only pooled calibration summaries and seed-level counts. This comparison addresses the original shuffle discrepancy. Test performance, individual certification, causal attribution and changes to the production guard are outside its scope.
