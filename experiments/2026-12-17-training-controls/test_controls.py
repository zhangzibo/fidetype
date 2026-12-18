"""Generated metadata only. No runner, signal, transcript or checkpoint access."""
import importlib.util
import io
import json
import math
from pathlib import Path
import sys

import numpy as np
import pytest

spec = importlib.util.spec_from_file_location("controls", Path(__file__).with_name("controls.py"))
c = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c)
DIGEST = "a" * 64


def test_source_layers():
    rows = [{"user": str(u), "session": f"{u}-{i}"} for u in range(108) for i in range(8)]
    from hashlib import sha256
    excluded = sorted(map(str, range(108)),
                      key=lambda s: sha256(b"fidetype-p11-01-2026-11-16" + s.encode()).hexdigest())[:8]
    generic = [r for r in rows if r["user"] not in excluded]
    generic += [dict(user=generic[0]["user"], session=f"x{i}") for i in range(236)]
    rows.extend(generic[800:])
    for i, r in enumerate(generic):
        r["n_frames"] = 413 + i
    index = {"sessions": rows[::-1]}
    names = sorted(r["session"] for r in generic)
    splits = dict(test_users=sorted(excluded), generic_train=names)
    layers = c.session_layers(index, splits)
    assert list(layers) == names
    masses = {r["session"]: r["n_frames"] - 412 for r in generic}
    assert list(layers.values()) == [(i, masses[s]) for i, s in enumerate(names)]
    with pytest.raises(ValueError):
        c.session_layers(index, dict(splits, generic_train=names[::-1]))
    with pytest.raises(ValueError):
        c.session_layers({"sessions": rows + rows[:1]}, splits)
    generic[0]["n_frames"] = 412
    with pytest.raises(ValueError):
        c.session_layers(index, splits)


@pytest.mark.parametrize("mode,n", [("emg", 5), ("bias", 3)])
def test_assignment(mode, n):
    dates, _ = c.inputs(mode)
    by_date = {d: [100 * k + i for i in range(c.COUNTS[d])] for k, d in enumerate(dates)}
    length = {i: 10 for group in by_date.values() for i in group[:24]}
    labels = {i: np.array([2, 2]) for i in length}
    pools, ev = c.prepare_trials(mode, by_date, length, labels)
    with pytest.raises(ValueError, match="prior"):
        c.prepare_trials(mode, by_date, {i: 1 for i in length}, {i: [1] for i in length})
    assert len(ev) == n * 10 and not set(ev).intersection(length)
    for b, (pool, orders) in pools.items():
        assert pool == [100 * k + i for k in range(n) for i in range(b)]
        assert len(orders) == (16 if mode == "emg" else 1)
        for key, p in orders.items():
            assert sorted(p) == list(range(n * b))
            if key:
                assert all(i != j for i, j in enumerate(p))
    if mode == "emg":
        pool, orders = pools[24]
        p = orders[64, 2]
        k = next(k for k, i in enumerate(pool) if i % 100 >= 12)
        labels[pool[p[k]]] = [1, 1, 1]
        length[pool[k]] = 4  # normal feasible, possible control needs five frames
        with pytest.raises(ValueError, match="CTC"):
            c.prepare_trials(mode, by_date, length, labels)
    by_date[dates[0]][-1] = 0
    with pytest.raises(ValueError, match="IDs"):
        c.prepare_trials(mode, by_date, length, labels)


def records(mode):
    rows = []
    for slot in c.schedule(mode):
        emg = mode == "emg"
        first = slot["budget"] == 12 and slot["seed"] == 60
        e0 = first and slot["arm"] == "E0"
        j = slot["j"]
        if slot.get("conditional") and not e0:
            continue
        # E0 alone triggers at the upper boundary, using retained attempt zero.
        cer = (0.7 if j is None else 0.83) if e0 else 0.5
        failures = 3 if e0 and j == 0 else int(first and slot["arm"] == "R" and j is None)
        for a in range(min(failures + 1, 3)):
            row = {k: slot[k] for k in ("stage", "arm", "sessions", "budget", "lr", "seed", "j", "steps")}
            row.update(run=slot["dir"] + (f"-a{a}" if a else ""), attempt=a,
                       init_seed=slot["seed"] + a * 1000, label_deranged=j is not None,
                       n_train=len(slot["sessions"]) * slot["budget"],
                       blank_bias=9.6 if slot.get("bias_on", True) else None,
                       prior_loss=3., final_train_loss=4. if a == failures else None, trained=a == failures)
            if emg:
                row.update(source_sha256=DIGEST if slot["arm"] != "R" else None,
                           copy_head=slot["arm"] == "E", test_cer_final=cer if not a else 0.1)
            else:
                row.update(val_cer_final=cer)
            rows.append(row)
    return rows


def test_bias_pairs():
    rows = records("bias")
    assert len(c.validate_attempts("bias", rows)) == 60
    grid = list(c.schedule("bias"))
    for on, off in zip(grid[::2], grid[1::2]):
        assert on == dict(off, dir=on["dir"], bias_on=True)
        a, b = map(c.target_spec, (on, off))
        assert a["bias"] is None and math.isnan(b["bias"]) and "stop_at" not in a
        assert a["sessions"] == c.DATES["val"]
    with pytest.raises(ValueError):
        c.validate_attempts("bias", rows[:-1])
    for change in (dict(steps=400), dict(blank_bias=None), dict(seed=21), dict(test_cer_final=0.3),
                   dict(sessions=c.DATES["test"]), dict(val_cer_final=math.inf), dict(trained=False),
                   dict(prior_loss=3.5)):
        with pytest.raises(ValueError):
            c.validate_attempts("bias", [dict(rows[0], **change), *rows[1:]])


def test_bias_summary(monkeypatch, capsys):
    rows = records("bias")
    # Different failures on different seeds. Both CERs still count.
    rows[0].update(trained=False, final_train_loss=None, val_cer_final=1.5)
    rows[5].update(trained=False, final_train_loss=4.5, val_cer_final=1.)
    monkeypatch.setattr(sys, "argv", ["controls.py", "bias-summary"])
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(rows)))
    c.main()
    report = json.loads(capsys.readouterr().out)
    assert report["split"] == "val"
    groups = report["groups"]
    assert [(g["budget"], g["steps"], g["lr"], g["n_pairs"]) for g in groups] == [
        (b, steps, lr, 5) for b, steps in [(3, 500), (12, 800), (24, 1100)] for lr in (.0003, .001)]
    first = groups[0]
    assert first["trained_on_only"] == first["trained_off_only"] == 1
    assert first["trained_rate_on_minus_off"] == 0
    assert first["on"] == dict(trained=4, trained_rate=.8, mean_val_cer=.7)
    assert first["off"] == dict(trained=4, trained_rate=.8, mean_val_cer=.6)
    assert first["mean_val_cer_on_minus_off"] == .1
    assert all(g["on"]["trained_rate"] == 1 and g["mean_val_cer_on_minus_off"] == 0 for g in groups[1:])
    rows[0].update(trained=True, final_train_loss=4.)
    assert c.bias_summary(rows)["groups"][0]["trained_rate_on_minus_off"] == .2


def test_bias_summary_refuses_incomplete_or_mixed_splits():
    rows = records("bias")
    for invalid in (rows[:-1], rows + rows[:1], [rows[1], rows[0], *rows[2:]]):
        with pytest.raises(ValueError):
            c.bias_summary(invalid)
    for change in (dict(split="test"), dict(test_cer_final=.1), dict(sessions=c.DATES["test"]),
                   dict(steps=400), dict(seed=21), dict(trained=False)):
        with pytest.raises(ValueError):
            c.bias_summary([dict(rows[0], **change), *rows[1:]])


def test_emg_matched_controls():
    rows = records("emg")
    out = list(c.validate_attempts("emg", rows, source_sha256=DIGEST).values())
    assert len(out) == 92 and out[0]["init_seed"] == 1060
    assert [(r["arm"], r["j"]) for r in out[:8]] == [
        ("R", None), ("E0", None), ("E", None), ("R", 0), ("E0", 0), ("E0", 1), ("E0", 2), ("E", 0)]
    assert out[4]["attempt"] == 0 and not out[4]["trained"]
    with pytest.raises(ValueError):
        c.validate_attempts("emg", rows + rows[-1:], source_sha256=DIGEST)
    for i in (1, 5, 8, 9):
        with pytest.raises(ValueError):
            c.validate_attempts("emg", rows[:i] + rows[i+1:], source_sha256=DIGEST)
    for change in (dict(source_sha256="b" * 64), dict(copy_head=True), dict(j=0), dict(init_seed=61)):
        with pytest.raises(ValueError):
            c.validate_attempts("emg", rows[:2] + [dict(rows[2], **change)] + rows[3:], source_sha256=DIGEST)
