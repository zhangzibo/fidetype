"""Experiment-local onset features, training and aggregate scoring. No data discovery."""

from dataclasses import dataclass

import numpy as np

from fidetype.demo.live.keys import normalize
from fidetype.eval.metrics import edit_distance
from fidetype.live.onset import LinearOnsetDetector, fit_linear, match_onsets


class PeakFeatures:
    """Attach causal activity summaries to the frozen detector's own peaks."""

    def __init__(self, detector: LinearOnsetDetector):
        self.detector = detector
        self.width = 1 + 3 * detector.C
        self.reset()

    def reset(self):
        self.detector.reset()
        self.history = np.empty((0, self.detector.C))
        self.history_times = np.empty(0)
        self.previous_score = np.empty(0)
        self.previous_score_time = np.empty(0)

    def process(self, samples, times):
        det = self.detector
        steps, step_times = det.steps(samples, times)
        if not len(steps):
            return np.empty(0), np.empty((0, self.width))
        z = det.scaler.transform(steps)
        rows, drop = det.stack(z)
        scores = rows @ det.w + det.b
        score_times = step_times[drop:]
        peaks = np.asarray(det.picker.push(scores, score_times))

        # The first confirmation in a chunk can refer to the previous chunk's last step.
        history = np.concatenate((self.history, z))
        clock = np.concatenate((self.history_times, step_times))
        values = np.concatenate((self.previous_score, scores))
        value_times = np.concatenate((self.previous_score_time, score_times))
        features = np.empty((len(peaks), self.width))
        for i, (index, score_index) in enumerate(zip(np.searchsorted(clock, peaks),
                                                     np.searchsorted(value_times, peaks))):
            stop = index + 1
            window = history[max(0, stop - 100):stop]
            features[i] = np.r_[values[score_index], window[-10:].mean(0), window.mean(0), window.std(0)]
        self.history = history[-100:].copy()
        self.history_times = clock[-100:].copy()
        self.previous_score = values[-1:].copy()
        self.previous_score_time = value_times[-1:].copy()
        return peaks - det.delay + det.lag, features


@dataclass
class PeakRun:
    truth: np.ndarray
    peaks: np.ndarray
    features: np.ndarray


def train(runs: list[PeakRun]):
    """Fit on all candidates in the given fit runs. PeakFeatures emits ordered peaks."""
    labels = []
    for run in runs:
        matches = match_onsets(run.truth, run.peaks, 0.05)
        label = np.zeros(len(run.peaks), dtype=bool)
        for _, candidate in matches["pairs"]:
            label[candidate] = True
        labels.append(label)
    y = np.concatenate(labels)
    if not y.any() or y.all():
        raise ValueError("gate fit needs matched and unmatched training peaks")
    x = np.concatenate([run.features for run in runs])
    w, b = fit_linear(x, y, shrinkage=0.1)
    scores = x @ w + b
    if not np.isfinite(scores).all():
        raise ValueError("nonfinite gate fit")
    thresholds = np.quantile(scores, [0, .1, .2, .3, .4, .5, .6, .7, .8, .9, .95, .99])
    return w, b, thresholds


def select(runs: list[PeakRun], w, b, thresholds):
    scores = [run.features @ w + b for run in runs]
    def rank(threshold):
        matches = [match_onsets(run.truth, run.peaks[s >= threshold], 0.05)
                   for run, s in zip(runs, scores)]
        tp, fp, fn = (sum(m[k] for m in matches) for k in ("tp", "fp", "fn"))
        worst = min(m["tp"] / max(1, m["tp"] + m["fp"]) for m in matches)
        pooled = 2 * tp / max(1, 2 * tp + fp + fn)
        return worst >= .3, min(.3, worst), pooled, -threshold

    return float(max(thresholds, key=rank))


class GatedDetector:
    def __init__(self, detector, w, b, threshold):
        self.base = PeakFeatures(detector)
        self.w, self.b, self.threshold = w, b, threshold

    def reset(self):
        self.base.reset()

    def process(self, samples, times):
        peaks, features = self.base.process(samples, times)
        return peaks[features @ self.w + self.b >= self.threshold].tolist()


def segment_errors(references, hypotheses):
    """Count aligned reference bursts including those with no emitted hypothesis."""
    if len(references) != len(hypotheses) or not len(references):
        raise ValueError("one hypothesis slot per reference burst required")
    edits = chars = empty = 0
    rate_sum = 0.0
    for reference, hypothesis in zip(references, hypotheses):
        ref, hyp = normalize(reference), normalize(hypothesis or "")
        distance = edit_distance(ref, hyp)
        edits += distance
        chars += len(ref)
        empty += not hyp
        rate_sum += distance / max(1, len(ref))
    return dict(segments=len(references), empty=empty, edits=edits, chars=chars,
                mean_cer=rate_sum / len(references), corpus_cer=edits / chars if chars else None)
