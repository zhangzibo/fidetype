"""Prospective offline adapter for pre-cut, samples-by-channel cue windows.

Import producer and frontier from this directory. Use split(inventory, samples)
to obtain the fit, calibration and test cues. Keep all windows in the same
physical units. Supply channels in frozen order. Use signal=None for a known
unavailable held-out window. A missing fit window invalidates the fit.
Call fit with the complete unlabeled inventory, fit windows and fit Trial rows.
Freeze its returned model. Call model.score("calibration", windows) and
model.score("test", windows) without labels. Seal both ledgers before joining
labels via frontier.frontier_report(fit_subjects=model.fit_subjects, ...).

Remaining P12-09 gate: verify EEGMMI licence, use and annotation mapping before
access. Independently review and commit the final run list, windows, exclusions,
producer, quality gates, versions and subject inventory before scoring. Check
the source roster and history independently. The CPU false-accept vs utility
frontier or quantitative explanation of failure is still pending. No reader,
run selection, data-dependent exclusion, threshold tuning or command execution.
"""
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256

import numpy as np

from fidetype.trust.intent import IntentPolicy, IntentSpec, IntentTrustConfig, IntentVocabulary
from frontier import Score, Trial, _index


@dataclass(frozen=True, order=True)
class Cue:
    subject: int
    trial: int  # also the unique hypothetical offer unit within this person
    run: int
    start: int  # sample offset within run


@dataclass(frozen=True)
class Window:
    cue: Cue
    channels: tuple[str, ...]
    signal: np.ndarray | None
    # Identity of the still-armed irreversible OFFER at decision time. None
    # for stale/cancelled/superseded offers. Never derive this from labels.
    pending: Cue | None
    final: bool
    quality: float | None


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _cue(c):
    _require(type(c) is Cue and all(type(i) is int and i >= 0 for i in
                                   (c.subject, c.trial, c.run, c.start)), "invalid cue identity")
    return c.subject, c.trial


def labeled_trial(cue, annotation):
    """For already selected unilateral imagery cues only. Keep T0 out of the roster."""
    subject, trial = _cue(cue)
    _require(type(annotation) is str and annotation in ("T1", "T2"), "expected T1 or T2")
    return Trial(subject, trial, annotation == "T2")


def split(inventory, samples):
    """Validate the frozen unlabeled roster and partition by the draft hash."""
    _require(type(samples) is int and samples >= 2, "invalid window size")
    cues = tuple(inventory)
    keys = {_cue(c) for c in cues}
    _require(len(keys) == len(cues), "duplicate trial")
    counts = Counter(c.subject for c in cues)
    _require(len(counts) >= 3 and len(set(counts.values())) == 1 and min(counts.values()) >= 2,
             "need three groups and equal opportunities")
    end = {}
    for c in sorted(cues, key=lambda c: c.start):
        k = c.subject, c.run
        _require(c.start >= end.get(k, 0), "overlapping windows")
        end[k] = c.start + samples
    people = sorted(counts, key=lambda i: (sha256(f"action-confirmation-v1/{i}".encode()).digest(), i))
    n = len(people) // 3
    by_person = {i: [] for i in people}
    for c in sorted(cues):
        by_person[c.subject].append(c)
    return tuple(tuple(c for i in group for c in by_person[i])
                 for group in (people[:n], people[n:2*n], people[2*n:]))


def _rows(cues, windows, channels):
    expected = {_cue(c): c for c in cues}
    seen = {}
    for w in windows:
        _require(type(w) is Window, "expected an unlabeled window")
        k = _cue(w.cue)
        _require(k not in seen and expected.get(k) == w.cue, "duplicate or unrelated window")
        _require(type(w.channels) is tuple and w.channels == channels, "channel identity changed")
        _require(type(w.final) is bool, "invalid final flag")
        if w.pending is not None:
            _cue(w.pending)
        if w.quality is not None:
            _require(type(w.quality) in (int, float) and 0 <= w.quality <= 1, "invalid quality")
        seen[k] = w
    _require(seen.keys() == expected.keys(), "missing window")
    return [seen[k] for k in expected]


def _features(w, samples):
    x = w.signal
    _require(type(x) is np.ndarray and x.dtype.kind in "fiu" and
             x.shape == (samples, len(w.channels)) and np.isfinite(x).all(), "invalid signal")
    # Within-window log(1 + variance), one value per channel. No pooling
    # across people or use of timing, run, quality, identity or label.
    with np.errstate(over="ignore", invalid="ignore"):
        f = np.log1p(np.var(x, axis=0, dtype=np.float64))
    _require(np.isfinite(f).all(), "nonfinite features")
    return f


@dataclass(frozen=True)
class Gates:
    threshold: float
    min_quality: float | None
    max_norm_entropy: float | None

    def policy(self):
        _require(self.threshold is not None, "missing pending threshold")
        for v in (self.threshold, self.min_quality, self.max_norm_entropy):
            if v is not None:
                _require(type(v) in (int, float) and 0 <= v <= 1, "invalid gate")
        vocab = IntentVocabulary((IntentSpec("no", "safe", "null"),
                                  IntentSpec("yes", "irreversible", "confirm"),
                                  IntentSpec("pending", "irreversible")))
        return IntentPolicy(IntentTrustConfig(
            vocab, thresholds={"safe": np.inf, "undoable": np.inf, "irreversible": self.threshold},
            min_signal_quality=self.min_quality, max_norm_entropy=self.max_norm_entropy))


@dataclass(frozen=True)
class Model:
    groups: tuple
    channels: tuple
    samples: int
    gates: Gates
    weight: tuple
    bias: float

    @property
    def fit_subjects(self):
        return tuple(dict.fromkeys(c.subject for c in self.groups[0]))

    def score(self, part, windows):
        _require(part in ("calibration", "test"), "expected held-out partition")
        cues = self.groups[1 if part == "calibration" else 2]
        policy = self.gates.policy()
        threshold = policy.config.threshold_of("irreversible")
        result = []
        for w in _rows(cues, windows, self.channels):
            eligible, p = False, None
            if w.signal is not None:
                z = float(np.dot(_features(w, self.samples), self.weight)) + self.bias
                _require(np.isfinite(z), "nonfinite logit")
                p = float(np.exp(-np.logaddexp(0., -z)))
                probs = np.array([1 - p, p, 0.])
                # Mirror IntentTrustLayer's confirmation branch. Null wins ties.
                eligible = (w.final and w.pending == w.cue and p > 0.5 and p >= threshold
                            and (self.gates.min_quality is None or w.quality is not None)
                            and policy.commit_blocked(probs, 1, True, w.quality) is None)
            result.append(Score(w.cue.subject, w.cue.trial, eligible, p))
        return tuple(result)


def fit(inventory, fit_windows, fit_trials, *, channels, samples, gates):
    """Equal-prior nearest-centroid softmax in fit-standardized feature space."""
    groups = split(inventory, samples)
    _require(type(channels) is tuple and channels and all(type(x) is str and x.strip() for x in channels)
             and len(set(channels)) == len(channels), "invalid channel order")
    _require(type(gates) is Gates, "expected fixed gates")
    gates.policy()
    labels = _index(fit_trials, Trial)
    _require(labels.keys() == {_cue(c) for c in groups[0]}, "fit label identity mismatch")
    classes = {}
    for row in labels.values():
        classes.setdefault(row.subject, set()).add(row.intended)
    _require(all(len(v) == 2 for v in classes.values()), "both classes required per fit subject")
    rows = _rows(groups[0], fit_windows, channels)
    x = np.stack([_features(w, samples) for w in rows])
    y = np.array([labels[_cue(w.cue)].intended for w in rows])
    center, scale = x.mean(axis=0), x.std(axis=0)
    scale[scale == 0] = 1
    z = (x - center) / scale
    a, b = z[~y].mean(axis=0), z[y].mean(axis=0)
    weight = (b - a) / scale
    bias = float((a @ a - b @ b) / 2 - center @ weight)
    _require(np.isfinite(weight).all() and np.isfinite(bias), "nonfinite fit")
    return Model(groups, channels, samples, gates, tuple(weight), bias)
