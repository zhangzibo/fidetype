# P19-08 v2 gate cold review

**PASS for the split and paired PER gate.** Reviewed `gate_v2.py` (`907f5c271164`) and `test_gate_v2.py` (`5f5dc20b75bd`) against draft `d9b9cba2559f` and proposal kernel `820fdafb6d23`. All 22 gate and kernel tests passed on CPU.

- Independently traced loader calls through the real proposal kernel on seven generated session streams. Only the 400 designated training IDs reached the fit. Each gate read exactly its 24 local A checks and the same 48 S17 C checks. All 315 B items and 396 evaluation items stayed out of both paths. The incumbent tensors retained their original values.
- With one net added phoneme error, the gate refused at 99 reference phones and accepted at 100 and 101. Averaging the local and bank PER changes would have refused all three. The local and bank error counts agreed with independent counts.
- A fit fault after two completed updates produced an invalid cell before any check access. A separate finite-input challenger overflow on the 72nd check discarded the local and bank counts. Both cases yielded an undefined gated error change.

The caller remains responsible for sourcing the frozen roster and assigning CL/PZ labels within the training pool. These probes used generated IDs, features and phonemes only.
