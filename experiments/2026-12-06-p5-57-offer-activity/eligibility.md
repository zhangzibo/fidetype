# Eligibility of the original handwriting bank

**2026-12-06, before scoring.** The original 80 attempts qualify for the exposed-bank comparison in the [registered plan](plan.md) (`3db82eb`). Their paired real-offer loss is retrospective. The three sets of 300 fresh synthetic draws estimate offer rates conditional on those 80 templates. The independent 300-attempt target study is blocked.

## Split and frame provenance

The [split producer](../2026-11-19-p15-08-e1-cross-body/e1.py) reserves the last eligible block in each session for test. Its original index accounts for 1,000 distinct session/trial pairs: 781 training-pool, 106 validation, 80 test and 33 excluded. The three roles partition the eligible rows. The [frame producer](../2026-11-20-p14-41-willett-guard/run.py) wrote one real matrix per attempt in index order. The [shipped guard check](../2026-11-23-p14-60-ship-direction-gate/run.py) already used this real test archive.

All 80 test positions match across the two indexes on session, original trial, block and frame count. Both block maps agree. All ten manifest sessions are represented. The archive contains exactly the ordered members `arr_0.npy` through `arr_79.npy`. Each header and member size matches a nonempty, C-order, little-endian float32 matrix with 98 columns and the recorded row count (335,829 rows in total). These checks used index metadata and array headers. File hashes cover opaque bytes. No transcript, frame value or new guard outcome was used.

| Frozen local input | SHA-256 |
|---|---|
| Original split, `splits.json` | `903b7feba47981efeba08d99200137be5c199aba5ef7b31d05e07bcbc9dc8eb8` |
| Original role metadata, `meta.json` | `6470e0cd3a0bf77e26cd89c99ac6127a97e129dc22c8c48b59cc159b7a374624` |
| Frame producer index, `items.json` | `248de93ec48e144ca052d3284fb3840c8ea960279fa59ce33503df035e6ae981` |
| Real test frames, `lp_test_real.npz` | `ef571b3de839328b3eda9a7db3164e9a0343940c407cda58449b6a02f48891e4` |
| Ordered target list | `87748c56fe1c29e1999a2eeeee27c91c94ac3619294ff0fcfe3b694748ec9cde` |

The ordered-list digest covers a JSON array in archive order. Each row is six integers: member ordinal, original metadata row ordinal, manifest session ordinal, original block number, original trial number and frame count. Ordinals are zero-based. This digest and the draw-index digests below use UTF-8 JSON with no whitespace or trailing newline. The file hashes pin the inputs available today. Historical linkage comes from the producer and matching indexes.

## Guard and control draws

Use [software `479ef80`](demo.py), scope `exposed target bank`, and the [v1 manifest](../../src/fidetype/pretrained/manifests/willett-hw.json) at that commit. Local weights, built-in guard configuration and direction-gate language model each match its manifest byte size and SHA-256. The baseline guard is `tcfg-39aac48688b8bd12+ogate-3f39cc94f648400e`. Appending the registered activity gate gives `tcfg-39aac48688b8bd12+ogate-f78a6a3269af26a5`. Use the built-in readout for both.

The [generator](../../src/fidetype/benchmark/hallucination.py) at that commit has blob `39527388e98708be2d2babb23abad71ebc41ab67`. It draws 300 template ordinals with replacement per kind, using NumPy 2.5.4, PCG64, `default_rng([57, tag]).integers(0, 80, 300)`. It continues the same per-kind random stream to generate segments, blank index 0. Only the ordinal lists were generated for this check. The scoring run must pair both guards on the same segments and report the resulting segment digest.

| Kind | Tag | Ordered template ordinals, SHA-256 |
|---|---:|---|
| Rest | 19 | `497a301ee10bb1491567d90ea8f34e1e52cc8efa059d72d307e3a0b5b4549cd1` |
| Other movement | 23 | `a686f3d3540464f354af0f16c18ce1b666786db5de15d36e5835f5a0195f746c` |
| Other modality | 29 | `09e3cf070255ef77520c87aa158165afd6f4101ab09d088080d13dc680c34769` |

## Evaluation boundary

Publish this manifest and confirm publication before opening matrices or scoring. Keep the registered denominators, limits and intervals. Report paired counts for all 80 targets, overall and by session, regardless of the control results.

The [exposure inventory](../2026-12-06-p15-16-cache-feasibility/feasibility.md) and original split identify no independent compatible bank. All eligible trials in these ten sessions have assigned roles. Independent utility requires 300 previously unused intended handwriting attempts under the same protocol, supported frozen session normalization, aligned frozen 98-column scores or compatible measurements, and auditable trial roles and alias checks. Excluded rows and fresh draws from old templates cannot supply these attempts. Measurement on actual non-target activity would separately require independently labelled recordings of each kind.
