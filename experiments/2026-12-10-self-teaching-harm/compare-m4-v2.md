# Private M4 snapshot comparison

Use two stable, local M4 preparation directories. The first holds the selected inputs. The second must come from an independently produced rebuild. Record the upstream ZIP digest, fresh extraction, split and phonemization code revisions and lexicon digest separately. The comparator cannot establish how either directory was produced. Use the existing source-pin procedure to identify the exact selected files. [Source evidence and rebuild procedure](results/notes-2026-12-12-v2-source-attestation.md)

From the repository root, set the two path variables to the private directories containing `sessions.json`. Keep both snapshots immutable during comparison and pinning.

```powershell
$env:OMP_NUM_THREADS='1'
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
.venv\Scripts\python.exe -I -B experiments/2026-12-10-self-teaching-harm/compare_m4_v2.py $selectedM4 $rebuiltM4
```

The tool reads nine files per snapshot. It checks the full 45-entry ordered session index against the committed preparation table used by the source-pin tool. It compares the complete text index across all sessions, including split names, row counts, order and exact string values. Duplicate JSON keys fail. [Preparation writer](../2026-11-13-m4-01-02-lookahead/prep.py)

For zero-based session indices 17, 19, 20, 22, 23, 25 and 26, each archive filename comes from that table. Each split must have exactly its indexed feature and phone arrays, count and known flags, including the expected count of unknown rows. Duplicate archive entries fail. The comparator checks shape, dtype and exact element bits in logical row-major order, including signed zero. JSON layout, object-key order, ZIP compression and array storage order may differ.

Exit 0 prints a single aggregate JSON object after all checks pass. The two index byte-match flags and count of byte-identical archives use whole-file SHA-256. Exit 2 gives a generic diagnostic for a failed comparison. Neither input directory is written. The scope excludes the other session archives and all F-U1-s2 replay logs. A pass describes these two snapshots only. Historical byte identity and archived training top-1 accuracy still need separate evidence.

For a generated-only check, run the following under the same CPU settings.

```powershell
$m4Temp = Join-Path $env:TEMP ('m4-check-' + [guid]::NewGuid())
.venv\Scripts\python.exe -I -B -m pytest -q -p no:cacheprovider --basetemp $m4Temp experiments/2026-12-10-self-teaching-harm/test_compare_m4_v2.py
```
