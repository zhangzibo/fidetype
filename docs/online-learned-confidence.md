# Adaptive thresholds for learned sentence confidence

Call `online()` on a guard calibrated with `confidence="learned"` to adapt the cutoff from feedback. The guard uses the same sentence model, decoder features, text gate and acoustic risk gate that it used offline. The learned score, calibrated top-candidate posterior and active cutoff are distinct quantities.

```python
online = guard.online("aci")
result, ticket = online.decide(input_item)
# Supply the user's final text when known. Use None for unknown feedback.
online.feedback(ticket, final_text)
sheet = online.policy_sheets()[-1]
print(sheet.method, sheet.statement, sheet.status)
```

| Method | Feedback and guarantee |
|---|---|
| `aci` | Adapts to observed decision losses. The sheet reports the realised finite-horizon certificate and any missing-feedback qualifications. |
| `window` | Uses known outcomes for the sliding window, including noncommits. Its guarantee under drift is approximate. |
| `aci_window` | Uses full feedback for window calibration and adapts the risk level from decision losses. The sheet reports the adaptive-level certificate. |
| `bandit` | Uses shown-item feedback. Choose marginal loss or precision among commits. Random exploration can supply an anytime audit when the exploration coins meet its independence assumptions. |

The default floor is the offline certified threshold of the learned score. A commit still needs to pass the ordinary gates. The retained subset preserves the offline marginal wrong-commit bound under its original assumptions. Conditional precision can change with selection. An infinite floor prevents commits. With `floor=False`, rely on the online sheet for the adapted policy. `result.commit_score` carries the raw model score even when a gate blocks a commit. The ticket carries the score admitted to the controller and its threshold. An invalid frame clock yields a withheld result without a ticket.

Saved sentence guards can start a new controller. To reproduce adaptive state, replay the same inputs and feedback in their original order, including missing or delayed labels. Use a fixed bandit seed only for reproducibility. Tickets are in-memory objects. A copied ticket, a reconstructed audit ID or a ticket from a previous controller cannot supply feedback to the current controller. Saving the offline guard alone does not save pending tickets or controller history.

Sentence feedback judges the complete top candidate. Prefix commits require a different loss. A learned guard with an offer gate supports ordinary shown-only bandit feedback at `explore=0`. Positive exploration requires an offer capacity of at least one and a policy that can show the sampled candidate. Route each feedback ticket to the controller that issued it, including when feedback arrives after a guard replacement.
