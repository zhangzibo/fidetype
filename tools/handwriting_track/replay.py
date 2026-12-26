"""Locked P14-12 replay. No file loader, fitting, registration or execution approval.

Upstream must verify permissions, original MAT and corpus pins, all SDK identities,
and an independent writing-only manifest including boundaries against every delay
and excluded trial. At test release only, take the ordered test rows from cuts.verify
and replace their empty sha256 fields with independently verified C-order uint8
digests. Neither split metadata nor cut digests prove timing.
Freeze training-only statistics, model, vocabulary and the matching word_guard.freeze
pair before release. The caller owns their provenance and isolation from truth.
"""

from collections import Counter
from dataclasses import replace
from hashlib import sha256
import json
import math
import re

import numpy as np
from fidetype.benchmark import scorecard, scoring, tracks
from fidetype.benchmark.registry import normalize
from fidetype.eval.metrics import edit_distance
from fidetype.trust import ControlResult

from . import prepare, word_guard


_TRACK = scorecard.scoring_track("willett-hw")
_CONDITIONS = ("real", "shuffled", "zeros")
# Historical P6-02 truth file bytes pinned in the 2026-12-16 word-LM plan.
_TRUTH = "4053c5930a80ba27ad6ad49395cc78255844d29b233ad470ed020f05d709e01c"


def _roster(rows):
    entries = prepare._entries()
    groups = tuple(dict.fromkeys(e["g"] for e in entries))
    test = [e for e in entries if e["s"] == "test"]
    if type(rows) is not tuple or len(rows) != 254 or len(test) != 254:
        raise ValueError("expected the complete test roster")
    for row, e in zip(rows, test):
        if (type(row) is not prepare.VerifiedTrial or type(row.session_index) is not int
                or row.session_index != groups.index(e["g"])
                or any(type(getattr(row, k)) is not str or getattr(row, k) != e[k]
                       for k in ("u", "h", "s", "g", "fp"))
                or type(row.n_write) is not int or type(row.frames) is not int
                or not 0 < row.n_write == row.frames or type(row.sha256) is not str
                or not re.fullmatch("[0-9a-f]{64}", row.sha256)):
            raise ValueError("invalid test identity, order or writing pin")
    return tuple(replace(row) for row in rows)


def _variants(row, load_cut):
    observed, x = load_cut(row.h)
    if (type(observed) is not str or observed != row.h or type(x) is not np.ndarray
            or x.dtype != np.uint8 or x.shape != (row.frames, 192)):
        raise ValueError("unexpected test cut")
    data = x.tobytes(order="C")
    if sha256(data).hexdigest() != row.sha256:
        raise ValueError("test cut digest mismatch")
    raw = np.frombuffer(data, np.uint8).reshape(row.frames, 192)
    seed = int(sha256(row.h.encode()).hexdigest()[:8], 16)
    order = np.random.default_rng(seed).permutation(row.frames)
    return raw.copy(), raw[order], np.zeros_like(raw)


def _status(report):
    if type(report) is not word_guard.Report or type(report.feasible) is not bool:
        raise ValueError("expected frozen word guard")
    usable = report.feasible and math.isfinite(report.threshold)
    status = "refused" if report.cause == "commit" else ("feasible" if usable else "vacuous")
    controls = report.controls
    if (report.status != status or report.cause not in (None, "commit")
            or not (0 <= report.threshold <= 1 or report.threshold == math.inf)
            or report.split != (31, 47, 46) or not 0 <= report.ltt_wrong <= report.ltt_commits <= 46
            or type(controls) is not tuple or any(type(c) is not ControlResult for c in controls)
            or tuple(c.name for c in controls) != ("uniform", "shuffled")
            or any(c.n != 300 or c.allowed != 15 or not 0 <= c.n_commit <= 300 for c in controls)
            or any(not c.passed for c in controls) != (status == "refused")):
        raise ValueError("inconsistent guard report")
    return status


def _decision(value, status):
    if (type(value) is not word_guard.Readout or type(value.greedy) is not str
            or type(value.top) is not str):
        raise ValueError("missing decoder evidence")
    action, text = value.action, value.committed
    if status == "refused":
        valid = action is None and text is None
    elif action == "commit":
        valid = status == "feasible" and type(text) is str and text.strip()
    else:
        valid = action in ("offer", "withhold") and text is None
    if not valid or (action is not None and type(action) is not str):
        raise ValueError("inconsistent guard action")
    return replace(value)  # Keep our own frozen snapshot before the next callback.


def _references(rows, data):
    if type(data) is not bytes or sha256(data).hexdigest() != _TRUTH:
        raise ValueError("truth digest mismatch")
    header, *lines = data.decode("utf-8").splitlines()
    meta = json.loads(header)
    if (meta.get("schema") != scorecard.TRUTH_SCHEMA or meta.get("track") != _TRACK.slug
            or len(lines) != len(rows)):
        raise ValueError("unexpected truth inventory")
    refs = []
    for row, line in zip(rows, lines):
        r = json.loads(line)
        text = r["text"]
        if (r["unit"] != row.h or tracks.id_hash(_TRACK.slug, r["id"]) != row.h
                or tracks.group_hash(_TRACK.slug, r["group"]) != row.g
                or tracks.fingerprint(_TRACK.slug, r["id"], r["payload"]) != row.fp
                or type(text) is not str or not text.strip() or r["payload"] != f"{text}|{row.frames}"):
            raise ValueError("truth does not match writing trial")
        refs.append(normalize(text, _TRACK.normalizer))
    return refs


def _score(rows, refs, outputs, refused):
    c = Counter()
    scores = []
    for row, ref, out in zip(rows, refs, outputs, strict=True):
        greedy = normalize(out.greedy, _TRACK.normalizer)
        top = normalize(out.top, _TRACK.normalizer)
        edits = edit_distance(ref, top)
        commit = out.action == "commit"
        wrong = commit and normalize(out.committed, _TRACK.normalizer) != ref
        c.update(chars=len(ref), edits=edits, greedy_edits=edit_distance(ref, greedy),
                 exact=int(top == ref), greedy_exact=int(greedy == ref),
                 gains=int(greedy != ref == top), losses=int(greedy == ref != top), wrong=int(wrong))
        if not refused:
            c[out.action] += 1
        # The SDK controls consume corrected top edits and actual commit flags.
        scores.append(scoring.TrialScore(
            id=row.h, truth=ref, top1=top, action="abstain" if out.action == "withhold" else out.action,
            edits_c=edits, n_c=len(ref), edits_w=None, n_w=None, committed=commit,
            wrong_commit=wrong, silent_error=None, time_s=None, words=None, clusters={"group": row.g}))
    n = len(rows)
    stats = dict(c, n=n, greedy_cer=c["greedy_edits"] / c["chars"], cer=c["edits"] / c["chars"],
                 greedy_accuracy=c["greedy_exact"] / n, accuracy=c["exact"] / n,
                 coverage=None if refused else c["commit"] / n,
                 wrong_rate=None if refused else c["wrong"] / n,
                 error_among_commits=c["wrong"] / c["commit"] if c["commit"] else None)
    for key in ("commit", "offer", "withhold", "wrong"):
        stats[key] = None if refused else c[key]
    return stats, scores


def replay(rows, load_cut, infer, frozen, load_truth):
    """Return aggregates only. All callbacks are in memory and run synchronously.

    load_cut(hash) returns observed hash and raw writing rows. infer(raw, session_index)
    normalizes once inside the frozen decoder and returns one float32 E1 log-probability
    row per bin. load_truth() releases the original SDK JSONL bytes only after sealing.
    """
    rows = _roster(rows)
    report, read = frozen
    status = _status(report)
    if not all(map(callable, (load_cut, infer, read, load_truth))):
        raise ValueError("missing replay callback")

    def decide(raw, row):
        lp = word_guard._frames(infer(raw, row.session_index))
        if len(lp) != row.frames:
            raise ValueError("missing writing frames")
        return _decision(read(lp), status)

    sealed = tuple(tuple(decide(x, row) for x in _variants(row, load_cut))
                   for row in rows)
    conditions = tuple(zip(*sealed, strict=True))
    if len(conditions) != len(_CONDITIONS):
        raise ValueError("missing replay condition")
    refs = _references(rows, load_truth())
    stats, scores = {}, {}
    for name, outputs in zip(_CONDITIONS, conditions, strict=True):
        stats[name], scores[name] = _score(rows, refs, outputs, status == "refused")
    real = scores.pop("real")
    controls = scoring.control_block(real, scores, _TRACK.ci_unit, B=2000, seed=0)
    if status == "refused":
        controls["null_commit"] = {"status": "unavailable", "commit_rate_zeros": None}
        controls["passed"] = False
    return dict(status=status, conditions=stats, controls=controls)
