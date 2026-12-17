# KT-sEMG v0.2 · 2026-12-16

**P6-05 option (c), scoped to the current oracle-timed LDA baseline.** Neither the published LTT procedure nor the SDK's CRC threshold search gives a nonvacuous guard with the saved gate and 22/33/34 allocation. The [track documentation](../../docs/benchmark-tracks.md#kt-semg-calibration-limits-v02) and [guard card](../../benchmark/results/v0.2/kt-semg__lda-oracle__guard.json) record this limitation. The original split, policy and metrics are unchanged.

## What blocks a commit

The [original guard](../2026-11-16-p6-02-scorer/results/guard-kt.json) spent 22 of 89 bursts on fitting and 33 on policy selection. It reserved 34 for the risk check. For marginal wrong commits per burst, the smallest possible exact binomial p-value at 5% risk is 0.95^34 = 0.17482461. That exceeds 0.10. Even with no errors LTT needs 45 bursts. This rules out every threshold in the published procedure.

For the separate CRC question, [run.py](run.py) lowered only the frozen confidence threshold to zero. It obtained **34 offers, zero eligible commits**. Guard risk ranged from 0.79821433 to 0.88596491. The [decision policy](../../src/fidetype/trust/policy.py) requires risk at most 0.10 independently of confidence. No higher confidence threshold can admit a burst here. These are gate scores, not measured error probabilities.

[SDK CRC](../../src/fidetype/trust/risk_control.py) enumerates finite eligible scores and positive infinity. All 34 scores are ineligible (negative infinity), leaving just positive infinity. Offers have zero wrong-commit loss here. Even setting every potential commit loss first to zero and then to one gives the same result. The bound 1/35 = 0.02857 passes 0.05 **only for never committing** in that search. This diagnostic needs no private labels and makes no new confidence claim.

The [paired always-commit card](../../benchmark/results/v0.2/kt-semg__lda-oracle__always-commit.json) uses the same first choices via [write_always_commit](../2026-11-16-p6-02-scorer/run.py). All 172 test bursts were wrong. Any nonempty subset of m choices therefore has m errors. Even 1 to 8 such commits would stay below 5% observed marginal error while producing no correct burst. That arithmetic concerns this test only. It cannot by itself establish whether a certificate exists.

## Scope and reproduction

This is a post-hoc feasibility check. The 67-burst alternative would require removing the policy-selection dependence. Three calibration runs do not establish burst independence or exchangeability. Other rules, gates, decoders and splits remain open.

The script matches the split digest, decoder version (12-character SHA-256 prefix) and guard ID. It reconstructs the 89 burst IDs and groups from derived times in the three calibration runs, orders them by the published split, then applies the seed-0 permutation. It uses only the last 34 feature slices with the saved decoder and the producer's key-to-CTC transform. It does not use labels to decide eligibility, verify label fingerprints, refit, read recordings or write caches. The initial inventory found two bursts with out-of-vocabulary keys whose full labels could not be recovered from cached class indices.

Run at the repository root with the original derived scorer outputs. Tests use generated inputs and public metadata.

```powershell
$env:OMP_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
.venv\Scripts\python.exe -I -B experiments/2026-12-16-kt-certification/run.py
.venv\Scripts\python.exe -I -B -m pytest -q --noconftest -p no:cacheprovider experiments/2026-12-16-kt-certification/test_certification.py tests/test_kt_semg_calibration.py
```
