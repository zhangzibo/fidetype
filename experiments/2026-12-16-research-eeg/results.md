# Research EEG under repeated large excursions

**Keep plain z-score and common-average reference (CAR) as the default.** With CAR, robust scaling brought the central spread closer to 1 in six of nine high-burden recordings. It also raised the median share of samples at the output limits from 0.189% to 1.252%. No alternative met the [plan](plan.md) requirement to improve both measures on every high-burden recording without worsening either elsewhere.

## Inputs and timing

On 2026-12-16 the [runner](check.py) at `b6185b5a` reproduced the [aggregate report](results/summary.json) from the earlier local check exactly. The local plan preceded that check. Its Git commit `e6c0d62e` followed the initial analysis. Treat this as descriptive reuse of public recordings, without an independent test cohort.

We took the first Train EDF per person from [PhysioNet bigP3BCI 1.0.0](https://doi.org/10.13026/0byy-ry86), Study A row/column, CC BY 4.0. The [manifest](../../src/fidetype/benchmark/hub/manifests/bigp3bci-physionet-1.0.0-study-a-rc.json) and all selected file hashes passed. The release README describes g.tec amplifiers and acquisition filtering. The runner checked nominal 256 Hz and 32 EEG channels marked uV. The EDF reader converts digital counts to µV using the header of each channel. We processed the continuous signal from sample zero, reset between files, used a 60 Hz notch and compared the same 71 whole seconds per file after 65 seconds. Only the reference and z-score varied.

## Screen before preset processing

A second qualified if any recorded channel spanned at least 200 µV peak to peak. High burden required at least 10% of measured seconds to qualify. This proxy screens for repeated large excursions independently of the preset. It does not label causes. The other recordings can also contain artifacts.

| Group | Files | Seconds | ≥200 µV | ≥200 µV on multiple channels | ≥400 µV |
|---|---:|---:|---:|---:|---:|
| High burden | 9 | 639 | 150 | 105 | 5 |
| Remaining | 4 | 284 | 16 | 13 | 1 |

## Paired results

Bulk scale is IQR/1.349. For bulk scale and standard deviation (SD), take the median across channels and then files. The reference value 1 describes standardized Gaussian output. Clamp percentages are medians of per-file fractions at ±5. The last column pools counts of channel samples, so its ratio can differ from the median.

| Group | Reference | Scaling | Bulk | SD | Median clamped | Pooled clamped / samples |
|---|---|---|---:|---:|---:|---:|
| High | CAR | Plain | 0.878 | 1.051 | 0.189% | 14,159 / 5,234,688 |
| High | CAR | Robust | 1.038 | 1.214 | 1.252% | 69,912 / 5,234,688 |
| High | Off | Plain | 0.949 | 1.056 | 0.126% | 9,766 / 5,234,688 |
| High | Off | Robust | 1.029 | 1.135 | 1.045% | 50,723 / 5,234,688 |
| Remaining | CAR | Plain | 0.909 | 1.001 | 0.243% | 5,612 / 2,326,528 |
| Remaining | CAR | Robust | 1.027 | 1.122 | 0.755% | 14,192 / 2,326,528 |
| Remaining | Off | Plain | 0.825 | 0.912 | 0.133% | 2,858 / 2,326,528 |
| Remaining | Off | Robust | 0.988 | 1.032 | 0.482% | 22,354 / 2,326,528 |

Median paired change in absolute bulk-scale error (robust minus plain) was −0.083 with CAR and −0.036 without CAR in the high group. Six of nine improved in each comparison. In the remaining group the changes were −0.062 and −0.118, with three of four improving in each comparison. Plain scaling without CAR had favorable high-group medians, but the remaining group's median absolute bulk error rose from 0.091 to 0.175.

**Reference sensitivity.** CAR agreed numerically with subtracting the instantaneous channel mean after filtering. During qualifying seconds we examined channels with recorded range below 100 µV. Before z-scoring, CAR reduced the median paired range by 9.31 µV across 3,439 such channel-seconds in the high group. Of the 3,374 still below 100 µV after filtering alone, 22 reached that level with CAR. In the remaining group the reduction was 12.00 µV across 355 channel-seconds, with 2 of 348 crossing. An individual channel can therefore pick up excursions even when the median range falls.

These checks measure output distributions and reference sensitivity. They do not establish task accuracy, artifact detection accuracy or a preferred reference for every cap. The recordings supply no independent positive and negative labels for mains faults. Both the false-flag and missed-flag rates for such faults remain unknown. No threshold decision follows for the line-noise flag.

To reproduce, run `check.py` with the original release under `FIDETYPE_BCI_DATA/raw/bigp3bci`, one CPU thread and GPUs masked. The script prints aggregates only.
