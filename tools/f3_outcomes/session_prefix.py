"""P15-67 sections 4-6. Replay an ordered prefix of generated attempts.

The caller snapshots Attempt.result with session_report, authenticates the
evidence and rechecks the pin after replay. Keep those dicts fixed here.
This checks chronology and retention only. A pending slot proves neither
a cap nor permission to resume.
"""

import re
from sys import float_info

from .session_report import FIELDS


def _finite(value):
    return type(value) in (int, float) and -float_info.max <= value <= float_info.max


def _check(row, slot, attempt, source, priors):
    # Mirror controls.validate_attempts on every row, including unfinished retries.
    if type(row) is not dict or not FIELDS <= row.keys() or any(type(k) is not str for k in row):
        raise ValueError("missing attempt metadata")
    name = slot["dir"]
    expected = {k: slot[k] for k in ("stage", "arm", "sessions", "budget", "lr", "seed", "j", "steps")}
    expected.update(run=name if not attempt else f"{name}-a{attempt}", attempt=attempt,
                    init_seed=slot["seed"] + 1000 * attempt, label_deranged=slot["j"] is not None,
                    n_train=slot["budget"] * len(slot["sessions"]), blank_bias=9.6,
                    source_sha256=None if slot["arm"] == "R" else source, copy_head=slot["copy_head"])
    if (any(type(row[k]) is not type(v) or row[k] != v for k, v in expected.items())
            or any(type(s) is not str for s in row["sessions"])):
        raise ValueError("unmatched attempt or schedule")

    cer = row["test_cer_final"]
    if not _finite(cer) or cer < 0:
        raise ValueError("invalid final CER")
    applies = slot["j"] is None and cer <= 0.70
    if row.keys() != (FIELDS | {"c1_shuffled_cer"} if applies else FIELDS):
        raise ValueError("unexpected or missing attempt fields")
    if applies and (not _finite(row["c1_shuffled_cer"]) or row["c1_shuffled_cer"] < 0):
        raise ValueError("invalid shuffled CER")

    prior, loss = row["prior_loss"], row["final_train_loss"]
    if not _finite(prior) or prior < 0 or (loss is not None and not _finite(loss)):
        raise ValueError("invalid training evidence")
    key = slot["budget"], slot["seed"], slot["j"]
    if priors.setdefault(key, prior) != prior:
        raise ValueError("different priors on matched assignments")
    if row["trained"] is not (loss is not None and loss <= prior + 1):
        raise ValueError("inconsistent training flag")


def prefix(rows, *, controls, source_sha256):
    """Return completed slot -> original retained dict, and the next required attempt."""
    if (type(rows) is not tuple or type(source_sha256) is not str
            or not re.fullmatch("[0-9a-f]{64}", source_sha256)):
        raise ValueError("expected ordered snapshot and source digest")
    retained, cer, priors = {}, {}, {}
    i = 0
    for slot in controls.required_slots(cer):
        first = i
        for attempt in range(3):
            if i == len(rows):
                pending = {k: slot[k] for k in ("arm", "budget", "seed", "j")}
                return retained, dict(pending, attempt=attempt)
            row = rows[i]
            _check(row, slot, attempt, source_sha256, priors)
            i += 1
            if row["trained"]:
                break
        chosen = row if row["trained"] else rows[first]
        retained[slot["dir"]] = chosen
        cer[slot["dir"]] = chosen["test_cer_final"]
    if i != len(rows):
        raise ValueError("unexpected extra attempts")
    return retained, None
