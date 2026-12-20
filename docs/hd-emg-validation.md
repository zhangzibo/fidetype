# Common-average reference on a public high-density EMG recording

The `hd-emg` preset flagged **0 of 1,024 one-second channel blocks** on a four-second Hyser forearm recording. The recording contained four 64-electrode grids sampled at 2,048 Hz. Its annotations identify the gesture. Independent clean-segment labels would be needed to estimate a false-flag rate. [Hyser dataset, version 2.0.0](https://doi.org/10.13026/hxan-pe94)

The comparison ran the preset once with its default common average and once with `car=False`. Each grid used its own reference. All other settings and inputs matched.

| RMS of the standardised output | Reference off | Reference on |
|---|---:|---:|
| Mean across electrodes in each grid | 0.896846 | 0.130338 |
| All electrode samples | 0.965561 | 1.043635 |

The reference reduced the shared grid-mean RMS by 85.47%. The electrode RMS increased slightly. Both measurements include filter startup and fall within the running standardiser's warm-up. The check measured signal processing on one trial. Decoder accuracy and performance on other grids remain unmeasured. [Method, source files and reproduction command](../experiments/2026-12-07-hd-emg-validation/results.md)

A later check ran the preset after the warm-up: [high-density EMG after warm-up](hd-emg-post-warmup.md).
