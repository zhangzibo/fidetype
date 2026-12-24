"""F6.2.10 unit tests on synthetic data only (no EMG file is read)."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experiments" / "2026-12-24-firewall-emg-gates"))

import eg_feat as F  # noqa: E402

G = F.EPN_G


def _emg(rng, C=8, n=1000, amp=20.0):
    """Correlated, bursty synthetic 'EMG': a common source with a burst envelope plus independent noise."""
    t = np.arange(n)
    env = 1.0 + 6.0 * np.exp(-0.5 * ((t - 500) / 80.0) ** 2)
    common = rng.normal(0, 1, n) * env
    mix = rng.uniform(0.5, 1.0, (C, 1))
    x = amp * (mix * common + 0.5 * rng.normal(0, 1, (C, n)) * env)
    return np.round(x).clip(-128, 127)


def test_longest_runs_basic():
    V = np.array([[1, 1, 1, 2, 2, 3], [0, 0, 0, 0, 0, 0], [5, 6, 5, 6, 5, 6]])
    M = np.ones_like(V, bool)
    assert F.longest_runs(V, M).tolist() == [3, 6, 1]
    M2 = M.copy()
    M2[1, 2] = False
    assert F.longest_runs(V, M2).tolist()[1] == 3
    assert F.longest_runs(V, np.zeros_like(M)).tolist() == [0, 0, 0]


def test_rail_rule_clip_vs_stuck():
    rng = np.random.default_rng(0)
    x = _emg(rng, amp=15.0)  # strong: clips on some samples (about 20 % on the top channel)
    th = dict(S_hi=0.5, P_hi=10, K_hi=20)
    lo = 46  # span around the burst
    rf = F.rail_span(x, lo, G)
    assert rf[0] > 0  # some clipping
    assert not F.railed(rf, th)[0]
    stuck = x.copy()
    stuck[3] = 127
    assert F.railed(F.rail_span(stuck, lo, G), th)[0]
    toggled = np.sign(x) * 127
    assert F.railed(F.rail_span(toggled, lo, G), th)[0]
    mid = x.copy()
    mid[0] = 5  # stuck at a mid value
    assert F.railed(F.rail_span(mid, lo, G), th)[0]


def test_rail_segments_shape_and_thresholds():
    rng = np.random.default_rng(1)
    segs = np.vstack([F.rail_segments(_emg(rng), G) for _ in range(5)])
    assert segs.shape == (50, 3)
    th = F.rail_thresholds(segs, G)
    assert 0.5 <= th["S_hi"] <= 0.95 and 10 <= th["P_hi"] <= 50 and 20 <= th["K_hi"] <= 80


def test_plausibility_separates_noise_and_shuffle():
    rng = np.random.default_rng(2)
    logb = np.log(np.full(8, 20.0))
    real, noise, shuf = [], [], []
    for _ in range(60):
        x = _emg(rng)
        y = F.filtered(x, F_SOS, G.step)
        real.append(F.plaus_features(y, 46, logb, G))
        nz = rng.normal(0, 60, x.shape)
        noise.append(F.plaus_features(F.filtered(nz, F_SOS, G.step), 46, logb, G))
        sx = np.stack([rng.permutation(c) for c in x])
        shuf.append(F.plaus_features(F.filtered(sx, F_SOS, G.step), 46, logb, G))
    real, noise, shuf = map(np.array, (real, noise, shuf))
    assert real[:, 1].mean() > noise[:, 1].mean() + 0.3  # channel correlation
    assert real[:, 3].mean() > shuf[:, 3].mean() + 0.3  # envelope autocorrelation
    pm = F.fit_oneclass(real)
    theta = np.percentile(F.d2(pm, real), 99.5)
    assert (F.d2(pm, noise) > theta).mean() > 0.95
    assert (F.d2(pm, shuf) > theta).mean() > 0.95


def test_flag_priority_and_encode():
    miss = np.array([True, False, False, False, False])
    fr = np.array([1.0, 0.05, 1.0, 1.0, 1.0])
    rf = np.array([[0, 0, 0], [0, 0, 0], [1.0, 0, 0], [0, 0, 0], [0, 0, 0]])
    pf = np.zeros((5, 7))
    pf[3] = 100.0
    pm = dict(mu=np.zeros(7), sd=np.ones(7), zmu=np.zeros(7), prec=np.eye(7))
    q = F.new_flags(miss, fr, rf, pf, dict(S_hi=0.5, P_hi=10, K_hi=20), pm, 10.0)
    assert q.tolist() == [F.Q_MISS, F.Q_FLAT, F.Q_RAIL, F.Q_IMPL, F.Q_GOOD]
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experiments" / "2026-12-24-firewall-emg-intent"))
    import ei_eval as E
    sc = F.encode(dict(fr=fr, sat=np.zeros(5), zc=np.zeros(5), miss=miss), q)
    assert E.flags(sc, F.ENC_ZHI).tolist() == q.tolist()


def test_crc_v0_and_v1():
    rng = np.random.default_rng(3)
    us = [rng.uniform(0, 1, 48) ** 8 for _ in range(50)]
    oks = [np.ones(48, bool) for _ in range(50)]
    t0, k0 = F.crc_v0(np.concatenate(us), np.concatenate(oks), 0.01)
    assert k0 <= 0.01 * 2401 - 1
    v1 = F.v1_tau(us, oks, 0.01, np.random.default_rng(4), reps=2000)
    assert v1["feasible"] and v1["tau"] >= t0 and v1["ucb"] <= 0.01
    v2 = F.v2_splits(us, oks, 0.01, lambda j: np.random.default_rng(100 + j), n_splits=20)
    assert v2["n_splits"] == 20


def test_ns_new_kinds():
    rng = np.random.default_rng(5)
    x = _emg(rng)
    b = np.full(8, 20.0)
    one, zero = np.ones(8), np.zeros(8)
    spec = np.ones(51)
    for k in F.NEW_KINDS:
        xp, xr = F.ns_new(k, x, x, b, np.random.default_rng(6), 127.0, one, zero, spec, 200.0)
        assert xp.shape == x.shape
    xp, xr = F.ns_new("NS8", x, x, b, rng, 127.0, one, zero, spec, 200.0)
    assert (xr == 127).all()
    xp, _ = F.ns_new("NS11", x, x, b, rng, 127.0, one, zero, spec, 200.0)
    assert np.allclose(np.sqrt((xp ** 2).mean(1)), 60.0, rtol=1e-6)


from scipy import signal as _signal  # noqa: E402

F_SOS = np.vstack([_signal.butter(4, 10.0, "highpass", fs=200.0, output="sos"),
                   _signal.tf2sos(*_signal.iirnotch(60.0, 30.0, fs=200.0))])
