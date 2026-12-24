"""Synthetic tests of the F7.2.12 pure logic (experiments/2026-12-28-firewall-fresh-emg/fe_core.py).
No data and no earlier card is read; every array and every zip is made here."""
from __future__ import annotations

import importlib.util
import io
import sys
import zipfile
from pathlib import Path

import numpy as np
import pytest

CARD = Path(__file__).resolve().parents[1] / "experiments" / "2026-12-28-firewall-fresh-emg"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


try:
    K = _load("fe_core_test", CARD / "fe_core.py")
except Exception as exc:  # pragma: no cover
    pytest.skip(f"fe_core not importable: {exc}", allow_module_level=True)


# ---------------------------------------------------------------- synthetic WFDB records in a zip

NAMES = ("U1", "W1", "W2", "W3", "W4", "W5", "W6", "U2", "U3", "W7", "W8", "W9", "W10", "W11", "W12", "U4")


def hea_text(base: str, names=NAMES, nsamp=64, fs=2048, gains=None) -> str:
    gains = gains or [1000.0 + i for i in range(len(names))]
    rec = base.split("/")[-1]
    lines = [f"{rec} {len(names)} {fs} {nsamp}"]
    for n, g in zip(names, gains):
        lines.append(f"{rec}.dat 16 {g}(0)/mV 16 0 0 0 0 {n}")
    return "\n".join(lines) + "\n"


def make_zip(people=(44,), sessions=(1,), names=NAMES, nsamp=64, drop=None, extra=(), all_gestures=False):
    buf = io.BytesIO()
    raw = {}
    recs = [(s, g, t) for s in sessions for g in range(1, 18) for t in range(1, 8)] if all_gestures else \
        K.records(sessions)
    with zipfile.ZipFile(buf, "w") as z:
        for p in people:
            for s, g, t in recs:
                base = K.flow_base(s, p, g, t)
                if drop == (s, p, g, t):
                    continue
                z.writestr(base + ".hea", hea_text(base, names, nsamp))
                r = (np.arange(nsamp * len(names), dtype=np.int64).reshape(nsamp, len(names)) % 300 - 150 + g + t)
                raw[base] = r.astype("<i2")
                z.writestr(base + ".dat", raw[base].tobytes())
        for m in extra:
            z.writestr(m, b"x")
    return zipfile.ZipFile(io.BytesIO(buf.getvalue())), raw


def test_reader_matches_by_name_and_scales():
    zf, raw = make_zip()
    base = K.flow_base(1, 44, 11, 1)
    x, r, g, b = K.read_record(zf, base)
    hea = K.read_hea(zf, base)
    ch = K.channel_index(hea)
    assert [hea["sigs"][i]["desc"] for i in ch] == list(K.WRIST)
    assert r.shape == (12, 64) and x.shape == (12, 64)
    want = raw[base].T.astype(float)[ch]
    assert np.array_equal(r, want)
    assert np.allclose(x, want / g[:, None])
    assert list(g) == [1000.0 + i for i in ch]


def test_reader_refuses_missing_channel_and_private_members():
    names = tuple(n if n != "W7" else "X7" for n in NAMES)
    zf, _ = make_zip(names=names)
    with pytest.raises(SystemExit):
        K.read_record(zf, K.flow_base(1, 44, 11, 1))
    with pytest.raises(SystemExit):
        K.guard_member("grabmyoflow-dataset-extension-1.0.0/subject-info.csv")
    with pytest.raises(SystemExit):
        K.guard_member("x/participant_info.csv")
    with pytest.raises(SystemExit):
        K.guard_member("x/photo.png")


def test_header_check_counts_and_missing():
    zf, _ = make_zip(people=(44,), sessions=(1, 2, 3), nsamp=10240, all_gestures=True)
    out = K.header_check(zf, people=(44,))
    assert out["records"] == 357 and out["problems"] == 0 and out["pass_"] is True
    zf2, _ = make_zip(people=(44,), sessions=(1, 2, 3), nsamp=10240, drop=(2, 44, 3, 4), all_gestures=True)
    assert K.header_check(zf2, people=(44,))["missing"] == 1
    zf3, _ = make_zip(people=(44,), sessions=(1, 2, 3), nsamp=100, all_gestures=True)
    assert K.header_check(zf3, people=(44,))["shape"] == 357
    zf4, _ = make_zip(people=(44,), sessions=(1, 2, 3), nsamp=10240)          # vocabulary records only
    assert K.header_check(zf4, people=(44,))["missing"] == 357 - 147


def test_records_order_and_labels():
    rec = K.records((1,))
    assert len(rec) == 49 and rec[0] == (1, 11, 1) and rec[-1] == (1, 17, 7)
    assert [K.label_of(g) for g in (11, 16, 17)] == [1, 6, 0]


# ---------------------------------------------------------------- rate mapping and decimation

def test_rate_params_native_and_decimated():
    n = K.rate_params("2048")
    assert (n["step"], n["band"], n["gate_low"], n["gate_high"], n["clamp_rho"], n["clamp_kappa"], n["lag1"],
            n["adv_blk"]) == (102, (20.0, 450.0), (30.0, 150.0), (300.0, 450.0), (100.0, 512.0), (200.0, 820.0), 10, 512)
    a = K.rate_params("512")
    assert a["fs"] == 512.0 and a["step"] == 26 and a["band"] == (20.0, 0.9 * 256) and a["adv_blk"] == 128
    assert a["gate_high"][1] < 256 and a["clamp_rho"] == (25.0, 128.0)
    b = K.rate_params("204.8")
    assert b["step"] == 10 and b["lag1"] == 1 and b["adv_blk"] == 51 and b["gate_high"][1] < 102.4
    oz = K.rate_params("2000", base_fs=2000.0, q=1)
    assert oz["step"] == 100 and oz["gate_low"] == (30.0, 150.0)
    assert K.rate_params("200", base_fs=2000.0, q=10)["step"] == 10


def test_decimate_shape_and_alias_suppression():
    fs = 2048.0
    t = np.arange(10240) / fs
    x = np.vstack([np.sin(2 * np.pi * 30 * t), np.sin(2 * np.pi * 400 * t)])
    y = K.decimate(x, 10)
    assert y.shape == (2, 1024)
    assert np.sqrt((y[0, 100:-100] ** 2).mean()) > 0.6       # 30 Hz kept at 204.8 Hz
    assert np.sqrt((y[1, 100:-100] ** 2).mean()) < 0.01      # 400 Hz removed (no alias)
    assert K.decimate(x, 1) is x


# ---------------------------------------------------------------- seeds, menus, picks

def test_seeds_menus_picks():
    m = K.menu_of(44)
    assert len(m) == 4 and np.all(np.diff(m) > 0) and m.min() >= 0 and m.max() <= 5
    assert np.array_equal(m, K.menu_of(44))
    p = K.pick_of(0)
    assert len(p) == 16 and len(set(p.tolist())) == 16 and p.max() <= 19
    assert not np.array_equal(K.pick_of(0), K.pick_of(1))
    assert K.MASTERS["q0"] == 2026122801 and K.M == 2026122800


# ---------------------------------------------------------------- bootstraps, H2 and the two-way rule

def stat(b, fn, line=None, side=None):
    """rt_score.Boot.stat (percentile CI and the F7.2.8 p form), re-stated for the test."""
    pt = float(fn(np.ones((1, b.n)))[0])
    v = fn(b.W)
    lo, hi = np.nanpercentile(v, [2.5, 97.5])
    out = dict(est=pt, lo=float(lo), hi=float(hi))
    if line is not None:
        k = int((v[np.isfinite(v)] >= line).sum())
        out["p"] = float(min(1.0, 2 * (1 + k) / (np.isfinite(v).sum() + 1)))
    return out


def test_boot_weights_and_emg_index():
    b = K.Boot("fe_boot_emg", (0,), 20, 500)
    assert b.W.shape == (500, 20) and np.all(b.W.sum(1) == 20) and b.J.shape == (20, 20)
    assert np.array_equal(K.emg_index([44, 63, 50]), [0, 19, 6])
    with pytest.raises(SystemExit):
        K.emg_index([43])


def test_two_way_takes_the_larger_upper_and_p():
    a = dict(est=0.01, lo=0.0, hi=0.012, p=0.01)
    b = dict(est=0.01, lo=0.0, hi=0.019, p=0.03)
    out = K.two_way(a, b, 0.02, cp=(5, 640))
    assert out["hi"] == max(0.019, K.cp_upper(5, 640)) and out["p"] >= 0.03
    assert out["pass_95"] == (out["hi"] <= 0.02)
    assert K.two_way(dict(hi=None), b, 0.02)["hi"] is None


def test_h2_ra_e2e_counts_with_both_bootstraps():
    """No-action slots with an unattended commit / no-action slots, clustered two ways."""
    rng = np.random.default_rng(0)
    n = 640
    errp = rng.integers(0, 16, n)
    emg = rng.integers(0, 20, n)
    spu = np.zeros(n)
    spu[:3] = 1
    be, bm = K.Boot("fe_boot", (0,), 16, 2000), K.Boot("fe_boot_emg", (0,), 20, 2000)
    se = (np.bincount(errp, spu, 16), np.bincount(errp, minlength=16).astype(float))
    sm = (np.bincount(emg, spu, 20), np.bincount(emg, minlength=20).astype(float))
    f = lambda s: (lambda W: (W @ s[0]) / (W @ s[1]))  # noqa: E731
    out = K.two_way(stat(be, f(se), 0.02, "le"), stat(bm, f(sm), 0.02, "le"), 0.02, cp=(3, n))
    assert abs(out["est"] - 3 / 640) < 1e-12 and out["k"] == 3 and out["n"] == 640
    assert out["hi"] >= K.cp_upper(3, 640) and out["pass_95"]
    assert out["p"] >= K.p_binom(3, 640, 0.02)


def test_ns_sums_by_and_pool():
    a = dict(tier=np.array([0, 1, 2, 0]), called=np.array([1, 1, 1, 0]), committed=np.array([1, 0, 1, 0]),
             unatt=np.array([1, 0, 1, 0]), conf=np.array([0, 1, 0, 0]), tie=np.array([0, 0, 1, 0]))
    s = K.ns_sums_by(a, np.array([0, 1, 1, 19]), 20)
    assert s["n"].sum() == 4 and s["leak"].sum() == 1 and s["leak"][0] == 1   # tier 2 commit is not a T0/T1 leak
    assert s["att"].sum() == 0 and s["calls"].sum() == 3 and s["ties"].sum() == 1
    p = K.pool([s, s])
    assert p["n"].sum() == 8


def test_mask_arrays_by_session():
    a = dict(x=np.arange(5), sess=np.array([2, 3, 2, 3, 3]), meta="keep")
    b = K.mask_arrays(a, a["sess"] == 3)
    assert list(b["x"]) == [1, 3, 4] and b["meta"] == "keep"


# ---------------------------------------------------------------- G-I: a refit with the test slots removed

def lam_from_cal(lay):
    """A stand-in fitter that, like rt_fit.fit_one, reads only lay['cal']."""
    s = np.array([x["s"] for x in lay["cal"]])
    return dict(lam=float(np.percentile(s, 90)))


def test_gi_refit_without_test_is_equal_and_catches_a_leak():
    rng = np.random.default_rng(1)
    lay = dict(cal=[dict(s=float(v)) for v in rng.random(25)],
               subjects=[dict(v=v, test=[dict(s=float(x)) for x in rng.random(40)]) for v in range(16)])
    stripped = dict(lay, subjects=[dict(s, test=[]) for s in lay["subjects"]])
    assert lam_from_cal(lay) == lam_from_cal(stripped)

    def leaky(l_):
        s = [x["s"] for x in l_["cal"]] + [x["s"] for sub in l_["subjects"] for x in sub["test"]]
        return dict(lam=float(np.percentile(s, 90)))
    assert leaky(lay) != leaky(stripped)


# ---------------------------------------------------------------- privacy and Ozdemir split

def test_privacy_path():
    assert K.privacy_path(dict(a=dict(b=[1, 2]), c=3)) is None
    assert K.privacy_path(dict(a=dict(person=1))) == "$.a.person"
    assert K.privacy_path(dict(a=[dict(p44=1)])) == "$.a[0].p44"
    assert K.privacy_path(dict(menus={})) == "$.menus"


def test_oz_segments_split():
    fs = 200.0
    x = np.zeros((4, int(640 * fs)))
    cal, test = K.oz_segments(x, fs)
    assert len(cal) == 25 and len(test) == 102 and cal[0].shape == (4, 1000)
