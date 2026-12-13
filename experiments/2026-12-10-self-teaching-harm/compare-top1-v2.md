# Private ordered comparison of frozen training labels

This read-only check implements step 3 of the [source attestation](results/notes-2026-12-12-v2-source-attestation.md). Use the prospective source root, its 21-entry source manifest and its separately retained SHA-256. Independently obtain the seven F-U1-s2 exports from a trusted historical archive or a documented reproduction. Freeze their manifest digest separately before comparing. Keep the acquisition or reproduction receipt privately.

The independent directory contains `S17.jsonl`, `S19.jsonl`, `S20.jsonl`, `S22.jsonl`, `S23.jsonl`, `S25.jsonl` and `S26.jsonl`. Its UTF-8 JSON manifest contains exactly `run` (the string `F-U1-s2`), `basis` (`historical-copy` or `reproduced`) and `files` (each basename mapped to the lowercase SHA-256 of its complete bytes). Pass both manifest digests from the retained receipts. The command does not create pins.

```powershell
$env:OMP_NUM_THREADS='1'
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
.venv\Scripts\python.exe -I -B experiments/2026-12-10-self-teaching-harm/compare_top1_v2.py $sourceRoot $sourceManifest $independentItems $independentManifest --source-sha256 $sourcePin --independent-sha256 $independentPin
```

Both exports must match the M4 roster built from the pinned session index, split counts and known-word masks in original E2 stream order. The check verifies session, index, phase, source split, item identity and shown base for all 1,327 rows. It checks references for the local check, shared bank and evaluation roles against M4 text and phone labels. The first 48 phase-C rows of S17 form the shared bank. Alternating the remaining phase-C positions, training first, gives 400 training rows and 396 evaluation rows.

For every training position the command compares the entire decoded JSON string, even when a label will be dropped. It separately compares the target phone sequence produced by the draft's normalization and pinned CMU dictionary. An empty or unknown target drops. A known target needs one output frame per phone plus one for each adjacent repeat. Frame counts use the recipient's M4 signal length and the frozen patch and stride. Eligibility counts cover clean labels on their own rows and eligibility differences after the five draft within-session donor permutations. The command performs no decoding, fitting, random sampling of new assignments or study analysis.

Exit 0 reports agreement on the ordered training values. Exit 1 reports aggregate differences on structurally valid, verified inputs. Both print counts only. `byte_matches` counts identical complete replay files out of seven. `text_differences`, `phone_label_differences` and `eligibility_differences` count training positions out of 400. `permuted_eligibility_differences` counts recipient and seed combinations out of 2,000. Exit 2 reports invalid inputs, such as a stale pin, shared file identity, missing row or source-order mismatch, with empty stdout.

Before comparing eligibility, the command verifies the realized 70-cell assignment grid against the draft preparer's SHA-256, including the dropout seed and ordered donor positions for each cell. The eligibility comparison uses the verified permutations directly. Each session archive must also have unique member names before the comparator reads its role masks, reference phones or signal dimensions. Either failure exits 2 with empty stdout.

A separately stored copy of the prospective inputs cannot establish independence. The operator must substantiate the declared basis. Even seven byte matches against a reproduction establish agreement with that reproduction. A claim about historical bytes requires an independently authenticated historical source. The remaining source-attestation and registration gates still apply.
