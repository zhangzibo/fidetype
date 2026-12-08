# High-density EMG preset on Hyser

The `hd-emg` preset flagged **0 of 1,024 channel-seconds** in one four-second raw forearm recording. The recording has gesture labels. Its release supplies no independently labelled clean channel-seconds for this trial, so the false-flag rate is undefined. The matched common-average comparison reduced the RMS of the final grid mean by 85.47%.

## Recording and processing

The input was the first maintenance trial in the first session folder of the Hyser pattern-recognition release, version 2.0.0. The header specifies 8,192 samples at 2,048 Hz and 256 channels. Electrode labels identify four complete 8 × 8 grids. The runner checks all four layouts, decodes each channel's signed 16-bit samples using its own WFDB baseline and gain in counts per volt, and checks each initial value and checksum. The preset converts volts to microvolts internally. [Dataset, attribution and ODC-By 1.0 licence](https://doi.org/10.13026/hxan-pe94)

Each grid started with a fresh preset. The default common average used all 64 channels of that grid. The comparison used the same inputs, grid grouping, 50 Hz mains setting, filter states and running standardisation, with only `car=False` changed. Scores below use every sample including startup. All four seconds fall inside the 60-second standardisation warm-up. The dataset's separate preprocessed files were excluded.

## Results

| Flag type | Flagged one-second channel blocks / evaluated |
|---|---:|
| Flat | 0 / 1,024 |
| Clipped | 0 / 1,024 |
| Residual line noise | 0 / 1,024 |
| Nonfinite | 0 / 1,024 |
| Any of the four | 0 / 1,024 |

All 16 grid-seconds had a complete upstream flag report. The two configurations produced identical reports.

| Final standardised output statistic | Common average off | Common average on |
|---|---:|---:|
| RMS across all channel samples | 0.965561 | 1.043635 |
| RMS of the spatial mean within each grid | 0.896846 | 0.130338 |

The RMS sample-by-sample difference between the two final outputs was 1.205313. The grid-mean statistic averages the 64 channels for every grid and time point before taking RMS. Per-channel standardisation follows the common average, so the final grid mean can be nonzero. The comparison measures the change in shared signal. It does not establish which component was noise or how a decoder would perform.

## Reproduce

From the [public recording directory](https://physionet.org/files/hd-semg/2.0.0/pr_dataset/subject01_session1/), download only `maintenance_raw_sample1.hea`, `maintenance_raw_sample1.dat` and `label_maintenance.txt` to a local directory outside the repository. The runner checks the exact SHA-256 of all three. The signal file is 4 MiB. Set both `HIP_VISIBLE_DEVICES` and `CUDA_VISIBLE_DEVICES` to `-1`. Set `OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS` and `MKL_NUM_THREADS` to `1`.

```sh
python experiments/2026-12-07-hd-emg-validation/validate.py "/path/to/local-directory"
```

The command prints aggregate JSON. With 257-sample chunks and with one 8,192-sample chunk per grid, flag counts matched exactly and every reported RMS differed by less than 1e-12. No thresholds were fitted. These measurements cover one recording, one task and one session.
