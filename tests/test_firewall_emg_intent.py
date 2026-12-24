"""F6.2.8 unit tests on synthetic data only (no EMG file is read)."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experiments" / "2026-12-24-firewall-emg-intent"))

import ei_core as C  # noqa: E402
import ei_eval as E  # noqa: E402

DEV = C.make_device("t", 200.0, 10, None, 10.0, 127.0)


def _sig(rng, n=992, amp=10.0, C_=8):
    return np.round(rng.normal(0, amp, (C_, n))).clip(-128, 127)


def test_window_features_match_direct():
    rng = np.random.default_rng(0)
    x = _sig(rng)
    bs = C.block_stats(x, DEV)
    F = C.window_features(bs, DEV.step)
    from scipy import signal
    y = signal.sosfilt(DEV.sos, x, axis=1)
    for w in (0, 7, len(F) - 1):
        seg = y[:, w * 10: w * 10 + 60]
        rms = np.sqrt((seg ** 2).mean(1))
        mav = np.abs(seg).mean(1)
        wl = np.abs(np.diff(seg, axis=1)).sum(1) / 60
        direct = np.stack([np.log(rms + C.EPS), np.log(mav + C.EPS), np.log(wl + C.EPS)], 1).ravel()
        assert np.allclose(F[w], direct, atol=1e-4)


def test_span_stats_and_flags():
    rng = np.random.default_rng(1)
    x = _sig(rng)
    bs = C.block_stats(x, DEV)
    F = C.window_features(bs, DEV.step)
    logb = C.baseline([F], 8)
    fr, sat, zc = C.span_stats(bs, 3, DEV.step, logb)
    assert 0.5 < fr < 2.0 and sat == 0.0 and 0.0 < zc < 1.0
    assert C.q_flag(0.05, 0, 0.3, None) == 3
    assert C.q_flag(1.0, 0.5, 0.3, None) == 2
    assert C.q_flag(1.0, 0.0, 0.6, 0.5) == 1
    assert C.q_flag(1.0, 0.0, 0.4, 0.5) == 0
    assert C.block_stats(np.full((8, 992), np.nan), DEV) is None
    assert C.block_stats(x[:, :50], DEV) is None
    fr0, _, _ = C.span_stats(C.block_stats(np.zeros((8, 992)), DEV), 0, DEV.step, logb)
    assert fr0 < 0.1
    s3 = C.block_stats(np.sign(x) * 127, DEV)
    assert C.span_stats(s3, 0, DEV.step, logb)[1] > 0.9


def test_decide_picks_active_span():
    nw, K = 40, 3
    lp = np.log(np.tile([0.9, 0.05, 0.05], (nw, 1)))
    lp[20:25] = np.log([0.1, 0.8, 0.1])
    z, lo = C.decide(lp)
    assert lo == 20 and np.argmax(z) == 1
    z, lo = C.decide(lp[19:25])  # active windows 1..5 of 6: w* = 3, span clamped to 1..5
    assert lo == 1


def test_crc_tau():
    u = np.linspace(0, 1, 1000, endpoint=False)
    ok = np.ones(1000, bool)
    tau, k = C.crc_tau(u, ok, 0.01)
    n = 1000
    assert (n / (n + 1)) * (k / n) + 1 / (n + 1) <= 0.01
    assert k == 9 and np.sum(u > tau) == 9
    tau2, k2 = C.crc_tau(u[:50], ok[:50], 0.01)  # infeasible below the top
    assert k2 == 0 and tau2 > 1
    tau3, k3 = C.crc_tau(u, ~ok, 0.01)  # flagged trials never count
    assert k3 == 0 and tau3 == 0.0


def test_restrict_and_temperature():
    p = np.array([[0.4, 0.1, 0.1, 0.1, 0.1, 0.2]])
    q = C.restrict(p, np.array([0, 1, 2, 4]))
    assert q.shape == (1, 5) and np.isclose(q.sum(), 1) and np.isclose(q[0, 0], 0.4 / 0.9)
    rng = np.random.default_rng(2)
    y = rng.integers(0, 3, 4000)
    Z = rng.normal(0, 1, (4000, 3))
    Z[np.arange(4000), y] += 1.0
    assert 0.5 < C.fit_temperature(Z, y) < 2.0
    assert C.fit_temperature(Z * 3, y) > 2.0


def test_ece_and_holm_and_rate_ci():
    cnt = np.zeros(10)
    cnt[9] = 100
    e, h = C.ece_hce(cnt, cnt * 0.95, cnt * 0.85)
    assert np.isclose(e, 0.10) and np.isclose(h, 0.10)
    r = C.holm(dict(a=0.01, b=0.04, c=0.02))
    assert r["a"]["reject"] and r["c"]["reject"] and not r["b"]["reject"] is False
    g = np.random.default_rng(3)
    ci = C.rate_ci(np.zeros(50, int), np.full(50, 20), g, reps=200)
    assert ci["rate"] == 0 and ci["hi"] >= C.cp_upper(0, 1000) > 0


def test_fit_and_personal_model_and_stats():
    rng = np.random.default_rng(4)
    n, d, K = 3000, 6, 3
    y = rng.integers(0, K, n)
    X = rng.normal(0, 1, (n, d)).astype(np.float32)
    X[:, 0] += y
    X[:, 1] -= y
    mx = C.fit_x(X, y, K, 1e-3, max_iter=100)
    acc = (mx.predict(X) == y).mean()
    assert acc > 0.6
    mp = C.fit_p(mx, X[:300], y[:300], 1e6, max_iter=50)
    assert np.allclose(mp.W, mx.W, atol=1e-3)  # a large pull keeps the X weights
    sc = dict(Z=np.log(np.array([[0.9, 0.05, 0.05, 0, 0, 0], [0.1, 0.8, 0.1, 0, 0, 0]]) + 1e-9),
              fr=np.ones(2), sat=np.zeros(2), zc=np.full(2, 0.3), miss=np.zeros(2, bool), label=np.array([0, 1]))
    st = E.person_stats(sc, np.array([0, 1, 2, 3]), dict(T=1.0, tau=0.5, z_hi=0.5))
    assert st["n_rest"] == 1 and st["k_ra"] == 0 and st["n_act"] == 1 and st["n_corr"] == 1
    assert st["cnt"].sum() == 1


def test_train_windows_balance_and_gt():
    rng = np.random.default_rng(5)
    rec = dict(feats=[rng.normal(0, 1, (94, 24)).astype(np.float32) for _ in range(4)],
               label=np.array([0, 1, 2, 0]), gt=np.array([[-1, -1], [200, 500], [300, 400], [-1, -1]]))
    X, y = E.train_windows(rec, np.zeros(8), np.arange(4), 10, rng, 3)
    c = np.bincount(y, minlength=3)
    assert (c == c[0]).all() and c[0] > 0


@pytest.mark.parametrize("kind", ["NS1", "NS2", "NS3", "NS4", "NS7", "NSr"])
def test_ns_transform_shapes(kind):
    import run as R
    rng = np.random.default_rng(6)
    x = _sig(rng)
    y = R.ns_transform(kind, x, np.ones(8), rng, 127.0)
    assert y.shape == x.shape
    if kind == "NS7":
        assert np.allclose(np.sort(y, 1), np.sort(x, 1))


def test_privacy_check():
    import ei_score as S
    assert S.privacy_ok(dict(a=1, b=[1, 2, 3]))
    assert not S.privacy_ok(dict(user12=1))
    assert not S.privacy_ok(dict(a=list(range(40))))
