# Aggregate renderer cold review

**Changes requested.** Reviewed [render_results.py](../render_results.py) `9662aeeacab0e2cad9c7d9fedff88f841b5fd324`, [test_render_results.py](../test_render_results.py) `4312b0e6aa91d30f74013b1432a22920673b2312` and [score.py](../score.py) `cda742789d2d453cd42b6baa355cf970c3f95fe4`. Verified the preregistration SHA-256 `1971de03d61d220cc17a017cb5683558d9ceef89e813a62c453ae3b42a8583cf` and the scorer's public control and drop-score pins against their sidecars.

1. **Unsupported verdicts on missing evidence.** The CLI rendered M-P and G-P and stated that the registered criteria passed from an object containing just those two labels. The hypothesis rows said “Not reported”. An unrelated plan digest also passed. For a nonfault report, require the scorer's plan pin and the corresponding hypothesis outcomes before printing verdicts. Preserve the scorer's unpinned fault format and its genuine partial-evidence states.
2. **Two registered threshold roles are missing.** Section 7a requires reporting the frozen drop score's LTT threshold. A generated summary included both scorer fields, `drop_ltt_report_only=0.92` and `threshold_floor=0.90`. The report displayed neither as such. Label both explicitly. The calibration error cutoff of 0.90 serves a different purpose.
3. **Bootstrap qualification is incomplete.** The table identifies one-sided session-bootstrap limits but omits the section 8 limitation that the eight-session resampling excludes calibration-draw variance. State this beside the limits, particularly for one-seed comparisons.

All four renderer tests passed on CPU. An independent partial-evidence case with 10 wrong among 10 commits yielded T-F and G-F while HG1 remained N. Precision, coverage and error bounds used fractions. Unknown top-level and nested session text stayed out of the generated Markdown. The renderer preserved null gate thresholds, displayed E-O12 first in the guard table, and stated the partly exposed target and extra gate-label budget. Only generated inputs were used.

## Renderer recheck

**Changes requested on finding 1. Findings 2 and 3 pass.** Verified renderer blob `be4bb01113adc6b93a9d0742ee3dd63fbd5ec61e` and test blob `103d4d19137dcc1a8d2463eb8384c0e3850fea50`. All 12 focused synthetic CPU tests passed.

The original labels-only, wrong-pin and unsupported G-P cases failed before replacing an existing output file. A partial run still rendered G-F with HG1 undetermined. The operative 0.90 floor and report-only 0.92 threshold are now identified separately. The bootstrap caption covers the eight-session resampling, excluded calibration-draw variance and single-draw limitation.

Finding 1 remains open for internally contradictory summaries. With the correct pin, the CLI printed G-P and stated that coverage passed while displaying HG2 seed outcomes of pass and fail and a J-200 seed-2 condition of T-Q. Section 9 requires T-P on both seeds. Independently, M-P was rendered with a failed H1 comparison at K=50 despite H1 requiring all three budgets to pass. Check the decisive seed and comparison outcomes against their parent verdicts before rendering an affirmative claim. Add regressions for both contradictions while preserving valid partial and fault reports.

## Finding 1 final recheck

**PASS. Finding 1 is closed** for renderer `887a3c246c180f40904e91418ff3694ae73bd210` and tests `248f2f879a3f030590276de8315296858b0a7fbf`. Eighteen focused synthetic CPU cases passed, including partial-evidence and fault reports. Three unrelated cases were deselected.

Independent CLI probes reproduced both previous contradictions. M-P with a failed H1 comparison at K=50 and G-P with a failed HG2 seed and a J-200 seed-2 T-Q condition both exited unsuccessfully, emitted no stdout, and preserved an existing report byte for byte. The same evidence rendered when the parent outcomes and labels were corrected to M-0 and G-V respectively. A consistent M-P/G-P control also rendered.
