# Offline ledger anchor audit, 2026-12-05

All **10 completed run ledgers** passed anchored verification. The verifier checked **908 entries** in total. This addresses the tail-truncation question in the [original review, L6](notes-2026-12-04-review.md).

The audit used the completed job directory. Each run result listed sessions S09 through S44 and its `LATEST` pointer named `ckpt-036`. The audit read the saved `anchor` from that checkpoint’s `state.pt` and passed it to `verify` as `expected_head` for the run’s top-level `ledger.jsonl`. It also checked the ledger identifier and final sequence number. The checkpoint serves as the trusted reference. The reader inspects the literal anchor fields in the historical checkpoint format without loading Python objects or tensors. [Audit entry point](../audit_ledger_anchors.py)

In the generated regression fixture, removing the last complete entry left a valid hash chain. Verification without an anchor accepted that prefix. Verification against the saved anchor rejected it. [Generated CPU tests](../test_audit_ledger_anchors.py)

To reproduce the aggregate, set `HIP_VISIBLE_DEVICES=-1`, `CUDA_VISIBLE_DEVICES=-1` and `OMP_NUM_THREADS=1`. From the experiment directory, run `python -I -B audit_ledger_anchors.py "<completed-job>"` with Fidetype installed. The command reads the finished artifacts and writes counts to standard output. The original H-id verdict remains as published.

## Independent review, 2026-12-05

**Pass.** The offline CPU rerun verified all 10 final checkpoint anchors against their run ledgers, covering 908 entries. Each top-level ledger also matched the ledger copy in its final checkpoint byte for byte. The audit inspected the serialized metadata without unpickling objects or loading tensors.

For each run, the reviewer removed the final entry from an in-memory copy. Ordinary verification accepted all 10 shortened chains. Verification against the original checkpoint anchor rejected all 10. All seven generated-fixture tests passed. This resolves L6 for these completed ledgers, with the stored checkpoints as the trusted reference.
