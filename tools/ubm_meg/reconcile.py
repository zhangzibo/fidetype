"""Private count diagnostic only. No file access, alignment, sizing or admission.

An independent custodian supplies an immutable SDK index and its release._digest,
then one Block per index entry in order. Bind the observed source names and
contents independently. Names and a pinned index cannot authenticate payloads.
Use simplify_cells=True MAT fields and unfiltered SDK sidecar rows. Sequence
and character vectors are needed only for their lengths. Never pass a decoder
dataset, which has already filtered out practice and nonclass keys.

An empty cell is observed zero. Missing cells, duplicate positions and malformed
records abort the entire diagnostic. Count differences describe observations,
not causes. A keyTrig is a log event, not proof of a matched MEG trigger.
"""
from collections import Counter
from dataclasses import dataclass
import math
import re

import numpy as np

from fidetype.data import preprocess as pp, spanishbcbl as sb
from . import release
from .study import check


@dataclass(frozen=True, repr=False)
class Block:
    log_name: str
    sidecar_name: str
    mat: dict
    sidecar: dict


def _sequence(x):
    check(type(x) in (list, tuple) or type(x) is np.ndarray and x.ndim == 1)
    return x


def _number(v):
    check(type(v) in (int, float) or isinstance(v, (np.integer, np.floating)))
    check(math.isfinite(v))
    return v


def _presses(cell):
    # SDK _records ignores unrecognised leaves. Validate even unpaired
    # records so malformed input cannot silently turn into an empty trial.
    if type(cell) in (list, tuple, np.ndarray):
        values = cell.ravel() if type(cell) is np.ndarray else cell
        return sum(_presses(v) for v in values)
    record, = sb._records(cell)
    for key in ("Keycode", "CookedKey"):
        value = _number(record[key])
        check(value == int(value))
    _number(record["Time"])
    return 1


def _triggers(cell):
    if type(cell) in (list, tuple):
        for value in cell:
            _number(value)
    elif type(cell) is np.ndarray:
        check(cell.dtype.kind in "iuf")
    else:
        _number(cell)
    ts = np.atleast_1d(np.asarray(cell, dtype=float)).ravel()
    check(np.isfinite(ts).all())
    return len(ts)


def _schedule(mat, counts):
    pr = mat["pr_trials"]
    # A MATLAB double scalar can carry the integer schedule count.
    n = _number(mat["ntrials"])
    check(n > 0 and n == int(n))
    size = int(n) + sb.N_TRAINING_TRIALS
    check(len(_sequence(mat["sequences_tr"])) == sb.N_TRAINING_TRIALS)
    check(all(len(_sequence(x)) == size for x in
              (mat["sequences"], pr["sequence"], pr["kp"], pr["keyTrig"])))
    expected = {}
    for i in range(size):
        p, t = _presses(pr["kp"][i]), _triggers(pr["keyTrig"][i])
        counts["presses"] += p
        counts["triggers"] += t
        counts["unpaired_presses"] += max(0, p - t)
        counts["unpaired_triggers"] += max(0, t - p)
        counts["zero_event_trials"] += p == t == 0
        counts["no_trigger_trials"] += t == 0 < p
        counts["no_press_trials"] += p == 0 < t
        counts["press_excess_trials"] += p > t > 0
        counts["trigger_excess_trials"] += t > p > 0
        # parse_log zips only the common prefix. build_segments drops
        # empty trials, retaining the original zero-based idx for the rest.
        if min(p, t):
            expected[i] = min(p, t)
    return size, expected


def _compare(row, block):
    c = Counter()
    size, expected = _schedule(block.mat, c)
    cached = {}
    practice = 0
    segments = block.sidecar["segments"]
    check(type(segments) is list)
    for seg in segments:
        i, flag = seg["trial_idx"], seg["is_training"]
        check(type(i) is int and 0 <= i < size and i not in cached and type(flag) is bool)
        vectors = [seg[k] for k in ("key_samples", "key_chars", "key_target_chars")]
        check(all(type(v) is list and len(v) == len(vectors[0]) > 0 for v in vectors))
        cached[i] = len(vectors[0])
        practice += flag
        c["practice_mismatches"] += flag != (i < sb.N_TRAINING_TRIALS)
        c["key_count_mismatches"] += i in expected and cached[i] != expected[i]
    indexed, nonpractice = row["n_segments"], row["n_test_trials"]
    check(type(indexed) is type(nonpractice) is int and 0 <= nonpractice <= indexed)
    c.update(blocks=1, scheduled=size, indexed=indexed, cached=len(cached), sdk_rows=len(expected),
             sdk_keys=sum(expected.values()), cached_keys=sum(cached.values()),
             schedule_exceeds_index_blocks=int(size > indexed), index_exceeds_schedule_blocks=int(size < indexed),
             index_count_mismatch_blocks=int(indexed != len(cached)),
             index_practice_mismatch_blocks=int(nonpractice != len(cached) - practice),
             sdk_count_mismatch_blocks=int(len(expected) != len(cached)),
             missing_cached_rows=len(expected.keys() - cached.keys()),
             unexpected_cached_rows=len(cached.keys() - expected.keys()),
             reordered_blocks=int(list(cached) != sorted(cached)))
    mismatch = expected != cached or bool(c["reordered_blocks"] or c["practice_mismatches"])
    unpaired = c["unpaired_presses"] + c["unpaired_triggers"] > 0
    c["row_mismatch_blocks"] = int(mismatch)
    c["unpaired_event_blocks"] = int(unpaired)
    c["gap_matching_sdk_blocks"] = int(size > indexed == len(cached) and not mismatch
                                       and not c["index_practice_mismatch_blocks"])
    c["gap_unpaired_blocks"] = int(size > indexed and unpaired)
    for key in ("zero_event_trials", "no_trigger_trials", "no_press_trials",
                "missing_cached_rows", "unexpected_cached_rows"):
        c["gap_" + key] = c[key] if size > indexed else 0
    return c


def reconcile(index, blocks, *, expected_index_sha256):
    """Aggregate across the ordered index. A gap means schedule exceeds index.
    Excess trials have both event types. Unpaired totals include one-sided
    trials too. Compare shared trial positions even across missing rows.
    """
    try:
        check(type(expected_index_sha256) is str and release._digest(index) == expected_index_sha256)
        rows = index["blocks"]
        check(type(index["schema"]) is int and index["schema"] == pp.SIDECAR_SCHEMA and len(rows) == 80)
        totals, subjects, people = Counter(), set(), set()
        previous = ""
        for row, b in zip(rows, blocks, strict=True):
            check(type(b) is Block and type(b.log_name) is type(b.sidecar_name) is str)
            side = b.sidecar
            check(all(side[k] == row[k] for k in ("subject", "participant", "session", "block")))
            sub, ses, blk = row["subject"], row["session"], row["block"]
            check(re.fullmatch(r"S[1-9][0-9]?", sub) and ses in ("ses1", "ses2") and blk in ("block1", "block2"))
            num = int(sub[1:])
            check(num <= 25 and num not in sb.EXCLUDED_SUBJECTS and row["participant"] == sb.participant_id(num))
            subjects.add(sub)
            people.add(row["participant"])
            stem = f"{sub}/{ses}_{blk}"
            check(stem > previous and row["npz"] == stem + ".npz" and b.sidecar_name == row["sidecar"] == stem + ".json")
            previous = stem
            check(type(side["schema"]) is int and side["schema"] == pp.SIDECAR_SCHEMA)
            check(b.log_name == side["source"]["log"] == side["qc"]["log_used"] == row["qc"]["log_used"]
                  and side["qc"]["log_reassigned"] is row["qc"]["log_reassigned"] is False
                  and re.fullmatch(r"MEG/logs/[^/\\]+", b.log_name)
                  and sb.parse_log_name(b.log_name) == (num, int(ses[-1]), int(blk[-1])))
            totals.update(_compare(row, b))
        check(len(subjects) == 23 and len(people) == 19)
        return dict(totals)
    except (LookupError, TypeError, ValueError, OverflowError, AttributeError, RecursionError):
        pass
    raise ValueError("ambiguous or malformed block evidence") from None
