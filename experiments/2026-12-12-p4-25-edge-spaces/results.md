# P4-25 external CSV edge-space replay

On 2026-12-12 the public `fidetype.adapters.text_nbest.read_csv` reader preserved a leading ASCII space in one published model output and a trailing ASCII space in another. All 152 IDs, their order, and the complete one-best strings matched the source after reading and again after serialization to NeuralTextStream JSON Lines. The written stream passed Trust-ready conformance.

## Sources

The original OCR source is *Heritage Made Digital Digitised Newspapers*, version 1, CC BY 4.0. I repeated the 32-record replay from `49d3d7bb` using its byte-pinned excerpt and column mapping. All 32 IDs, strings and numeric quality scores matched in order, with zero conformance failures. I then extended the scan of `hmd-csv/0002194.csv` to 4,217 complete records. Rows 2,754 through 4,217 added 1,464 records and zero leading or trailing U+0020 spaces in the `text` column. This scan used archive bytes 0–12,582,911 inclusive (SHA-256 `dff5f4bc625500d5093e0c9e9ebcdd354984ceeca4797b508a5d21a752c6cd13`). The member's raw DEFLATE payload starts at offset 163. Count complete CSV records with all header fields after decompression, ignoring the final incomplete record. [OCR dataset](https://zenodo.org/records/15056046) · [Original replay and command](../../wiki/concepts/text-nbest-adapter.md#independent-csv-writer-check)

The edge-space evidence comes from the published `dmitva/human_ai_generated_text` export. Its dataset card declares CC BY 4.0 and identifies `ai_text` as AI-generated text. The excerpt is the header and first 152 complete records of `model_training_dataset.csv` at revision `dacfc1bc7960967bb515a46e66b07e33bb081ddf`. The verifier copies bytes 0–593,005 inclusive, SHA-256 `c173434506637d38b962121f7ee82a54dd69ded75e4f0ee02840aaa0b026e303`. It preserves the original CSV bytes and maps the publisher's `id` and `ai_text` fields directly. The file provides no decoder score. The adapter emits its default score of 0.0 with semantics `none`. This result concerns text preservation in the published export. It does not establish where in the publisher's pipeline the spaces originated. [Pinned dataset card and licence](https://huggingface.co/datasets/dmitva/human_ai_generated_text/blob/dacfc1bc7960967bb515a46e66b07e33bb081ddf/README.md) · [Pinned file inventory](https://huggingface.co/datasets/dmitva/human_ai_generated_text/tree/dacfc1bc7960967bb515a46e66b07e33bb081ddf)

## Results

| Measurement on the AI-generated column | Count |
|---|---:|
| Input records / emitted hypotheses | 152 / 152 |
| Texts starting / ending with U+0020 | 1 / 1 |
| Texts containing a comma / literal double quote / newline | 152 / 8 / 152 |
| Reader mismatches / serialized hypothesis mismatches | 0 / 0 |
| Conformance failures | 0 |

The oracle uses the standard library CSV parser with newline translation disabled. The comparison includes IDs, order, list cardinality, strings and score values. The verifier invokes `check_stream_file(stream, level="trust-ready")` on the serialized file, which runs the v0.1 Trust-ready checks and the FEP-0001 core checks. Only aggregates are printed.

## Reproduce

Run from the repository root in PowerShell. The [verifier](verify.py) requests only the pinned byte range, checks its digest, and writes the exact excerpt and stream in a temporary directory outside the repository. It removes that directory on exit.

```powershell
$env:OMP_NUM_THREADS='1'
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
.venv\Scripts\python.exe -I -B experiments/2026-12-12-p4-25-edge-spaces/verify.py
```

For an offline replay, append `--prefix <path-to-exact-excerpt>`. The local and remote replays both exited 0 and returned the counts above.
