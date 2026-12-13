# P19-08 cache preparation review, 2026-12-12

**FAIL. Two findings on generated CPU inputs.** Reviewed [prepare_cache_v2.py](../prepare_cache_v2.py) at `968373fc88c6109369db5eecb94932ba352d1980`, [test_prepare_cache_v2.py](../test_prepare_cache_v2.py) at `20e7bed3a6df0d1901e99c8b9965e16d23b2a4a3` and [prepare-cache-v2.md](../prepare-cache-v2.md) at `87d4d7e1494f3c0325edb4f982034e1e9f5bceb0`.

1. **Inconsistent reference phones can enter the update gate.** At lines 203–214, only evaluation items undergo the comparison between stored phones, normalized source words and replay truth. I changed one phone in an S17 local check to another valid ID of the same length and pinned the resulting generated source manifest. Both word sources still agreed on the original phone. Preparation published the contradictory label and the downstream loader accepted it. The same branch supplies the 48 shared bank labels. Reconcile both sets of check references before publication and add a regression for each. A length check alone would miss this case.
2. **A malformed source archive escapes the CLI diagnostic.** A correctly pinned generated M4 archive contained plain bytes in the first check-phone member. At line 203, reading `phones.ndim` raised an uncaught `AttributeError`. The destination stayed absent, but the CLI lost its generic exit-2 error handling and would print a traceback with local paths. Validate the type of each consumed NPZ array before accessing array attributes. Cover the script entry with the malformed member.

All six submitted tests passed. The generated seven-session preparation reproduced the bundle digest, matched an independent S7 forward, and yielded 400 training, 216 check and 396 evaluation items. The drift tests rejected changes to the model pin, resource, replay identity, evaluation truth and seed mapping. The source manifest binds the 21 input files by digest. The documented historical reconciliation remains open for the 16 M4 and replay files without independent historical digests. This review used generated private-format fixtures only.

## Focused recheck, 2026-12-12

**PASS. Both preparation findings are resolved.** Verified preparer `57621a29c3464746bc745974a06b01366fedbba7`, tests `5045b7e45fc99392d372629409eedb5f98035b32` and documentation `ffbf1b48571969d109ed4bc27a3d25cb09632533`. Seven generated CPU cases passed.

- Same-length substitutions of a valid phone ID in an S17 local check and in the shared bank each raised the reference-phone mismatch before publication. The preparer now reconciles normalized source words, replay truth and the exact phone sequence for both roles.
- Pinned non-array members in the count, known-label flags, reference phones and signal features each produced script exit 2, empty stdout and only the generic diagnostic on stderr. Every failure left the destination absent.
- The valid seven-session fixture still produced the same bundle digest on two preparations and matched the independent S7 forward check. Historical input provenance remains open.
