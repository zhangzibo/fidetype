"""Offline confirmation audit. Only aggregate statistics leave this function."""
from dataclasses import dataclass
from math import inf, isfinite
from statistics import mean

from fidetype.trust.conformal import conformal_quantile


ALPHAS = (0.005, 0.01, 0.025, 0.05, 0.10)


@dataclass(frozen=True)
class Trial:
    subject: int
    trial: int
    intended: bool


@dataclass(frozen=True)
class Score:
    subject: int
    trial: int
    eligible: bool
    confidence: float | None


def _index(rows, kind):
    index = {}
    for row in rows:
        if type(row) is not kind:
            raise ValueError("unexpected row type")
        key = row.subject, row.trial
        if any(type(i) is not int or i < 0 for i in key) or key in index:
            raise ValueError("invalid or duplicate trial key")
        if kind is Trial:
            if type(row.intended) is not bool:
                raise ValueError("expected a Boolean intent label")
        else:
            p = row.confidence
            if type(row.eligible) is not bool or (p is None and row.eligible):
                raise ValueError("invalid eligibility flag")
            if p is not None and (type(p) not in (int, float) or not 0 <= p <= 1):
                raise ValueError("expected a finite probability")
        index[key] = row
    return index


def _join(roster, scores):
    labels = _index(roster, Trial)
    values = _index(scores, Score)
    if not labels or labels.keys() != values.keys():
        raise ValueError("empty or unmatched trial inventory")
    groups = {}
    for key, label in labels.items():
        group = groups.setdefault(label.subject, {False: [], True: []})
        group[label.intended].append(values[key])
    if any(not rows for group in groups.values() for rows in group.values()):
        raise ValueError("each subject needs null and intended trials")
    return groups


def _rates(groups, intended, threshold):
    counts = []
    missing = 0
    for group in groups.values():
        rows = group[intended]
        hits = sum(r.eligible and r.confidence is not None and r.confidence > threshold
                   for r in rows)
        counts.append((hits, len(rows)))
        missing += sum(r.confidence is None for r in rows)
    accepted = sum(k for k, _ in counts)
    total = sum(n for _, n in counts)
    return dict(accepted=accepted, trials=total, unscored=missing,
                pooled=accepted / total, macro=mean(k / n for k, n in counts),
                subjects_with_accept=sum(k > 0 for k, _ in counts))


def frontier(*, fit_subjects, calibration, calibration_scores, test, test_scores):
    """Use separate frozen rosters and keyed scores. Return every planned point."""
    fit = list(fit_subjects)
    if (not fit or any(type(i) is not int or i < 0 for i in fit)
            or len(set(fit)) != len(fit)):
        raise ValueError("invalid fit roster")
    cal = _join(calibration, calibration_scores)
    held = _join(test, test_scores)
    if set(fit).intersection(cal.keys() | held.keys()) or cal.keys() & held.keys():
        raise ValueError("subject overlap across splits")

    # A missing calibration score cannot lower the null maximum.
    maxima = [max(1.0 if r.confidence is None else r.confidence for r in g[False])
              for g in cal.values()]
    points = []
    for alpha in ALPHAS:
        q = conformal_quantile(maxima, alpha)
        far = _rates(held, False, q)
        points.append(dict(alpha=alpha, threshold=q if isfinite(q) else None,
                           support_limited=q == inf, false_accept=far,
                           any_false_accept=far["subjects_with_accept"] / len(held),
                           utility=_rates(held, True, q)))
    return dict(calibration_subjects=len(cal), test_subjects=len(held),
                calibration_null_trials=sum(len(g[False]) for g in cal.values()),
                calibration_null_unscored=sum(r.confidence is None for g in cal.values()
                                              for r in g[False]), points=points)
