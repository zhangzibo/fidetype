# NTS frame decision parity

Synthetic harness only. The [real replay criterion](../../wiki/questions/roadmap-standard.md#p4-24-frames-route-trust-decisions-over-lsl-on-real-streams) remains open. The [earlier LSL replay](../2026-11-22-p4-21-lsl-replay/run.py) used hypotheses for decisions and checked frame transport separately.

## Offline check

From the repository root in PowerShell, run only the generated cases.

```powershell
$env:OMP_NUM_THREADS='1'
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
.venv\Scripts\python.exe -I -B -m pytest -q -p no:cacheprovider experiments/2026-12-15-lsl-frame-parity
```

The [harness tests](test_parity.py) use scripted inlets. The [caller tests](test_caller.py) replace pylsl with an in-memory substitute below the repository adapter. Both use a toy decoder with two generated symbols. Neither needs a network, hardware or recordings.

## Injected caller

[caller.preflight](caller.py) has no file loader, network default or measured mode. Every result has `scope="preflight"` and `measured=False`, even if all 816 generated trials pass. Use the generated fixtures for offline checks. Never treat the trial count as proof of the source.

| Keyword | Contract |
|---|---|
| `admission` | Supply an independent `Admission` with the approved ordered manifest digest, frozen configuration ID, decoder ID and explicit boolean authorization and cache-disabled flags. `manifest_digest` hashes the compact JSON key sequence with SHA-256. A candidate manifest cannot serve as its own authorization. |
| `manifest`, `batch_streams`, `event_files`, `config` | Use the comparison contract below. Each file is a sequence of dense events with a header, frames and one end. |
| `keyed_reference` | Supply pairs of a manifest key and its original batch decision dictionary. The caller rejects duplicate, missing and extra keys. It checks action, shown candidates, top probability, guard risk, prediction set and top text against the fresh batch decision before sending that trial. |
| `decoder_factory` | Return a `Decoder` with the pinned ID, a new weak-referenceable callable or bound method owner, and a cache status probe. Each instance runs once. The probe must return exactly `True` before and after decoding. The caller rejects reuse of a live instance. |
| `network` | The repository LSL adapter interface. The test fixture substitutes the underlying library before using this interface. Never supply a live backend to the offline check. |

The pins and probes are assertions by the authorized supplier. The caller cannot authenticate their origin or detect a hidden cache behind a new wrapper. Independent review must verify those bindings and the original reference. The tests generate their own reference solely to exercise the comparison.

The caller deep-copies the configuration before consuming any input iterator. It checks the copy against the admitted content ID, uses only that copy for all three routes and rechecks its ID before returning. A mutation of the supplier's policy dictionary cannot change the admitted thresholds.

For each trial, `paired` opens a unique double64 frame outlet and its marker outlet. Resolution, inlet information and stream opening each have a separate three-second timeout per stream. Both consumer waits share another three seconds. The nominal setup allowance is therefore 21 seconds per trial. Sending is synchronous on the sender clock with no heartbeats. The receiver allows 10 ms per poll for 32 polls plus one per full chunk. Before draining, it checks the counts and makes a nonblocking empty read from each inlet. This only checks the buffers at that instant.

Cleanup is best effort. The experiment uses the repository adapter's `outlets` and `_inlet` attributes to register handles even when construction fails partway through. It calls native `close_stream` directly because the SDK wrapper suppresses close errors. It attempts every registered close in reverse order. A close exception fails the trial with an aggregate `cleanup` fault. The outlet wrapper releases references to its two native outlets. This cannot prove native destruction or recover a handle that the native constructor never returned. Recheck these bindings if the SDK changes. No overall deadline interrupts synchronous sends, callbacks or native cleanup.

## Comparison contract

Supply `parity.compare` with the complete expected manifest, independent batch streams, sequences of NTS file events, one frozen trust configuration, a fresh decoder factory and a transport callback. Keep the manifest independent of both input collections. The key is the pair of `session.id` and `fidetype.trial_index`. Input order can differ. Duplicate, missing and extra keys fail before decoding.

Each trial starts with fresh state and uses one pair of bound double64 frame and string event inlets. The callback returns a `Reception` with a finite poll budget and an independent check that the producer finished and both inlets were fully read. A quiet poll or a decision count alone cannot establish completion. The receiver checks the header, frame values and order against the batch input. It permits a constant clock shift and 10 ns of timestamp rounding. This assumes unit speed and a stable clock offset.

Each poll needs a finite, nonnegative timeout. The completion check must return the boolean `True`. Callbacks must bound their own running time. The harness cannot interrupt a blocked callback. Only recognized fault codes reach the report. Other exceptions count against the input or processing stage without exposing their arguments.

The two streaming paths each need one explicit end and exactly one final frames decision. Polling continues past the first decision. Draining releases held events without forcing a decision on incomplete input. Faults include transport loss, gaps, ordering corrections, malformed markers, rejected events, unexpected boundaries and data after end.

The independent batch path uses `TrustPipeline.decode`, `analyze` and the final-attempt policy with the same frozen components. All three paths decode afresh. All three pairwise comparisons require exact equality of the decision, policy inputs and guard risk, including shown candidates, top probability and prediction set. Receiver timestamps and route provenance are outside decision equality. Counts of completed comparisons include mismatches. Fault counts can overlap. Only a nonempty full match with zero faults passes.

## Remaining real check

Before any real replay, obtain owner admission, preregister the inputs, transport completion rule, timing tolerance and fault criteria, and complete independent review. Real inputs and measurement remain outside this preflight. A later authorized integration must bind the [original replay decoder](../2026-11-13-m4-06-real-replay/run.py) with caches disabled, the matching frozen configuration, original keyed batch reference and independently verified 816-trial Brain-to-Text '25 manifest to actual paired LSL streams. Require 816 matches for each comparison and zero faults. Keep text, trial identifiers and logs private. Report aggregate counts only.
