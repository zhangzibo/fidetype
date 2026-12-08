# Bounds on a learned sentence score

Pass `confidence="learned"` and `target_precision=` to `fidetype.trust.calibrate` to bound the fraction of committed sentences that are wrong. For example, a target of 0.95 tests an error rate of at most 0.05 among commits. Read `guard.sheet.precision` for the selected score cutoff, the number of test commits and their errors. An infeasible result gives an infinite cutoff and the guard withholds every commit.

For a joint test, pass `grounding=` with decoder logits, or pass `llm=` to define fluent text. The grid parameter `halluc_grid["commit_p"]` sets candidate cutoffs on the learned score. The other two grid axes limit the sentence and word grounding deficits. At decision time a grounding veto restores the ordinary no-commit action. Reload a saved guard with the same custom decoder and grounding provider when applicable.

The score fits on the fit and policy-grid parts. The policy-grid part orders candidate cutoffs or joint configurations. The separate LTT part tests that fixed sequence. The guard selects among certified candidates at or above its marginal-risk cutoff and repeats the null controls on the final policy. The head, feature scaling and clipping stay fixed.

The exact binomial tests assume independent test utterances from the deployment distribution, conditional on each fixed candidate policy. Precision uses the errors among the items that policy commits. Repeated observations with a shared error need an independent sampling unit or a test that accounts for dependence. Keeping groups in separate splits prevents leakage but does not establish independence within a split.

Precision alone uses level `precision_delta` (default `delta`). Its simultaneous confidence with the original marginal bound is at least one minus the sum of the two levels. The joint test bounds marginal loss and fluent-wrong commits per utterance together. Adding precision includes a third risk in that test and uses the smaller of the precision and hallucination levels. Without a fluency scorer every wrong commit counts toward the fluent-wrong bound.

Read `guard.policy_sheets()` for the fixed policy's levels, assumptions and counts. Changing the threshold online changes which sentences enter the precision denominator. Use the online controller's own sheet for adaptive decisions. These options apply to whole-sentence commits. The examples and checks for this combination use generated inputs.
