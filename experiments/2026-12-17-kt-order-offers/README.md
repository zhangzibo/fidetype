# KT order offer candidate

Prospective only. Register the features and selection rule before using calibration data. No evaluation, certification, asset changes or manifest update here.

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

## Proposed rule

1. For the top-scoring rendered candidate, use forward minus reversed LM score per character (no EOS), weighted by mean character confidence. The second feature is expected squared confidence change under random permutation minus mean adjacent squared change. These read rendered order, which can lose edits and spaces. Missing confidence or too few characters (2 and 3 required respectively) suppresses an offer. Uniform controls lack confidence by construction, so suppression alone gives no evidence of order sensitivity.
2. Use the sheet permutation's first 108 fit and policy bursts. No LTT decisions enter selection. Seed 3305 separately draws 300 equal-score lists and one random-window control per selected length from the original six-run pool (shared with P5-31). The latter is named `shuffled`. Both must pass the SDK offer control, including its half-rate limit and count or Fisher test.
3. Use ascending real-offer ranks `m // 20` for singles, then `m // 40` for both together if neither single qualifies. Missing values rank first and a missing cutoff is ineligible. Prefer the lowest worst null rate, direction first on ties. Require at least 85% retention on selection as a screen. No fallback choice on failure.
4. The local adapter only changes final offers to withholds. It supports the quiet decision interface for a future independent recheck. That still requires both original controls, unchanged commits and sheet agreement, and at least 56 of 65 real LTT offers (`retention(65, after)`). A selection result cannot establish these outcomes.

Generated checks use `.venv\Scripts\python.exe -I -B -m pytest --noconftest -p no:cacheprovider -q experiments/2026-12-17-kt-order-offers/test_order_gate.py` with CPU masks and single-thread limits.
