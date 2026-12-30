"""Public T12 metadata and generated boundary cases. No recordings or labels."""
from collections import Counter
from itertools import groupby
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]

from fidetype.benchmark import tracks
from tools.t12_speed import selection as s


def test_public_counts_and_exact_raw_support():
    split = tracks.load_split("b2t24-t12")
    source = [e for e in split["entries"] if e["s"] in ("train", "cal")]
    rows = s.plan()
    assert [(r.unit, r.group) for r in rows] == [(e["h"], e["g"]) for e in source]
    assert len(set(r.unit for r in rows)) == 8780
    assert s.counts() == dict(fit=6460, selection_history=480, selection=480,
                              cal_history=480, cal=880, sessions=24, min_fit=80, max_fit=420)
    official_train = {e["h"] for e in source if e["s"] == "train"}
    official_cal = [e["h"] for e in source if e["s"] == "cal"]
    assert [r.unit for r in rows if r.role == "cal"] == official_cal
    for _, chunk in groupby(rows, key=lambda r: r.group):
        session = list(chunk)
        ids = tuple(r.unit for r in session)
        n = sum(h in official_train for h in ids)
        assert [r.role for r in session[n-60:n]] == (
            ["selection_history"] * 20 + ["selection"] * 20 + ["cal_history"] * 20)
        for i, row in enumerate(session):
            if row.role.endswith("_history"):
                assert row.history == ()
            else:
                assert row.history == (ids[:20] if i < 20 else ids[i-20:i])
    support = {}
    for role in ("fit", "selection", "cal"):
        targets = s.verify_windows(role, (r for r in rows if r.role == role))
        support[role] = {h for r in targets for h in (r.unit, *r.history)}
    assert support["fit"].isdisjoint(support["selection"])
    assert support["fit"] | support["selection"] <= official_train
    assert support["cal"].isdisjoint(support["fit"] | support["selection"])
    assert set.union(*support.values()) == {r.unit for r in rows}


def session(n=80, m=20):
    return [dict(h=str(i), g="generated", u="trial", s="train" if i < n else "cal")
            for i in range(n + m)]


def test_minimum_startup_and_boundaries():
    rows = tuple(s._session("generated", session()))
    assert Counter(r.role for r in rows) == dict(fit=20, selection=20, cal=20,
                                                selection_history=20, cal_history=20)
    assert rows[0].history == rows[19].history == tuple(str(i) for i in range(20))
    for i in (40, 41, 59, 80, 81, 99):
        assert rows[i].history == tuple(str(j) for j in range(i - 20, i))


@pytest.mark.parametrize("bad", ["short_fit", "short_cal", "interleaved", "duplicate", "foreign", "test"])
def test_broken_session_rejected(bad):
    entries = session(n=79 if bad == "short_fit" else 80, m=19 if bad == "short_cal" else 20)
    if bad == "interleaved":
        entries[79], entries[80] = entries[80], entries[79]
    elif bad == "duplicate":
        entries[60]["h"] = entries[0]["h"]
    elif bad == "foreign":
        entries[39]["g"] = "other"
    elif bad == "test":
        entries[-1]["s"] = "test"
    with pytest.raises(ValueError):
        tuple(s._session("generated", entries))


@pytest.mark.parametrize("bad", ["reorder", "duplicate", "missing", "fingerprint", "role"])
def test_registry_pin_includes_order(monkeypatch, bad):
    split = tracks.load_split("b2t24-t12")
    entries = split["entries"]
    if bad == "reorder":
        entries[0], entries[1] = entries[1], entries[0]
        assert tracks.check_split(split) == []
    elif bad == "duplicate":
        entries[0] = entries[1]
    elif bad == "missing":
        entries.pop()
    elif bad == "fingerprint":
        entries[0]["fp"] = entries[1]["fp"]
    else:
        entries[0]["s"] = "test"
    split["digest"] = tracks.entries_digest(entries)
    split["counts"] = tracks.counts_of(entries)
    monkeypatch.setattr(tracks, "load_split", lambda _: split)
    with pytest.raises(ValueError, match="registry"):
        s.plan()


@pytest.mark.parametrize("bad", ["missing", "duplicate", "foreign", "short", "swapped", "cal", "test",
                                 "startup", "selection_history", "cal_history"])
def test_reject_wrong_targets_and_histories(bad):
    rows = s.plan()
    role = "fit" if bad in ("startup", "cal", "test") else "selection"
    windows = [r for r in rows if r.role == role]
    first = windows[0]
    if bad == "missing":
        windows.pop()
    elif bad == "duplicate":
        windows[-1] = first
    elif bad == "foreign":
        windows[0] = first._replace(group=windows[-1].group)
    elif bad == "short":
        windows[0] = first._replace(history=first.history[:-1])
    elif bad == "swapped":
        windows[0] = first._replace(history=first.history[::-1])
    elif bad.endswith("_history"):
        windows[0] = next(r for r in rows if r.role == bad)._replace(role=role)
    else:
        if bad == "startup":
            alias = first.history[1]
        else:
            alias = next(e["h"] for e in tracks.load_split("b2t24-t12")["entries"] if e["s"] == bad)
        windows[0] = first._replace(history=(alias, *first.history[1:]))
    with pytest.raises(ValueError):
        s.verify_windows(role, windows)
