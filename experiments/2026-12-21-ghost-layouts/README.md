# Which sensor layouts transfer to held-out recordings?

**Internal benchmark for all error results (BNCI 013-2015, non-commercial).** P300 uses Study A of bigP3BCI. [BNCI source](../../wiki/entities/bnci-013-2015-errp-dataset.md) · [bigP3BCI source](../../wiki/entities/bigp3bci-dataset.md) · [preregistration](prereg.md) · [aggregate evidence](results/aggregate.json) · [hardware mapping](../../wiki/questions/ghost-device-layouts.md)

**The four-site error panel reached 0.8116 AUC. The four-site P300 panel reached 0.6832.** These were the primary 32-site searches. After limiting the rate to 200 Hz and adding 5 µV RMS noise, their final scores were 0.8078 and 0.6805. The fixed four-site midline comparison reached 0.7876 and 0.6878 at native rates. Selecting sites did not always improve on a simple placement.

The primary eight-site winners reached 0.8205 and 0.7012 at native rates. The supplemental error search tied 15,486 eight-site layouts for the best screening score. Its selected layout reached 0.7913 on the next session. The study set no minimum acceptable AUC.

## How to read the tables

We ranked 4,447,912,272 panel entries across nine searches using a fixed additive linear score. Every 2-, 4- and 8-site subset was scored on held-out examples within its search. The primary searches shared 32 sites. A separate error search used all 64. We sealed the winners before opening the final evaluation. The final results compare those choices with 99 randomly drawn layouts of the same size per search and with the 32 shared sites together.

Each person contributed 16 positive and 16 negative examples to each primary screen. The supplemental screen used only four of each per person. Its many ties and tiny sample make the screen AUC particularly optimistic. We used the earliest tied tuple in frozen order. The same people contribute to ranking and evaluation. Error uses the next session. P300 uses later runs in one session. The tables give equal-person means and descriptive 95% intervals from 10,000 whole-person draws. The JSON includes the paired intervals, changes from native clean, tie counts, exact rank checks and class counts.

All noise experiments refit the same model on the same sites. Clean means no extra noise. We also added independent white noise at the output sample rate and averaged three realizations per person. These changes simulate limited sampling and additive noise only. They omit contact, reference, fit and motion effects. No hardware was measured.

## Error (internal benchmark)

6 people. 4,437,357,516 panel scores. All sites in search order, with shared sites first and the supplemental sites appended for error.

F3 Fz F4 T7 C3 Cz C4 T8 CP3 CP4 P3 Pz P4 PO7 PO8 Oz FP1 FP2 F7 F8 FC5 FC1 FC2 FC6 CPz P7 P5 PO3 POz PO4 O1 O2 FCz C1 C2 AF3 AF4 AF7 AF8 AFZ C5 C6 CP1 CP2 CP5 CP6 F1 F2 F5 F6 FC3 FC4 FPZ FT7 FT8 IZ P1 P10 P2 P6 P8 P9 TP7 TP8

| Candidate sites | Selected | Screen AUC | Tied for best | Final AUC [95% interval] | Final minus random | Final minus all 32 |
|---|---|---:|---:|---:|---:|---:|
| 32 | Cz O1 | 0.8561 | 1 | 0.8027 [0.6822, 0.8783] | 0.0888 | 0.0619 |
| 32 | Cz PO8 FP2 P7 | 0.9102 | 1 | 0.8116 [0.7105, 0.8908] | 0.0645 | 0.0708 |
| 32 | Cz Pz PO7 PO8 FP2 F7 P7 PO4 | 0.9102 | 1 | 0.8205 [0.7208, 0.8979] | 0.0628 | 0.0796 |
| 64 | Cz P7 | 0.9688 | 4 | 0.8112 [0.7162, 0.8735] | 0.0965 | 0.0704 |
| 64 | Cz Pz POz AF8 | 1.0000 | 25 | 0.7698 [0.6786, 0.8230] | 0.0214 | 0.0290 |
| 64 | Fz Cz Pz FP2 F8 POz AF8 IZ | 1.0000 | 15,486 | 0.7913 [0.7117, 0.8445] | 0.0247 | 0.0504 |

Fixed panels and winners from the other search, where all sites exist. The rank includes ties.

| Candidate sites | Panel | Screen AUC | Rank | Tied | Final AUC |
|---|---|---:|---:|---:|---:|
| 32 | Cz P7 | 0.8503 | 3 | 1 | 0.8112 |
| 32 | Fz Cz | 0.8145 | 41 | 3 | 0.7589 |
| 32 | Fz Cz Pz Oz | 0.8470 | 1,974 | 99 | 0.7876 |
| 32 | T7 T8 F7 F8 | 0.6862 | 35,747 | 13 | 0.7101 |
| 64 | Cz O1 | 0.9063 | 101 | 51 | 0.8027 |
| 64 | Fz Cz | 0.8854 | 212 | 73 | 0.7589 |
| 64 | Cz PO8 FP2 P7 | 0.9792 | 175 | 634 | 0.8116 |
| 64 | Fz Cz Pz Oz | 0.9063 | 68,360 | 30,274 | 0.7876 |
| 64 | T7 T8 F7 F8 | 0.7083 | 616,882 | 5,116 | 0.7101 |
| 64 | Fz Cz FC1 FC2 CPz FCz C1 C2 | 0.8646 | 2,514,572,205 | 406,559,643 | 0.7591 |
| 64 | Cz Pz PO7 PO8 FP2 F7 P7 PO4 | 0.9688 | 2,116,830 | 11,218,600 | 0.8205 |

### Effect of sampling and noise on error (internal benchmark)

Mean final AUC. Each cell gives clean / added 5 µV RMS. The original files supply the reference and the native rate.

| Panel | Native (512 Hz) | 200 Hz | 128 Hz |
|---|---:|---:|---:|
| All 32 shared sites | 0.7408 / 0.7939 | 0.8010 / 0.8025 | 0.7355 / 0.7870 |
| Fz Cz FC1 FC2 CPz FCz C1 C2 | 0.7591 / 0.7582 | 0.7615 / 0.7595 | 0.7589 / 0.7549 |
| Cz O1 | 0.8027 / 0.7994 | 0.8038 / 0.7956 | 0.8058 / 0.7952 |
| Cz PO8 FP2 P7 | 0.8116 / 0.8109 | 0.8142 / 0.8078 | 0.8137 / 0.8056 |
| Cz Pz PO7 PO8 FP2 F7 P7 PO4 | 0.8205 / 0.8189 | 0.8240 / 0.8150 | 0.8194 / 0.8115 |
| Cz P7 | 0.8112 / 0.8095 | 0.8165 / 0.8089 | 0.8120 / 0.7995 |
| Cz Pz POz AF8 | 0.7698 / 0.7656 | 0.7730 / 0.7634 | 0.7722 / 0.7592 |
| Fz Cz Pz FP2 F8 POz AF8 IZ | 0.7913 / 0.7881 | 0.7914 / 0.7869 | 0.7925 / 0.7824 |
| Fz Cz | 0.7589 / 0.7569 | 0.7607 / 0.7555 | 0.7584 / 0.7516 |
| Fz Cz Pz Oz | 0.7876 / 0.7841 | 0.7908 / 0.7833 | 0.7906 / 0.7767 |
| T7 T8 F7 F8 | 0.7101 / 0.7080 | 0.7114 / 0.7089 | 0.7070 / 0.7031 |

## P300

13 people. 10,554,756 panel scores. All sites in search order, with shared sites first and the supplemental sites appended for error.

F3 Fz F4 T7 C3 Cz C4 T8 CP3 CP4 P3 Pz P4 PO7 PO8 Oz FP1 FP2 F7 F8 FC5 FC1 FC2 FC6 CPz P7 P5 PO3 POz PO4 O1 O2

| Candidate sites | Selected | Screen AUC | Tied for best | Final AUC [95% interval] | Final minus random | Final minus all 32 |
|---|---|---:|---:|---:|---:|---:|
| 32 | C4 F8 | 0.7028 | 1 | 0.6765 [0.6427, 0.7083] | 0.0122 | -0.0157 |
| 32 | C4 F8 FC6 P7 | 0.7139 | 1 | 0.6832 [0.6533, 0.7128] | 0.0067 | -0.0091 |
| 32 | F4 C4 T8 FP1 F8 CPz P7 O2 | 0.7168 | 1 | 0.7012 [0.6651, 0.7373] | 0.0153 | 0.0089 |

Fixed panels and winners from the other search, where all sites exist. The rank includes ties.

| Candidate sites | Panel | Screen AUC | Rank | Tied | Final AUC |
|---|---|---:|---:|---:|---:|
| 32 | Fz Cz | 0.6746 | 150 | 3 | 0.6667 |
| 32 | Fz Cz Pz Oz | 0.6794 | 15,441 | 347 | 0.6878 |
| 32 | T7 T8 F7 F8 | 0.6893 | 5,158 | 235 | 0.6636 |

### Effect of sampling and noise on P300

Mean final AUC. Each cell gives clean / added 5 µV RMS. The original files supply the reference and the native rate.

| Panel | Native (256 Hz) | 200 Hz | 128 Hz |
|---|---:|---:|---:|
| All 32 shared sites | 0.6923 / 0.6922 | 0.6925 / 0.6921 | 0.6929 / 0.6925 |
| Fz Cz | 0.6667 / 0.6651 | 0.6666 / 0.6648 | 0.6666 / 0.6643 |
| Fz Cz Pz Oz | 0.6878 / 0.6865 | 0.6881 / 0.6858 | 0.6884 / 0.6855 |
| C4 F8 | 0.6765 / 0.6741 | 0.6764 / 0.6728 | 0.6762 / 0.6711 |
| C4 F8 FC6 P7 | 0.6832 / 0.6816 | 0.6831 / 0.6805 | 0.6829 / 0.6794 |
| F4 C4 T8 FP1 F8 CPz P7 O2 | 0.7012 / 0.7000 | 0.7012 / 0.6995 | 0.7013 / 0.6982 |
| T7 T8 F7 F8 | 0.6636 / 0.6614 | 0.6635 / 0.6611 | 0.6641 / 0.6600 |

## Reproduce

Use the [registered inputs and CPU limits](prereg.md). Plan and freeze at `1594e086`. Implementation at `35930e01`. Independent code review passed 27 generated tests, including direct arithmetic, offsets beyond 2³², noise sharing and restart integrity. Run from the repository root with a fresh output name. This run used `g56-layout-01`. Keep the private ranking files, checkpoints and recordings under the data root.

```powershell
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
$env:OMP_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
.venv\Scripts\python.exe -I -B experiments/2026-12-21-ghost-layouts/run.py --output new-layout-replay
```

For an interruption, add `--resume` with the original output name and unchanged sources. The ranking files alone take over 4 GB. The full ranks stay private. The [lookup function](layout_search.py) reads the exact score for a sorted panel and counts the entries strictly above it.
