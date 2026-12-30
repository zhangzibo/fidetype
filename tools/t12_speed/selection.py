"""Draft T12 train-only selection. Only the count summary is public."""
from collections import Counter
import hashlib
from itertools import groupby
import json
from typing import NamedTuple

from fidetype.benchmark import tracks


# SDK entries_digest sorts its input. Bind the entire ordered v0.2 registry.
_REGISTRY = "f7005c086670f99c039f9d807c25e47cb8724bc82db07e3d6b3574502ef53b04"
W = 20
_HISTORY = {"fit": {"fit"}, "selection": {"selection_history", "selection"},
            "cal": {"cal_history", "cal"}}


class Trial(NamedTuple):
    unit: str
    group: str
    role: str
    history: tuple[str, ...]  # raw trial aliases, empty for history-only rows


def _session(group, entries):
    """One train file in registry order, including its calibration suffix."""
    ids = tuple(e["h"] for e in entries)
    parts = [e["s"] for e in entries]
    n = parts.count("train")
    m = len(parts) - n
    if (n < 4 * W or m < W or parts != ["train"] * n + ["cal"] * m
            or any(e["g"] != group or e["u"] != "trial" for e in entries)
            or len(set(ids)) != len(ids)):
        raise ValueError("invalid session layout or insufficient history")

    roles = (["fit"] * (n - 3 * W) + ["selection_history"] * W + ["selection"] * W
             + ["cal_history"] * W + ["cal"] * m)
    for i, (unit, role) in enumerate(zip(ids, roles, strict=True)):
        history = ()
        if role in _HISTORY:
            # v2 startup pools the first 20 fit rows, including the current row.
            end = max(W, i)
            history = ids[end - W:end]
            if len(history) != W or not set(roles[end - W:end]) <= _HISTORY[role]:
                raise ValueError("normalization crosses a role boundary")
        yield Trial(unit, group, role, history)


def plan() -> tuple[Trial, ...]:
    """Private in-memory roles for the SDK train files. Never sort or fill gaps."""
    split = tracks.load_split("b2t24-t12")
    encoded = json.dumps(split, sort_keys=True, separators=(",", ":")).encode()
    if hashlib.sha256(encoded).hexdigest() != _REGISTRY or tracks.check_split(split):
        raise ValueError("changed T12 registry or ordering")
    rows = []
    seen = set()
    for group, chunk in groupby(split["entries"], key=lambda e: e["g"]):
        entries = list(chunk)
        if entries[0]["s"] in ("test", "holdout"):
            break
        if group in seen:
            raise ValueError("noncontiguous session")
        seen.add(group)
        rows.extend(_session(group, entries))
    if len(seen) != 24 or len(rows) != 7900 + 880:
        raise ValueError("incomplete T12 roster")
    return tuple(rows)


def verify_windows(role, windows):
    """Check a complete ordered role of Trial records, including raw support.

    Supply independently reconstructed aliases before reading features. Only
    fit, selection and cal have target windows. History-only rows have no targets.
    """
    if type(role) is not str or role not in _HISTORY:
        raise ValueError("invalid target role")
    expected = tuple(row for row in plan() if row.role == role)
    for row, target in zip(windows, expected, strict=True):
        if (type(row) is not Trial or type(row.history) is not tuple
                or any(type(k) is not str for k in (row.unit, row.group, row.role, *row.history))
                or row != target):
            raise ValueError("unexpected trial or normalization aliases")
    return expected


def counts():
    rows = plan()
    fit = Counter(r.group for r in rows if r.role == "fit")
    return dict(Counter(r.role for r in rows), sessions=len(fit),
                min_fit=min(fit.values()), max_fit=max(fit.values()))


if __name__ == "__main__":
    try:
        print(json.dumps(counts(), sort_keys=True))
    except (OSError, KeyError, TypeError, ValueError):
        raise SystemExit("Invalid T12 metadata. No split produced.") from None
