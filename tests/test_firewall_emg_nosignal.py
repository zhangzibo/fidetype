"""F6.2.11 unit tests on synthetic data only (no EMG file and no derived file is read)."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experiments" / "2026-12-25-firewall-emg-nosignal"))

import ns_feat as N  # noqa: E402

CD = N.EPN_C


def _emg(rng, C=8, n=1000, amp=20.0, lowpass=True):
    """Correlated, bursty synthetic 'EMG': a smoothed common source with a burst envelope plus channel noise."""
    t = np.arange(n)
    env = 1.0 + 6.0 * np.exp(-0.5 * ((t - 600) / 80.0) ** 2)
    src = rng.normal(0, 1, n)
    if lowpass:
        src = np.convolve(src, np.ones(3) / 3, mode="same")
    mix = rng.uniform(0.5, 1.0, (C, 1))
    return amp * (mix * src * env + 0.3 * rng.normal(0, 1, (C, n)) * env)


def test_context_window_and_clamp():
    x = np.arange(8 * 1000, dtype=float).reshape(8, 1000)
    c = N.context(x, 50, CD)  # span end (50 + 10) * 10 = 600
    assert c.shape == (8, 400)
    assert np.allclose(c.mean(1), 0)
    c0 = N.context(x, 0, CD)  # span end 100, clamped at the trial start
    assert c0.shape == (8, 100)


def test_g_features_shuffle_and_white_noise():
    rng = np.random.default_rng(1)
    x = _emg(rng)
    lo = 50
    g_real = N.g_features(x, lo, CD)
    xs = np.stack([rng.permutation(r) for r in x])
    g_shuf = N.g_features(xs, lo, CD)
    g_white = N.g_features(rng.normal(0, 5, x.shape), lo, CD)
    # shuffle destroys lag-1 structure, cross-channel coupling and the envelope order
    assert g_real[0] > g_shuf[0] + 0.2
    assert g_real[4] > g_shuf[4] + 0.2
    assert g_real[6] > g_shuf[6] + 0.2
    assert g_real[7] > g_shuf[7]
    assert g_real[5] > g_white[5]
    # white noise is flatter than the low-passed source
    assert g_white[2] > g_real[2]


def test_g_features_degenerate_inputs():
    z = np.zeros((8, 1000))
    g = N.g_features(z, 50, CD)
    assert np.all(np.isfinite(g))
    assert g[0] == 0 and g[4] == 0 and g[6] == 0 and g[7] == 0
    one = np.zeros((8, 1000))
    one[0] = np.random.default_rng(0).normal(0, 1, 1000)
    assert np.all(np.isfinite(N.g_features(one, 50, CD)))


def test_menu_fit_and_nosignal_rules():
    rng = np.random.default_rng(2)
    FT = rng.normal(0, 1, (5000, 10))
    FK = rng.normal(0, 1, (2000, 10))
    rules = N.fit_menu(FT, FK)
    assert tuple(rules) == N.MENU_NAMES
    # floor at q % of T: about q % of T rows fall below each floor
    r = rules["M1a"]
    assert set(r["floors"]) == {"f2", "f4"} and not r["ceils"]
    assert abs((FT[:, N.GI["f2"]] < r["floors"]["f2"]).mean() - 0.001) < 0.001
    assert set(rules["M3b"]["ceils"]) == {"g3"}
    # M5 = M1 u M3 at the same q
    m1, m3, m5 = (N.nosignal(rules[k], FT) for k in ("M1a", "M3a", "M5a"))
    assert np.array_equal(m5, m1 | m3)
    # one-class: theta at the 99.9 / 99.5 percentile of the K scores
    dk = N.d2(rules["M4a"]["model"], FK[:, :8])
    assert abs((dk > rules["M4a"]["theta"]).mean() - 0.001) < 0.001
    assert abs((dk > rules["M4b"]["theta"]).mean() - 0.005) < 0.002
    # a far-out row is flagged by every candidate
    far = np.full((1, 10), -50.0)
    far[0, N.GI["g3"]] = 50.0
    assert all(N.nosignal(rules[k], far)[0] for k in N.MENU_NAMES)


def test_final_flags_priority_and_calls():
    q10 = np.array([0, 1, 2, 3, 4, 0, 0])
    ns = np.array([1, 1, 1, 1, 1, 0, 0], bool)
    q = N.final_flags(q10, ns)
    assert q.tolist() == [N.Q_NOSIG, N.Q_NOSIG, N.Q_RAIL, N.Q_FLAT, N.Q_MISS, N.Q_GOOD, N.Q_GOOD]
    u = np.array([0.9, 0.9, 0.9, 0.9, 0.9, 0.9, 0.2])
    f5 = np.array([1.0, 1.0, 1.0, 1.0, 1.0, -1.0, -1.0])
    called, low = N.calls(q, u, f5, tau=0.5, e_min=0.0)
    assert called.tolist() == [False] * 7
    assert low.tolist() == [False, False, False, False, False, True, False]  # C4 acts on would-be calls only
    called, low = N.calls(q, u, f5, tau=0.5, e_min=None)
    assert called.tolist() == [False] * 5 + [True, False] and not low.any()


def test_tau_off_ignores_card_flags():
    q10 = np.array([0, 1, 2, 3, 4])
    assert N.tau_off_ok(q10).tolist() == [True, True, False, False, False]
    rng = np.random.default_rng(3)
    u = rng.uniform(0, 1, 2000)
    t, k = N.crc_tau(u, np.ones(2000, bool), 0.01)
    n = len(u)
    assert (n / (n + 1)) * (k / n) + 1 / (n + 1) <= 0.01
    # flagging part of rest as implausible does not change tau_off (the coupling fix)
    q10b = np.where(rng.uniform(0, 1, 2000) < 0.65, 1, 0)
    t2, _ = N.crc_tau(u, N.tau_off_ok(q10b), 0.01)
    assert t2 == t


def test_pick_rule_and_fallback():
    rows = [dict(candidate=n, tierA_calls_X=0, tierA_calls_P=0, extra_block_share=s)
            for n, s in zip(N.MENU_NAMES, [0.004, 0.003, 0.003, 0.010, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0])]
    for r in rows[4:]:
        r["tierA_calls_X"] = 1
    p = N.pick(rows)
    assert p == dict(index=1, candidate="M1b", fallback=False)  # tie on share -> lower index
    for r in rows:
        r["tierA_calls_X"] = 3
    rows[7]["tierA_calls_X"] = 1
    p = N.pick(rows)
    assert p["fallback"] and p["candidate"] == "M4b"
    rows2 = [dict(candidate=n, tierA_calls_X=0, tierA_calls_P=0, extra_block_share=0.007) for n in N.MENU_NAMES]
    assert N.pick(rows2)["fallback"]


def test_adversarial_surrogates_keep_what_they_claim():
    rng = np.random.default_rng(4)
    x = _emg(rng)
    one, zero = np.ones(8), np.zeros(8)
    b = np.full(8, 3.0)
    # per-channel phase surrogate: same amplitude spectrum per channel
    p, r = N.adv_input("NS14", x, x, b, rng, 127.0, one, zero, 50)
    assert np.allclose(np.abs(np.fft.rfft(p - p.mean(1, keepdims=True), axis=1)),
                       np.abs(np.fft.rfft(x - x.mean(1, keepdims=True), axis=1)), atol=1e-6)
    assert np.array_equal(p, r)
    # multivariate surrogate keeps the cross-spectrum (so the zero-lag channel correlation)
    p15, _ = N.adv_input("NS15", x, x, b, rng, 127.0, one, zero, 50)
    c0 = np.corrcoef(x)[~np.eye(8, dtype=bool)]
    c15 = np.corrcoef(p15)[~np.eye(8, dtype=bool)]
    assert np.allclose(c0, c15, atol=1e-6)
    # block shuffles keep the multiset of blocks; the common one keeps channel alignment
    p13, _ = N.adv_input("NS13", x, x, b, rng, 127.0, one, zero, 50)
    p16, _ = N.adv_input("NS16", x, x, b, rng, 127.0, one, zero, 50)
    assert np.allclose(np.sort(p13, 1), np.sort(x, 1))
    assert np.allclose(np.corrcoef(p16), np.corrcoef(x), atol=1e-9)
    # quantised noise: integers within the rail
    q5, q5r = N.adv_input("NS5q", x, x, b, rng, 127.0, one, zero, 50)
    assert np.array_equal(q5r, np.round(q5r)) and np.abs(q5r).max() <= 127
    assert abs(np.sqrt((q5 ** 2).mean()) - 9.0) < 0.5


def test_row_layout():
    r = N.row_of(1, 0.9, 0.8, 0.95, 0.3, np.arange(10.0))
    assert r.dtype == np.float64 and len(r) == N.ROW_LEN
    assert r[N.R_Q] == 1 and r[N.R_U] == 0.9 and r[N.R_F5] == 0.3
    assert np.array_equal(r[N.R_G:], np.arange(10.0))
