# Selector input cold review, 2026-12-12

**PASS.** Both generated selector packets matched the counterbalanced design and the paired-decision producer contract.

| Reviewed file | Git blob |
|---|---|
| prepare_selector_inputs.py | 8022551f43376d18acc0ea9d3b4e4c58d497b719 |
| test_prepare_selector_inputs.py | d01239c962e5f4101b60d5594288855dd27e790a |
| selector-inputs.md | b6e7ea249dd1f3a4528a27f3fdc1b5bbcfcda161 |
| design.md | f49caca1647db6aeff2740e824604166bba5f232 |
| produce_counterbalanced.py | 37c60aa643a62caa3632e6e26f785f1c33781935 |
| compare.py | 5ee50a1afec22c4ba8630818c433cae153725ce4 |

The preparer checks disjoint item identities, matched block order and equal X/Y counts within each block. It permits a different untouched count. The selector and producer suites passed all 28 tests on CPU with generated fixtures.

In an independent CLI check, A received exactly the two ordered X lists and their hashes, and B received exactly the corresponding Y fields. I recomputed each digest from compact UTF-8 JSON. Replacing every item in both hidden roles and updating their hashes left each respective packet byte-identical. A stale untouched hash failed for both selectors before file creation. Diagnostics contained zero generated item identifiers.

I copied each packet's visible IDs into the matching producer arm. The producer emitted an aggregate containing zero item IDs, and the comparison CLI accepted it. Substituting B's exposure for A's caused the producer to reject the export.

The evidence covers file preparation and handoff. The curator still needs to verify the prior assignment, source independence and session matching. Private destination permissions and downstream reader allowlists enforce access during selection. Registration and real-data admission remain open.
