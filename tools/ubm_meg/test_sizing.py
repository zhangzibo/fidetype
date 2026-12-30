"""Generated inventory and CPU doubles. No model, recording, file or SDK payload."""
from collections import Counter
from dataclasses import replace
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.ubm_meg import release, sizing as s, study  # noqa: E402
from tools.ubm_meg.test_study import geometry, roster, tokens  # noqa: E402


@pytest.fixture(scope="module")
def plan():
    index, blocks = roster()
    people = [row["participant"] for row in index["blocks"]]
    person = next(p for p, count in Counter(people).items() if count > 4)
    selected = [i for i, p in enumerate(people) if p == person]
    assert len({index["blocks"][i]["subject"] for i in selected}) > 1
    # Smallest admissible training roster. Include ties, stride and EOF.
    blocks = list(blocks)
    for j, i in enumerate(selected):
        block = blocks[i]
        count = len(range(j, 50, len(selected)))
        train = [replace(t, start=a, end=a+55, key_abs=(a+10, a+25))
                 for t, a in zip(block.trials[:count], range(900, 900+60*count, 60), strict=True)]
        if j == 0:
            train[0] = replace(train[0], start=700, end=795, key_abs=(749, 750, 750))
        if j == 1:
            # This physical 8s window also spans held segments.
            train[-1] = block.trials[24]
        if i == selected[-1]:
            train[-1] = replace(train[-1], start=4450, end=5000, key_abs=(4499, 4500, 4999))
        blocks[i] = replace(block, trials=(*train, *block.trials[-2:]))
    blocks = tuple(blocks)
    pairs = tuple((i, t.trial_idx) for i in selected for t in blocks[i].trials if t.split == "train")
    pin = release.inventory_digest(index, blocks)
    return SimpleNamespace(index=index, blocks=blocks, person=person, selected=selected, pairs=pairs,
                           inventory=pin, selection=s.selection_digest(pin, person, pairs))


@pytest.fixture
def case(plan, monkeypatch):
    for k, v in s.base.LIMITS.items():
        monkeypatch.setenv(k, v)
    c = SimpleNamespace(now=0, reads=[], windows=[], layouts=[])
    monkeypatch.setattr(s, "perf_counter_ns", lambda: c.now)
    monkeypatch.setattr(s, "_peak_bytes", lambda: 1000 + c.now)

    def layout(i):
        c.layouts.append(i)
        return i, 9999, geometry()

    def read(request):
        i, k, lo, hi = request
        assert (i, k) in plan.pairs
        assert all(t.split == "train" or hi <= 2*t.start or lo >= 2*t.end for t in plan.blocks[i].trials)
        c.reads.append(request)
        c.now += 5
        return request, np.broadcast_to(np.arange(lo, hi, dtype="f"), (306, hi-lo))

    def encode(*, x, channel_positions):
        c.windows.append(x[0, 0].copy())
        c.now += 7
        assert np.array_equal(channel_positions, geometry())
        return tokens()

    args = dict(index=plan.index, blocks=plan.blocks, participant=plan.person,
                inventory_sha256=plan.inventory, selection_sha256=plan.selection,
                geometry=layout, read_train=read, encode=encode, max_elapsed_ns=2000, max_peak_bytes=3000)
    c.measure = lambda **kw: s.measure(**(args | kw))
    return c


def test_both_scopes_costs_and_clipping(case, plan, monkeypatch):
    fit, pool = release.Inventory.fit, study.pooled_keys
    roles, visited = [], []

    def train_only(inv, role, arm):
        roles.append((role, arm))
        return fit(inv, role, arm)

    def observe(item, *args, **kw):
        timing = kw.get("timing", False)
        if timing:
            assert set(kw) == {"timing"} and len(case.reads) == 52
        visited.append((timing, item.ordinal, item.trial.trial_idx))
        return pool(item, *args, **kw)

    monkeypatch.setattr(release.Inventory, "fit", train_only)
    monkeypatch.setattr(release.Inventory, "scoring", Mock(side_effect=AssertionError))
    monkeypatch.setattr(study, "pooled_keys", observe)
    report = case.measure()
    assert roles == [("train", "ubm"), ("train", "ubm_timing")]
    assert visited == [(timing, i, k) for timing in (False, True) for i, k in plan.pairs]
    assert case.layouts == plan.selected and len(case.windows) == 104
    assert [r[2:] for r in case.reads[:2]] == [(1400, 1590), (1500, 1590)]
    assert [r[2:] for r in case.reads[-2:]] == [(8900, 9100), (9000, 9999)]
    assert any(r[2:] == (4800, 4990) for r in case.reads)
    for j, (i, _, lo, hi) in enumerate(case.reads):
        # Exactly these ticks survive clipping on both arms.
        origin = (lo // 1500) * 1500
        ticks = np.clip(origin + np.arange(1600), lo, hi-1)
        np.testing.assert_array_equal(case.windows[j], ticks)
        if j in (0, 1, 51):
            noise = study.noise_samples(i, lo, hi, 306, seed=0)
            np.testing.assert_array_equal(case.windows[j + 52], noise[ticks-lo, 0])
    assert report["elapsed_ns"] == 52 * 19 and report["peak_process_bytes"] == 1988
    for arm, ns, peak in [("ubm", 624, 1624), ("ubm_timing", 364, 1988)]:
        assert report["arms"][arm] == dict(
            trials=50, keys=102, windows=52, pooled_bytes=102*6144, elapsed_ns=ns,
            keys_per_second=102e9/ns, windows_per_second=52e9/ns, peak_process_bytes=peak)
    assert set(report) == {"elapsed_ns", "peak_process_bytes", "arms"}
    assert set(report["arms"]) == {"ubm", "ubm_timing"}
    json.dumps(report, allow_nan=False)


def test_system_high_water():
    first, second = s._peak_bytes(), s._peak_bytes()
    assert type(first) is type(second) is int and second >= first > 0


def test_no_read_into_held_segment_even_outside_held_key_windows(case, plan):
    i = plan.selected[1]
    blocks = list(plan.blocks)
    block = blocks[i]
    val = replace(block.trials[-2], start=2450, end=3150, key_abs=(3050,))
    blocks[i] = replace(block, trials=(*block.trials[:-2], val, block.trials[-1]))
    pin = release.inventory_digest(plan.index, tuple(blocks))
    release.Inventory(plan.index, tuple(blocks), expected=pin)
    with pytest.raises(ValueError):
        case.measure(blocks=tuple(blocks), inventory_sha256=pin,
                     selection_sha256=s.selection_digest(pin, plan.person, plan.pairs))
    assert case.reads and all(j != i or hi <= 4900 for j, _, _, hi in case.reads)


@pytest.mark.parametrize("issue", ["participant", "inventory", "omission", "order", "limit", "memory", "mask"])
def test_refuse_before_access(case, plan, issue, monkeypatch):
    change = {}
    if issue == "participant":
        change["participant"] = next(x["participant"] for x in plan.index["blocks"]
                                     if x["participant"] != plan.person)
    elif issue == "inventory":
        change["inventory_sha256"] = "b"*64
    elif issue in ("omission", "order"):
        pairs = plan.pairs[:-1] if issue == "omission" else plan.pairs[::-1]
        change["selection_sha256"] = s.selection_digest(plan.inventory, plan.person, pairs)
    elif issue == "limit":
        change["max_elapsed_ns"] = True
    elif issue == "memory":
        change["max_peak_bytes"] = 999
    else:
        monkeypatch.delenv("MKL_NUM_THREADS")
    with pytest.raises(ValueError):
        case.measure(**change)
    assert not case.layouts and not case.reads and not case.windows


@pytest.mark.parametrize("issue", ["time", "backwards", "peak", "failed", "drop", "deadline", "over_memory"])
def test_meter_stops_before_encoding(case, issue, monkeypatch):
    change = {}
    if issue == "time":
        monkeypatch.setattr(s, "perf_counter_ns", lambda: None)
    elif issue == "backwards":
        monkeypatch.setattr(s, "perf_counter_ns", iter([8, 7]).__next__)
    elif issue == "peak":
        monkeypatch.setattr(s, "_peak_bytes", lambda: None)
    elif issue == "failed":
        monkeypatch.setattr(s, "_peak_bytes", Mock(side_effect=OSError))
    elif issue == "drop":
        monkeypatch.setattr(s, "_peak_bytes", iter([200, 100]).__next__)
    elif issue == "deadline":
        change["max_elapsed_ns"] = 5
    else:
        change["max_peak_bytes"] = 1004
    with pytest.raises(ValueError):
        case.measure(**change)
    assert len(case.reads) == int(issue in ("deadline", "over_memory")) and not case.windows


@pytest.mark.parametrize("issue", ["geometry", "length", "foreign", "error", "short", "nonfinite", "tokens", "partial"])
def test_incomplete_returns_no_report(case, issue, capsys):
    change = {}
    if issue == "geometry":
        change["geometry"] = lambda i: (i+1, 9999, geometry())
    elif issue == "length":
        change["geometry"] = lambda i: (i, 9997, geometry())
    elif issue == "tokens":
        change["encode"] = lambda **kw: tokens()[:, :, :128]
    elif issue == "partial":
        change["max_elapsed_ns"] = 631  # first timing call after complete signal arm
    else:
        def bad(request):
            if issue == "error":
                raise RuntimeError("private sentinel")
            size = request[-1] - request[-2] - int(issue == "short")
            observed = (request[0]+1, *request[1:]) if issue == "foreign" else request
            return observed, np.full((306, size), np.nan if issue == "nonfinite" else 0, dtype="f")
        change["read_train"] = bad
    with pytest.raises(ValueError, match="^incomplete CPU sizing pass$") as caught:
        case.measure(**change)
    assert caught.value.__context__ is None and capsys.readouterr() == ("", "")
    if issue == "partial":
        assert len(case.windows) == 53 and len(case.reads) == 52
    elif issue != "tokens":
        assert not case.windows
