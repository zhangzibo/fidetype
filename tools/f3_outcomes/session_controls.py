"""P15-67 retained target controls for one arm and budget, plan sections 4-6."""

from collections.abc import Iterable
import math
from sys import float_info
from typing import NamedTuple


class Evidence(NamedTuple):
    c1: bool | None
    c2: bool | None
    unstable: bool
    missing: tuple[str, ...]
    applicable: int
    failed: int


def _cer(value):
    if type(value) in (int, float) and 0 <= value <= float_info.max:
        return float(value)
    return None


def _seed(seed, slots, missing):
    def read(j):
        key = "normal" if j is None else f"C2[{j}]"
        row = slots.get((seed, j))
        if row is None or row.get("partial"):
            missing.append(f"{seed} {key} missing")
            return None, None
        cer = _cer(row.get("test_cer_final"))
        trained = row.get("trained")
        if cer is None:
            missing.append(f"{seed} {key} invalid or missing CER")
        if type(trained) is not bool:
            missing.append(f"{seed} {key} missing training flag")
            trained = None
        return cer, trained

    normal, trained = read(None)
    applies = None if normal is None else normal <= 0.70
    shuffled = None
    if applies:
        shuffled = _cer(slots[seed, None].get("c1_shuffled_cer"))
        if shuffled is None:
            missing.append(f"{seed} C1 invalid or missing CER")
    c1 = None if shuffled is None else shuffled >= 0.85

    first = read(0)
    need = None if normal is None else max(0.75, normal + 0.10)
    trigger = None if need is None or first[0] is None else abs(first[0] - need) <= 0.03 + 1e-12
    draws = [first]
    if trigger:
        draws.extend((read(1), read(2)))
    values = [v for v, _ in draws]
    flagged = [j for j, (_, ok) in enumerate(draws) if ok is False]
    margins = [None if v is None or need is None else v - need for v in values]
    mean = margin = votes = c2 = None
    if trigger is not None and None not in values:
        # Match frozen P15-54's float64 mean over one or three draws.
        mean = (values[0] if not trigger else (values[0] + values[1] + values[2]) / 3)
        if not math.isfinite(mean):
            missing.append(f"{seed} C2 nonfinite mean")
            mean = None
        else:
            margin = mean - need
            votes = sum(v >= need for v in values)
            if trained is not None and all(ok is not None for _, ok in draws):
                c2 = not flagged and mean >= need and votes >= (2 if trigger else 1)
    return dict(normal=normal, flagged_normal=None if trained is None else not trained, applicable=applies,
                shuffled=shuffled, c1=c1, need=need, triggered=trigger, draws=values,
                n_draws=sum(v is not None for v in values), flagged_draws=flagged,
                margins=margins, votes=votes, mean=mean, margin=margin, c2=c2)


def assess(arm: str, budget: int, retained: Iterable[dict]) -> tuple[Evidence, dict[int, dict]]:
    """Assess one cell of retained F3 rows, returning evidence and five seed reports.

    Supply the cell's values from controls.validate_attempts or an independently
    verified partial schedule. Upstream verifies attempts (including flagged
    attempt zero), slot provenance, paired trials and pooled CERs. Omit skipped
    slots at a cap. Only applicable C1 and triggered extras enter the controls.
    Untriggered extras never supply votes. Schedule violations and the cause
    of any missing slots (cap, pairing or audit failure) are reported upstream.
    Draws and margins are indexed by j. n_draws counts available finite CERs.
    """
    if (type(arm) is not str or arm not in ("R", "E0", "E")
            or type(budget) is not int or budget not in (3, 12, 24)):
        raise ValueError("invalid arm or budget")
    slots = {}
    for row in retained:
        if type(row) is not dict or "j" not in row:
            raise ValueError("invalid retained row")
        seed, j = row.get("seed"), row["j"]
        if (type(row.get("arm")) is not str or row["arm"] != arm
                or type(row.get("budget")) is not int or row["budget"] != budget
                or type(seed) is not int or seed not in range(60, 65)
                or (j is not None and (type(j) is not int or j not in range(3)))
                or (seed, j) in slots):
            raise ValueError("unexpected or duplicate retained slot")
        slots[seed, j] = row

    missing = []
    details = {s: _seed(s, slots, missing) for s in range(60, 65)}
    rows = details.values()
    applicable = [r for r in rows if r["applicable"]]
    failed = sum(r["c1"] is False for r in applicable)
    incomplete = any(r["applicable"] is None or r["flagged_normal"] is None for r in rows)
    c1 = None if incomplete or any(r["c1"] is None for r in applicable) else failed == 0
    c2 = None if any(r["c2"] is None for r in rows) else all(r["c2"] for r in rows)
    return Evidence(c1, c2, any(r["flagged_normal"] for r in rows),
                    tuple(missing), len(applicable), failed), details
