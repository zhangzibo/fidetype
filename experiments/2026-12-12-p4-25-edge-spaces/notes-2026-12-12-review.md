# Independent P4-25 review, 2026-12-12

**PASS.** Together, the published model-output CSV and the scored OCR CSV meet the [P4-25 round-trip criterion](../../wiki/questions/roadmap-standard.md#p4-25-text-nbest-csv-reader-on-a-third-party-file-and-real-quoting-cases). Reviewed Git blobs `04b738d9f9f782bced6e2f521e131f0114db0ca9` ([verifier](verify.py)) and `e0e614881eb6c3b1461145dc9ffb6b9f70eb54ff` ([results](results.md)).

The pinned publisher card declares CC BY 4.0 and identifies the AI-generated column. The cached 593,006-byte excerpt matched the verifier’s SHA-256. Its 152 unique records included one with a leading U+0020 and a different one with a trailing U+0020. All 152 contained commas and newlines, and eight contained literal double quotes. [Pinned dataset card](https://huggingface.co/datasets/dmitva/human_ai_generated_text/blob/dacfc1bc7960967bb515a46e66b07e33bb081ddf/README.md)

The offline verifier exited 0. The public CSV reader and serialized hypothesis events matched the independent CSV parse for every ID, position, complete string and default score. All events declared score semantics `none`. The written stream passed both v0.1 Trust-ready and FEP-0001 core conformance. The verifier printed aggregate counts only.

The separately pinned 32-row OCR excerpt reproduced the mapped numeric scores, IDs, order and texts in the public reader and stored stream, with zero conformance failures. The extended archive digest matched. Its 1,464 additional complete records brought the total to 4,217 and added zero edge-space cases. [OCR source record](https://zenodo.org/records/15056046)
