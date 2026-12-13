# N-best cache adapter cold review, 2026-12-12

**Verdict: changes required.** Reviewed `nbest_v2.py` at blob `d986e7b56cfb5e1cbd28daf2029af399a3ac03fe` and `test_nbest_v2.py` at `4b7642602d0ebe07d717e14109a991b3258f0f8c`. Historical source pin: `ce15bfa`.

## Finding

`_row` accepts any string and `_cache` checks uniqueness on its literal spelling. The historical word decoder's `Decoders.words_fn` in `experiments/2026-11-10-b2t25-trust/run.py` calls `from_lm_hypotheses` with its default whitespace normalization. That constructor collapses whitespace and retains the best candidate per normalized string before the writers serialize the list. In an independent generated probe, two spellings differing only by surrounding spaces produced one candidate through that constructor. Both passed cache admission and reached A0 replay as two candidates on the same signal, with no decoder call on the hit.

Reject a candidate when its text differs from `" ".join(text.split())`, using a diagnostic that omits its text. Preserve the canonical empty string. Cover both a single noncanonical candidate and a pair that collides after normalization. Rejection preserves evidence of cache drift.

## Verified behavior

Compared the P5, P6 and signal-track base-row writers and P15-07 signal key at the source pin. The key is the binary SHA-1 digest of contiguous float32 frame bytes. It does not identify the decoder. Cache selection for the correct decoder remains a caller obligation. The adapter preserves tied-score order and the writer's optional score and confidence fields. P6 overrides P5, previous rows fill misses, and an empty list counts as a hit.

All 32 focused tests passed on masked CPU. An independent generated Fortran-layout float64 input produced identical A0, B0, B1 and grounding-anchor outputs on fresh decode and prepared-cache replay. The same probe reproduced the finding above. Verification used generated in-memory mappings and source inspection only.

## Recheck, 2026-12-12

**PASS.** The revised adapter rejects each noncanonical candidate before replay using the historical whitespace rule. Canonical empty and single-spaced strings round-trip unchanged. All 37 focused synthetic CPU tests passed. Nine independent generated checks paired a canonical candidate with an alias using surrounding spaces, a nonbreaking space or a newline in each of P5, P6 and previous. Every case failed admission with the same text-free diagnostic, including shadowed rows.

Reviewed blobs were `cfe149c23e81268a3e17fd7d52761ce208416454` for `nbest_v2.py` and `1e3ad4caab2ace482902500e916861e628c103b6` for `test_nbest_v2.py`. The whitespace finding is closed.
