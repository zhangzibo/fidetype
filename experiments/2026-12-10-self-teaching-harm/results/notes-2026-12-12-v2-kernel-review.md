# P19-08 v2 proposal kernel cold review

**PASS for the proposal kernel.** Reviewed `update_v2.py` (`820fdafb6d23`) and `test_update_v2.py` (`5f6cf7848a5a`) against the v2 draft (`d9b9cba2559f`) and the v1 update in `3f0f0a1b`. All 11 supplied tests passed on synthetic CPU inputs.

- On feasible finite trials, the proposed weights, bias and mean loss matched v1 exactly for all 70 draft seed/session/arm combinations. Repeated-token targets were included. Returned tensors had separate storage from the incumbent.
- Independently reproduced the original hidden-loss defect with finite inputs and a structurally feasible repeated-token target that overflowed raw CTC loss. V1 reported a finite mean and `broken=False`. After two successful updates and one dropped label, v2 stopped at `view_loss`, returned no candidate or mean loss, and consumed no further trials. The incumbent parameters, tensor version counters and pre-existing gradients were unchanged.
- The supplied fault tests also discarded partial proposals on nonfinite reduced loss, gradients, clipping norm, post-step parameters and optimizer state. Study-level handling of invalid cells and gate decisions belongs to the future runner. No real run was performed.
