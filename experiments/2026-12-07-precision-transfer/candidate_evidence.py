"""Create one selector's text-free candidate records from arm-scoped in-memory lookups."""

import json
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from fidetype.eval.metrics import edit_distance
from fidetype.pretrained.lmreadout import greedy_tokens

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fit_counterbalanced import visible
from produce_counterbalanced import digest, keys, require


def checkpoint_counts(log_probs, frames, reference):
    """Use the historical trainer's valid-frame slice, blank ID and phone denominator."""
    matrix = np.asarray(log_probs)
    require(matrix.ndim == 2 and matrix.shape[1] == 41 and matrix.dtype.kind == "f",
            "expected T12 frame log probabilities")
    require(isinstance(frames, (int, np.integer)) and not isinstance(frames, bool)
            and 0 <= frames <= len(matrix), "invalid output frame count")
    reference = np.asarray(reference)
    require(reference.ndim == 1 and (not reference.size or reference.dtype.kind in "iu")
            and np.all((reference > 0) & (reference < 41)), "invalid reference phone IDs")
    valid = matrix[:frames]
    require(not np.isnan(valid).any() and not np.isposinf(valid).any()
            and np.isfinite(valid).any(axis=1).all(), "invalid frame log probabilities")
    decoded = greedy_tokens(valid, blank=0)
    return dict(edits=edit_distance(reference.tolist(), decoded), phones=len(reference))


def sentence_exact(texts, reference):
    """Compare the first word-route hypothesis verbatim, using empty text for empty n-best."""
    require(isinstance(texts, (list, tuple)) and all(isinstance(text, str) for text in texts)
            and isinstance(reference, str), "expected ordered sentence hypotheses and a reference")
    return dict(exact=(texts[0] if texts else "") == reference)


def write_arm(packet, candidates, lookup, destination):
    """Read only (kind, visible item, candidate) requests. Publish a fresh evidence directory."""
    ids = visible(packet)
    keys(candidates, ("checkpoint", "artifact"))
    jobs = []
    for kind, entries in candidates.items():
        require(isinstance(entries, (list, tuple)) and all(digest(c) for c in entries),
                "invalid candidate roster")
        jobs.extend((kind, c) for c in entries)
    require(jobs and len({c for _, c in jobs}) == len(jobs), "empty or conflicting candidate roster")
    destination = Path(destination)
    try:
        return _write_staged(ids, jobs, lookup, destination)
    except OSError:
        # Leave the handler before raising so private paths are absent from the exception chain.
        pass
    raise OSError("Candidate evidence filesystem operation failed.")


def _write_staged(ids, jobs, lookup, destination):
    require(not os.path.lexists(destination), "evidence destination already exists")
    with TemporaryDirectory(dir=destination.parent) as temp:
        staged = Path(temp) / "evidence"
        staged.mkdir(mode=0o700)
        for item in ids:
            folder = staged / item
            folder.mkdir(mode=0o700)
            for kind, candidate in jobs:
                try:
                    record = lookup(kind, item, candidate)
                    fields = ("log_probs", "frames", "reference") if kind == "checkpoint" else ("texts", "reference")
                    keys(record, ("item", "candidate", *fields))
                    require(record["item"] == item and record["candidate"] == candidate, "lookup mismatch")
                    if kind == "checkpoint":
                        counts = checkpoint_counts(record["log_probs"], record["frames"], record["reference"])
                    else:
                        counts = sentence_exact(record["texts"], record["reference"])
                except Exception:
                    # Reader errors can include an input path, private text or an opaque ID.
                    raise ValueError("Candidate evidence unavailable or invalid.") from None
                with (folder / (candidate + ".json")).open("x", encoding="utf-8") as stream:
                    json.dump(dict(item=item, candidate=candidate, **counts), stream, separators=(",", ":"))
        staged.rename(destination)
