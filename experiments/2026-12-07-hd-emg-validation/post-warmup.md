# Continuous post-warm-up check

One continuous tibialis anterior HDsEMG recording supplied 65 seconds at 2,048 Hz. The BioSemi ActiveTwo recorded 126 unreferenced surface electrodes in a 9 × 14 grid with 4 mm spacing. We selected the 126 grid columns in microvolts. We excluded the separate reference, soleus and mechanical channels. The data repository declares CC0 1.0 Universal and contains an unlimited public distribution statement. [Dataset and licence](https://doi.org/10.17605/OSF.IO/9S3U6) · [Acquisition and HDsEMG column definitions](https://pmc.ncbi.nlm.nih.gov/articles/PMC10326057/)

The input is the first 133,120 samples of the dorsiflexion maximal voluntary contraction file at OSF object `mdjkq`, version 1. Every timestamp matched the sample clock to within 0.000051 ms. Each arm processed the same samples continuously with the normal `hd-emg` preset, 60 Hz mains, in one-second chunks. One arm used the default common average across the grid and one used `car=False`. Each arm maintained its own standardiser. The first 60 seconds supplied warm-up. Only samples in [60, 65) seconds contributed to these aggregates.

| Measurement over five complete seconds | Reference off | Reference on |
|---|---:|---:|
| Flat / clipped / line-noisy / nonfinite channel-seconds | 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 |
| Channel-seconds with any flag, out of 630 | 0 | 0 |
| RMS of grid mean, standardised output | 0.028502 | 0.002399 |
| RMS across electrode samples, standardised output | 0.034229 | 0.068053 |

The grid-mean RMS fell by 91.58%. Total electrode RMS increased. Both values include the effects of each arm's downstream standardisation. Neither identifies what fraction of the shared activity was noise.

**False-flag rate remains unmeasured.** The recording columns provide signals, time and task instrumentation. The study describes placement and visual signal checks. It supplies no independent clean/poor ratings mapped to these electrodes and seconds. A separate electrode-quality study used expert ratings on its own arrays. Those ratings cannot label this recording. A false-flag denominator still requires matched independent quality annotations or a separately documented assessment blinded to the detector output. [Recording protocol and data dictionary](https://pmc.ncbi.nlm.nih.gov/articles/PMC10326057/) · [Expert electrode-quality assessment](https://doi.org/10.3390/s23104759)

## Reproduction

In a scratch directory outside the repository, download the exact prefix (header plus complete CSV rows). The full file's OSF SHA-256 is `c7163c3de79bea0556750ef657f5aeddcbbd8e9ae4972bc8d2c0497edc39680a`. The prefix is 195,968,309 bytes with SHA-256 `5d6016bd168b6c3b718cf83c40929d7fa6640e05b42e5529669d2acef747d5d7`. Use a client that honors HTTP ranges. The runner checks the prefix digest, header, row count and every time sample.

```sh
curl --fail --location --range 0-195968308 --max-filesize 195968309 'https://osf.io/download/mdjkq/?version=1' -o prefix.csv
HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 python -I /path/to/experiment/continuous.py prefix.csv
```

The separate [Hyser forearm result](results.md) covers four seconds during warm-up.
