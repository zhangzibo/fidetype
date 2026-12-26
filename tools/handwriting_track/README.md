# Willett handwriting track preparation

This is a preparation step for a future clean P14-12 retrain. Existing v2 training and validation overlap the track test set. Do not reuse those statistics or weights. The [published RNN entry](../../experiments/2026-12-16-willett-word-lm/results.md) remains partial. This tool registers no study and authorizes no fit, calibration or test access.

## Input contract

[The SDK v0.2 split](../../src/fidetype/benchmark/splits/tracks-v0.2/willett-hw.json) at `py-v0.2.0` fixes all 967 non-excluded trials and their order. The file pin covers all bytes after CRLF conversion to LF. Seven sessions have 527 train and 62 validation trials. The last three have 124 calibration and 254 test trials.

Supply an independently verified, text-free inventory. For each [`units_willett` unit](../../src/fidetype/benchmark/tracks.py#L423-L450), retain its `entry("willett-hw")` fields and integer `ref["session_index"]`. Use the SDK hash of `session|index` with the original zero-based trial index, including gaps from exclusions. The pretrained reader's longer item key differs. Verify the SDK fingerprint independently. Never copy identities or fingerprints from the split to attest local inputs. The split does not authenticate neural bytes.

For training only, independently pin `n_write`, total `frames` and `sha256` of the unpadded count matrix in C byte order. Follow the [SDK cut](../../src/fidetype/pretrained/readers.py#L254-L301) and [E1 preprocessing](../../experiments/2026-11-19-p15-08-e1-cross-body/e1.py#L129-L151). Start at the go cue, convert from one-based indexing, take the declared writing bins and up to 100 same-block trailing bins. Use finite threshold crossings in original channel order, 10 ms per bin. Clip to [0, 255] and cast to uint8. Never divide by 255.

**Stop on overlapping cuts or unknown boundaries.** The independent input verifier must check every trailing bin against all other trial windows, including excluded trials and the next role. Staying in the same block alone cannot establish separation. Do not silently trim, skip or reassign trials. This module checks lengths and digests. It cannot verify timestamps, raw scale, boundaries or the origin of the supplied evidence.

## Use

```python
from tools.handwriting_track.prepare import VerifiedTrial, prepare

rows = (VerifiedTrial(**entry, session_index=i, **pins) for entry, i, pins in inventory)
out = prepare(rows, load_train)
```

Use empty `pins` for held roles. The isolated `load_train(h)` returns the observed trial hash and its `(frames, 192)` uint8 array. Resolve the observed hash from the stored identity. Never echo the request as evidence. No held loader is needed.

`out.roles` maps `train`, `val`, `cal`, `test` to ordered hashes. `out.session[h]` selects the row in `out.groups`, `out.mean` and `out.std`. Copy the float32 (10, 192) buffers into [XBody](../../experiments/2026-11-19-p15-08-e1-cross-body/e1.py#L219-L243) and pass session indices explicitly. Normalize once before augmentation.

Use population moments over training frames, with SD floored at 0.1. For each zero in `out.train_frames`, use the same pooled moments across all training frames, including between-session variation. This fixed fallback replaces the historical [pool plus validation](../../experiments/2026-11-19-p15-08-e1-cross-body/run.py#L148-L163) rule. No held features contribute.

Run generated checks with `.venv/Scripts/python.exe -I -B tools/handwriting_track/test_prepare.py` from the repository root.
