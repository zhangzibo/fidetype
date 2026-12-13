# Guard-owned offer finalizer review, 2026-12-12

**Changes requested.** The guard now makes the post-provider decision on display order. Two generated embedding cases still violate the accepted design's baseline and single-dispatch requirements.

1. **The fallback can publish a different action.** In `src/fidetype/trust/offer_provider.py`, `OfferRanking.finish` and the veto in `TrustGuard.authorize_offer_display` return the caller's mutable event. I started with a generated guard OFFER, waited for a valid mock response, then changed the pending event's action to ASK before release. Finalization detected the mismatch and omitted the permutation, but returned ASK. The supplied nested-evidence test also expects the same mutated object on fallback. Give the publisher a private baseline for the pending decision and verify that release preserves its action and evidence under mutation. Preserve redaction and revocation when defining how a superseded event is discarded. This probe used the embedding API. The mock provider itself received only choices and a deadline.
2. **One completed result can dispatch twice.** `OfferRanking.begin` uses the separately supplied `seq` for duplicate suppression. With the same guard, grant and exact `TrustResult.event`, I completed the first request, then supplied the next sequence number for the same result. Both requests invoked the mock provider and both received a display permutation. Bind duplicate suppression to the identity of the completed decision; retain support for distinct offers with identical choices. The ordinary live and Collector callers supply their own consistent sequence numbers. The duplicate was reproduced through the public embedding path.

## Roadmap and integration checks

- **Design and providers (criteria 1–2).** The project log records independent design clearance before implementation. The local character model and hosted HTTPS adapter implement the same ranking interface. The accepted design keeps the risk decision synchronous and gives the guard the final say on the proposed order.
- **Grant and privacy (criterion 3).** Synthetic checks covered explicit disclosure, fake HTTPS payloads, revocation, prompt exclusions and stale responses. The guide describes the phrases and metadata sent and the limits of withdrawal. Repeated dispatch under one grant remains possible as described above.
- **Action and ordering (criterion 4).** For an intact baseline, the post-provider guard veto and strict permutation checks passed. The generated Collector CLI produced OFFER, COMMIT, ABSTAIN, OFFER in baseline order. It ranked only the first offer, preserved the checked decision fields, and stopped ranking after a replacement header. Delayed replies and source loss kept the baseline order. The mutation finding prevents a general baseline-preservation sign-off.
- **Null controls and mock evidence (criteria 5–6).** The generated calibrated guard passed its named uniform, lag and sequence-shuffle controls, each with 30 items and zero commits or offers. Its real-input fixture exercised commits and eligible offers. These checks support this synthetic guard/provider combination. Model-specific benefit and deployment efficacy require separate evidence.

**Execution.** On isolated source copies with CPU masking, 16 supplied provider cases, one generated Collector CLI case and two independent reproductions passed (19 total). The browser-button case was deselected. The live-selection and feedback test ran. No live endpoint, device or deployment was used.

| Reviewed file | Git blob |
|---|---|
| src/fidetype/trust/dropin.py | `d6e1bc6197016687a14d44f265e549a055c29add` |
| src/fidetype/trust/offer_provider.py | `1cf522f8d15b8a57791b990c2047b8bc4d6aac57` |
| tests/test_offer_provider.py | `3c1061b40fdd8fba3d374b566e4a4dfa463140e8` |
| docs/offer-ranking.md | `fbe5cf262844b8bc65f13067780b085422e27356` |

## Independent recheck, 2026-12-12

**Changes requested.** The two original reproductions now pass. Editing the pending action and nested input evidence drops the proposed order and restores the sealed OFFER. Reusing that decision with a higher sequence number, including through a shallow publisher copy, produces no second request. A separately issued offer with identical choices remains eligible. Two related blockers remain.

1. **The grant can rank an offer issued under a different guard configuration.** The guard records only the choices against the issued identity in `dropin.py` (line 1160). Sealing stamps the guard ID current at dispatch (line 885). With one guard instance, I issued an offer with its offer gate disabled, restored the gate covered by the controls and passed the earlier result to the ranking session. The mock received one call and the finalizer authorized its permutation. Bind the issuing guard configuration to the decision when the guard creates it and reject a mismatch before disclosure.
2. **Partial redaction can restore a removed input reference.** After the mock replied, I revoked the grant, removed the pending event's generated `input` reference and changed the action to ASK, leaving the choices intact. Release correctly returned OFFER without display indices, but also returned the removed hypothesis identifier. In `offer_provider.py` (lines 68–74), the redaction check depends entirely on a change to `shown`. Preserve field removal on revoked release even when the choices stay intact. The supplied case that removes both the choices and another field passes.

**Roadmap readiness.** Criteria 1 and 2 retain their prior pass for design review and the shared local/hosted interface. Criterion 3 remains open on disclosure binding and redaction. Criterion 4 has a guard-owned post-provider decision and preserves the tested action edits, but it still accepts an offer issued under a different configuration. Criterion 5 passes for the generated measured combination, with 30 items and zero commits or offers in each named null batch. Criterion 6 passes for mock-provider coverage. P5-62 remains open.

Reviewed working blobs in the table's file order: `e3a8616f5a4d`, `eed573c384a9`, `dbd8ec666659`, `209952f653d6`. On masked CPU source copies, 17 supplied provider cases and the generated Collector CLI case passed. One additional embedding probe reproduced both blockers. Two supplied cases needed a rerun after adding their packaged synthetic fixture to the temporary copy. Socket connections were disabled. The browser test was excluded.

## Final binding and redaction recheck, 2026-12-12

**PASS. Both remaining findings are resolved.** The issuing guard records the configuration ID and ordered choices with the offer identity. A generated offer issued with the measured gate disabled produced zero mock calls after the gate was restored, including through a shallow publisher copy. A fresh offer from the restored configuration reached the mock.

An independent embedding probe paused that fresh request before send, revoked its grant, removed one nested input identifier while retaining the choices, and changed the action to ASK. Release preserved the sealed OFFER action, original choices and surviving input field. The removed identifier and proposed order stayed absent, and the mock recorded zero sends. The supplied tests also covered whole-reference removal, partial removal before and after revocation, duplicate dispatch and post-provider guard veto.

Twenty focused generated CPU checks passed on isolated TEMP source copies (19 supplied cases and one independent probe). The previous generated Collector, local-adapter and live-selection evidence is retained from the earlier reviews. The six roadmap criteria are satisfied for integration on the reviewed snapshot. The named null controls support the tested synthetic combination. This review establishes no efficacy claim for a deployed provider.

Verified Git blobs in table order: `1672169793f27ade29f15d29701e575e559b11a4`, `52f8064fd6c6a02f2175e4e04204fe0b23b6ca23`, `af27548463e3662c2cdcf9168858b9ac7a46997e`, `6974d40de42378c41c217d1c3e7dd215e0fd1341`.
