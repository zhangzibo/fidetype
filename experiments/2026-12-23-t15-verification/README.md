# T15 evidence verification for P5-25 and P5-26

2026-12-23, base `b7373df0`. **Both holds remain.** Generated checks only. This tool issues no admission, manifest, verification digest or replay result. It has no private file reader, decoder or policy selector. Leave the failed December diagnostic intact. D-27 remains paused.

## What the archive establishes

The [source audit](../2026-12-22-t15-source-audit/README.md) traces the requested jobs and the reported checkpoint, model, split, L0, step, device and counts. Metadata agreement supports the recipe. With independent lengths and masks one can also check key coverage, order and complete matrix shapes. Writer source gives the batching rule. It cannot prove the actual runtime kernels, labels, ordered matrix contents or learned scores. The original writer recorded no ordered output digest. A later archive hash, split hashes, cache hits, matching writable sentence files and reproduced marginal counts cannot fill that gap.

The previous CPU comparison found zero byte-identical matrices in the first 16 GPU outputs. It gives no error magnitude or downstream decision comparison. Preserve that finding. No tolerance, extrapolation to 701 or retry follows from it.

## Generated check

From the repository root run the following in PowerShell.

```powershell
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
$env:OMP_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
.venv\Scripts\python.exe -I -B -m pytest --noconftest -p no:cacheprovider --tb=short -q experiments/2026-12-23-t15-verification/test_evidence.py
```

[Tests](test_evidence.py) supply complete generated examples for both studies. Simulated trust commitments exist only inside tests. No trial material goes in Git.

## Independent evidence procedure

1. Before any private work obtain separate authority and review. An independent custodian must establish the historical record's origin, capture time and custody. If no authenticated complete ordered output record survives, the reconstruction route requires independent full reproduction, including all 701 evaluation matrices exactly and the original inputs, masks, lengths, batching, checkpoint and decoder settings. P5-25 alone also permits authenticated historical scores. Stop if the chosen evidence is missing.
2. The custodian binds the exact private witness bytes to the study and evidence basis. An independent verifier checks the observations against the original sources and binds the exact witness, observation, projection and, for joint replay, source bundle bytes together. Verify the chain from each ordered matrix to the corresponding score and candidate with the same frozen word resources, temperature, guard and gates. For a paired comparison establish distinct origins for both streams and derive the two score tables from their respective streams. A copied array cannot demonstrate independent production.
3. [evidence.py](evidence.py) checks two separate trusted commitments. The witness tuple contains study, basis and SHA-256 of the witness. The review tuple contains study and SHA-256 of each of witness, observed, projection and sources in that order, with None for absent sources. Both trusted sets are empty. No input can set them. Any future trusted integration needs separate review and a protected out-of-band channel. Never derive trust from the submitted files, a caller's flag or this tool's output. Run only reviewed code in a trusted process.
4. Keep only aggregate reports. Invalid or incomplete evidence, any difference or either missing commitment leaves evidence incomplete. Even a complete comparison always returns `hold=True`. The original study-specific verification and release gates remain mandatory.

## In-memory contract

`diagnose(part, sidecar, roster=None, archive=None, rebuilt=None)` checks a redacted sidecar alone or the complete ordered outputs too. It always reports unauthenticated. `verify(study, witness, observed, projection, *, sources=None, archive=None, rebuilt=None)` adds independent evidence checks. JSON arguments are exact UTF-8 bytes. No duplicate keys or nonfinite values. The matrix arguments are in memory. Do not pass filenames, raw text or identifiers.

- The witness contains `metadata` as fixed by `_recipe`, `roster`, `scores`, `outputs`, `paired`, `projection_sha256` and the study-specific fields below. Observations contain independently sourced `roster`, `scores` and `sidecars`. Sidecars retain exactly the fields in `_sidecar` from the actual writers. Never synthesize missing metadata from expected values.
- Partition maps use `val_eval` and, for P5-26, `val_select`. Roster rows in pooled order contain zero-based session ordinal, numeric split index with OOV gaps, original 20 ms bins and opaque key, named `session, index, bins, key`. Verify the eligible positions against original validation groups and masks independently. Public counts alone cannot locate exclusions.
- For `authenticated-historical-outputs` supply the full archive. For `independent-decoder-reconstruction` also supply a separate full reconstruction. The witness fixes `paired` to the presence of the second stream. Each stream maps partition to ordered pairs of SHA-256 of the ASCII NPZ stem `sessionName|part|index|L0` and a complete little-endian float32 matrix with 41 columns and `(bins - 14) // 4 + 1` rows. Preserve insertion order. Evaluation sorts stably by length globally in batches of 16. Calibration sorts within session in batches of eight. Witness `outputs` lists SHA-256 of each unpadded C-order matrix in that same producer order per partition. Mapping and dimensions follow from the bound roster. Reconstruct the learned scores independently even with authenticated outputs.
- Score rows use pooled order and contain `key, candidate, score, eligible, action`. Use private equality-preserving opaque digests, raw binary64 scores including noncommits, whole-sentence eligibility before the score cutoff and uppercase actions at inclusive 0.87. Reports separate byte changes, numerical changes, absolute errors, threshold crossings, eligibility, candidates, actions and commit changes. Matrix mean absolute error weights each valid scalar equally. No numerical agreement overrides a byte difference. Without paired matrices the matrix comparison count is zero.

### [P5-25](../frozen-score-online-replay/plan.md)

Follow the [original input contract](../frozen-score-online-replay/t15-inputs.md). The score-only basis `authenticated-historical-score-record` requires all 701 scores, empty outputs, no matrix arguments and the independent review above. The output routes support independent score reconstruction. They add no new admission basis.

Include numeric `block, trial` in each roster row and `guard_risk, p_top1` in each score row. Join before chronological sorting. Bind `ordered_scores_sha256` in the original binary64 and commit-bit format. Check the nonempty candidate and risk gate, fallback even on commits, masking, timing and 113 commits with 10 wrong. The verifier must separately establish normalized exactness, counts, chronology and durations from original sources and cross-check both sentence writers. The projection digest binds every field.

### [P5-26](../learned-score-joint-replay/plan.md)

Supply both archives and the [joint source bundle](../learned-score-joint-replay/t15-preparation.md). Bind `sources_sha256` and `controls`. The registered assembler checks the 13 ordered features against the pinned head, candidate joins, losses and the seed-zero 180/271/271 split. Only the first 180 references set the median. Score tables omit those 180 and add the two ordered 300-draw nulls.

For every decision, check the reported zero-cutoff and final actions against the frozen gate and final-attempt policy. The gate requires a nonempty top choice and guard risk strictly below 1. The verifier uses `log_n_words` to distinguish no candidate (null), an empty candidate (zero) and a nonempty candidate. It requires measured `guard_risk` and `p_top1` in [0, 1]. A failed gate or a score below 0.87 requires the exact fallback. ASK cannot be final. Check frozen controls of 61/8 and 113/10 commits/wrong and zero commits on each null.

`controls` contains ordered uniform and shuffled digest lists. Reuse the original generator after the split permutation, with replacement and one continuous RNG stream. Each hash covers compact JSON of kind, draw ordinal, opaque draw key, sampled pooled position, source key, dtype string and shape as an array, followed by C-order draw bytes. Verify original draw identities and order independently. Independently check the identical candidate, M4-13 calibrated CTC grounding and anchor, pronunciation and separation rules, frozen Qwen prompt, tokenizer and loss semantics. A score list or online projection lacks this evidence.
