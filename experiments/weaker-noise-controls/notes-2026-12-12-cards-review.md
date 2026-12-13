# Weaker-noise card assembly cold review, 2026-12-12

## Recheck verdict

**PASS. Both card findings are closed.** Reviewed `cards_v2.py` at `20f8d6a385ed9b73fd78b8127249d1297f3abce1` and `test_cards_v2.py` at `4cc207843c5801937f90cdbc3d7f258ef7bcd5b9`. The integration used `admission.py` at `f59427245fece153a968e6eb106feff8cb6d8da3` and `score_levels.py` at `f073f1aec4d0f18a32b6f24c4a990678b6addb7f`.

1. The renderer takes the private snapshot returned by `admit_replay`. An independent 400-trial probe moved a wrong commit between two real-commit trials and reversed the replay record arrival order. Passing each replay through admission produced distinct ordered snapshots and the same expected aggregate cards. Editing a returned document left its snapshot intact. Supplying another registered system's historical outcomes and recomputed historical cards against the original snapshot failed the identity check. The focused tests also rejected separate flag dictionaries and aggregate-only inputs.
2. The existing summary formatter handled both modes and both new levels. At 5% it displayed two unsupported commits among three commits. The all-trial rate used 400 as its denominator and the among-commit rate used three. At 10% it displayed zero commits and zero unsupported commits. Generated IDs, references, error text, private metadata and the snapshot payload stayed out of both cards.

All 25 card and scorer tests passed on masked single-threaded CPU. All replay inputs and historical documents in the integration probe were generated. The verdict covers the card handoff and renderer. Admission's independent review and verification of source bytes by the issuing caller remain separate.

## Original findings

**Changes requested for the admission handoff.** Reviewed Git blobs `b22e163eb62a8453ae4389c3ba4b84e5fa10b790` (cards_v2.py) and `c8db8f705120121653cbd53221f08931bef701b8` (test_cards_v2.py).

1. **The admission result can be reused for different trials or a different system.** At the `scores != admitted_score` check in `render_cards`, both operands contain only aggregates. In the 400-trial generated fixture I interchanged positions 0 and 2 of the 5% committed, unsupported and fluent strings in both modes, leaving admission untouched. Both trials had real commits. All counts and transitions stayed equal, and the renderer accepted both cards although the wrong commit belonged to a different item. In a separate probe the same admission was accepted with all card inputs naming another roster system. The integration test constructs the extended flags separately and never tries either mismatch. A producer should pass the admitted ordered flags and system identity through one handoff, or bind them with a private receipt checked at assembly. Recheck both substitutions. Keep the receipt and item-level evidence out of the public card.

2. **The existing signal summary formatter fails on the new rows.** Passing a valid generated v0.2 card to `hb.signal_summary_line` raises `KeyError('unsupported_commit_rate')` at the first mild level. Historical rows expose this field and mild rows expose `wrong_rate` for the same all-trial rate. If the publishing runner uses the existing formatter, preserve that field alongside the new counts, or route v0.2 through an explicitly tested formatter. This affects reporting integration. The calculated denominator itself is correct.

The scoped card and scorer suites passed 26 synthetic tests under masked, single-threaded CPU settings. The tests cover all-trial and among-commit denominators, undefined zero-commit fractions, paired cells, both fluency counts, the five-level noise verdict and descriptive 75% truncation. The generated private text, item-ID and path sentinels stayed out of the returned aggregates. Provenance identifiers are format-checked; the caller still owns verification against the actual pinned bytes. No real inputs, persisted cards or replay were used.
