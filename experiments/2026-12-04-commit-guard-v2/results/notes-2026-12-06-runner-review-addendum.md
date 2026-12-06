# Commit Guard v2 scoped re-review addendum, 2026-12-06

**PASS for the scoped T15 and T12 fixes on the blobs below.** All findings in the [whole-runner review of `04345b3`](notes-2026-12-06-whole-runner-review.md) meet their acceptance checks. The queue, launcher and other unchanged paths retain the evidence from that review. All new probes used generated inputs, temporary output roots and CPU PyTorch 2.9.1+cpu with `HIP_VISIBLE_DEVICES=-1`, `CUDA_VISIBLE_DEVICES=-1` and `OMP_NUM_THREADS=1`. The real S8 pseudo-session check and owner approval remain separate run preconditions.

## T12 canonical replay and recovery

**PASS** against base `380f009a89a9adb9842faae41c3199defe4411bc`.

| Reviewed file | Git blob |
|---|---|
| [t12_replay.py](../t12_replay.py) | `bcdd1e014dea2994ef7fbc6218697b36e9bad6ab` |
| [test_t12_inputs.py](../test_t12_inputs.py) | `76f4d82a2d0f997deae4f729b7acb43e872c6f76` |

- Through `main([])`, generated 1,760 finite 41-column streams and supplied deterministic score views. With 700 phase-C items per seed, zero commits gave T-V and 700 correct commits gave T-P. For both outcomes the public report contained the validated counts for each of the 24 sessions, totaling 880 val and 880 pool streams. Each seed's private record contained 700 decisions.
- Recovered a missing public copy from the private copy and a missing private copy from the public copy. All four restorations were byte-identical. Then changed one field at a time in the surviving copy: label, session commit count, per-item upper bound or minimum-evidence check. All 16 cases returned 2, preserved the survivor and left the destination absent. Recovery ran with a sentinel that would fail on any replay.
- A changed registered digest and unreadable metadata each produced early T-X without seed records. A second invocation restored the missing aggregate byte-for-byte and returned 5. An unavailable optional route produced a fixed public reason. Its generated private path marker appeared in the private run log only.
- All 48 selected input, recovery and label tests passed. A scored file missing the required layout counts is refused before copying. Early input faults carry the evidence available at the point of failure.

## T15 runner and summary

**PASS** against base `04345b363b56922afbf0636dd8be29fce597ced0` with the T12 fix present at `e124e1e`.

| Reviewed file | Git blob |
|---|---|
| [cg2.py](../cg2.py) | `a43b03b94305144a82fbdb7e420623fdc80c93fa` |
| [test_t15_review_findings.py](../test_t15_review_findings.py) | `a1cbe66ded1b45b47e51755f5934369802779900` |
| [test_dry_s8.py](../test_dry_s8.py) | `af3cd6b48f77183d5314d03b037b0ead7ec36baf` |
| [test_harm_detection.py](../test_harm_detection.py) | `b7312a03dc293981b74583e790dc35df5590e978` |
| [test_ht_accept_qualifier.py](../test_ht_accept_qualifier.py) | `0a5919b294ec54c8e26562addce6434b5c673991` |
| [test_ht_policy_scenarios.py](../test_ht_policy_scenarios.py) | `8a84d8e05165bac4f2dd9cf57991b0854fea72fc` |
| [test_t15_budget.py](../test_t15_budget.py) | `943a4e8eaa3e19eede606de685dab3bcfd4d7cb6` |
| [test_t15_summary.py](../test_t15_summary.py) | `b5c4d33c562c22a9b068f675c8197f0e45dae7a8` |

- **Sole-survivor correction.** The first candidate, runner blob `1788784df08a53870d8835a58acd44e76622dd37`, restored a cap summary claiming `harm_hash_checked=true` even when the HX run digest and its same-seed selected digest were both absent. The fixture included completed F, FB, HX0 and HX runs for seed 2. On the final blob, both `all` and `summary` returned 2, preserved the sole surviving `terminal.json` byte-for-byte and left the missing mirror absent.

- **HT exposure and historical recovery.** Generated two S39–S41 results with the actual `50ccbd8` writer. Both accepted at S39. Immediate rollback yielded harmful item counts of 0, 0, 0. Replacement yielded 15, 0, 0 and lacked the required frozen predictions. With each unpublished cache, the current standalone summary returned 2. When the historical writer had already frozen the report, the current reader restored each missing mirror byte-for-byte.
- **Same-seed decoder identity.** On generated ten-run results, changing the cached run digest in HX or HT separately caused both `all` and `summary` to return 2. Omitting only the selected file at the start of either arm made `all` return 5 with FAULT and X. After removing the mirror, `summary` restored the exact fault report in both cases.
- **Verified inputs at load.** After the four registered digests passed, replacing the guard with a valid file whose threshold changed from 0.97 to 0.61 produced FAULT/X before the first guard load completed. Replacing a tiny CPU checkpoint during deserialization left the model with the original weights. A fresh context rejected the replacement.
- **Section 16 private scores and public rollback evidence.** Independently captured decoder views by version and item. Matched prefix scores, gate, risk and risk components for all 180 FB block pairs (135 on accepted proposals, 45 on rejected proposals) and all 60 phase-C pairs (45 accepted, 15 rejected). The HX S11 and S12 public rollback records both identified `FB-U1-s2-S09-c` and recorded that the last-good decode ran. Both matched the generated run.

## Integrated check

On the final blobs, a fresh invocation of `all` completed all ten generated runs across seeds 2 and 3. It used the synthetic decoder, four replay sessions and the fixture's disabled futility threshold. The test supplied the generated context and stood in for the Git gate and machine controls. The runner checked the four input digests, selected a harmful decoder per seed, wrote DONE and returned 0. All four completed HX and HT runs carried the selected digest for their seed. Core B, HX HV/HV and HT HR/HR matched the original smoke fixture. Removing the summary and invoking `summary` restored the frozen bytes. Both full-layout T12 cases also passed with the revised T15 module loaded.

All 25 selected T15 regressions passed, including generated S8 model loading, branch interruption and recovery, harm attempt resumption, legacy publication and item reporting. The verdict also uses the independent entry-path, score, integrity and historical-writer probes above.
