"""Offline confirmation audit. Only aggregate statistics leave this function."""
from dataclasses import dataclass
from math import inf, isfinite
from statistics import mean
from xml.etree import ElementTree as ET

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


def frontier_report(**inputs):
    """Return the aggregate frontier and a standalone SVG from the same scoring pass.

    Use the keyword arguments of frontier(). The caller retains responsibility
    for the frozen inventory, split assignment and source attribution.
    """
    report = frontier(**inputs)
    svg = ET.Element("svg", xmlns="http://www.w3.org/2000/svg", viewBox="0 0 760 450",
                     style="font-family:sans-serif;font-size:16px", fill="#172d40")
    ET.SubElement(svg, "title").text = "Offline confirmation rates by alpha"
    ET.SubElement(svg, "rect", width="760", height="450", fill="white")

    def label(x, y, text, **attrs):
        ET.SubElement(svg, "text", x=str(x), y=str(y), **attrs).text = text

    label(36, 28, "Offline confirmation   /   Mean participant rates")
    for i in range(5):
        x, y = 68 + 80 * i, 378 - 80 * i
        ET.SubElement(svg, "path", d=f"M{x} 58V378 M68 {y}H388", stroke="#cad4db")
        label(x, 406, f"{i / 4:g}", style="text-anchor:middle")
        label(54, y + 5, f"{i / 4:g}", style="text-anchor:end")
    label(180, 430, "False accept")
    label(0, 0, "Utility", transform="translate(16 240) rotate(-90)")
    label(424, 67, "Alpha")
    label(502, 67, "False accept")
    label(632, 67, "Utility")
    # Concentric rings keep coincident points visible, including forced zeros.
    for i, point in enumerate(report["points"]):
        far = point["false_accept"]["macro"]
        utility = point["utility"]["macro"]
        limited = point["support_limited"]
        color = ("#30489b", "#a53914", "#087658", "#832b77", "#17556a")[i]
        y = 101 + i * 40
        attrs = dict(stroke=color, fill="none", r=str(3 + 2 * i))
        if limited:
            attrs["stroke-dasharray"] = "3 2"
        marker = ET.SubElement(svg, "circle", cx=str(68 + 320 * far),
                               cy=str(378 - 320 * utility), **attrs)
        alpha = f'{point["alpha"]:g}'
        ET.SubElement(marker, "title").text = f"Alpha {alpha}, false accept {far}, utility {utility}"
        ET.SubElement(svg, "circle", cx="427", cy=str(y - 5), **attrs)
        label(445, y, alpha + ("*" if limited else ""))
        label(502, y, f"{far:.4f}")
        label(632, y, f"{utility:.4f}")
    if any(p["support_limited"] for p in report["points"]):
        label(420, 310, "* Insufficient calibration support.")
        label(420, 333, "Acceptance is forced to zero.")
    label(420, 372, f'Calibration participants   {report["calibration_subjects"]}')
    label(420, 396, f'Test participants   {report["test_subjects"]}')
    return report, ET.tostring(svg, encoding="unicode")
