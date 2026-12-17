# Preparing the T12 replay projection

**Read-only sources (2026-12-17).** For the authorized private preparation,
append `--scratch <private-TEMP-subdirectory>` to every command below,
including verification and admission. Create a fresh directory outside the
data root and checkout first. This routes `t12-candidate.json` there.
The examples without that option describe the historical layout. The
independent verifier must still authenticate all 400 ordered scores.

The [registered replay](plan.md) uses the learned sentence guard and the 400 test trials in the [confirmatory roster](../2026-11-13-confirmatory-t12-v2/results/prep.json). This importer reads private T12 source files locally. Run it only with authorization to join the historical scores and references. The two decision archives contain private text.

| Source under the private data root | Use |
|---|---|
| `raw/b2t24/competitionData.tar.gz` and `raw/b2t24/extracted/competitionData/test/<session>.mat` | Verify the registered archive MD5 and the bytes of each of the ten test files. Read normalized references, block order and 20 ms sample counts from those test files. |
| `runs/t12-v2-final/best.pt` and `derived/2026-11-13-confirmatory-t12-v2/logprobs-meta.json` | Match both checkpoint digests to the [registered configuration](../2026-11-13-confirmatory-t12-v2/config.json). |
| `derived/2026-11-13-confirmatory-t12-v2/<session>.npz` | Verify each `pool_X<i>` duration against the original trial. |
| `derived/p5-23/decisions-p5-23-t12-v2-learned.json` and `derived/p5-24/decisions-p5-24-t12-v2-sentence.json` | Match the two historical sentence decisions at each ordinal, including full-precision scores, choices and references. Check the independent guard configuration against the original learned head and policy. |

The original split uses the ordered session roster and original test-file row index. Both historical decision writers traversed that order and stored a pooled ordinal. The importer hashes the cohort, session, partition and row into an opaque trial key. It checks the historical commit against the learned threshold and content gate. At the frozen no-commit settings, each nonempty final candidate takes an offer under either conformal-set branch. The installed policy supplies that fallback even for a historical commit.

From this directory, run the following with the private data root as the argument. The first command creates `derived/p5-25/t12-candidate.json` exclusively. The second compares an existing candidate byte for byte with a reconstruction.

```text
python -IB prepare_t12.py --data-root <private-data-root>
python -IB prepare_t12.py --data-root <private-data-root> --verify
```

The candidate contains only the fields in the registered projection schema. Its checksum identifies the candidate. Admission requires a separate verifier authorized for the original T12 inputs to check the full ordered join, commit eligibility, fallback, normalized counts and per-trial durations, and to supply the verified SHA-256 to the scorer. Keep all row-level material and that attestation in private storage. The public result contains cohort aggregates only.

## Independent admission

The two writable decision archives can agree after a common edit. Reconstruction alone cannot detect it. The verifier needs a previously authenticated ordered score record from the original P5-23 run, or an independent reconstruction using the frozen decoder, authenticated inputs and learned head. The T12 loader reads `derived/2026-11-13-confirmatory-t12-v2/logprobs.npz` by `<session>|pool|<i>`. Its metadata names the checkpoint. Authentication must cover the actual decoder outputs used, as well as the checkpoint. Restrict any separately authorized reconstruction to the ten registered T12 test sessions.

The verifier supplies a private JSON manifest and its SHA-256 through an independent trusted channel. Admission compares the scores for **all 400 items**, including historical noncommits, and every byte of the candidate. Only an independently verified result supplies the digest for the [registered scorer](replay.py).

| Manifest field | Required value or encoding |
|---|---|
| `schema`, `protocol` | `t12-frozen-scores-attestation/1` and the full registered commit `43c88bacf8870c8c65b276fef3fc046e81d83e71` |
| `config_id`, `n_trials` | `tcfg-4131ce53f292693c` and integer 400 |
| `archive_md5`, `checkpoint_sha256` | The published T12 raw archive and decoder checkpoint digests |
| `basis` | `authenticated-historical-score-record` or `independent-decoder-reconstruction`, supported by the verifier's private source evidence |
| `ordered_scores_sha256` | SHA-256 of ASCII lines in original order. Each line contains decimal ordinal, opaque item key, Python binary64 `float.hex()` score and offline commit bit (0 or 1), separated by single spaces, ending in LF. The key is SHA-256 of ASCII `b2t24/t12-v2/<session>/pool/<i>`. |
| `projection_sha256` | SHA-256 of the exact verified text-free projection file |

```text
python -IB prepare_t12.py --data-root <private-data-root> --admit --attestation <private-verifier-manifest> --attestation-sha256 <digest-from-verifier>
```

The preparer cannot issue its own source attestation. A missing independent score record or reconstruction leaves the cohort pending.
