# Draft v2 historical input preparation

The offline preparer builds a new private cache directory for the reviewed runner. It derives the output head and hidden features from the same checked E2 checkpoint. The only execution evidence here comes from generated fixtures. The static policy remains a proposal. [Scientific critique](results/notes-2026-12-12-v2-scientific-critique.md) and [cache contract](cache-v2.md).

## Private source contract

The CLI accepts a data root, a fresh private destination with an existing parent, a private JSON source manifest, its independently recorded SHA-256, and the expected static-policy SHA-256. The manifest is a flat map from each of the 21 root-relative names returned by `prepare_cache_v2.inventory()` to a lowercase SHA-256 of the entire file. Paths use forward slashes. Inventory discovery reads committed preparation counts only. Choose the measured input pins separately from materialization. Computing a new digest from today's file can identify that snapshot but cannot establish its historical origin.

```powershell
$env:OMP_NUM_THREADS='1'
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
.venv\Scripts\python.exe -I experiments/2026-12-10-self-teaching-harm/prepare_cache_v2.py <data-root> <new-private-destination> <source-manifest> --source-sha256 <source-pin> --policy-sha256 <policy-pin>
```

The command returns the prepared cache manifest digest. The bundle contains private features, head, role-specific labels and resources. Keep the entire directory outside Git. The separate `preparation.json` links the source manifest, cache manifest, code identities, seed mapping and local NumPy/PyTorch versions. Retain the independent source manifest alongside the bundle. The destination is published only after all seven sessions finish. Inside the data root the destination belongs under `derived/p19-08-self-teaching-harm-v2`.

The preparer compares the session table to committed M4 counts, reconstructs train order then interleaves val_select and val_eval, verifies part counts and OOV flags, and joins that independently constructed eligible ID stream to each ordered F-U1-s2 item log. Session, position, part, item, phase and shown base identity must agree. ReplayGate supplies the draft roles. Phase B contributes only identity and batch geometry. Training receives phones from the frozen top-1 through the historical CMU first-pronunciation rule, with SIL between words and null on OOV. For each local check, bank check and evaluation item, the preparer verifies normalized M4 words against the replay truth and re-phonemizes them with the pinned lexicon. Their phone IDs must match the stored reference exactly. Checks export only phones. Evaluation exports phones and normalized words. The cg2 writer omits truth_ph from its saved logs. [M4 preparation](../2026-11-13-m4-01-02-lookahead/prep.py), [E2 store](../2026-11-23-e2-self-teaching-t15/e2.py), [cg2 writer](../2026-12-04-commit-guard-v2/cg2.py).

The checkpoint must match the committed base digest, session order, step 30000 and native GRU recipe. The preparer loads its state strictly, copies both S7 day parameters into the seven destination sessions, and uses eval mode with zero lookahead. It captures the input to the output layer, slices to each item's valid frame count and stores float16. Stable bin-length sorting, batches of eight and padding to 100 bins follow the original feature recipe. Excluded B batch slots use zeros and retain their shape. The model operates separately on each batch element. There are no pilot, FB, P19-11, T12 or prior v1 challenger inputs. The sessions still have earlier historical replay exposure. [Original feature recipe](run.py) and [draft exclusions](preregistration-v2-draft.md).

The seed check binds the reviewed producer and update-kernel blobs and the 70 ordered session/seed/arm mappings. Seeds are 11 through 15, CL index 0 and PZ index 1. The update generator takes its integer seed from NumPy initialized with [seed, session, arm index]. PZ uses [seed, session, 7, 1] and permutes training positions only. Mapping SHA-256, including the realized donor positions, is `38c107bbe6d853c126921e9442c8b2dbaedb5fc86d346c1d919ab88668678b8d`. Preparation performs no challenger fit or endpoint analysis.

## Local availability on 2026-12-12

This inventory used filesystem names and byte lengths only. The dated session names below come from committed prep.json. The NPZs are under `derived/m4-01-02-lookahead`. The replay files are under `derived/p15-cg2/runs/F-U1-s2/items`. All seven corresponding `derived/p19-08-self-teaching-harm/features/Sxx.npz` files were absent.

| Session | M4 NPZ basename | NPZ bytes | Frozen replay file | JSONL bytes |
|---|---|---:|---|---:|
| S17 | t15.2023.11.03 | 205936565 | S17.jsonl | 254842 |
| S19 | t15.2023.11.17 | 145216513 | S19.jsonl | 158010 |
| S20 | t15.2023.11.19 | 67250696 | S20.jsonl | 93824 |
| S22 | t15.2023.12.03 | 279839176 | S22.jsonl | 352613 |
| S23 | t15.2023.12.08 | 259037818 | S23.jsonl | 334389 |
| S25 | t15.2023.12.17 | 171830675 | S25.jsonl | 214736 |
| S26 | t15.2023.12.29 | 251560982 | S26.jsonl | 325821 |

M4 sessions.json (810 bytes) and texts.json (331221 bytes) are present. The original neural ZIP is present at its committed size of 11051034483 bytes. Its published SHA-256 is `fb828fa7ef937aca405d6912addc876f6747f75a8a1711f6d2052aacf34ec5b5`. This identifies the upstream archive separately from its derived outputs. [M4 configuration](../2026-11-13-m4-01-02-lookahead/config.json).

| Other required source | Local bytes | Committed expected SHA-256 |
|---|---:|---|
| derived/p15-49/base/final.pt | 182397377 | 2c825ce1efc49306cae84f48043600bec6798d946b01f0edab39090eaa15ebd7 |
| derived/p15-cg/guard/start_guard.json | 12907 | d4bca0a539bdb4299a9e79674346fbecd9411e7d26f0a6a897ba002fb84b22d3 |
| lexicon/cmudict/cmudict.dict | 3618488 | 81917843c7f44ce2b094ac63873c2c7a4cf802040792c455ba3ca406891c3d22 |
| lm/eng_tatoeba_6gram_mkn.npz | 3350061 | 616a201e4c846490f99849aad0eaa98877d19ac05380f2c180f4d25fbcc3c538 |
| lm/eng_tatoeba_word_counts.json | 1247300 | a6143894c6b64d13852656774c63f492547ec17e684ac4be8fd5cd2dfa8c393f |

The expected hashes come from the [cg2 frozen manifest](../2026-12-04-commit-guard-v2/config.json) and [T15 text-resource manifest](../../src/fidetype/pretrained/manifests/t15-m4-13.json). No local historical file was hashed or decoded for this inventory.

## Remaining evidence

All 21 required source filenames exist. Independent per-file historical digests for the two M4 indexes, seven M4 session archives and seven F replay logs were not identified in the inspected committed records. A prospective freeze can record current file digests before challenger outcomes and document the independent checks performed. The committed session list and writer give an expected sessions.json digest. The pinned upstream archive and recipe support private reconstruction of the other M4 products. Freeze the seven replay logs and reconcile their ordered roles and references against M4. Training top-1 values still depend on those archived logs unless independently corroborated. A current snapshot pin establishes which bytes preparation uses. Historical byte identity requires historical evidence. [Source attestation and verification route](results/notes-2026-12-12-v2-source-attestation.md). The measured cache manifest digest and actual historical validation remain outstanding.

The generated test repeats preparation byte-for-byte on a complete seven-session fixture, consumes it with the reviewed loader, and compares a sliced cached feature projected through the exported head against an independent single-item S7 forward. It also exercises model and resource substitution, late ID drift, reference drift and seed drift. CPU PyTorch is required in the isolated interpreter; local tests used the cached CPU build. No measured bundle or performance result was produced. Policy scope, decision thresholds, critique of this preparation and registration remain open.
