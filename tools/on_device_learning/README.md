# Replay local guard personalization

This CPU tool calibrates the sentence guard from corrected labels while the decoder stays fixed. It uses the SDK's [PersonalTrust](../../src/fidetype/trust/personal.py), [guard update hooks](../../src/fidetype/trust/update_hooks.py) and [GuardedUpdateLoop](../../src/fidetype/trust/adaptive.py). The guard, labels and update ledger live in memory. Nothing is installed in an app or saved for the next run.

## Generated exercise

Run from the repository root in PowerShell.

```powershell
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
$env:OMP_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
$py='.venv\Scripts\python.exe'
$dir='tools/on_device_learning'
& $py -I -B "$dir/replay.py" --demo accept
& $py -I -B "$dir/replay.py" --demo refuse
& $py -I -B -m pytest --noconftest -p no:cacheprovider -q "$dir/test_replay.py"
```

Both examples generate short scored candidate lists. The second gives the candidate high confidence on artificial nulls. The tests run an acceptance followed by a refusal in a fresh process with Python socket operations, child processes and file writes blocked by an audit hook. This checks the Python code path. Use OS network isolation for an actual replay, especially with a native decoder.

## How the comparison works

1. Calibrate a starting guard on 128 chronological labelled items. The SDK internally splits those items for fitting, policy selection and risk testing. Use one local profile and one frozen decoder throughout.
2. In each later session take 128 new labelled decisions for a recalibration proposal, then 48 disjoint labelled items for the champion and challenger check. Each decision precedes feedback. This simulates complete feedback, including corrections after offers and withheld decisions. No text is inserted. Drift monitors can record alarms but cannot swap the guard.
3. Let the SDK gate decide once. Keep the default evidence gate, required champion outputs and same-decoder noninferiority rule. Use alpha 0.05 and delta 0.10. Require both null controls at calibration and on an accepted update. The SDK flattens candidate scores for 100 uniform trials. The second control uses the 128 frozen decoder outputs on shuffled fit windows. Each must have at most floor(0.05 × trials) commits. A shuffled list of text alternatives cannot substitute for decoding shuffled frames.
4. Verify the in-memory ledger, the proposal and its decision. Require a changed live configuration on acceptance and the previous configuration on refusal. A failed check stops the replay. An accepted update with an infeasible check threshold stays offer-only.
5. Only then consume the remaining evaluation items. Score each with independent in-memory copies of the guard immediately before and after the proposal. The next session starts with the live guard. Evaluation decisions and labels never enter feedback, fitting, checks or null generation.

The JSON output pools paired evaluation items across sessions. It counts wrong whole-sentence commits after whitespace normalization over **all** evaluation items, including offers and withheld decisions. The point criterion is at most 5%, with a descriptive two-sided 95% Clopper–Pearson interval. Check coverage and precision alongside the rate. Zero commits give null precision. The report flags fewer than ten commits as sparse evidence. This follows the [historical wrong-commit and control checks](../../experiments/2026-11-17-p15-03-f1-m4-13/plan.md) for this replay. It does not reproduce that study's arms or establish a deployment guarantee. Dependence within sessions can invalidate binomial coverage.

The tool compares process CPU time with a **600-second budget** separately for initialization and each session's adaptation. It includes reading and validating the relevant rows, feedback, fitting, the gate, ledger verification and guard copies. It excludes later evaluation, upstream preprocessing, other processes and blocked I/O. A synchronous decoder supplied in Python runs inside this clock. Precomputed inputs exclude their original decoding cost. The budget is checked at each update boundary. It cannot interrupt a running SDK call. Exit 2 means incomplete evidence or an exceeded budget. A completed comparison can contain a refusal or a missed point criterion.

## Local inputs after authorization

Use `replay.py --stdin` with a local UTF-8 JSON Lines producer, or pass a lazy iterable of dictionaries to `replay(rows)`. Keep the producer, pipe and output private. Never pass labels on the command line. The CLI prints aggregate JSON only and suppresses private error details.

The first object contains only the following fields.

| Field | Required value |
| --- | --- |
| `schema` | `local-guard-replay/1` |
| `decoder_sha256` | Lowercase 64-digit hex digest identifying the frozen decoder and its settings |
| `held` | Nonempty array of positive evaluation counts, one per adaptation session |

All subsequent objects represent individual windows in source order.

| Field | Meaning |
| --- | --- |
| `session`, `index` | Consecutive integers. Session 0 contains only the initial fit. Restart the index at zero for each session. |
| `role` | `fit` for indices 0–127, `check` for 128–175 and `evaluate` for the declared suffix |
| `unit` | Unique lowercase SHA-256 of an opaque original trial key, stable across roles and sessions |
| `truth`, `label_source` | Nonempty whitespace-normalized sentence and either `reference` or `correction`. Evaluation requires an independent reference. |
| `nbest` | Nonempty array of distinct normalized candidate strings with finite scores, highest first. Each object has exactly `text` and `score`. |
| `shuffled` | Fit rows only. Same format as `nbest`, decoded from a within-window frame permutation. |

For a page export, use the SDK's [high-reliability feedback export](../../src/fidetype/typing_ui/feedback.py) and [strict input join](../../src/fidetype/typing_ui/feedback_join.py) upstream. Verify complete, unambiguous links to original scored hypotheses and independent references or explicit corrections. Exclude silent and explicit accepts, unknown labels and display-only choices. Keep the original check and evaluation blocks untouched. Stop on missing labels or joins.

For public replay, `public_rows` accepts a lazy sequence of dense [NeuralTextStream](../../src/fidetype/streams/spec.py) objects carrying the [benchmark replay](../../src/fidetype/benchmark/hub/replay.py) metadata. Supply a matching, independently verified chronological roster of `(session, index, unit_hash, truth)` tuples. Each 16-digit benchmark unit hash must match its stream. The adapter checks track and stream consistency and makes seeded permutations inside individual fit windows. Its stateless local decode callback receives only a copy of the frame log probabilities and returns scored candidates. Use an appropriate word decoder for phoneme streams.

```python
rows = public_rows(streams, roster, held=counts, decoder_sha256=digest, decode=decode_window)
summary = replay(rows)
```

The adapter recognizes T15, Toronto sEMG and compatible emg2qwerty streams. The hub does not supply every track or the needed chronological partitions. A benchmark test set alone is ineligible for adaptation. The tool cannot authenticate custody, verify that a digest describes the decoder, prove temporal disjointness from arbitrary row numbers or establish permission. Before public replay, verify licence and purpose, same-profile chronology, checkpoint and decoder identity, independent labels, nonoverlapping windows, enough eligible fit and check items, and a fresh evaluation suffix. Arrange separate authorization, prospective review and an isolated CPU run. No public-session measurement is supplied here.
