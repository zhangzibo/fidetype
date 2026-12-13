# Rank text offers in the typing page

The typing page can ask a language model to reorder the choices in a final text offer. Selecting a displayed choice still requires a user action. The trust guard decides which phrases it can offer and which text it can commit.

Before dispatch, the guard checks the completed offer and saves an immutable snapshot of its decision fields. The provider receives only the eligible choices. After ranking, the guard checks the proposed indices against the original decision and the current guard configuration. It can authorize a display order or keep the original order. Both paths preserve the action, decoder scores and feedback indices. Ranking does not run the risk policy a second time.

Each completed offer can trigger one request per session grant, even if the application changes its sequence number. Two separate decisions can offer the same phrases. Withdrawing permission discards a pending ranking. Removing or replacing the pending choices suppresses their display.

Only offers issued under the measured guard configuration can reach the provider. If the application removes an input reference or masks a private field while ranking is pending, the guard omits that metadata from the released offer, even when its choices remain visible.

## Check a guard and provider

Use the original calibration inputs in their original order. Supply the same decoder null batches used for calibration and the original groups for a group-aware split. The report includes real offer counts, each null batch, the number of eligible offers ranked, and commit counts. A guard with zero real commits needs a generated `commit_probe` that exercises a commit. Optional `truths` add first-choice counts and rank sums on the labelled offers. Use the covered count as the denominator for mean rank and all labelled offers for first-choice accuracy.

```python
import json
from pathlib import Path
from fidetype.trust.offer_provider import LocalRanker
from fidetype.trust.offer_provider_controls import check_evidence, measure

provider = LocalRanker("my-character-model.npz")
report = measure(guard, provider, inputs, null_inputs=decoder_nulls, truths=truths)
check_evidence(guard, provider, report)
Path("offer-controls.json").write_text(json.dumps(report), encoding="utf-8")
```

Choose a local character model saved by `CharNgramLM.save`. Its SHA-256 identifies the model. For a hosted service use `HostedRanker(endpoint, model_revision)`. Measuring a hosted model sends eligible calibration phrases and needs separate permission for those data and `allow_hosted=True`. The service must support HTTPS chat completions at the supplied path and return an index array. This adapter supports endpoints that accept requests without credentials. It does not follow redirects.

Use a controls file from a trusted measurement. The live page checks the guard and provider identities, the saved per-batch commit counts, and the offer rate tests. Missing controls or a failed comparison leave offers in their original order. Passing these checks establishes eligibility to rank. Use labelled comparisons to evaluate whether the model improves choice order.

Custom adapters receive an immutable tuple of phrases and a deadline capability. Call its `check()` method for the remaining seconds and use `send(initiate)` before sending phrases. Measuring a custom adapter also requires `allow_hosted=True`. An application embedding `OfferRanking` must grant each session explicitly with the selected `provider_identity` and `check_free=True` after checking prompt state. For hosted or custom adapters, obtain permission to disclose phrases and pass `allow_disclosure=True`. Revocation ends that grant.

## Start a session

Pass typing options before `--live`. For local ranking:

```console
fidetype ui --rank-offers --offer-local my-character-model.npz --offer-controls offer-controls.json --live --source lsl --model my-model.json --guard my-guard.json
```

For hosted ranking, replace `--offer-local` and its path with `--offer-endpoint HTTPS_URL --offer-model REVISION --send-offer-text` and supply the controls for that endpoint and revision. This grants permission for the rest of the session. Each eligible request sends the candidate phrases, their temporary indices, a fixed sorting instruction and the model name. Phrases can include private or incorrectly decoded text. The service receives connection information, including your IP address, and applies its retention policy. Turning ranking off cancels unsent requests. The service can retain requests already sent.

Use **Turn off offer ranking** on the page to withdraw permission. Starting a manual check also withdraws permission. Start a new session to grant it again. Scheduled check sessions and replay use the existing choices. A decision log can carry a saved `offer_display_order` for offline replay. The original `shown` array and feedback choice indices retain decoder order.

The acquisition loop waits at most 250 ms for an idle-source result. A new frame or boundary releases the original offer immediately if the reply is outstanding. An invalid response, a busy provider or an expired request also leaves that offer in decoder order.
