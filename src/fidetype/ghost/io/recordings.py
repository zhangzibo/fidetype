"""Fit on local recordings and yield separate replay runs. Nothing is persisted.

BNCI 013-2015 is an internal benchmark only. All downstream outputs from
that dataset must carry the label "internal benchmark".
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
import hashlib
import math
from pathlib import Path
from typing import cast

import numpy as np

from fidetype.adapters.bigp3bci import find_runs, run_from_signals
from fidetype.adapters.edf import read_edf
from fidetype.ghost.contract import Detector
from fidetype.ghost.detectors import ErrPDetector, P300Detector
from fidetype.ghost.io.pipeline import epoch_for

_STUDY_A_SUBJECTS = 13
_P300_WINDOW = (0., 0.8)


@dataclass(frozen=True)
class Run:
    """Continuous EEG in microvolts. Zero-based marker positions and scoring labels."""

    data: np.ndarray = field(repr=False)
    fs: float
    channels: tuple[str, ...]
    indices: list[int] = field(repr=False)
    labels: list[bool] = field(repr=False)
    dropped: int


@dataclass(frozen=True)
class Fitted:
    """Counts refer to complete epochs used for fitting and calibration."""

    detector: Detector = field(repr=False)
    n_fit: int
    n_cal: int
    runs: Iterable[Run] = field(repr=False)


def _run(data, fs, channels, indices, labels, window, seen, valid=None) -> Run:
    """Check the split before using any samples. Mirror epoch_for's half-open bounds."""
    if (data.ndim != 2 or data.dtype.kind not in "iuf" or not data.shape[1] or data.shape[0] != len(channels)
            or not all(channels) or len(set(c.upper() for c in channels)) != len(channels)
            or not np.isfinite(data).all()):
        raise ValueError("invalid EEG layout or values")
    if (indices.ndim != 1 or not len(indices) or labels.shape != indices.shape
            or indices.dtype.kind not in "iu" or labels.dtype.kind != "b"
            or indices[0] < 0 or indices[-1] >= data.shape[1] or np.any(indices[1:] <= indices[:-1])):
        raise ValueError("invalid marker positions or labels")

    # A copy with a different filename or different labels still leaks EEG.
    digest = hashlib.sha256(np.ascontiguousarray(data, dtype=np.float64)).digest()
    if digest in seen:
        raise ValueError("duplicate EEG across recording splits or runs")
    seen.add(digest)
    start, stop = (math.ceil(t * fs - 1e-9) for t in window)
    keep = (indices >= -start) & (indices <= data.shape[1] - stop)
    if valid is not None:
        keep &= valid
    return Run(data, float(fs), channels, indices[keep].tolist(), labels[keep].tolist(),
               int((~keep).sum()))


def _integers(values):
    a = np.atleast_1d(values)
    if (a.ndim != 1 or a.dtype.kind not in "iuf" or not np.isfinite(a).all()
            or np.any(a < 0) or np.any(a > np.iinfo(np.int32).max) or np.any(a != np.floor(a))):
        raise ValueError("invalid event metadata")
    return a.astype(np.int64)


def _errp_runs(path, subject, session, detector, seen):
    """BNCI 013-2015, internal benchmark. MATLAB positions start at one."""
    from scipy.io import loadmat  # type: ignore[import-untyped]

    mat = loadmat(path, variable_names=["run"], squeeze_me=True, struct_as_record=False)
    if "run" not in mat or np.shape(mat["run"]) != (10,):
        raise ValueError("expected ten runs in each session")
    runs = []
    for raw in mat["run"]:
        h = raw.header
        if h.Subject != subject or h.Session != session or h.SampleRate != 512:
            raise ValueError("session or sampling metadata mismatch")
        names = tuple(h.Label)
        if names[-1:] == ("Status",):
            names = names[:-1]
        if (raw.eeg.ndim != 2 or len(names) != raw.eeg.shape[1]
                or not all(isinstance(n, str) and n.strip() for n in names)
                or len(names) != len({n.upper() for n in names})
                or not set(detector.channels).issubset(names)):
            raise ValueError("inconsistent EEG channels")
        # Retain only the picked channels and the two reference channels.
        data = raw.eeg.T[[names.index(c) for c in detector.channels]]
        codes = _integers(h.EVENT.TYP)
        positions = _integers(h.EVENT.POS)
        if codes.shape != positions.shape or np.any(positions < 1) or np.any(positions > data.shape[1]):
            raise ValueError("invalid event positions or metadata lengths")
        action = np.isin(codes, (5, 6, 9, 10))
        runs.append(_run(data, h.SampleRate, detector.channels, positions[action] - 1,
                         np.isin(codes[action], (6, 9)), detector.window, seen))
    return runs


def _epochs(detector, runs, marker):
    return [epoch_for(detector, r.data, r.fs, r.channels, 0., i, marker)
            for r in runs for i in r.indices]


def _errp(root: Path) -> Iterator[Fitted]:
    seen: set[bytes] = set()
    for subject in range(1, 7):
        detector = ErrPDetector()
        train, test = (root / f"Subject{subject:02d}_s{s}.mat" for s in (1, 2))
        if train.samefile(test):
            raise ValueError("training and replay files overlap")
        runs = _errp_runs(train, subject, 1, detector, seen)

        fit_y = [y for r in runs[:-1] for y in r.labels]
        cal_y = runs[-1].labels
        detector.fit(_epochs(detector, runs[:-1], "ai_action"), fit_y,
                     _epochs(detector, runs[-1:], "ai_action"), cal_y)
        del runs
        held = _errp_runs(test, subject, 2, detector, seen)
        # V1's writable channels: Sequence[str] is invariant. Replay only reads the tuple.
        yield Fitted(cast(Detector, detector), len(fit_y), len(cal_y), held)


def _p300_run(path, seen, channels=None) -> Run:
    # Read the EDF units before the speller adapter discards them.
    edf = read_edf(path)
    names, fs = edf["labels"], edf["sample_rate"]
    # EDF record durations round to two slightly different rates near 256 Hz.
    if (not math.isclose(fs, 256., abs_tol=0.001) or len(names) != len(set(names))
            or not np.isfinite(edf["signal"]).all()
            or any(unit != "uV" for name, unit in zip(names, edf["units"], strict=True)
                   if name.startswith("EEG_"))):
        raise ValueError("invalid Study A rate, channels, units or samples")
    for control in ("StimulusBegin", "StimulusType"):
        if not np.isin(edf["signal"][:, names.index(control)], (0, 1)).all():
            raise ValueError("invalid binary flash metadata")
    target = edf["signal"][:, names.index("CurrentTarget")]
    if np.any((target < 0) | (target > 72) | (target != np.floor(target))):
        raise ValueError("invalid Study A target index")
    raw = run_from_signals(edf["signal"], names, fs)
    montage = tuple(name.removeprefix("EEG_") for name in raw.channel_names)
    if channels is not None and montage != channels:
        raise ValueError("Study A montage changed between recordings")
    trial = raw.flash_trial
    valid = trial >= 0
    if np.any(trial < -1) or np.any(trial >= raw.n_trials):
        raise ValueError("invalid flash trial")
    targets = raw.trial_target[trial[valid]]
    if (np.any(targets < 0) or np.any(targets >= raw.flash_items.shape[1])
            or not np.array_equal(raw.flash_items[valid, targets], raw.flash_is_target[valid])):
        raise ValueError("inconsistent flash target metadata")
    return _run(raw.eeg.T, fs, montage, raw.flash_samples, raw.flash_is_target,
                _P300_WINDOW, seen, valid)


def _features(detector, run):
    """Compute training features one recording at a time to bound memory."""
    if not run.indices:
        raise ValueError("no complete training windows")
    epochs = np.stack([e.data for e in _epochs(detector, [run], "cue")])
    return detector.features(epochs)


def _study_files(root: Path):
    """Check all paths before fitting. find_runs also accepts a study directory directly."""
    groups = find_runs(root)
    if len(groups) != _STUDY_A_SUBJECTS:
        raise ValueError("expected all 13 Study A participants")
    paths = set()
    splits = []
    for subject in sorted(groups):
        train = sorted(groups[subject]["train"])
        test = sorted(groups[subject]["test"])
        if len(train) != 5 or len(test) != 5:
            raise ValueError("expected five Train and five Test files per participant")
        for path in train + test:
            resolved = path.resolve()
            if resolved in paths:
                raise ValueError("Study A recording paths overlap")
            paths.add(resolved)
            if path.parents[4].name != "StudyA":
                raise ValueError("expected the Study A directory")
        splits.append((train, test))
    return splits


def _p300(root: Path) -> Iterator[Fitted]:
    seen: set[bytes] = set()
    for train, test in _study_files(root):
        first = _p300_run(train[0], seen)
        detector = P300Detector(first.channels, first.fs, window=_P300_WINDOW)
        features, labels = [_features(detector, first)], first.labels.copy()
        for path in train[1:-1]:
            run = _p300_run(path, seen, detector.channels)
            features.append(_features(detector, run))
            labels.extend(run.labels)
        detector.fit_lda(np.concatenate(features), np.asarray(labels))
        cal = _p300_run(train[-1], seen, detector.channels)
        detector.calibrate(_features(detector, cal), np.asarray(cal.labels))
        held = [_p300_run(path, seen, detector.channels) for path in test]
        # P300 also exposes a tuple for the read-only use of v1 channels in replay.
        yield Fitted(cast(Detector, detector), len(labels), len(cal.labels), held)


def sessions(root: Path, dataset: str) -> Iterator[Fitted]:
    """Yield one fitted detector and its held-out runs per participant.

    Pass the dataset directory or its parent raw or data directory.
    Use "errp" for BNCI 013-2015 (internal benchmark) or "p300" for
    bigP3BCI Study A. Only the final training run supplies calibration.
    """
    if dataset not in ("errp", "p300"):
        raise ValueError("expected errp or p300")
    folder = "bnci-013-2015" if dataset == "errp" else "bigp3bci"
    root = next((p for p in (root / "raw" / folder, root / folder) if p.is_dir()), root)
    if dataset == "errp":
        try:
            yield from _errp(root)
        except (OSError, AttributeError, KeyError, TypeError):
            raise ValueError("BNCI internal benchmark: missing or malformed session") from None
        except ValueError as exc:
            raise ValueError("BNCI internal benchmark: " + str(exc)) from None
    else:
        yield from _p300(root)
