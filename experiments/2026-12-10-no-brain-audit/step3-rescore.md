# Stored-output rescore of the step-3 output-length control

## Scope and procedure fixed before reading the archived rows

This is a disclosed descriptive second use of the original 99 test outputs. The [step-3 preregistration, sections 3–4](../2026-12-11-gaddy-emg-path/preregistration-step3.md) fixes one test decode and its criteria. The [original test discipline, section 8](../2026-12-11-gaddy-emg-path/preregistration.md) specifies private per-item rows and aggregate reporting. Neither prohibits analysis of the saved outputs. The [step-3 report, section 5](../2026-12-11-gaddy-emg-path/results-step3.md) calls for this length-matched follow-up and disclosing reuse of the test split. The analysis uses only the two archived JSONL outputs and the published aggregate reports. The original configuration, model selection and C3 verdict stay frozen.

Use all real hypotheses, including empty ones, in original item order. Require unique IDs in the ordinary rows and exactly one indexed audit row for every expected condition and item. Cross-check reference, real hypothesis and action across the two writers. Reproduce the published real CER, WER, empty outputs, commits, exact commits, floor, signal-free shares and headline before scoring the null. Abort on missing or inconsistent evidence.

Use the audit's existing output-length control, seed 0, character accuracy, with no parameter selection. Each real output supplies its normalized Unicode code-point count. For each position the generator independently draws lowercase ASCII letters. Score against the original references and use the unrounded real-minus-deranged-floor denominator. Report only aggregates. No generator, alphabet or seed comparisons are planned.

## Measured result

On this one-speaker test archive, the output-length random text attained a **0.3275 share**. The historical Gaussian-input condition attained **0.4577**, the largest registered signal-free share. The descriptive difference is 0.1302 share units. Both values use the same 8,806 reference characters and the same denominator.

| Output | Character edits | Character accuracy |
|---|---:|---:|
| Real decoder output | 3,574 | 0.594140 |
| Deranged-reference floor | 9,941 | −0.128889 |
| Output-length random text | 7,856 | 0.107881 |

The random strings had 7,736 characters in total. The share is the fraction of the floor-to-real reduction in edits attained by the control: (9,941 − 7,856) / (9,941 − 3,574). It describes one fixed draw conditioned on each **observed decoder output length**. That length can carry information from both the signal and the LM. The Gaussian-input condition runs the actual decoder with the recording duration and language resources. The difference between these controls cannot identify a causal LM contribution. The registered C3 threshold was below 0.25 for the original headline; C3 remains failed.

## Archive validation

The rescore matched 99 unique primary IDs to the 99 real audit positions using writer order, references, hypotheses and actions. All seven conditions had every index exactly once (693 rows total). One recorded reference was empty after normalization. An initial nonempty-reference check rejected it. The final check requires the field to exist as a string and match across archives, which preserves that row under the original scoring rule. Two real outputs were empty. All 99 rows contributed to corpus totals.

The archived rows reproduced all seven conditions' published CER, WER and BLEU-1 to four decimals. Real WER was 0.6738 and CER was 0.4059. The 16 commits, zero exact commits, floor, both signal-free shares and winning condition agreed with the historical reports. Two full read-only rescores produced identical aggregate results. In-memory removal of one audit row, duplication of one row and substitution of a mismatched reference each stopped scoring.

## Reproduction

From the repository root in PowerShell, set `$archive` to the existing local `<bci-data>/derived/2026-12-11-gaddy-emg-path/step3-test` directory. The [driver](rescore_step3.py) opens both JSONL files for reading and prints aggregate JSON. It uses `_output_length_null` from the reviewed audit implementation. The archive ordering, seed and full-precision denominator are required for reproduction.

```powershell
$env:OMP_NUM_THREADS='1'
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
.venv\Scripts\python.exe -I experiments/2026-12-10-no-brain-audit/rescore_step3.py $archive
```
