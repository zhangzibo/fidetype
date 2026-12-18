"""KT-sEMG v0.2 inference on one continuous raw recording, without markers.

Call check_split with independently verified run roles before benchmark use.
P4-10 tuned on run21 (cal), not on the six test runs. Do not use its oracle
arm, key markers, key-count chunks or fitted guard here. A card or a declared
roster alone cannot authenticate an asset. Check actual fit and tuning records.

Call decode separately for each run and signal control. Segment assignment,
reference keys, measured durations and scoring belong downstream. No label,
timestamp file, trial boundary or requested number of keys enters inference.
"""
from collections import deque
import math

import numpy as np

from fidetype.adapters import kt_semg as kt
from fidetype.live.model import KeyWindowModel
from fidetype.live.onset import EnvelopeDetector, LinearOnsetDetector


def _raw_training(model):
    # Legacy cards can omit the preset. Verify those assets independently.
    training = model.card.get("training", {})
    if not isinstance(training, dict) or training.get("signal_preset", "raw") != "raw":
        raise ValueError("KT inference requires raw EMG")
    return training


def check_split(model, *, train, cal, test, detector_fit, detector_tune):
    """Check KT v0.2 run IDs against the live LDA card and detector provenance.

    Supply the track's start-time ordered partitions, not a split inferred
    from file names. An envelope detector may have an empty fit roster.
    """
    def roster(names, *, allow_empty=False):
        if (not isinstance(names, (list, tuple)) or (not names and not allow_empty)
                or not all(isinstance(x, str) and x for x in names)
                or len(set(names)) != len(names)):
            raise ValueError("missing or duplicate run IDs")
        return set(names)

    tr, ca, te = map(roster, (train, cal, test))
    # Cross-check the supplied split against the fixed KT v0.2 roster.
    if (tr != {f"run{i}" for i in range(1, 21)}
            or ca != {"run21", "run22", "run23"}
            or te != {f"run{i}" for i in range(24, 30)}):
        raise ValueError("unexpected KT track partitions")
    training = _raw_training(model)
    fits = roster(training.get("model_runs")) | roster(detector_fit, allow_empty=True)
    if not fits <= tr or not roster(detector_tune) <= (tr | ca):
        raise ValueError("fit or tuning outside allowed split")


def decode(emg, model: KeyWindowModel, detector: LinearOnsetDetector | EnvelopeDetector,
           *, chunk_samples=2000):
    """Return (estimated onset seconds, natural log probabilities) from sample zero.

    Input is (samples, 32) raw KT EMG at 2 kHz. Output shapes are (K,) and
    (K, 32) in kt.KEY_VOCAB order with no blank. Times are estimated key
    positions, not availability times. A detected peak can be retrospective.
    Wait for both the detector and the complete model window. Never pad an
    incomplete window, flush a fabricated peak or force a minimum count.
    """
    _raw_training(model)
    x = np.asarray(emg)
    fs = kt.SAMPLE_RATE_HZ
    if x.ndim != 2 or x.shape[1] != kt.N_CHANNELS or x.dtype.kind not in "iuf":
        raise ValueError("expected real KT samples by channel")
    if type(chunk_samples) is not int or chunk_samples <= 0:
        raise ValueError("chunk_samples must be a positive integer")
    if (model.sample_rate != fs or model.channels != kt.N_CHANNELS
            or detector.fe.fs != fs or detector.fe.C != kt.N_CHANNELS
            or tuple(model.vocab) != kt.KEY_VOCAB
            or tuple(model.card.get("vocab", kt.KEY_VOCAB)) != kt.KEY_VOCAB):
        raise ValueError("incompatible KT model or detector")
    if (not math.isfinite(model.pre_s) or not math.isfinite(model.post_s)
            or min(model.pre_s, model.post_s) < 0 or model.n_sub < 1):
        raise ValueError("invalid model window")
    pre, post = round(model.pre_s * fs), round(model.post_s * fs)
    if pre + post < 2 * model.n_sub:
        raise ValueError("log-RMS needs two samples per subwindow")

    detector.reset()
    scaler = model.new_scaler()
    pending = deque()
    times, rows = [], []
    previous = -math.inf
    for start in range(0, len(x), chunk_samples):
        stop = min(start + chunk_samples, len(x))
        samples = x[start:stop]
        if not np.isfinite(samples).all():
            raise ValueError("nonfinite signal")
        clock = np.arange(start, stop, dtype=np.float64) / fs
        for value in detector.process(samples, clock):
            onset = float(value)
            if not math.isfinite(onset) or onset <= previous:
                raise ValueError("invalid or unordered detection")
            previous = onset
            if onset < model.pre_s:
                continue
            # Match LiveDecoder._frame's first sample at or after the estimate.
            # Compare on the source clock to avoid ceil rounding at exact ticks.
            center = round(onset * fs)
            if center / fs < onset:
                center += 1
            pending.append((center, onset))

        # Compare sample indices, including the exact tick at the post delay.
        while pending and pending[0][0] + post < stop:
            center, onset = pending.popleft()
            window = x[:stop][center - pre:center + post]
            if len(window) != pre + post:
                raise ValueError("incomplete feature window")
            features = model.features(window, [pre / fs])
            lp = model.log_proba(scaler.update_transform(features))
            if (lp.shape != (1, len(kt.KEY_VOCAB)) or not np.isfinite(lp).all()
                    or not np.isclose(np.exp(lp).sum(), 1.0)):
                raise ValueError("invalid LDA posterior")
            times.append(onset)
            rows.append(lp[0])
    return np.asarray(times, dtype=float), np.asarray(rows, dtype=float).reshape(-1, len(kt.KEY_VOCAB))
