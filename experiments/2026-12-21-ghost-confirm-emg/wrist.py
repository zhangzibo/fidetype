"""Window features, detector and aggregate screens for the frozen EMG replay."""
from dataclasses import dataclass
from itertools import product
import math

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view


class Invalid(ValueError):
    """Only fixed, aggregate failure reasons may cross the reporting boundary."""


def require(ok, reason):
    if not ok:
        raise Invalid(reason)


def finite(*arrays):
    require(all(np.isfinite(a).all() for a in arrays), "nonfinite calculation")


@dataclass(repr=False)
class Episode:
    person: int
    series: int
    kind: str
    x: np.ndarray
    valid: np.ndarray

    @property
    def usable(self):
        return self.valid[:-2] & self.valid[1:-1] & self.valid[2:]


def windows(samples, available):
    """100 samples per window. Invalid hops retain their place in the clock."""
    blocks = sliding_window_view(samples, 100, axis=0)[::20]
    valid = sliding_window_view(available, 100)[::20].all(axis=1)
    flat = (blocks == blocks[:, :, :1]).all(axis=2)
    valid &= ~flat.all(axis=1)
    x = np.zeros((len(valid), 16))
    if valid.any():
        b = blocks[valid]
        b -= b.mean(axis=2, keepdims=True)
        b[flat[valid]] = 0
        r = np.sqrt(np.mean(b ** 2, axis=2))
        d = np.sqrt(np.mean(np.diff(b, axis=2) ** 2, axis=2))
        finite(r, d)
        ratio = np.divide(d, r, out=np.zeros_like(r), where=r > 0)
        r.sort(axis=1)
        x[valid, :8] = r / r.sum(axis=1, keepdims=True)
        x[valid, 8:] = np.sort(ratio, axis=1)
        finite(x)
    return x, valid


def fit(episodes):
    x = np.concatenate([e.x[e.valid] for e in episodes])
    y = np.concatenate([np.full(int(e.valid.sum()), int(e.kind == "extension")) for e in episodes])
    counts = np.bincount(y, minlength=2)
    require(counts.min() > 0, "missing fitting class")
    mean = x.mean(axis=0)
    sd = np.maximum(x.std(axis=0), 1e-6)
    z = np.column_stack(((x - mean) / sd, np.ones(len(x))))
    ztw = z.T * (0.5 / counts[y])
    penalty = np.diag([0.01] * 16 + [0.0])
    beta = np.linalg.solve(ztw @ z + penalty, ztw @ y)
    finite(mean, sd, beta)

    def score(e):
        q = np.zeros(len(e.valid))
        q[e.valid] = ((e.x[e.valid] - mean) / sd) @ beta[:-1] + beta[-1]
        finite(q)
        return q

    return score


def calibrate(episodes, score):
    maxima = []
    n = 0
    for e in episodes:
        if e.kind == "extension":
            n += 1
            if e.usable.any():
                triples = sliding_window_view(score(e), 3)[e.usable]
                maxima.append(float(triples.min(axis=1).max()))
    rank = (4 * n + 4) // 5
    require(0 < rank <= len(maxima), "calibration target unavailable")
    return sorted(maxima, reverse=True)[rank - 1]


def triggers(q, valid, threshold):
    """Return firing endpoint indices. Hop zero ends 0.5 s into the episode."""
    fired = []
    armed, released = True, False
    high = low = 0
    for i, (value, ok) in enumerate(zip(q, valid, strict=True)):
        if not ok:
            high = low = 0
        elif armed:
            high = high + 1 if value >= threshold else 0
            if high == 3:
                fired.append(i)
                armed = released = False
                high = low = 0
        else:
            low = low + 1 if value < threshold else 0
            released |= low >= 2
            if released and i - fired[-1] >= 10:
                armed = True
    return fired


def exposure(group):
    planned = sum(len(e.valid) - 2 for e in group)
    usable = sum(int(e.usable.sum()) for e in group)
    return dict(episodes=len(group), planned_seconds=planned / 10, usable_seconds=usable / 10,
                coverage=usable / planned if planned else None,
                episodes_without_triples=sum(not e.usable.any() for e in group))


def covered(stats):
    return stats["coverage"] is not None and stats["coverage"] >= 0.90


def inventory(roles, external):
    summary, errors = {}, []
    for role, episodes in roles.items():
        people = {"fit": 18, "calibration": 6, "test": 12}[role]
        summary[role] = {}
        for kind in ("extension", "flexion", "rest", "other"):
            group = [e for e in episodes if e.kind == kind]
            stats = exposure(group)
            series = len({(e.person, e.series) for e in group})
            stats["series_present"] = series
            summary[role][kind] = stats
            if kind != "other":
                if len({e.person for e in group}) != people or 10 * series < 18 * people:
                    errors.append(f"{role} {kind} episode coverage")
                if not covered(stats):
                    errors.append(f"{role} {kind} usable exposure")
    transfer = {}
    for kind in ("rest", "typing"):
        group = [e for e in external if e.kind == kind]
        stats = transfer[kind] = exposure(group)
        if len(group) != 4 or not all(covered(exposure([e])) for e in group):
            errors.append(f"external {kind} file coverage")
        if stats["usable_seconds"] < 210:
            errors.append(f"external {kind} usable exposure")
    return summary, transfer, errors


def results(stats, events):
    seconds = stats["usable_seconds"]
    total = sum(map(len, events))
    hits = sum(bool(t) for t in events)
    stats.update(triggers=total, episodes_with_trigger=hits,
                 detection_fraction=hits / len(events) if events else None,
                 triggers_per_hour=total * 3600 / seconds if seconds else None)
    if not total and seconds:
        stats["zero_poisson_upper95_per_hour"] = -math.log(0.05) * 3600 / seconds


def movement(extension, flexion):
    diff = np.asarray(extension) - np.asarray(flexion)
    require(diff.shape == (12,), "movement pairs missing")
    observed = float(diff.mean())
    signs = np.array(list(product((-1, 1), repeat=12)))
    count = int(((signs * diff).mean(axis=1) >= observed - 1e-12).sum())
    return dict(mean_person_extension=float(np.mean(extension)),
                mean_person_flexion=float(np.mean(flexion)), paired_difference=observed,
                assignments=len(signs), at_least_observed=count, tail=count / len(signs))


def screen(control, test, transfer):
    return dict(detection=control["mean_person_extension"] >= 0.8,
                positive_difference=control["paired_difference"] > 0,
                chance=control["tail"] <= 0.05,
                uci_rest=test["rest"]["triggers_per_hour"] <= 1,
                external_rest=transfer["rest"]["triggers_per_hour"] <= 1,
                external_typing=transfer["typing"]["triggers_per_hour"] <= 1)


def analyse(roles, external):
    uci, transfer, errors = inventory(roles, external)
    report = dict(uci=uci, physical_action=transfer, invalid_reasons=errors, verdict="invalid")
    if errors:
        return report
    try:
        score = fit(roles["fit"])
        threshold = calibrate(roles["calibration"], score)
    except Invalid as exc:
        errors.append(str(exc))
        return report
    test = roles["test"]
    people = sorted({e.person for e in test})
    fractions = {}
    for group, summary in ((test, uci["test"]), (external, transfer)):
        for kind, stats in summary.items():
            episodes = [e for e in group if e.kind == kind]
            events = [triggers(score(e), e.valid, threshold) for e in episodes]
            results(stats, events)
            if kind == "extension":
                times = [(5 + t[0]) / 10 for t in events if t]
                stats["median_initial_seconds"] = float(np.median(times)) if times else None
            if kind in ("extension", "flexion"):
                fractions[kind] = [np.mean([bool(t) for e, t in zip(episodes, events, strict=True)
                                            if e.person == p]) for p in people]
    control = movement(fractions["extension"], fractions["flexion"])
    checks = screen(control, uci["test"], transfer)
    report.update(control=control, checks=checks, verdict="pass" if all(checks.values()) else "fail")
    return report
