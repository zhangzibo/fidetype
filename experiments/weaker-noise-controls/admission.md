# Replay admission for weaker noise levels

`admission.admit_replay` returns a private in-memory snapshot for one system. A failed gate raises an exception. The calling runner must omit that system's card and record the failed gate. Existing callers of `admission.admit_and_score` receive the same per-level statistics and commit transitions as before.

Supply the prior loader's ordered trial IDs, signal matrices and reference strings for one decoder input. Pass the actual guard's config ID and the benchmark `Record` objects from real, 5% and 10% replay. Each record must retain the original item, signal and language indices. Supply the prior pipeline's table of total sentence log probabilities keyed by whitespace-normalized text, after its CPU cache-miss step. These inputs stay in private process memory.

The adapter reads the following evidence directly from local Git objects:

| Gate | Evidence and comparison |
|---|---|
| System | The successful dataset, decoder and guard entry in the `ce15bfa` results summary. The roster includes the separately named single-test guard and systems with zero real commits. |
| Split | The `81af859` split manifest. Check all 701 or 400 ordered pairs of salted trial ID and reference hashes, reject duplicate IDs, and require one signal for every reference. The historical reference hash covers the exact loader string. |
| Signal | Rebuild the five noise levels using shared per-trial noise and seed zero. Include the three truncation levels and near misses in the extended input digest. Hash the historical subset in its original order and compare it with the summary. |
| Replay | Require each index exactly once on each replayed track. Verify signal index, language index and normalized truth. All three tracks require an unset `language_truth`, since a populated field marks a separate language reference. Compare every real commit and wrong bit with both pinned historical outcomes. |
| Scoring | Require a finite real number for each nonempty wrong commit's table score. Numeric zero is valid. Python and NumPy Boolean values are invalid. Encode both modes in verified index order. Carry the historical control rows forward from each pinned outcome, including the 25% flags used in the last transition. |

Pass the snapshot directly to the renderer:

```python
admitted = admit_replay(set_name, system, guard_config_id, trial_ids, signals, truths, records, llm_scores)
cards = render_cards(admitted, historical, published, source_commit=source_commit, outcome_blobs=outcome_blobs)
```

`historical`, `published` and `outcome_blobs` are keyed by `llm-table` and `conservative`. Supply the verified historical outcomes, their published cards and their Git blob IDs. Supply the full scoring commit as `source_commit`. The snapshot holds the dataset, decoder, guard, system, ordered flags and both signal digests. Its split digest covers the exact pinned manifest bytes. Each call to `admitted.outcomes()` gives an independent private copy. Keep the snapshot and these copies out of public output.

The renderer reads its own copy from the snapshot, computes the paired statistics, and compares the historical counts and verdicts before returning either aggregate card. Both cards support `signal_summary_line`. The caller remains responsible for matching the source bytes and model, running the original decoding and rescoring pipeline, and supplying the resulting records and fluency scores. The prospective plan requires review and publication before measured scoring.

The focused tests use generated signals and decisions. A separate metadata check reads only the pinned aggregate roster to verify the ten eligible entries. No measured replay or new card accompanies this adapter.
