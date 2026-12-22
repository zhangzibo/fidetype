# Could a P300 response confirm a proposed selection?

**The proxy failed.** The seven-repeat rule selected the intended cell in only **49 of 468** copy-spelling trials. It selected one wrong cell and withheld 418 times. Correctness among the 50 resolved trials was 98%. That leaves most intended selections unanswered.

A person attended to a target on a grid. A proposed cell matches when the rule resolves exactly that cell. The study contained no explicit yes/no prompt, refusal, tool action or consent label. These numbers measure selection agreement. They cannot establish safe authorization.

## Results

[Study A](https://doi.org/10.13026/0byy-ry86) contributed 36 held-out trials per person, 13 people and 130 verified files across training, calibration and testing. All earlier full-montage checks reproduced within tolerance. The recorded times include the response window through the last included flash. Median and 95th percentile round to the same values.

| Repeats | Flashes | Seconds, median / 95th | Correct | Wrong | Withheld |
|---|---:|---:|---:|---:|---:|
| 1 | 17 | 2.80 / 2.80 | 8 | 0 | 460 |
| 3 | 51 | 7.05 / 7.05 | 32 | 3 | 433 |
| 7 (primary) | 119 | 15.55 / 15.55 | 49 | 1 | 418 |

- Correct selections reached 10.47% (95% participant bootstrap interval 1.28–24.36%). The lower endpoint missed the required 50%. Only 572 of 6,552 target flashes yielded a positive vote. The detector abstained on 4,703 target flashes.
- Wrong selections reached 0.21% (0–0.64%), below the 5% upper endpoint limit. One of 13 people had a wrong selection. The one-sided 95% upper limit on the fraction of people with any wrong selection was 31.63%.
- The one wrong cell shared a target axis. Averaged over all wrong proposals the false match fraction was 1/33,228. For alternatives on a shared axis it was 1/7,020. The alternatives reuse the same trials.
- Shuffled alignment averaged 0.019% hits over 999 draws. The paired hit advantage was 10.45 percentage points (1.28–24.31), tail fraction 0.001. Both pre-stimulus and artefact-only controls withheld on all 468 trials.

## Reproduction

[Pre-registration](prereg.md) at `d31b1162`, [implementation](run.py) at `42e12a2f` and [aggregate results](results/aggregate.json). See [bigP3BCI and PhysioNet attribution](../../docs/p300-speller.md#data) for the CC BY 4.0 source. We extracted flash windows, fitted within-person models and scored repeated votes. All outputs are offline.

Run from the repository root with the registered local inputs. Set `HIP_VISIBLE_DEVICES` and `CUDA_VISIBLE_DEVICES` to `-1`. Set `OMP_NUM_THREADS`, `MKL_NUM_THREADS` and `OPENBLAS_NUM_THREADS` to `1`.

```powershell
$study = 'experiments/2026-12-21-ghost-confirm-p300'
.venv\Scripts\python.exe -I -B -m pytest -q -p no:cacheprovider $study
.venv\Scripts\python.exe -I -B "$study/run.py" --output new-replay
```

Use a fresh run name. The private derived folder holds separate scores and targets. Only the aggregate may enter Git.
