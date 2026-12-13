# Paired-decision export cold review

**Changes requested for aggregate privacy.** At line 88, [the producer](produce_counterbalanced.py) copies the supplied block digest into the aggregate. A synthetic source used the first untouched item's opaque ID as the matched block identifier in all three roles. Both CLIs accepted it. The producer printed that exact item ID in each role, and [the analyzer](compare.py) printed it as a `per_block` key. Before printing, reject any exported digest equal to a private item ID. Document separate block and item identifiers and add a normal-entry regression that checks for empty stdout on rejection.

All 28 focused tests passed on CPU. An independent item-by-item calculation matched all nine transition cells and all four stage counts and error counts across 360 generated role/block tables. Cases included scores immediately below and above .99, equality at .99, the .995 band boundary, failed gates, missing scores, refused sessions and active alarms. The common-candidate and selection contributions summed to the B-minus-A change in wrong per item. Separate probes rejected partial overlap of X with Y or untouched and rejected assigning A the untouched roster even after recomputing its manifest digest. Real exposure, item identity and correctness flags still require source verification.

| Reviewed file | Git blob |
|---|---|
| [produce_counterbalanced.py](produce_counterbalanced.py) | `5d88d78a52786e9bb2c0749a0f9fd54a7b5f8ebf` |
| [test_produce_counterbalanced.py](test_produce_counterbalanced.py) | `1ac735d248d70ddc8febca7d2e969f8b1996325e` |
| [paired-decision-export.md](paired-decision-export.md) | `e6ea5a01ff8140ca844bac857f97d10957eaa1ee` |
| [compare.py](compare.py) | `5ee50a1afec22c4ba8630818c433cae153725ce4` |

## Identifier leakage recheck

**PASS.** Both CLIs processed a clean synthetic fixture. The producer rejected the original block-ID collision and a selector procedure that reused an untouched item ID even after both manifest digests were recomputed. Both rejected runs had empty stdout and omitted the private ID from stderr. All 31 producer and comparison tests passed on CPU.

Tested blobs were `37c60aa643a62caa3632e6e26f785f1c33781935` (producer), `6cd9d440bd3dde0f7a49ea928e0374f9aef6fc5b` (producer tests), `3adc025e397c2ef92002d1fe3179ef7e3f5eb100` (export guide) and `5ee50a1afec22c4ba8630818c433cae153725ce4` (comparison).
