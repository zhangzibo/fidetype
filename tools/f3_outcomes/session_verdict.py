"""P15-67 sections 4–5, generated decisions only.

Upstream must verify admission and source, the scheduled attempts and extras,
control evidence, seed/trial pairing and audits. Supply unrounded Plan B raw
decisions, not scores. The continuity rule never enters this classifier.
"""

from .f3_outcomes import Scope, outcome
from .session_controls import Evidence


_NAMES = ("E0_12", "E_12", "E0_3", "E_3", "E0_24", "E_24")
CORE = ALL = Scope(_NAMES, _NAMES, ("R_12", "E0_12", "E_12", "R_3", "E0_3", "E_3",
                                   "R_24", "E0_24", "E_24"))


def _reasons(values):
    if type(values) is not tuple or any(type(v) is not str or not v.strip() for v in values):
        raise ValueError("expected aggregate reason codes")
    return values


def _check(e):
    if (type(e) is not Evidence or type(e.unstable) is not bool
            or any(v is not None and type(v) is not bool for v in (e.c1, e.c2))
            or type(e.applicable) is not int or type(e.failed) is not int
            or not 0 <= e.failed <= e.applicable <= 5
            or (e.c1 is not None and e.c1 != (e.failed == 0))):
        raise ValueError("invalid control evidence")
    _reasons(e.missing)


def _cell(name, raw, evidence, missing):
    baseline = "R_" + name.split("_")[1]
    arm, ref = evidence.get(name), evidence.get(baseline)
    gaps = list(_reasons(missing))
    flags = []
    if raw is None:
        gaps.append("missing decision")
    elif type(raw) is not str or raw not in ("WIN", "NEG", "NULL", "INC"):
        raise ValueError("expected a Plan B decision")
    for key, e in ((name, arm), (baseline, ref)):
        if e is None:
            gaps.append(f"{key}: missing evidence")
            continue
        gaps.extend(f"{key}: {reason}" for reason in e.missing)
        for control, value in (("C1", e.c1), ("C2", e.c2)):
            if value is None:
                gaps.append(f"{key}: missing {control}")
        if e.unstable:
            flags.append(f"{key}: unstable normal")

    if ref is None or ref.c2 is None:
        qualifier = "R-not-tested"
        gaps.append(qualifier)
    elif ref.unstable:
        qualifier = None  # C2 was supplied, but no stable baseline to qualify.
    else:
        qualifier = "R-reads" if ref.c2 else "R-no-read"

    if gaps:
        verdict = "incomplete"
    elif flags:
        verdict = "unstable"
    elif raw == "WIN":
        verdict = "H" if arm.c1 and arm.c2 else "invalid-win"
    else:
        verdict = "neg" if raw == "NEG" else raw
    return dict(raw=raw, verdict=verdict, arm=arm, baseline=ref, qualifier=qualifier,
                reasons=tuple(gaps + flags))


def classify(decisions, evidence, *, missing=None, stopped=()):
    """Use registered names for six decisions and nine shared Evidence rows.

    stopped holds admission/source failure reasons. missing maps affected
    pairs to all additional gaps (pairing, audit, cap-skipped required slots).
    Omit untriggered extras. Use only public reason codes. Absent decisions
    and absent evidence are incomplete even without explicit reasons.
    """
    if _reasons(stopped):
        return dict(status="stopped", reasons=stopped)
    if missing is None:
        missing = {}
    for rows, names in ((decisions, ALL.arms), (missing, ALL.arms), (evidence, ALL.controls)):
        if type(rows) is not dict or any(type(k) is not str or k not in names for k in rows):
            raise ValueError("unexpected roster")
    for e in evidence.values():
        _check(e)

    cells = {k: _cell(k, decisions.get(k), evidence, missing.get(k, ())) for k in ALL.arms}
    verdicts = {k: cell["verdict"] for k, cell in cells.items()}
    for status in ("incomplete", "unstable"):
        if status in verdicts.values():
            return dict(status=status, cells=cells)

    h = {k for k, v in verdicts.items() if v == "H"}
    neg = {k for k, v in verdicts.items() if v == "neg"}
    passed = {k for k, e in evidence.items() if e.c2}
    coverage = outcome(CORE, ALL, h, neg, passed)
    primary = {"H": "success", "INC": "inconclusive"}.get(verdicts["E0_12"], "not-supported")
    return dict(status="complete", cells=cells, primary=primary, coverage=coverage.label,
                d_core=coverage.d_core, d_all=coverage.d_all)
