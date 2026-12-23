# KT order offer candidate

The [plan](plan.md), candidate and recheck were registered at `87aad081`.
This is a calibration study. It cannot certify or deploy a guard.

## Authorized CPU run

After independent review and clearance to run, use PowerShell from the
repository root with the editable CPU environment. Run once, outside timing
measurements. The same command with `--verify` in place of `--run` checks
the files without decoding, selecting, evaluating or writing a report.

```powershell
$env:HIP_VISIBLE_DEVICES='-1'; $env:CUDA_VISIBLE_DEVICES='-1'; $env:OMP_NUM_THREADS='1'; $env:OPENBLAS_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'; .venv\Scripts\python.exe -I -B experiments/2026-12-17-kt-order-offers/run_cpu.py --run
```

[The runner](run_cpu.py) uses `FIDETYPE_BCI_DATA` (default `~/bci-data`)
and `FIDETYPE_PRETRAINED_DIR` (default `<bci-data>/pretrained`). It checks
sizes and SHA-256 against the following manifests at `a1610be8`.

- The [KT manifest](../../src/fidetype/pretrained/manifests/kt-semg-lda.json)
  identifies the card, weights and guard in `pretrained/kt-semg-lda/`.
- The [T15 manifest](../../src/fidetype/pretrained/manifests/t15-m4-13.json)
  identifies the exact P5-33 LM in `pretrained/text/eng_tatoeba_6gram_mkn.npz`.
- The [Dataverse v1.1 manifest](../../src/fidetype/benchmark/hub/manifests/kt-semg-dataverse-v1.1.json)
  identifies the CSV, key log and start time for each of the six registered
  guard runs under `raw/kt-semg/`. No other runs are opened.

The runner pins the registered files and the relevant SDK modules at
`4d2f2658`. The live collector and SDK recheck, control generation and Fisher
test match `a1610be8`. It checks each burst start against the event order,
uses rendered lengths and resets the pool scaler per run. It defers seed-0
null draws until the choice is fixed. Calling P5-33's whole `kt_data()`
would draw those controls early and append to its log.

Allow roughly 5–10 minutes on one CPU thread, based on the
[P5-33 timings](../2026-11-21-p5-33-withhold/results.md). The runner reads
one recording at a time and prints progress after each run. It writes only
`<bci-data>/derived/2026-12-17-kt-order-offers/report.json` and refuses to
overwrite it. Keep this aggregate private. An exit code of zero means the
procedure completed. Read `passed` for the verdict. A null `selection.choice`
ends the study before recheck. A refusal or interruption gives no verdict.
Do not retune or retry a negative result. A pass still needs independent
review and separate manifest work.

## In-memory use

Use the ungated `kt-semg-lda` guard, the fixed English character LM from [P5-33](../2026-11-21-p5-33-withhold/plan.md) and only the six [P5-31](../2026-11-21-p5-31-offer-control/recheck_kt.py) guard runs. Verify asset identity, split and burst order separately. From the repository root, with these objects already available in an authorized process:

```python
import runpy
gate = runpy.run_path("experiments/2026-12-17-kt-order-offers/order_gate.py")
selection = gate["select_from_runs"](guard, lm, runs)
if selection["choice"] is not None:
    candidate = gate["Candidate"](guard, lm, selection)
```

`runs` maps each of run14, run15, run16, run19, run22 and run23 to the tuple of live n-best lists, integer burst lengths and per-key log posterior matrix (32 columns). Follow P5-31 for lengths (rendered calibration string length) and the pooled real key windows. No reference text is passed. If using existing [P5-33](../2026-11-21-p5-33-withhold/run.py) outputs instead, call `select(guard, lm, nbs, lengths, nulls_for)` with its selection sampler. Never pass test records. Keep inputs local.

## Registered rule

1. For the top-scoring rendered candidate, use forward minus reversed LM score per character (no EOS), weighted by mean character confidence. The second feature is expected squared confidence change under random permutation minus mean adjacent squared change. These read rendered order, which can lose edits and spaces. Missing confidence or too few characters (2 and 3 required respectively) suppresses an offer. Uniform controls lack confidence by construction, so suppression alone gives no evidence of order sensitivity.
2. Use the sheet permutation's first 108 fit and policy bursts. No LTT decisions enter selection. Seed 3305 separately draws 300 equal-score lists and one random-window control per selected length from the original six-run pool (shared with P5-31). The latter is named `shuffled`. Both must pass the SDK offer control, including its half-rate limit and count or Fisher test.
3. Use ascending real-offer ranks `m // 20` for singles, then `m // 40` for both together if neither single qualifies. Missing values rank first and a missing cutoff is ineligible. Prefer the lowest worst null rate, direction first on ties. Require at least 85% retention on selection as a screen. No fallback choice on failure.
4. The local adapter only changes final offers to withholds. It supports the quiet decision interface for a future independent recheck. That still requires both original controls, unchanged commits and sheet agreement, and at least 56 of 65 real LTT offers (`retention(65, after)`). A selection result cannot establish these outcomes.

Generated checks use `.venv\Scripts\python.exe -I -B -m pytest --noconftest -p no:cacheprovider -q experiments/2026-12-17-kt-order-offers` with the CPU masks and single-thread limits above. They need no local assets.
