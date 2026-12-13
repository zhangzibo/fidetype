# Produce one arm's candidate evidence

`candidate_evidence.write_arm(packet, candidates, lookup, destination)` is the in-memory producer for the [CPU selector](fit-counterbalanced.md). Give it one verified [visible packet](selector-inputs.md) and a reader authorized for that arm alone. It validates the packet and candidate digests before requesting any item. It never needs the master assignment, the other arm, or the untouched roster.

Supply `candidates` as two lists, `checkpoint` and `artifact`, containing the actual candidate digests required by the selection library. The caller provides the common training provenance, the eligible item roster, the historical stopping budget and the appropriate checkpoint/word-route evidence. The producer does not choose a checkpoint, change exposure or resolve a tie.

For each visible item it calls `lookup(kind, item, candidate)`. Return a dictionary repeating the authenticated `item` and `candidate` digests, plus these fields:

| Kind | Reader supplies in memory | Evidence written |
|---|---|---|
| `checkpoint` | `log_probs` in original precision and T12 column order, shape (time, 41), `frames` from the model's output length, and `reference` as target phone IDs | `edits` and `phones` |
| `artifact` | `texts` from the word decoder's ordered n-best and the full `reference` string used by the historical evaluator | `exact` |

The valid-frame argmax uses the first column on a tie. CTC collapses adjacent repeats before dropping blank ID 0. The selector receives the unit-cost edit distance and reference length separately for pooling. For word-route evidence the producer compares the first hypothesis literally, using an empty string for an empty n-best. Preserve case, spacing and Unicode exactly as the evaluator received them. [Historical greedy evaluation](../2026-11-13-confirmatory-t12-v2/train_decoder.py) · [Historical word-route scoring](../2026-11-13-confirmatory-t12-v2/run.py)

Use a fresh destination under an existing private directory. Provision its access controls before calling, including the parent ACL on Windows. The producer stages only the minimal JSON records and publishes the directory after all lookups succeed. Each `<item>/<candidate>.json` contains the two digests and the fields in the final column. Keep these records private. The reader must enforce its own source permissions and verify candidate identity, frame lengths and source alignment. Echoed digests alone cannot establish provenance.

The generated round-trip test supplies a separate in-memory reader per arm and passes the two resulting directories to the frozen selector. From the repository root:

```powershell
$env:OMP_NUM_THREADS='1'
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
.venv\Scripts\python.exe -I -B -m pytest -q -p no:cacheprovider experiments/2026-12-07-precision-transfer/test_candidate_evidence.py
```

This is synthetic software verification. The common tie policy and prospective admission requirements still need to be settled before actual use.
