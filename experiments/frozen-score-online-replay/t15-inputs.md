# Preparing the T15 replay projection

**Read-only sources (2026-12-17).** For the separately authorized private
preparation, append `--scratch <private-TEMP-subdirectory>` to every
command below, including verification and admission. Create a fresh
directory outside the data root and checkout first. This routes both the
temporary validation member and `t15-candidate.json` there. The examples
without that option describe the historical layout. The separate D-27
holdout stays paused and out of scope. The independent verifier must
still authenticate all 701 ordered scores.

The [registered protocol](plan.md) at `43c88bacf8870c8c65b276fef3fc046e81d83e71` requires 701 T15 validation-evaluation trials from the learned sentence guard. **Admission is pending.** The public records identify sources and aggregate checks. Their presence and authenticity in any particular private installation have to be verified separately. The D-27 split/tune permission applies to a different study. A separately authorized preparer must handle the evaluation inputs. [Access decision](../../wiki/questions/decision-queue.md) · [T12 admission](t12-inputs.md)

| Historical source under the private data root | Check |
|---|---|
| `brain-to-text-25/neural/t15_copyTask_neuralData.zip` | Match the [registered source archive](../2026-11-13-m4-01-02-lookahead/config.json) by SHA-256. The original prep sorted HDF5 group names in each validation session and assigned odd positions to val_eval. Read eligible groups' original block/trial numbers, normalized references and 20 ms input shapes. A temporary seekable copy of one validation member at a time uses the private root. |
| `derived/m4-01-02-lookahead/sessions.json` and per-session NPZs | Match the [public session roster](../2026-11-13-m4-01-02-lookahead/results/prep.json). Match the eval known-label masks to the eligible decoder keys and each historical feature header to the original measured bin count. The split has 704 eval candidates and three OOV exclusions. |
| `runs/m4-13-long0/best.pt`, `derived/m4-13/decode-m4-13-long0-val_eval.json` and its `logprobs-m4-13-long0-val_eval.npz` | Verify the [checkpoint pin](../../src/fidetype/pretrained/manifests/t15-m4-13.json), the dedicated L0 decode metadata and the complete NPZ key roster. NPZ insertion order follows decoder batching. P5-23 read keys in session-roster and ascending numeric split-index order. No checkpoint deserialization or decoder inference is needed. |
| `derived/p5-23/decisions-p5-23-t15-m4-13-learned.json` and `derived/p5-24/decisions-p5-24-t15-m4-13-sentence.json` | Cross-check both sentence writers at every pooled ordinal, including all unrounded scores. Verify the decision against the pinned learned guard, inclusive 0.87 cutoff and content gate. Compute fallback under the same final no-commit policy even on a historical commit. [P5-23 writer](../2026-11-18-p5-23-learned-confidence/run.py) · [P5-24 writer](../2026-11-18-p5-24-prefix-commits/run.py) |

The preparer joins the decisions to original trials **before** sorting by session, numeric block and numeric trial for the online stream. The output masks scores on noncommits and contains only the [replay fields](replay.py). The independent trial key is SHA-256 of ASCII `b2t25/t15-m4-13/<session>/<block>/<trial>`, with unpadded decimal integers. The candidate excludes trial names, texts, predictions, neural arrays and decoder frames.

The public learned guard and [aggregate](../2026-11-18-p5-23-learned-confidence/results/results.json) fix config ID `tcfg-4211e41a0b5d69b9`, 451 score-fit items, 271 certification items and the historical 113 commits with 10 wrong. They cannot recover ordered scores, correctness, fallback actions or durations. The [split audit](../2026-11-17-t15-split-audit/results/audit-counts.json) confirms 701 M4-13 val_eval keys; the partial benchmark entry contains 103 units, including only 98 matched val_eval units. The benchmark cohort, posterior-score replay, P5-24 prefix arm, calibration labels, mixed pilot sources and frozen F replay are ineligible substitutes.

## Private workflow after purpose-specific authorization

From this experiment directory, use the isolated repo CPU interpreter (with h5py), both GPU masks at `-1` and one OpenMP thread:

```text
<cpu-python> -I prepare_t15.py --data-root <private-root>
<cpu-python> -I prepare_t15.py --data-root <private-root> --verify
<cpu-python> -I prepare_t15.py --data-root <private-root> --admit --attestation <private-manifest> --attestation-sha256 <digest-from-independent-verifier>
```

The first command exclusively creates `derived/p5-25/t15-candidate.json`. Verification reconstructs and compares the exact bytes. Both operations label the digest unattested. An independently authorized verifier must certify the original chronology, joined trial identities, measured durations, fallback, normalized text counts and exactness. Verify the learned scores and threshold eligibility for **all 701** from an authenticated original ordered score record or independent reconstruction using authenticated decoder outputs, the exact decoder/word resources and the learned guard. Two writable decision files can agree after a common edit. Neither their agreement nor the decoder metadata's checkpoint hash authenticates the scores.

The verifier supplies a private JSON manifest and transmits its SHA-256 through an independent trusted channel. Its exact fields are:

- `schema` = `t15-frozen-scores-attestation/1`, `protocol` = the full registration commit above, `config_id` = the original guard ID, and integer `n_trials` = 701.
- `archive_sha256` and `checkpoint_sha256` are the original digests from the linked archive config and release manifest. `basis` is `authenticated-historical-score-record` or `independent-decoder-reconstruction`, supported by the verifier's private records.
- `ordered_scores_sha256` hashes ASCII lines in chronological order. Each line contains the decimal ordinal, opaque trial key, binary64 score in Python `float.hex()` format and historical commit bit (0 or 1), separated by single spaces and terminated by LF. This also binds scores masked in the candidate.
- `projection_sha256` hashes the exact text-free candidate bytes. Only the independently admitted projection and its verified digest supply inputs to the registered scorer. T12 retains its separate admission.
