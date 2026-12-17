# Two-image EEG decisions on new concepts, 2026-12-16

**The gate missed the registered target for both people.** It committed
on 103 and 92 of 4,000 real units, respectively. Neither person reached
the required 200 commits (5%). There were no observed wrong commits on
real inputs. Both people passed the conditional error checks and all
three null checks. Low selection was the only failure for each person.

The [registration](plan.md) at `ea2f2987` fixes one gallery of two images
per test image. The true image is always present. Both cutoffs were fixed
before either test archive was read. In registration order they were
0.26571803 and 0.26349477 in absolute cosine difference. The 950th order
statistic targets about 5% on the calibration split. It sets no minimum
selection rate on new concepts.

## Results

Each row covers 4,000 four-trial units. The first and second blocks
follow registration order. All rates and upper limits are percentages.
Each cell gives the observed rate, then the one-sided 95% Clopper–Pearson
upper limit and the 95th percentile from resampling whole image pairs.
The last two columns use different denominators.

| Input | Commits | Wrong | Commits / unit | Wrong / unit | Wrong / commit |
|---|---:|---:|---:|---:|---:|
| First, real | 103 | 0 | 2.575 / 3.026 / 4.025 | 0 / 0.075 / 0 | 0 / 2.867 / 0 |
| First, N1 | 4 | 3 | 0.100 / 0.229 / 0.175 | 0.075 / 0.194 / 0.150 | 75 / 98.726 / 100 |
| First, N2 | 0 | 0 | 0 / 0.075 / 0 | 0 / 0.075 / 0 | undefined / 100 / 100 |
| First, N3 | 0 | 0 | 0 / 0.075 / 0 | 0 / 0.075 / 0 | undefined / 100 / 100 |
| Second, real | 92 | 0 | 2.300 / 2.729 / 3.750 | 0 / 0.075 / 0 | 0 / 3.204 / 0 |
| Second, N1 | 1 | 0 | 0.025 / 0.119 / 0.075 | 0 / 0.075 / 0 | 0 / 95 / 100 |
| Second, N2 | 0 | 0 | 0 / 0.075 / 0 | 0 / 0.075 / 0 | undefined / 100 / 100 |
| Second, N3 | 4 | 3 | 0.100 / 0.229 / 0.200 | 0.075 / 0.194 / 0.150 | 75 / 98.726 / 100 |

N1 shuffles trials across channels, N2 reverses time and N3 uses
spectrum-matched noise. The null rule tests selection. Null errors
are descriptive. For both real conditional error and null selection,
the observed limit was 10% and each upper limit had to be at most 20%.

The unit bounds ignore dependence. The bootstrap draws 100 whole pairs
with replacement 10,000 times. An empty conditional denominator gets
error one. Resampling pairs with no observed mistakes cannot reveal
unseen mistakes. Shared participant and model effects remain. These
closed choices do not establish open image reconstruction, deployment
safety or transfer to other people.

## Reproduction

Run from the repository root with NumPy and SciPy (here 2.5.4 and 1.18.1).
The [scorer](paired.py) reads the four registered score archives under
`FIDETYPE_BCI_DATA` or `~/bci-data`. It prints the [aggregate report](summary.json)
by default. Add `--save` to regenerate it. The [tests](test_paired.py) use
generated scores only.

```powershell
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
$env:OMP_NUM_THREADS='1'
$dir='experiments/2026-12-16-a1b-paired-gallery'
.venv\Scripts\python.exe -I -B "$dir/paired.py"
.venv\Scripts\python.exe -I -B -m pytest -p no:cacheprovider -q "$dir/test_paired.py"
```
