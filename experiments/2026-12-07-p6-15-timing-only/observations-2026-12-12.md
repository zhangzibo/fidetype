# Paired timing-only observations

The [registered protocol](plan.md) compares held-out top-1 accuracy after fitting the same decoder on measured signals and on a reproducible continuous noise signal. The windows, overlap, event order, labels and recording boundaries are shared between arms. Each interval below resamples paired participants 2,000 times with seed 0. It is conditional on the registered noise realization.

## emg2qwerty oracle key decoder

The personalised shrinkage LDA scored 243,068 of 479,484 held-out keys correctly on real EMG (50.69%) and 38,689 on timing-only input (8.07%). The paired gain was **42.62 percentage points**, with a participant-bootstrap 95% interval of **40.17 to 45.27 points**. The lower bound exceeds zero, so the preregistered timing-ambiguity flag is false. The evaluation used 15,867 prompts from 104 participants, with the registered key timestamps in both arms. [Machine-readable diagnostic](emg2qwerty-timing-2026-12-12.json)

All 1,135 local sessions matched the registered roster, metadata counts and file sizes. Each participant's last training session supplied their fit, and their test session supplied the scored prompts. The real-arm accuracy exactly reproduced the archived decoder accuracy of 0.5069366235369689. Every field in the historical card's `metrics` block matched the new local score. The original always-commit system still failed its policy controls. Source data and derived results carry CC BY-NC-SA 4.0, for non-commercial research. [Archived decoder result](../2026-11-16-p6-02-scorer/results/e2q.json) · [Original scored card](../../benchmark/results/v0.2/emg2qwerty__lda-oracle__always-commit.json) · [Dataset licence and attribution](../../LICENSES/DATA.md)

Both shipped oracle LDA submissions have a verified diagnostic. A second producer run for the guard reproduced the ordered participant counts and held-out reference digest exactly. Each local card passed the scorer's check against its own submission digest, and the guard's original metrics also matched. The two cards share the same decoder and evaluated keys. They contribute one decoder comparison. [Guard diagnostic](emg2qwerty-guard-timing-2026-12-12.json) · [Original guard card](../../benchmark/results/v0.2/emg2qwerty__lda-oracle__guard.json)

## bigP3BCI row-column EEG speller

With all seven flash sequences, the shipped decoder selected the correct character on 376 of 468 known-target trials using real EEG (80.34%) and on 0 of 468 using timing-only input (0%). The paired gain was **80.34 percentage points**, with a participant-bootstrap 95% interval of **66.45 to 92.74 points**. The timing-ambiguity flag is false for this noise realization. [Standalone decoder result](bigp3bci-timing-2026-12-12.json)

The producer checked the size and SHA-256 of all 130 PhysioNet Study A row-column EDFs. Each of 13 participants supplied five calibration and five test runs. The decoder uses nested run-held-out fits. Its top-ranked choice can be “no selection”, which counts as a miss against a known target here. The demo also reports accuracy after selecting the best grid item (85.5%); that statistic excludes the “no selection” class from the choice. Calibration and test repeat the same five prompts. These results apply to that prompt schedule. The dataset licence is CC BY 4.0. [Shipped speller](../../docs/p300-speller.md) · [PhysioNet dataset and attribution](https://physionet.org/content/bigp3bci/1.0.0/)

## Reproduction

Run these PowerShell commands from the repository root with the local licensed archives. The commands write the private evidence and the newly scored card to a fresh temporary directory.

```powershell
$env:HIP_VISIBLE_DEVICES = '-1'
$env:CUDA_VISIBLE_DEVICES = '-1'
$env:OMP_NUM_THREADS = '1'
$env:OPENBLAS_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
$data = Join-Path $env:USERPROFILE 'bci-data'
$exp = 'experiments/2026-12-07-p6-15-timing-only'
$work = New-Item -ItemType Directory -Path (Join-Path $env:TEMP ([guid]::NewGuid().ToString()))
$raw = Join-Path $data 'raw/emg2qwerty/extracted/emg2qwerty-data-2021-08'
$archive = Join-Path $data 'derived/p6-02-scorer'
foreach ($policy in 'always-commit','guard') {
    $submission = Join-Path $archive "submissions/emg2qwerty__lda-oracle__$policy"
    .venv\Scripts\python.exe -I "$exp/emg_card.py" --submission $submission --data $raw --out "$work/$policy-evidence.json"
    if ($LASTEXITCODE -ne 0) { throw "Producer failed for $policy" }
    .venv\Scripts\python.exe -I -m fidetype.benchmark score emg2qwerty $submission --truth "$archive/truth/emg2qwerty.jsonl" --timing-evidence "$work/$policy-evidence.json" --B 2000 --seed 0 --out "$work/$policy-card.json"
    $expected = if ($policy -eq 'guard') { 0 } else { 1 }
    if ($LASTEXITCODE -ne $expected -or !(Test-Path "$work/$policy-card.json")) { throw "Score failed for $policy" }
}
.venv\Scripts\python.exe -I "$exp/run.py" bigp3bci-rc-lda --data "$data/raw/bigp3bci"
```

The scorer verifies the binding to the original submission, split, reference sequences and cluster denominators. Read the aggregate field `decoder_timing_control` in each new card. The scorer returns 0 for the guard card, 1 for the historical always-commit policy's failed controls and 2 if it rejects the evidence. The timing diagnostic measures the decoder before policy decisions.

The EEG command prints its standalone aggregate. Both producers use the protocol committed at `bead8818`.

## Remaining comparisons

- **KT-sEMG.** The archive matches the registered 29-run roster, including 172 test bursts across six runs. Its per-run feature cache contains times, features and labels. The timing arm also needs the raw recording lengths and clipped windows. The raw CSV archive totals 20.98 GB. [KT producer](emg_card.py)
- **Toronto sEMG.** The local archive contains 1,968 RHD recordings, the window cache and the held-out composition corpus. The registered comparison requires two preprocessing passes and fresh CNN fits for the cross-session, session-calibrated and cross-subject regimes. The designated CPU environment lacks PyTorch, and the three generated Toronto regime tests skipped on that dependency. The other seven timing-control tests passed. [EMG protocol](emg-plan.md)
- **Synchronous SpanishBCBL.** The cache grew from the original 20 blocks across 11 participants to 80 blocks across 23. All 20 original NPZ/sidecar pairs are still present. A comparable run needs a private index restricted to the original block roster, preserving the cache index's sorted-sidecar order for the registered noise ordinals. It also needs both grouped-CV fits on those blocks. Running on the live 80-block index would change the evaluated cohort. [Original roster](../2026-11-08-m2-real-keystroke/results/decoder.json) · [Original split and decoder](../2026-11-08-m2-real-keystroke/results.md)
