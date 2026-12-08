# Startup sensitivity of robust normalization

Doubling all three quartile gains with the one-second start was the only one of the eight alternatives to pass the registered replication screen. It reduced both departures in both intervals on both datasets. The shipped one-second start and original gains remain in use. This six-second comparison supports replicating the higher gain on separate recordings before changing a default.

The [design](plan.md) was published at `3656b2d` before reading the comparison output. Two of two PhysioNet EEGMMIDB recordings and eight of eight Toronto sEMG recordings met the six-second requirement. No recording was replaced. Each of the nine cells used the same samples after the normal preset filters. The reference cell reproduced the ordinary robust preset sample for sample on every recording.

| Dataset | Seconds after start | Absolute median at reference | Paired change at double gain | Absolute scaled-IQR departure at reference | Paired change at double gain |
|---|---|---:|---:|---:|---:|
| EEGMMIDB | [2, 4) | 0.06491 | −0.00329 | 0.13230 | −0.04664 |
| EEGMMIDB | [4, 6) | 0.06302 | −0.00274 | 0.12715 | −0.00438 |
| Toronto sEMG | [2, 4) | 0.01538 | −0.00309 | 0.07473 | −0.02089 |
| Toronto sEMG | [4, 6) | 0.01639 | −0.00123 | 0.06480 | −0.01848 |

Results are unitless. Within an interval, the two metrics are the absolute channel median and the absolute departure of the channel IQR divided by 1.349 from one. Each recording contributes its median channel result. The table shows the dataset median at reference and the median of paired recording changes. A negative change means a smaller departure. The [aggregate JSON](aggregate.json) gives every cell in the fixed interval and metric order.

The EEG roster contains two recordings from one participant. The EMG roster contains two recordings from each of four participants. With this roster the analysis cannot establish a population effect, later drift behavior, artifact rejection or a decoder accuracy gain. Higher gains track local variation more quickly and warrant testing over longer recordings.

## Reproduction

The Toronto roster check uses the directory of the original Borealis v1 ZIP, file 836662. Its SHA-256 matched the [archived download record](../../references/README.md). The directory contains 1,968 recordings from 19 participants. Applying the earlier validation order and strides to that directory yields eight paths. Their SHA-256 is `17c22fb53d38a0e8dc397c5d6725d3d15ea70f795e3def220e18f87f0ff526ff` when encoded as UTF-8 paths relative to `CleanData`, with forward slashes and a newline after each path. The comparison checks this digest before reading any Toronto samples. This admission check was added during review and leaves the reported aggregate unchanged.

Use the local public EEGMMIDB (ODC-By 1.0) and Toronto sEMG typing (CC BY 4.0) directories described in the [earlier preset validation](../2026-12-01-p4-31-preset-validation/results.md). Set `HIP_VISIBLE_DEVICES=-1`, `CUDA_VISIBLE_DEVICES=-1`, and `OMP_NUM_THREADS=OPENBLAS_NUM_THREADS=MKL_NUM_THREADS=1`. From the checkout, run the following with the CPU interpreter. The command prints the aggregate JSON.

```sh
python -IB experiments/2026-12-08-robust-z-startup/compare.py --data-root "<bci-data>"
```
