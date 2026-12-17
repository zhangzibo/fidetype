# Research EEG stress check · 2026-12-16

This is a descriptive engineering check. The cohort, clock and physical units were inspected before fixing the screen. The preset outputs and voltage traces were not used to set it. This local plan precedes this analysis, without a separate registration commit.

## Source and selection

Use [PhysioNet bigP3BCI 1.0.0](https://doi.org/10.13026/0byy-ry86), CC BY 4.0, Study A row/column, first Train EDF for each of the 13 people in the [release manifest](../../src/fidetype/benchmark/hub/manifests/bigp3bci-physionet-1.0.0-study-a-rc.json). One fixed file per person limits load and avoids weighting people by available runs. Earlier P300 work used these data. This is not a new held-out decoder test.

The release README describes g.tec research amplifiers, gel or dry electrodes, 256 Hz sampling, hardware band-pass filtering and notch filtering where applicable. Use only the 32 EEG channels, scaled from digital to physical values by each EDF header. Require uV, matching checksums, nominal clock and continuous data. No event selection, epoch concatenation, rejections or interpolation. Stop on invalid inputs. Use one CPU thread and one file at a time. Keep labels, identities and individual results private.

## Fixed severity proxy

From 65 seconds onward (60 s warm-up plus 5 s as in the [earlier check](../2026-12-01-p4-31-preset-validation/results.md)), use complete nonoverlapping seconds. A large excursion is a peak-to-peak range ≥200 µV on any one channel in a second. Call a recording artifact-heavy by proxy if at least 10% of those seconds qualify. This requires repeated large swings on the scale of a full ±100 µV excursion, avoids counting a constant offset and excludes an isolated spike. These are engineering cutoffs, not physiological labels. Also count seconds reaching 400 µV and seconds with multiple affected channels. The screen cannot distinguish an electrode fault, movement, eye activity or genuine high amplitude. If none qualify, stop and report the gap. Never relax the rule.

## Paired check

Run the public research EEG preset from sample zero of each file with 60 Hz mains as in the earlier [P300 comparison](../2026-12-07-eeg-preset-comparison/plan.md). Cross plain vs robust scaling with all-channel common average (CAR) on vs off. Keep other defaults, including the ±5 clamp. Compare identical post-warm-up samples. Report high-burden and remaining recordings separately.

- Per recording take the median across channels of standard deviation and IQR/1.349 (bulk scale), and fraction of all channel samples at the clamp. Report medians across recordings and pooled clamp counts. Report paired changes in absolute bulk-scale error from 1 and numbers improved by robust scaling, separately by reference.
- Check CAR before scaling against explicit instantaneous mean subtraction after the filters. In large-excursion seconds measure median peak-to-peak change in channels whose original range was below 100 µV, and count crossings to ≥100 µV from below that level after filtering. Pool channel-seconds and report the eligible denominator. This measures reference sensitivity, without assuming those channels are clean.
- Retain the default unless a single alternative strictly reduces both bulk error and clamp fraction in every high-burden file without worsening either in any remaining file. Even then recommend independent replication before a library change. This does not measure decoder accuracy.

Line-fault sensitivity requires independent positive and negative fault labels. Neither a large excursion nor residual spectral power defines a known mains fault. No wrong-notch simulation or rates without labels.
