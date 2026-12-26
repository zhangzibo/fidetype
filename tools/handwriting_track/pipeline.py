"""P14-12 draft, one in-memory attempt. No reader, launcher, retries or fit permission.

Caller owns registration, approvals, queue admission, cumulative resource limits,
and independent authentication of E1, corpus, sources and releases per fit/cuts.
Keep only the current role available. Never derive pins from the payload loader.
"""
from collections import Counter
from dataclasses import replace
from hashlib import sha256
import json
import math
import re

import numpy as np
from fidetype.adapters.willett_handwriting import ascii_to_text
from fidetype.benchmark import tracks
from fidetype.benchmark.registry import normalize
from fidetype.eval.metrics import edit_distance

from . import cuts, fit, replay, word_guard, word_lm


def _labelled(session, cut, row, payload):
    name, index, raw, intended = payload
    if (type(name) is not str or name != session.name or type(index) is not int
            or index != cut.index or type(intended) is not str):
        raise ValueError("wrong source identity")
    local = f"{name}|{index}"
    text = ascii_to_text(intended)
    if (tracks.id_hash("willett-hw", local) != row.h or not text.strip()
            or not set(text).issubset(word_lm.VOCAB[1:])
            or tracks.fingerprint("willett-hw", local, f"{text}|{row.frames}") != row.fp):
        raise ValueError("target or duration mismatch")
    if type(raw) is not np.ndarray or raw.dtype != np.uint8 or raw.shape != (row.frames, 192):
        raise ValueError("invalid writing matrix")
    data = raw.tobytes()
    if sha256(data).hexdigest() != row.sha256:
        raise ValueError("writing digest mismatch")
    return np.frombuffer(data, np.uint8).reshape(raw.shape), text


def _diagnostics(rows, labelled, decode):
    stats = Counter()
    for row in rows:
        _, lp, text = labelled(row.h)
        ref = normalize(text, replay._TRACK.normalizer)
        choices = decode(lp.astype(np.float64))
        stats.update(n=1, chars=len(ref))
        for key, guess in (("greedy", word_lm.greedy(lp)), ("word", choices[0][0] if choices else "")):
            hyp = normalize(guess, replay._TRACK.normalizer)
            stats[key + "_exact"] += int(hyp == ref)
            stats[key + "_edits"] += edit_distance(ref, hyp)
    return dict(stats, greedy_cer=stats["greedy_edits"] / stats["chars"],
                word_cer=stats["word_edits"] / stats["chars"])


def _guard(report):
    status = replay._status(report)
    infinite = bool(report.threshold == math.inf)
    if infinite and status != "vacuous":
        raise ValueError("unexpected infinite threshold")
    return dict(status=status, cause=report.cause, split=list(report.split),
                feasible=report.feasible, threshold=None if infinite else float(report.threshold),
                threshold_infinite=infinite, ltt_commits=report.ltt_commits, ltt_wrong=report.ltt_wrong,
                controls={c.name: dict(n=c.n, n_commit=c.n_commit, allowed=c.allowed, passed=c.passed)
                          for c in report.controls})


def pipeline(sessions, manifest, words, *, run, pins, load, load_truth, proceed):
    """Return aggregates only. Supply frozen parser counts and the authenticated E1 module.

    pins(role) releases that role's independent hash -> uint8 SHA256 map.
    load(role, hash) follows fit's (name, index, counts, intended) contract for
    train/val/cal. Test returns only (observed hash, counts). Only replay may
    call load_truth() after sealing. proceed(stage, step_or_None) must return
    True at train, val, cal, test, truth and finish. SDK calibration and
    bootstrap are synchronous. The caller must budget for each entire call.
    """
    def check(stage):
        if proceed(stage, None) is not True:
            raise InterruptedError("pipeline stopped")

    def checked(stage, fn, *args, **kwargs):
        check(stage)
        result = fn(*args, **kwargs)
        check(stage)
        return result

    if type(words) is not dict or len(words) != word_guard._WORD_COUNT:
        raise ValueError("unexpected retained vocabulary size")
    if not all(map(callable, (pins, load, load_truth, proceed))):
        raise ValueError("missing pipeline callback")
    words = words.copy()
    decode = checked("train", word_lm.decoder, words)
    train = checked("train", pins, "train")
    rows = cuts.verify(sessions, manifest, train)
    by_hash = {c.trial.h: c for c in manifest}
    infer = checked("train", fit.fit, sessions, manifest, train,
                    lambda h: checked("train", load, "train", h),
                    run=run, proceed=lambda step: proceed("train", step))

    if not callable(infer):
        raise ValueError("missing frozen decoder")

    def release(role, size):
        held = tuple(r for r in rows if r.s == role)
        digests = checked(role, pins, role)
        if (len(held) != size or type(digests) is not dict or digests.keys() != {r.h for r in held}
                or any(type(h) is not str or type(d) is not str or not re.fullmatch("[0-9a-f]{64}", d)
                       for h, d in digests.items())):
            raise ValueError("incomplete or invalid role pins")
        return tuple(replace(r, sha256=digests[r.h]) for r in held)

    def labelled_phase(role, size, consume, decoder):
        held = release(role, size)
        pending = iter(held)

        def labelled(h):
            row = next(pending, None)
            if row is None or row.h != h:
                raise ValueError("unexpected role request")
            raw, text = _labelled(sessions[row.session_index], by_hash[h], row,
                                  checked(row.s, load, row.s, h))
            lp = word_guard._frames(checked(row.s, infer, raw, row.session_index))
            if len(lp) != row.frames:
                raise ValueError("wrong frame count")
            return h, lp, text

        result = checked(role, consume, held, labelled, decoder)
        if next(pending, None) is not None:
            raise ValueError("incomplete role")
        return result

    diagnostics = labelled_phase("val", 62, _diagnostics, decode)
    frozen = labelled_phase("cal", 124, word_guard.freeze, words)
    guard = _guard(frozen[0])
    if not callable(frozen[1]):
        raise ValueError("missing frozen readout")

    def release_truth():
        check("test")  # Replay has now sealed the final guard readout.
        return checked("truth", load_truth)

    test = release("test", 254)
    result = replay.replay(test, lambda h: checked("test", load, "test", h),
                           lambda x, k: checked("test", infer, x, k), frozen, release_truth)
    out = dict(validation=diagnostics, guard=guard, replay=result)
    json.dumps(out, allow_nan=False)
    check("finish")
    return out
