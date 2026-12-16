# NTS frame decision parity

Synthetic harness only. The [real replay criterion](../../wiki/questions/roadmap-standard.md#p4-24-frames-route-trust-decisions-over-lsl-on-real-streams) remains open. The [earlier LSL replay](../2026-11-22-p4-21-lsl-replay/run.py) used hypotheses for decisions and checked frame transport separately.

## Offline check

From the repository root in PowerShell, run only the generated cases.

```powershell
$env:OMP_NUM_THREADS='1'
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
.venv\Scripts\python.exe -I -B -m pytest -q -p no:cacheprovider experiments/2026-12-15-lsl-frame-parity/test_parity.py
```

The tests use two scripted inlets and a fixed clock. They exercise the production LSL event source, merge and trust runner without pylsl, network discovery or files of recordings. The toy decoder scores two generated symbols. No signal quality, user safety, transport latency or hardware claim follows.

## Comparison contract

Supply `parity.compare` with the complete expected manifest, independent batch streams, sequences of NTS file events, one frozen trust configuration, a fresh decoder factory and a transport callback. Keep the manifest independent of both input collections. The key is the pair of `session.id` and `fidetype.trial_index`. Input order can differ. Duplicate, missing and extra keys fail before decoding.

Each trial starts with fresh state and uses one pair of bound double64 frame and string event inlets. The callback returns a `Reception` with a finite poll budget and an independent check that the producer finished and both inlets were fully read. A quiet poll or a decision count alone cannot establish completion. The receiver checks the header, frame values and order against the batch input. It permits a constant clock shift and 10 ns of timestamp rounding. This assumes unit speed and a stable clock offset.

Each poll needs a finite, nonnegative timeout. The completion check must return the boolean `True`. Callbacks must bound their own running time. The harness cannot interrupt a blocked callback. Only recognized fault codes reach the report. Other exceptions count against the input or processing stage without exposing their arguments.

The two streaming paths each need one explicit end and exactly one final frames decision. Polling continues past the first decision. Draining releases held events without forcing a decision on incomplete input. Faults include transport loss, gaps, ordering corrections, malformed markers, rejected events, unexpected boundaries and data after end.

The independent batch path uses `TrustPipeline.decode`, `analyze` and the final-attempt policy with the same frozen components. All three paths decode afresh. All three pairwise comparisons require exact equality of the decision, policy inputs and guard risk, including shown candidates, top probability and prediction set. Receiver timestamps and route provenance are outside decision equality. Counts of completed comparisons include mismatches. Fault counts can overlap. Only a nonempty full match with zero faults passes.

## Remaining real check

Before any real replay, obtain the required admission, preregister the inputs, transport completion rule, timing tolerance and fault criteria, and complete independent review. This folder supplies neither real data access nor an outlet launcher. A later authorized driver must bind the [original replay decoder](../2026-11-13-m4-06-real-replay/run.py) with caches disabled, the matching frozen configuration and the independently verified full 816-trial Brain-to-Text '25 manifest to a real LSL pair per trial. Check every fresh batch result against the original keyed batch reference as well. Require 816 matches for each pair and zero faults. Keep text, trial identifiers and logs private. Report aggregate counts only.
