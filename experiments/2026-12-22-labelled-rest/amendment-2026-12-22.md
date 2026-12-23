---
title: Labelled idle trials for the non-target track
type: experiment
task: P5-59
gap: 455
updated: 2026-12-22
---

# Amendment to the [P5-47 plan](../2026-11-30-p5-47-nontarget/plan.md) · 2026-12-22

Prospective, offline, CPU only. Commit this amendment and obtain independent
review before reading signal arrays, counting eligible windows or running
either guard on recordings. Keep the synthetic tracks, results, cards and
criteria unchanged. This adds one separate recorded kind, `rest_recorded`.

## Evidence for the label

Use the public [handwriting BCI dataset](https://doi.org/10.5061/dryad.wh70rxwmv),
Dryad version 5, CC0 1.0. The [archive record](https://zenodo.org/records/4695519)
has the same DOI. The local `readme.pdf` SHA-256 matches the
[verified source inventory](../../references/README.md). Pages 2–3 describe
the single-character protocol and the `characterCues` and
`neuralActivityCube_{x}` fields. In the session `t5.2019.05.08` alone,
the `doNothing` cue instructed the participant to sit idle without moving.
This is an instructed motor-rest condition. It cannot establish compliance,
absence of thought or physiological quiescence.

The [earlier gate check](../2026-11-21-p14-55-willett-gate-robustness/results.md)
already examined this condition with the earlier model and full aligned
trials. The label and prior outcomes are known. This replay uses the released
v2 guards and only the interior of the instructed period. It supplies no
independent replication or evidence about new people or days.

### Other sources considered

| Source | Reason to exclude |
|---|---|
| [KT-sEMG v1.1](https://doi.org/10.7910/DVN/AV6XIR), CC BY 4.0 | The original `README.txt` specifies dictation, signal, key events and recording start. It gives no idle intervals. The [model](../../src/fidetype/pretrained/manifests/kt-semg-lda.json) requires onsets. |
| [Toronto](https://doi.org/10.5683/SP3/KV65VI), CC BY 4.0 | [Keylogs and alignment offsets](../../wiki/sources/toronto-semg-typing.md) label paced presses. Gaps have no rest instruction. The [CNN](../../src/fidetype/pretrained/manifests/toronto-semg-cnn.json) has no packaged guard. |
| [emg2qwerty](https://arxiv.org/abs/2410.20081), research only, CC BY-NC-SA 4.0 | Section 4 and appendices A and C document prompted typing and the licence. An inspected `Intro` prompt had ordered start and end times but no payload. Neither the name nor an `Instructions` screen proves a no-typing instruction or signal coverage. The [generic release](../../src/fidetype/pretrained/manifests/emg2qwerty-p11-01.json) has no guard. The [benchmark guard](../../benchmark/results/v0.2/emg2qwerty__p11-01-crt-subset8__guard.json) uses personalised decoders and a key-code writer. Do not transfer it. |
| [UCI gestures](https://archive.ics.uci.edu/dataset/481/emg+data+for+gestures), CC BY 4.0, and [NinaPro DB5](https://ninapro.hevs.ch/instructions/DB5.html) | UCI label 1 denotes hand rest, but one eight-channel Myo cannot supply the typing models' montages. DB5 uses two Myo bands at 200 Hz. No local DB5 archive or verified explicit licence was identified. |
| [EEGMMI](https://physionet.org/content/eegmmidb/1.0.0/), ODC-By 1.0 | T0 denotes rest. Its 64-channel scalp EEG does not match a shipped text decoder and guard. An action-confirmation experiment answers a different question. |

## Fixed procedure

1. Read only `neuralActivityCube_doNothing` from that session's
   `singleLetters.mat`. Take **all rows once in file order**. The specified
   layout is trials × 201 bins × 192 electrodes, with 10 ms per bin. MATLAB
   bin 51 is the go cue. The go period lasts one second, then preparation for
   the next trial starts. Exclude the first and last bins of that second
   to avoid boundary ambiguity. Take MATLAB bins 52 through 149 inclusive
   (Python `[:, 51:149, :]`, 980 ms). Use no preceding context, tail, other
   cue, text, activity filter, replacement, overlapping windows or augmentation.
   Stop on missing or empty data, incorrect dimensions or invalid counts in
   the selected windows. Never drop individual trials.
2. Use the [released manifest](../../src/fidetype/pretrained/manifests/willett-hw-v2.json)
   at base `4d2f2658`, with the local verified files. The native electrode
   order, bin width, units and session match the decoder. The training split
   used sentence data. Use its fixed session normalisation. No fitting.
   Decode each window from a fresh start with `decode_array` and the named
   session. Give identical output matrices to both guards. Use the default
   `greedy` and `lm` readouts with their shipped coherence and direction
   gates. Check both [released guard IDs](../2026-11-29-p14-65-willett-hw-v2/results/release-guards.json).
   The local language model uses sentences from [Tatoeba](https://tatoeba.org/)
   by the Tatoeba contributors, [CC BY 2.0 FR](https://creativecommons.org/licenses/by/2.0/fr/).
3. Use the [non-target scorer](../../src/fidetype/benchmark/hallucination.py)
   with `source=real`, no templates or synthetic kinds. Make one final decision
   per window per guard. Report separately for each guard the fraction of
   windows with a commit (all unintended), total commits, commits per window
   and fraction with an offer. Give two-sided exact 95% Clopper–Pearson
   intervals for the two fractions. Keep the original one-sided 95% rule.
   Pass the kind if the commit upper bound is below 0.05, fail if the lower
   bound is above 0.05, otherwise report insufficient evidence. A real-only
   card cannot pass the full track. Offers are descriptive.
4. These guards are **offer-only**. A zero commit rate is vacuous for testing
   commit safety. Flag any commit as inconsistent with the release, retain it
   in the score and investigate before interpretation. Never pool arms. The
   intervals assume independent Bernoulli trials. Within-session dependence
   can invalidate that coverage. Treat them as nominal trial summaries only.

## Execution after the gates

From the repository root, use the masked CPU environment below. No downloads.
The runner reads the release guards from `<bci-data>/derived/p14-65/release/`
and the weights and language model from `<bci-data>/pretrained/`. Keep the
aggregate cards in `<bci-data>/derived/2026-12-22-labelled-rest/report.json`
only. Stop if that folder exists. Keep all recording metrics outside Git.

```powershell
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
$env:OMP_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
.venv\Scripts\python.exe -I -B experiments/2026-12-22-labelled-rest/labelled_rest.py --run
```
