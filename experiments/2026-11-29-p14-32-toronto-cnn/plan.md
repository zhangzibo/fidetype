---
title: P14-32 Toronto sEMG key-press CNN in the registry - plan and status
type: experiment
task: P14-32
updated: 2026-12-02
---

# P14-32: `load("toronto-semg-cnn").decode_file(<Toronto session>)`

**Status (2026-12-02): done, all checks pass, `--apply` written (status `available`).** export: `toronto-semg-cnn.weights.npz` 634,098 bytes, SHA-256 `3d50dfb7...98bb0` (checkpoint SHA-256 `4ee4bd24...97f4`). torch: max abs log-prob diff 2.3e-5, argmax equal 14,929 / 14,929, NumPy accuracy 0.16773. rerun: n = 14,929, key accuracy 0.16773 (diff 0.0 to the card), 983 / 983 streams `provenance`, 38 s. Aggregates: [results/results.json](results/results.json). The weights are not hosted; their release and licence wait for the owner.

(2026-11-29: code done; the real-data check waited until E2 ended.)

## What is built (committed)
- Runtime `key-cnn` (`src/fidetype/pretrained/_cnn.py`, class `KeyCnnDecoder`): the `ConvNet` of `experiments/2026-11-11-emg-toronto/train.py` in eval mode, NumPy only. Equal to the PyTorch module (max abs diff < 1e-4, test with torch on CPU) and to a plain loop reference.
- Reader `read_toronto_session` (`readers.py`): the `prep.py` recipe (zero-phase filters, decimation, per-session channel scale over all recordings of the session, -0.35..+0.35 s windows on the float16 grid); one item per recording. File format `toronto-semg-rhd`.
- Streams: `vocab_type = "key"`, one frame per key press, `decoder.causal = false`, level `provenance` (test on a synthetic session folder).
- `tools/pretrained/export_weights.py toronto-semg-cnn` (bare state_dict -> `.npz`), toy model `key-cnn`.
- The manifest stays `planned` (no weights file, so no SHA-256) until the stages below pass (until 2026-12-02; now `available`).

## Done-when check (to run)
```
C:\venvs\fidetype-rocm\Scripts\python.exe -I experiments/2026-11-29-p14-32-toronto-cnn/run.py export
.venv\Scripts\python.exe -I experiments/2026-11-29-p14-32-toronto-cnn/run.py patch torch rerun
```
| Stage | Pass rule |
|---|---|
| torch | NumPy log-probs on the cached windows vs the stored `preds.npz`: max abs diff < 1e-3, argmax equal on all 14,929 |
| rerun | `decode_file` on the 19 `T2` folders: n = 14,929 and key accuracy within 0.002 of 0.168 (0.16773); every stream `provenance` |

Then `patch --apply`, change the `toronto-semg-cnn` assertion in `tests/test_pretrained.py` (planned -> available) and the docs rows that say "weights not exported yet". Release and licence of the weights: owner decision (not in D11; see docs/weights-licence-audit.md).
