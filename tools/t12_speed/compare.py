"""Private, single-candidate T12 v2 checkpoint replay on train-only selection.

Supply independently authenticated end-of-epoch checkpoints for one fit,
in order through the first v2 stop. The candidate pin identifies the fit
including configuration, training inputs and session mapping. Each checkpoint
pin covers the epoch-specific snapshot. schedule_sha256 covers compact ASCII
JSON ["t12-per-v1", source_sha256, expected_sha256, checkpoints] with each
checkpoint an array in field order. expected_sha256 is the selection label pin.

The caller verifies model provenance, eval mode, row order and the predictor's
observed identities. Returned identities check agreement only. No fitting,
authorization, cross-candidate choice or use of official calibration here.
"""
import re
from typing import NamedTuple

import numpy as np
from fidetype.adapters.ctc_logits import detect_input_kind
from fidetype.eval.metrics import edit_distance
from fidetype.pretrained.lmreadout import greedy_tokens

from . import labels


class Checkpoint(NamedTuple):
    candidate_sha256: str
    epoch: int
    checkpoint_sha256: str

    def __repr__(self):
        return "<private T12 checkpoint>"


def _pin(value):
    return type(value) is str and re.fullmatch("[0-9a-f]{64}", value) is not None


def _valid(key):
    return (type(key) is Checkpoint and type(key.epoch) is int
            and _pin(key.candidate_sha256) and _pin(key.checkpoint_sha256))


def _edits(key, number, batch, predict):
    # v2 collate(train=False). Never pass labels or references to the model.
    bins = batch[-1].bins
    x = np.zeros((len(batch), bins, 512), dtype=np.float32)
    sessions = np.array([r.session_index for r in batch], dtype=np.int64)
    for i, row in enumerate(batch):
        x[i, :row.bins] = row.x
    try:
        result = predict(key, number, x, sessions)
    except Exception:
        result = None
    if type(result) is not tuple or len(result) != 3:
        raise ValueError("missing validation prediction")
    observed, index, lp = result
    if not _valid(observed) or observed != key or type(index) is not int or index != number:
        raise ValueError("checkpoint or batch mismatch")
    if (type(lp) is not np.ndarray or lp.dtype != np.float32
            or lp.shape != (len(batch), (bins - 32) // 4 + 1, 41)
            or not np.isfinite(lp).all() or detect_input_kind(lp) != "log_probs"):
        raise ValueError("invalid validation log probabilities")
    return sum(edit_distance(row.phones, greedy_tokens(scores[:(row.bins - 32) // 4 + 1]))
               for row, scores in zip(batch, lp, strict=True))


def select(checkpoints, *, schedule_sha256, predict, inventory, source_sha256,
           evidence, expected_sha256, cmu_bytes, read, read_label):
    """Return (private winning Checkpoint, aggregate PER report).

    predict(key, zero_based_batch, padded_float32, session_indices) returns
    (observed_key, observed_batch, float32 log_softmax[B, frames, 41]).
    All selection inputs follow labels.iter_labeled. Exhaust them before
    prediction, retaining only eligible rows for this phoneme comparison.
    """
    if (type(checkpoints) is not tuple or not 21 <= len(checkpoints) <= 120
            or not all(map(_pin, (source_sha256, expected_sha256, schedule_sha256)))
            or any(not _valid(k) or k.epoch != i or k.candidate_sha256 != checkpoints[0].candidate_sha256
                   for i, k in enumerate(checkpoints, 1))
            or len({k.checkpoint_sha256 for k in checkpoints}) != len(checkpoints)
            or labels._digest(["t12-per-v1", source_sha256, expected_sha256, checkpoints]) != schedule_sha256):
        raise ValueError("invalid checkpoint schedule")

    rows = labels.iter_labeled("selection", inventory, source_sha256=source_sha256,
                               evidence=evidence, expected_sha256=expected_sha256,
                               cmu_bytes=cmu_bytes, read=read, read_label=read_label)
    items = []
    excluded = dict(unknown=0, empty=0, short=0)
    for row in rows:
        if row.exclusion is None:
            items.append(row)
        else:
            excluded[row.exclusion] += 1
    if len(items) + sum(excluded.values()) != 480 or not items:
        raise ValueError("incomplete or empty selection")
    # v2 evaluate uses batches of 32. All 480 rows fit in a single
    # 20-batch sorting chunk. Stable sorting preserves file order on ties.
    items.sort(key=lambda r: r.bins)
    total = sum(len(r.phones) for r in items)
    best = None
    stale = 0
    for key in checkpoints:
        if stale == 20:
            raise ValueError("checkpoint after early stop")
        edits = sum(_edits(key, i // 32, items[i:i + 32], predict)
                    for i in range(0, len(items), 32))
        if best is None or edits < best:  # same pooled denominator every epoch
            winner, best, stale = key, edits, 0
        else:
            stale += 1
    if stale < 20 and len(checkpoints) < 120:
        raise ValueError("incomplete checkpoint sequence")
    return winner, dict(epochs=len(checkpoints), best_epoch=winner.epoch, early_stopped=stale == 20,
                        eligible=len(items), excluded=excluded, phones=total, edits=best, per=best / total)
