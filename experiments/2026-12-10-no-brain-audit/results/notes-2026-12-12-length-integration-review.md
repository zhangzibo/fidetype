# Output-length null integration recheck, 2026-12-12

**PASS.** The output-length null retains its reviewed behavior in the current P19-07 audit implementation. The [stored rescore review](notes-2026-12-12-step3-rescore-review.md) still applies.

| File | Verified Git blob |
|---|---|
| Current `src/fidetype/benchmark/no_brain.py` | `7d7634b8122dd5d89abf47f4c2043ec9d6548bb4` |
| Original reviewed audit implementation | `aa379c05d70d5190e55444a4f614c38563a74c58` |
| `tests/test_no_brain_output_length.py` | `5825a028d02fb1ccbf8304532bd360606c8b9752` |
| `docs/no-brain-audit.md` | `261242cde70708f4d8a23b1ee06234793ed95006` |
| `rescore_step3.py` | `12b3d81f369ba20f350337f1e6a39a00a9ea92cf` |
| `step3-rescore.md` | `7ae5896fdb2f8139cbdeccfc71459f50a51cde78` |

I reconstructed the [originally reviewed snapshot](notes-2026-12-12-output-length-null-review.md) in memory from the base and the three length-null additions, then verified its blob hash. The integration changed three existing functions: pooled statistics, condition construction and audit execution. It added a streaming condition iterator, checked condition lengths and deferred row publication until success. The scoring functions used by the stored rescore match the reviewed snapshot.

All 22 selected generated CPU tests passed, including CLI reporting and rejection of incomplete or overlong conditions. An independent comparison used six generated items with unequal durations, repeated and empty references, Unicode outputs and session contexts. Across four metrics, two bootstrap counts and eager versus streamed conditions, all 16 comparisons matched the original complete report, ordered rows and formatted table.

The scorer and report hashes match the prior independent review. Its published counts reproduce a length-null share of 2,085/6,367 = 0.3275 and a Gaussian-input share of 2,914/6,367 = 0.4577. The difference of 0.1302 remains descriptive on the reused test split. The Gaussian-input C3 criterion of less than 0.25 still fails. This recheck used generated fixtures and published aggregate counts only.
