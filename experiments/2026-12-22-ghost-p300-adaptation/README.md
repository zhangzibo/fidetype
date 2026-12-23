# Can a short session update improve P300 probabilities?

**Both primary decisions are withheld.** On the same held-out flashes,
the supervised blend (W075) and label-free adjustment (L) both lowered
the Brier score relative to the unchanged map. Both point estimates of
calibration error also fell, but both paired intervals for that change
included zero. These findings do not settle the registered high-confidence
questions.

The [protocol](prereg.md) requires high-confidence calibration error
(HCE), support, and signed calibration checks for each primary decision.
The joint disclosure check failed. For a nonempty threshold group or
its complement, the minimum is five contributing people and ten rows.
The [aggregate](results/aggregate.json) withholds all P300 reliability
tables, threshold summaries, HCE controls, dependent comparisons,
flags and decisions across arms. A null decision means withheld.
Neither primary can be classified as a pass or failure from this release.

## P300 replay

Eight people each had two visits with five Train recordings per visit.
We used the [verified Study N inventory](../../wiki/questions/ghost-p300-adaptation.md)
of 80 EDFs (554,927,840 bytes). The eight-site detector used 205 samples
per flash at 256 Hz. Visit one supplied the classifier and reference map.
We fixed the classifier and replayed visit two in chronological order.

| Role | Flashes | Targets |
|---|---:|---:|
| Visit one, fit on recordings 1–3 | 18,144 | 2,016 |
| Visit one, calibrate on recordings 4–5 | 12,096 | 1,344 |
| Visit two, update on opening 20% | 6,048 | 672 |
| Visit two, unused gap | 6,048 | — |
| Visit two, common final 60% | 18,144 | 2,016 |

M0 retains the original Platt map. U20 fits a new map using the labelled
prefix. W075 blends 75% of U20 with 25% of M0 in coefficient space.
P100 fits on the prefix with reference data weighted as 100 observations.
L matches prefix score mean and spread to the reference without using
prefix labels, then applies M0. No map needed a fallback.

| Map | ECE | Brier | Mean AUC | Balanced accuracy | Abstention fraction |
|---|---:|---:|---:|---:|---:|
| M0 | 0.05838 | 0.12914 | 0.64229 | 0.61086 | 0.24135 |
| W075 | 0.01942 | 0.10018 | 0.66322 | 0.62209 | 0.22360 |
| L | 0.01726 | 0.09409 | 0.64229 | 0.61062 | 0.19444 |
| U20 | 0.00710 | 0.09127 | 0.66322 | 0.62615 | 0.22299 |
| P100 | 0.00976 | 0.09162 | 0.66322 | 0.62643 | 0.22035 |

ECE is pooled expected calibration error in ten equal-width probability
bins. Brier is pooled mean squared probability error. Lower is better for
both. AUC averages people equally. Balanced accuracy uses the fit target
fraction as threshold. Abstention is diagnostic. Every held-out flash
contributes to scoring, including abstentions.

| Map minus M0 | ECE change [95% interval] | Brier change [95% interval] |
|---|---:|---:|
| W075 | −0.03896 [−0.08408, 0.00290] | −0.02896 [−0.06740, −0.00223] |
| L | −0.04112 [−0.10858, 0.00384] | −0.03505 [−0.08540, −0.00141] |
| U20 | −0.05128 [−0.13952, −0.00230] | −0.03787 [−0.09137, −0.00241] |
| P100 | −0.04862 [−0.13852, 0.00042] | −0.03753 [−0.09094, −0.00220] |

U20 and P100 were secondary comparisons. U20 had the lowest point ECE
and Brier. The release does not establish that it beats W075 or L.
Flashes can overlap within a role. The replay checked for separation
between update and scoring samples. Intervals use 10,000 paired
whole-person bootstrap draws within each task, recomputing pooled
metrics each time. No released interval dropped a draw.

## Separate cached error-score check

Sixteen people supplied previously scored tails. We used 3,840 session-two
probabilities as reference and split the 3,483 session-three probabilities
into 704 update rows, a gap of 695 and 2,084 scoring rows with 497 errors.
L matched clipped logit moments without labels. The original session
prefix was absent. This is a descriptive comparison within cached tails.
It cannot test an update at the start of a session.

| Map | ECE | Brier | HCE | Rows with p ≥ 0.5 | Mean AUC |
|---|---:|---:|---:|---:|---:|
| M0 | 0.05264 | 0.10471 | 0.05103 | 449 | 0.91637 |
| L | 0.05303 | 0.10060 | 0.04743 | 446 | 0.91637 |

| Map minus M0 | ECE change [95% interval] | Brier change [95% interval] | HCE change [95% interval] |
|---|---:|---:|---:|
| L | 0.00039 [−0.03089, 0.02293] | −0.00411 [−0.01261, 0.00333] | −0.00360 [−0.05018, 0.04664] |

HCE uses each arm's own rows with probability at least 0.5. Both cached
reliability tables passed the release check. All three paired intervals
above include zero. This task has no pass rule and never contributes to
the P300 decision.

## Matched controls

Each family kept the same scoring rows. One rotated update labels within
each person and refit W075. The other assigned each person someone else's
standardized shift and spread for L. Each row shows the control median,
the central 95% range across draws, and how often the control error was
at or below the corresponding real update. These are descriptive counts.
All displayed controls had 99 defined draws.

| Task | Control and comparison | Error | Median [2.5%, 97.5%] | At or below |
|---|---|---|---:|---:|
| P300 | Rotated labels, W075 | ECE | 0.02052 [0.01688, 0.02671] | 31/99 |
| P300 | Rotated labels, W075 | Brier | 0.10370 [0.10256, 0.10477] | 0/99 |
| P300 | Other person, L | ECE | 0.07913 [0.05171, 0.09521] | 0/99 |
| P300 | Other person, L | Brier | 0.14018 [0.11855, 0.15580] | 0/99 |
| ErrP | Other person, L | ECE | 0.06802 [0.05280, 0.08625] | 3/99 |
| ErrP | Other person, L | Brier | 0.11343 [0.10156, 0.12652] | 2/99 |
| ErrP | Other person, L | HCE | 0.09327 [0.05040, 0.14570] | 2/99 |

The P300 Brier improvement for L depended on whose correction was used
in these draws. Rotated labels sometimes matched or improved on W075's
ECE. Label rotation may preserve time structure. A shift in score
moments can reflect prevalence or noise. Visit, electrode type and order
are confounded in Study N. With eight paired people and previously used
recordings, these offline comparisons cannot establish generalization,
electrode equivalence or safe automatic updates.

## Provenance and reproduction

Credit the creators listed in the [PhysioNet bigP3BCI 1.0.0 release](https://doi.org/10.13026/0byy-ry86)
for Study N and those in the [Zenodo 6415455 release](https://doi.org/10.5281/zenodo.6415455)
for the error recordings. Both are [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
This analysis transforms flash EEG and previously computed error probabilities
into group summaries. The [freeze](freeze.json) records the input inventory,
[reader](../2026-12-21-ghost-dry-wet/run.py), [cache producer](../2026-12-21-ghost-iwane-fresh/run.py)
and receipt checks. The aggregate includes both archive digests, the
manifest and subset digests, and software hashes.

- Plan and pins at `f20169ed9149573eb27c90d481846fd5a4977a03`.
- Runner and generated tests at `9c3142ba7279b5c2bc58739309746c4978c10afe`.
- Freeze SHA-256 (LF) `5bb38ad071f53fe12dc16291dcdd50843633fa68960de4071ed679945772e31c`.
- Runner SHA-256 (LF) `630054a8a0428ab4c6cf2591d7b4a6fcc130aa991c5e0b8e07e1ae9fe44b403e`.
- Group aggregate SHA-256 `cffee5eaa3a6f21a89f3a3f21fa37ffcdcfabc4911517cd5af31a0131e405383`.

The recorded run used Python 3.12.16, NumPy 2.5.4 and SciPy 1.18.1.
Bootstrap seed 1316 and control seed 1315 were fixed. The original
PowerShell command follows. The runner requires a fresh private output
directory. Use a new tag for an authorized repeat.

```powershell
$env:OMP_NUM_THREADS = '1'
$env:OPENBLAS_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
$env:HIP_VISIBLE_DEVICES = '-1'
$env:CUDA_VISIBLE_DEVICES = '-1'
.venv\Scripts\python.exe -I -B experiments/2026-12-22-ghost-p300-adaptation/run.py --output g13-top-01
```
