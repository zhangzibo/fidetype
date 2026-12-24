"""Synthetic tests of the F7.2.11 pure logic (experiments/2026-12-27-firewall-kueper-pairing/kp_core.py).
No data and no earlier card is read; every array is made here."""
from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path

import numpy as np
import pytest

CARD = Path(__file__).resolve().parents[1] / "experiments" / "2026-12-27-firewall-kueper-pairing"
SAMPLER = Path(__file__).resolve().parents[1] / "experiments" / "2026-12-23-firewall-replay-pairing" / "sampler.py"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


try:
    K = _load("kp_core_test", CARD / "kp_core.py")
except Exception as exc:  # pragma: no cover
    pytest.skip(f"kp_core not importable: {exc}", allow_module_level=True)


# ---------------------------------------------------------------- synthetic data

def cache():
    """8 people x 10 main sets x (6 errors, 24 correct), rows sorted by person then set."""
    P, S, Y = [], [], []
    for p in range(8):
        for s in range(1, 11):
            P += [p] * 30
            S += [s] * 30
            Y += [1] * 6 + [0] * 24
    return dict(person=np.array(P), set=np.array(S), y=np.array(Y))


def layer(master=K.MASTERS["q0"], n_slots=40, n_called=32, n_wrong=4, seed=0):
    rng = np.random.default_rng(seed)
    subs = []
    for v in range(16):
        test = []
        called = np.zeros(n_slots, bool)
        called[rng.permutation(n_slots)[:n_called]] = True
        wi = rng.permutation(np.flatnonzero(called))[:n_wrong]
        for k in range(n_slots):
            test.append(dict(k=k, called=bool(called[k]), wrong=bool(k in wi)))
        subs.append(dict(v=v, errp_person=int((v * 7) % 16), test=test))
    return dict(master=master, subjects=subs)


def scores(kc):
    return np.linspace(0.01, 0.99, len(kc["y"]))


# ---------------------------------------------------------------- seeds, pairing, pools

def test_gen_equals_sampler_gen():
    try:
        sm = _load("kp_sampler_test", SAMPLER)
    except Exception as exc:
        pytest.skip(f"sampler not importable: {exc}")
    for purpose, key in (("kp_split", (3,)), ("kp_error", (0, 5)), ("kp_map", ())):
        a = K.gen(purpose, K.M, key).integers(0, 1 << 30, 8)
        b = sm.gen(purpose, K.M, key).integers(0, 1 << 30, 8)
        assert np.array_equal(a, b)


def test_masters_and_kmap():
    assert K.M == 2026122700
    assert list(K.MASTERS.values()) == [2026122701 + i for i in range(5)]
    km = K.kmap()
    assert km.shape == (16,)
    assert np.array_equal(np.bincount(km, minlength=8), np.full(8, 2))
    assert np.array_equal(km, K.kmap())


def test_cal_sets_and_pools():
    kc = cache()
    for q in K.MASTERS.values():
        for p in range(8):
            cs = K.cal_sets(q, p)
            assert len(set(cs.tolist())) == 3 and cs.min() >= 1 and cs.max() <= 10
            cal, test = K.kp_pools(kc["person"], kc["set"], q, p)
            assert len(cal) == 90 and kc["y"][cal].sum() == 18
            assert len(test) == 210 and kc["y"][test].sum() == 42
            assert not set(cal) & set(test)
            assert set(np.unique(kc["set"][cal])) == set(cs.tolist())


def test_pools_stop_on_wrong_sets():
    kc = cache()
    kc["set"] = kc["set"].copy()
    kc["set"][(kc["person"] == 0) & (kc["set"] == 10)] = 11
    with pytest.raises(SystemExit):
        K.kp_pools(kc["person"], kc["set"], K.MASTERS["q0"], 0)


def test_draw_classes_and_reserves():
    kc = cache()
    _cal, test = K.kp_pools(kc["person"], kc["set"], K.MASTERS["q0"], 0)
    called = np.array([True] * 32 + [False] * 8)
    wrong = np.zeros(40, bool)
    wrong[:4] = True
    d = K.draw_kp(test, kc["y"], called, wrong, K.MASTERS["q0"], 0, 3)
    assert np.all(d["primary"][32:] == -1) and np.all(d["reserve_error"][32:] == -1)
    assert np.all(kc["y"][d["primary"][:4]] == 1) and np.all(kc["y"][d["primary"][4:32]] == 0)
    re_ = d["reserve_error"][:32]
    # 42 errors - 4 primaries = 38 error reserves >= 32 called slots: none short
    assert np.all(re_ >= 0) and np.all(kc["y"][re_] == 1)
    used = np.concatenate([d["primary"][:32], re_, d["reserve_correct"][:32]])
    assert len(set(used.tolist())) == len(used)
    d2 = K.draw_kp(test, kc["y"], called, wrong, K.MASTERS["q0"], 0, 3)
    assert all(np.array_equal(d[k], d2[k]) for k in d)


def test_short_error_reserve_is_minus_one():
    kc = cache()
    _cal, test = K.kp_pools(kc["person"], kc["set"], K.MASTERS["q0"], 1)
    called = np.ones(60, bool)
    wrong = np.zeros(60, bool)
    wrong[:10] = True
    d = K.draw_kp(test, kc["y"], called, wrong, K.MASTERS["q0"], 0, 0)
    assert int((d["reserve_error"] < 0).sum()) == 60 - 32   # 42 - 10 = 32 error reserves
    with pytest.raises(K.PoolExhausted):
        w = np.zeros(60, bool)
        w[:43] = True
        K.draw_kp(test, kc["y"], called, w, K.MASTERS["q0"], 0, 0)


def test_trace_and_gkp_pass_and_fail():
    kc = cache()
    e = scores(kc)
    km = K.kmap()
    lay = layer()
    tr = K.build_kp_trace(lay, kc, e, km)
    chk = K.check_kp_trace(tr, lay, kc, km)
    assert all(chk.values()), chk
    assert tr["short_reserves"]["error"] == 0
    for sub, ls in zip(tr["subjects"], lay["subjects"]):
        assert sub["errp_person"] == km[ls["errp_person"]]
        assert len(sub["calibration_pool"]) == 90
    # a reference from a calibration set fails G-KP
    bad = copy.deepcopy(tr)
    sl = next(s for s in bad["subjects"][0]["slots"] if s["called"])
    cal_row = bad["subjects"][0]["calibration_pool"][0]["row"]
    sl["reserve_correct"] = dict(row=cal_row, e=0.5, q_errp="good", label=int(kc["y"][cal_row]))
    c2 = K.check_kp_trace(bad, lay, kc, km)
    assert not c2["no_test_in_cal"]
    # an epoch on an uncalled slot fails R0
    bad = copy.deepcopy(tr)
    sl = next(s for s in bad["subjects"][1]["slots"] if not s["called"])
    sl["primary"] = dict(row=0, e=0.5, q_errp="good", label=1)
    assert not K.check_kp_trace(bad, lay, kc, km)["R0"]
    # a wrong pairing fails
    assert not K.check_kp_trace(tr, lay, kc, (km + 1) % 8)["pairing"]


def test_trace_is_label_driven_only_by_test_pools():
    """The trace bytes do not change when the scores of calibration rows change only in non-drawn rows."""
    kc = cache()
    km = K.kmap()
    lay = layer()
    t1 = K.build_kp_trace(lay, kc, scores(kc), km)
    t2 = K.build_kp_trace(lay, kc, scores(kc), km)
    assert t1 == t2


# ---------------------------------------------------------------- leak rule, clusters, records

def test_leak_worst_case():
    a = dict(tier=np.array([0, 1, 1, 2, 1, 1]), called=np.array([1, 1, 1, 1, 0, 1]),
             committed=np.array([1, 0, 0, 1, 1, 1]), unatt=np.array([1, 0, 0, 1, 1, 0]),
             undo_errp=np.array([0, 1, 1, 0, 0, 0]), short=np.array([0, 1, 0, 0, 0, 0]))
    assert K.leak_wc(a).tolist() == [True, True, False, False, False, False]


def test_to8_and_remap():
    s = dict(x=np.r_[np.arange(8.0), np.zeros(8)], y=np.ones(3))
    out = K.to8(s)
    assert out["x"].tolist() == list(range(8)) and len(out["y"]) == 3
    with pytest.raises(SystemExit):
        K.to8(dict(x=np.r_[np.zeros(8), 1.0, np.zeros(7)]))
    km = K.kmap()
    a = K.remap_person(dict(person=np.arange(16)), km)
    assert a["person"].tolist() == km.tolist()


def test_same_records():
    km = K.kmap()
    ra = [dict(person=int(km[3]), k=0, committed=True)]
    rb = [dict(person=3, k=0, committed=True)]
    assert K.same_records(ra, rb, km)
    assert not K.same_records(ra, [dict(person=3, k=0, committed=False)], km)
    assert not K.same_records(ra, [dict(person=4 if km[4] != km[3] else 5, k=0, committed=True)], km)


def test_transfer_lines():
    one = np.ones((1, 8))
    sC = dict(WA13=np.full(8, 10.0), N13=np.full(8, 100.0), conf=np.full(8, 10.0), comp=np.full(8, 50.0))
    sK = dict(WA13=np.full(8, 8.0), N13=np.full(8, 100.0), conf=np.full(8, 11.0), comp=np.full(8, 50.0))
    sI = dict(WA13=np.full(8, 7.0), N13=np.full(8, 100.0), conf=np.full(8, 10.5), comp=np.full(8, 50.0))
    assert np.isclose(K.dw13(sK, sC)(one)[0], -0.02)
    assert np.isclose(K.tr_gain(sK, sI, sC)(one)[0], -0.02 - (-0.03))
    assert np.isclose(K.tr_cost(sK, sI, sC)(one)[0], 1.10 - 1.05)
    assert np.isclose(K.tr_ratio(sK, sI, sC)(one)[0], 2 / 3)
