# Prospective EMG shift comparison (P11-24)

Scoring only. No registration, data collection, fitting or evaluation. Use generated fixtures until an independently reviewed plan and eligible holdout exist. From the repository root with CPU masks set, run the generated checks with

```powershell
.venv\Scripts\python.exe -I -B -m pytest --noconftest -p no:cacheprovider -q experiments/2026-12-17-emg-heldout-shift/test_score.py --basetemp (Join-Path $env:TEMP ('ft-shift-'+[guid]::NewGuid()))
```

The entry point is `score.py ROSTER.json EVIDENCE.json --roster-sha256 PIN`. Use an independent SHA-256 pin of the exact roster bytes. Keep both inputs local. Stdout contains aggregate JSON only. Exit 0 means complete, 2 invalid, 3 incomplete. See [fixture()](test_score.py) for executable examples.

## Input contract

- Roster fields are `mode` and six nonempty arrays named `training`, `margin`, `track_val`, `track_test`, `calibration`, `test`. Each row is `{"user":"u1","session":"s1","prompts":["p1","p2"]}`. Supply complete historical exclusions including both margin sessions. Use stable lowercase opaque IDs. Session and prompt **instance** IDs must be globally unique. Repeated phrase content does not identify an instance.
- Both modes require one distinct calibration and test session for each of the same users. `held_out_users` excludes every historical user. `new_sessions` permits returning users. Verify chronology, actual identity, exclusion completeness and the fixed L-FL pipeline independently. A digest cannot detect relabeling or omitted history.
- Evidence has `roster_sha256` and `draws`, one pair per `k` from 1 to 40. Each pair has `k`, `S` and `S2`. Each arm supplies `seed`, `ltt_alpha`, `draw_info` and `status`. Preserve the [partition-only producer](../2026-11-21-p11-17-emg-calibration-ci/run.py) fields `split`, `distinct_per_part`, `sha_desired` in draw_info. Flatten calibration prompts in roster order. Both arms use the same P11-18 seed and permutation.
- For status `guard`, include `ltt` and `test` maps from every applicable prompt ID to two booleans `[committed, correct_commit]` using the original same-text rule on real decisions. Use `[false,false]` for noncommits. For `refused`, omit both maps. Any refusal withholds the comparison. Descriptive rates then use only available guards.

## Interpretation

The two arms share a holdout and neither is an unadjusted baseline. Report exceedance counts and fractions only for this comparison. One exceedance can still leave mean risk above 5%. Check mean commits alongside risk because an arm that always abstains has zero wrong commits.

[S](../2026-11-21-p11-20-emg-shift-robust/plan.md) uses 0.0455 and [S2](../2026-11-21-p11-23-shift-margin-steps/plan.md) uses 0.0314 after flooring the original unrounded estimate. Both test against 0.05. Each draw pools wrong commits over **all test prompts**. LTT risk uses only LTT prompts. The A/A2 check requires mean test risk at most 5% and at most four of 40 draws strictly above 5%. The comparison names the arms meeting both checks. “Both” cannot distinguish the margins. The paired McNemar count and test are descriptive. Neither this check nor the empirical test-minus-LTT gap proves a population shift bound or certifies safe WPM.
