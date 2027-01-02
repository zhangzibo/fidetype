"""Synthetic tests of the F7.2.21 code (experiments/2027-01-07-firewall-person-floors), prereg 13: seeds, picks and
repetition sets, the loosen-only rules, the floor / battery / fallback test on synthetic AR(2) persons, the reader
code check and gate, G1 leave-one-out, the count rules, Holm p = 1 for a failed line, the persisted-sums round trip,
and the full summary through the privacy check. No data of any card is read; every number is made here. The tests
that need the earlier card modules (code only) skip if those cannot load."""
from __future__ import annotations

import pickle
import sys
from pathlib import Path

import numpy as np
import pytest

CARD = Path(__file__).resolve().parents[1] / "experiments" / "2027-01-07-firewall-person-floors"
F716 = Path(__file__).resolve().parents[1] / "experiments" / "2027-01-01-firewall-epn107"
for p_ in (CARD,):
    if str(p_) not in sys.path:
        sys.path.insert(0, str(p_))

import pfl_core as P  # noqa: E402

GI = {n: i for i, n in enumerate(("g1", "g2", "g3", "g4", "g5", "g6", "g7", "g8", "f2", "f4"))}
M3B_FLOORS = ("g1", "g2", "g5", "g6", "g7", "g8")


def _f716():
    """The F7.2.16 modules by path, hash-pinned (pfl_common); the earlier chain is not loaded."""
    try:
        import pfl_common as C
        return C.load_f716(load_chain=False)
    except BaseException as exc:  # noqa: BLE001  (SystemExit on a pin mismatch)
        pytest.skip(f"F7.2.16 modules not loadable here: {exc}")


def _earlier():
    try:
        import pfl_common as C
        return C.load_f716(load_chain=True)
    except BaseException as exc:  # noqa: BLE001
        pytest.skip(f"earlier modules not loadable here: {exc}")


def _pooled(F):
    return dict(kind="floor", q=0.5, floors={f: float(np.percentile(F[:, GI[f]], 0.5)) for f in M3B_FLOORS},
                ceils={"g3": float(np.percentile(F[:, GI["g3"]], 99.5))})


def _nosignal(rule, F):
    out = np.zeros(len(F), bool)
    for f, v in rule["floors"].items():
        out |= F[:, GI[f]] < v
    for f, v in rule["ceils"].items():
        out |= F[:, GI[f]] > v
    return out


# ---------------------------------------------------------------- seeds, picks, repetition sets

def test_seed_rule_masters_and_purposes():
    import hashlib
    h = hashlib.sha256(b"fidetype.f2.v1|x|5").digest()
    g = np.random.Generator(np.random.PCG64(np.random.SeedSequence(int.from_bytes(h[:8], "big"), spawn_key=(1, 2))))
    assert P.gen("x", 5, (1, 2)).integers(1 << 30) == g.integers(1 << 30)
    assert P.M == 2027010700 and P.MASTERS["q0"] == 2027010701 and P.MASTERS["q4"] == 2027010705
    assert P.SPARES == (2027010706, 2027010707, 2027010708, 2027010709)
    assert P.ARMS == ("A", "C10", "D10", "DH", "DS", "DS_PF", "DS_G1", "DS_R3")


def test_picks_from_the_eligible():
    el = [j for j in range(34, 69) if j != 41]
    for ri in range(5):
        p = P.pick_of(1, ri, el)
        assert len(set(p.tolist())) == 16 and set(p.tolist()) <= set(el)
        assert np.array_equal(p, P.pick_of(1, ri, el))
    assert not np.array_equal(P.pick_of(1, 0, el), P.pick_of(1, 1, el))


def _labels():
    lab = np.repeat(np.arange(6), 15)
    rank = np.tile(np.arange(15), 6)
    return lab, rank


def test_span_pool_and_battery_repetitions():
    lab, rank = _labels()
    s = P.span_idx(lab, rank)
    assert len(s) == 8 + 5 * 10                                   # relax 8-15, gestures 6-15
    assert set(rank[s][lab[s] == 0]) == set(range(7, 15)) and set(rank[s][lab[s] > 0]) == set(range(5, 15))
    a = P.battery_src(lab, rank, "admission")
    h = P.battery_src(lab, rank, "heldout")
    assert len(a) == 50 and len(h) == 75 and (lab[a] > 0).all() and (lab[h] > 0).all()
    assert set(rank[a]) == set(range(5, 15)) and set(rank[h]) == set(range(15))
    ok = P.test_part_ok(lab, rank)
    assert all(ok.values())
    assert not all(P.test_part_ok(lab[:-1], rank[:-1]).values())


# ---------------------------------------------------------------- rules

def test_pf_rule_is_loosen_only():
    rng = np.random.default_rng(1)
    F = rng.normal(0, 1, (2000, 10))
    pooled = _pooled(F)
    own_low = _pooled(F - 0.5)                    # a shifted person: lower floors, lower g3 ceiling
    pf = P.pf_rule(pooled, own_low)
    assert P.is_looser(pf, pooled)
    assert all(pf["floors"][f] == own_low["floors"][f] for f in M3B_FLOORS)
    assert pf["ceils"]["g3"] == pooled["ceils"]["g3"]            # the own ceiling is tighter: pooled kept
    own_high = _pooled(F + 0.5)
    ph = P.pf_rule(pooled, own_high)
    assert ph["floors"] == pooled["floors"]                           # tighter own floors: pooled kept
    assert ph["ceils"]["g3"] == own_high["ceils"]["g3"] > pooled["ceils"]["g3"]   # looser own ceiling: own kept
    r3 = P.r3_rule(pooled)
    assert set(r3["floors"]) == set(P.R3_FLOORS) and r3["ceils"] == {}
    tight = dict(pf, floors=dict(pf["floors"], g1=pooled["floors"]["g1"] + 1))
    assert not P.is_looser(tight, pooled)


def test_flags_lost_and_sub():
    q = np.array([0, 0, 1, 0])
    sp = np.array([1, 0, 0, 1])
    sr = np.array([0, 0, 0, 1])
    assert P.lost_flags(q, sp, sr).tolist() == [True, False, False, False]
    assert P.sub_violations(sp, sr) == 0 and P.sub_violations(np.zeros(4), sr) == 1


def test_g1_leave_one_out_does_not_use_own_data():
    rng = np.random.default_rng(2)
    pools = {j: rng.normal(0, 1, (60, 10)) for j in range(40, 45)}
    pooled = _pooled(np.vstack(list(pools.values())))
    r = P.at_q(pooled, P.loo_pool(pools, 42), GI)
    pools2 = dict(pools)
    pools2[42] = rng.normal(-5, 3, (90, 10))                      # p's own data change
    assert P.at_q(pooled, P.loo_pool(pools2, 42), GI) == r
    pools3 = dict(pools)
    pools3[41] = rng.normal(-5, 3, (90, 10))                      # another person's data change
    assert P.at_q(pooled, P.loo_pool(pools3, 42), GI) != r
    assert P.loo_pool({7: np.zeros((3, 10))}, 7) is None


def test_count_rules():
    n = np.array([1500.0, 1500.0, 0.0])
    assert P.count_part(np.array([1, 0, 0]), n, 0.001)["pass_95"]
    bad = P.count_part(np.array([2, 0, 0]), n, 0.001)
    assert not bad["pass_95"] and bad["p"] == 1.0 and bad["clusters_failing"] == 1
    assert P.count_part(np.zeros(3), n, None)["pass_95"]
    assert not P.count_part(np.array([0, 1, 0]), n, None)["pass_95"]
    assert not P.count_part(np.zeros(3), np.zeros(3), None)["pass_95"]       # no input: not a pass
    assert P.point_limit(750) == 0 and P.point_limit(1000) == 1


# ---------------------------------------------------------------- A1 (no-reserve leak) and the grid boolean

def _ns_arrays(rng, m=400):
    a = dict(person=rng.integers(16, size=m), tier=rng.integers(4, size=m).astype(np.int16),
             called=(rng.random(m) < 0.8).astype(np.int16), committed=np.zeros(m, np.int16),
             unatt=np.zeros(m, np.int16), conf=np.zeros(m, np.int16), refused=np.zeros(m, np.int16),
             m10=np.zeros(m, np.int16), epoch_reads=np.zeros(m, np.int16), tie=np.zeros(m, np.int16),
             noreserve=(rng.random(m) < 0.1).astype(np.int16))
    leak = (rng.random(m) < 0.02) & (a["noreserve"] == 0)
    a["committed"][leak] = 1
    a["unatt"][leak] = 1
    reach = (a["noreserve"] > 0) & (rng.random(m) < 0.5)          # unflagged inputs that reached the ErrP read
    a["epoch_reads"][reach | leak] = 1
    a["m10"][reach] = 1
    return a


def test_a1_leak_rule_and_assertion():
    rng = np.random.default_rng(21)
    a = _ns_arrays(rng)
    m = P.a1_masks(a)
    t01 = np.isin(a["tier"], (0, 1)) & (a["called"] > 0)
    assert (m["frozen"] == ((a["committed"] > 0) & (a["unatt"] > 0) & t01)).all()
    assert (m["extra"] == ((a["noreserve"] > 0) & (a["m10"] > 0) & t01)).all() and m["extra"].any()
    assert not (m["extra"] & m["frozen"]).any() and (m["a1"] == (m["frozen"] | m["extra"])).all()
    assert P.a1_check(a) == len(a["m10"])
    s = P.ns_sums(a, a["person"], 16)
    assert s["leak"].sum() == m["a1"].sum() and s["leak_frozen"].sum() == m["frozen"].sum()
    assert s["a1_extra"].sum() == m["extra"].sum() and s["n_res"].sum() == (a["noreserve"] == 0).sum()
    assert s["leak_res"].sum() == (m["frozen"] & (a["noreserve"] == 0)).sum() and s["n"].sum() == len(a["m10"])
    X = _f716()
    ref = X.RP.ns_sums_by(a, a["person"], 16)                    # the frozen fields are unchanged
    for f in ("n", "att", "conf", "calls", "ties"):
        assert np.array_equal(ref[f], s[f])
    assert np.array_equal(ref["leak"], s["leak_frozen"])
    bad = dict(a, m10=a["m10"].copy())
    bad["m10"][np.flatnonzero(a["noreserve"] == 0)[0]] = 1        # an m10 block on a slot with a reserve
    with pytest.raises(SystemExit, match="A1"):
        P.a1_check(bad)


def test_testing_grid_boolean():
    on = [np.round(np.random.default_rng(1).normal(0, 0.2, (50, 8)) * 128) / 128]
    off = [on[0] + 1e-4]
    assert P.on_grid(on, "unit", True) is True and P.on_grid(off, "unit", True) is False
    assert P.on_grid([np.array([[3.0, -127.0]])], "int8", True) is True
    assert P.on_grid(off, "unit", False) is None


# ---------------------------------------------------------------- prereg 13.1: floors, battery, fallback

def _ar2(rng, n=800, shift=0.0):
    """8-channel AR(2) EMG-like signal at 200 Hz; `shift` lowers the pole radius (a device shift)."""
    r, th = 0.9 - shift, 2 * np.pi * 40 / 200
    a1, a2 = 2 * r * np.cos(th), -r * r
    e = rng.normal(0, 1, (8, n + 50))
    e[1:] += 0.6 * e[:1]                                         # cross-channel correlation
    x = np.zeros_like(e)
    for t in range(2, e.shape[1]):
        x[:, t] = a1 * x[:, t - 1] + a2 * x[:, t - 2] + e[:, t]
    env = 1 + 0.5 * np.sin(np.linspace(0, 6, n + 50))[None]
    return (x * env)[:, 50:] / 30.0


def _feat(N, x):
    n = x.shape[1]
    lo = n // N.EPN_C.step - N.SPAN_BLOCKS
    g = N.g_features(x, lo, N.EPN_C)
    return N.feature_row(g, np.zeros(7))


def test_floor_battery_fallback_on_synthetic_people():
    X = _earlier()
    K7, RP, N = X.K7, X.RP, X.E.N
    import pfl_fit as F
    rng = np.random.default_rng(11)
    shifts = {0: 0.0, 1: 0.0, 2: 0.0, 3: 0.35}                    # person 3: a device shift
    act = {j: np.array([_feat(N, _ar2(rng, shift=s)) for _ in range(40)]) for j, s in shifts.items()}
    pooled = _pooled(np.vstack([act[j] for j in (0, 1, 2)]))
    b_lin = np.full(8, 0.05)
    lost_any = {}
    for j in shifts:
        own = P.at_q(pooled, act[j], GI)
        pf = P.pf_rule(pooled, own)
        assert P.is_looser(pf, pooled)
        q_all, sp_all, sr_all = [], [], []
        for kind in K7.TIER_A:
            g = P.gen("pfl_bat", P.M, (1, j, K7.KINDS.index(kind)))
            for _ in range(5):
                xp, _xr = RP.ns_input(kind, _ar2(rng, shift=shifts[j]), b_lin, g, 1.0, np.ones(10))
                f = _feat(N, xp)
                q_all.append(int(not np.isfinite(f).all()))      # the decoder refuses a non-finite input
                f = np.nan_to_num(f)
                sp_all.append(int(_nosignal(pooled, f[None])[0]))
                sr_all.append(int(_nosignal(pf, f[None])[0]))
        q_all, sp_all, sr_all = map(np.array, (q_all, sp_all, sr_all))
        assert P.sub_violations(sp_all, sr_all) == 0              # (a) PF flags within pooled flags
        assert not ((sr_all != 0) & (sp_all == 0)).any()
        lost_any[j] = int(P.lost_flags(q_all, sp_all, sr_all).sum())
        rules = dict(pooled=pooled, PF=pf, few_spans=False)
        bat = {"NS1": dict(lost_PF=lost_any[j])}
        adm = F.admit(bat, rules)
        if lost_any[j]:                                           # (b) a lost flag -> fallback to pooled
            assert not adm["admitted"] and adm["PF"] == P.pf_rule(pooled, None) and adm["reason"] == "lost flags"
        else:
            assert adm["admitted"] and adm["PF"] == pf
    # (c) a planted loose floor (g1 at -inf) loses the flags g1 alone sets, and the person falls back
    F0 = act[0].copy()
    F0[:, GI["g1"]] = pooled["floors"]["g1"] - 1.0               # inputs that only the g1 floor catches
    loose = P.pf_rule(pooled, dict(floors=dict(pooled["floors"], g1=-np.inf), ceils=dict(pooled["ceils"])))
    only_g1 = (F0[:, GI["g1"]] < pooled["floors"]["g1"]) & ~_nosignal(dict(loose), F0)
    assert only_g1.any(), "some inputs must sit beyond the g1 floor only"
    lost = P.lost_flags(np.zeros(len(F0), int), _nosignal(pooled, F0).astype(int), _nosignal(loose, F0).astype(int))
    assert lost.sum() == only_g1.sum() > 0
    adm = F.admit({"NS4": dict(lost_PF=int(lost.sum()))}, dict(pooled=pooled, PF=loose, few_spans=False))
    assert not adm["admitted"] and adm["PF"] == P.pf_rule(pooled, None)
    adm2 = F.admit({"NS4": dict(lost_PF=0)}, dict(pooled=pooled, PF=loose, few_spans=True))
    assert adm2["reason"] == "few spans" and adm2["PF"] == P.pf_rule(pooled, None)


# ---------------------------------------------------------------- reader (prereg 13.2)

def test_reader_code_check():
    src = (CARD / "pfl_read.py").read_text(encoding="utf-8")
    assert P.reader_check(src)["pass_"]
    for bad in (src + '\n\ndef leak(u):\n    return u["userInfo"]\n',
                src + '\n\ndef leak(u):\n    return u["extraInfo"]\n',
                src + '\n\ndef leak(u):\n    return u["groundTruthIndex"]\n',
                src + '\n\nP = "photo.png"\n',
                src + '\n\ndef leak(t):\n    return t["user" + "Info"]\n',
                src.replace('GATE["open"]', 'GATE["shut"]'),
                src.replace('"training"', '"testing_group"')):
        assert not P.reader_check(bad)["pass_"]
    assert P.reader_check(src + '\n\ndef leak(u, name):\n    return u[name]\n')["non_constant_struct_subscripts"] == 1


def test_reader_gate_blocks_before_g_op_and_testing_group(tmp_path):
    import pfl_read as RD
    RD.GATE["open"] = False
    with pytest.raises(SystemExit, match="G-F"):
        RD.read_part(tmp_path / "training" / "u" / "userData.mat", None, {})
    RD.GATE["open"] = True
    try:
        with pytest.raises(SystemExit, match="G-E"):
            RD.read_part(tmp_path / "testing" / "u" / "userData.mat", None, {})
    finally:
        RD.GATE["open"] = False


# ---------------------------------------------------------------- scoring, Holm, privacy (prereg 13.4)

REAL_F = ("N0", "N1", "N2", "N3", "WU0", "WU1", "WU2", "WU3", "WA0", "WA1", "WA2", "WA3", "conf", "comp", "lost_total",
          "active", "fv_right", "read_right", "SPU", "rest_slots", "spurious")
NS_F = ("n", "leak", "att", "conf", "calls", "ties", "leak_frozen", "leak_res", "n_res", "a1_extra")


def _sums(n, rng, wu1=0.0, lost=5.0):
    s = {f: rng.poisson(5, n).astype(float) for f in REAL_F}
    s["N1"] = np.full(n, 60.0)
    s["WU1"] = rng.binomial(60, wu1, n).astype(float) if wu1 else np.zeros(n)
    s["comp"] = np.full(n, 30.0)
    s["conf"] = np.full(n, 3.0)
    s["active"] = np.full(n, 300.0)
    s["lost_total"] = np.full(n, lost)
    return s


def _synthetic_P(d, n_d, rng, wu1=0.0, leak=0.0, lost_pf=0):
    K7 = _f716().K7
    Pd = dict(set=P.SETS[d], n_d=n_d, real={}, ns={}, lost_by_cause={}, sp_shares={})
    for arm in P.ARMS:
        Pd["real"][arm] = dict(errp=_sums(16, rng, wu1), emg=_sums(n_d, rng, wu1))
        Pd["lost_by_cause"][arm] = dict(no_call_rest_gate=3, wrong_call=1)
        Pd["sp_shares"][arm] = dict(n=4, committed_unattended=0.0, refused=0.25)
        for kind in K7.KINDS:
            Pd["ns"][(arm, kind)] = dict(
                errp={f: np.full(16, 300.0) if f == "n" else (np.full(16, leak * 300) if f == "leak" else np.zeros(16))
                      for f in NS_F},
                emg={f: np.full(n_d, 150.0) if f == "n" else (np.full(n_d, leak * 150) if f == "leak" else
                                                              np.zeros(n_d)) for f in NS_F})
    hv = dict(n=np.full(n_d, 750.0), **{f"lost_{r}": np.zeros(n_d) for r in ("PF", "G1", "R3", "OWN")})
    hv["lost_PF"][0] = lost_pf
    kinds = {k: dict(n=50, flagged=50, lost_PF=0, lost_G1=0, lost_R3=0, lost_OWN=0) for k in K7.TIER_A}
    Pd["extra"] = dict(
        heldout_vectors=hv, batteries=dict(admission=kinds, heldout=kinds),
        admission=dict(eligible=n_d, admitted=n_d - 2, fallback_few_spans=1, fallback_lost_flags=1, g1_fallback=0,
                       spans_min=30, spans_median=50.0, battery_sub_violations=0),
        diagnostic=dict(span_pool_pooled_rule=dict(n=100, any=3, g1_floor=dict(beyond=1, only=1))),
        SFR={f"soft_{r}": dict(by_tier={f"T{t}": dict(called=10, flagged=1) for t in range(4)},
                               spurious=dict(called=3, flagged=0)) for r in ("pooled", "PF", "G1", "R3")},
        counts=dict(emg_clusters=n_d, soft_confirms={a: 0 for a in P.ARMS}, no_signal_inputs=1000),
        reserves=dict(called_active_slots=4800, no_error_reserve=300),
        testing_grid=dict(on_grid=True, clusters_with_grid_rule=n_d, clusters_off_grid=0),
        **{"lambda": dict(cells=5, T1_infeasible=0)})
    return Pd


def _gates():
    return {g: True for g in ("G-S6", "G-E", "G-E2", "G-R9", "G-R10", "G-F", "G-BAT", "G-OP", "G-SUB", "G-I", "G-NC",
                              "G-SF", "G-S4")}


def _score(Ps, gates=None):
    import pfl_score as SC
    SC.bind(_f716().K7)
    return SC, SC.score_all(Ps, {d: (gates or {}).get(d, _gates()) for d in Ps}, 300, 200)


def test_lines_pass_and_fail():
    rng = np.random.default_rng(3)
    SC, out = _score({0: _synthetic_P(0, 19, rng), 1: _synthetic_P(1, 34, rng)})
    for h in ("H1", "H2", "H3"):
        assert out["holm"][h]["iut_pass"], (h, out["sets"])
        assert out["holm"][h]["label"] == "fresh repetitions, seen people, same session"
    _SC, bad = _score({0: _synthetic_P(0, 19, rng, wu1=0.2), 1: _synthetic_P(1, 34, rng, leak=0.01)})
    assert not bad["holm"]["H3"]["iut_pass"] and not bad["holm"]["H2"]["iut_pass"]
    _SC, b2 = _score({0: _synthetic_P(0, 19, rng), 1: _synthetic_P(1, 34, rng, lost_pf=1)})
    assert not b2["sets"]["gForce"]["parts"]["battery_each"]["pass_95"] and not b2["holm"]["H2"]["iut_pass"]
    assert b2["holm"]["H1"]["iut_pass"]                          # H1 has no battery part


def test_failed_line_enters_holm_with_p_one():
    rng = np.random.default_rng(7)
    g = _gates()
    g["G-SUB"] = False
    _SC, out = _score({0: _synthetic_P(0, 19, rng), 1: _synthetic_P(1, 34, rng)}, {1: g})
    for h in ("H1", "H2"):
        assert not out["holm"][h]["iut_pass"] and out["holm"][h]["p"] == 1.0 and out["holm"][h]["reading"] == "not shown"
    assert out["holm"]["H3"]["iut_pass"]
    _SC, o2 = _score({0: _synthetic_P(0, 19, rng), 1: _synthetic_P(1, 34, rng, lost_pf=1)})
    assert o2["holm"]["H2"]["p"] == 1.0                           # a failed count rule: p = 1 (S3)


def test_g_n_rule():
    rng = np.random.default_rng(4)
    Pd = _synthetic_P(1, 34, rng)
    Pd["real"]["C10"]["errp"]["N1"] = np.full(16, 10.0)          # 160 T1 slots < 300
    _SC, out = _score({1: Pd})
    assert not out["sets"]["gForce"]["G_N"]["pass_"] and not out["holm"]["H2"]["iut_pass"]


def test_persisted_sums_round_trip(tmp_path):
    rng = np.random.default_rng(8)
    Ps = {0: _synthetic_P(0, 19, rng), 1: _synthetic_P(1, 34, rng)}
    for d, v in Ps.items():
        (tmp_path / f"{d}.pkl").write_bytes(pickle.dumps(v, protocol=pickle.HIGHEST_PROTOCOL))
    back = {d: pickle.loads((tmp_path / f"{d}.pkl").read_bytes()) for d in Ps}
    _SC, a = _score(Ps)
    _SC, b = _score(back)
    C7 = _f716().C7
    assert C7.jbytes(a) == C7.jbytes(b)


def test_full_summary_passes_privacy_and_a_planted_row_is_refused():
    X = _f716()
    rng = np.random.default_rng(5)
    SC, sc = _score({0: _synthetic_P(0, 19, rng), 1: _synthetic_P(1, 34, rng)})
    top = dict(gates={s: _gates() for s in P.SETS},
               run=dict(G_R9=dict(pass_=True, C10_T1_k=23, C10_T1_n=796, DS_T1_k=12, DS_T1_n=796),
                        G_E=dict(structure=True, files=True, pass_=True),
                        G_E_file=dict(files_107=True, no_image=True, reader_check_training=True,
                                      reader_check_testing=True, gate_closed=True),
                        G_E2=dict(myo_decided=True, excluded_per_set={"myo": 0, "gForce": 1}),
                        G_F=dict(plan=True, folds=True), G_R10=dict(fits=53, equal=53),
                        operating_points_sha256="a" * 64, rules_and_lambda_sha256="b" * 64, n_replicates=5,
                        runtime_s=10, peak_ram_gb=1.0))
    doc = SC.summary_doc(sc, top)
    assert set(sc["holm"]) == {"H1", "H2", "H3"}
    assert X.K7.privacy_path(doc) is None, X.K7.privacy_path(doc)
    for plant in (lambda d: d["sets"]["gForce"]["report"]["admission"].__setitem__("person_7", 1),
                  lambda d: d["sets"]["myo"]["report"].__setitem__("per_cluster_lost", [0, 1, 0]),
                  lambda d: d["sets"]["myo"]["report"]["SFR"].__setitem__("R3", {"n": 1}),
                  lambda d: d["run"].__setitem__("operating_points_sha256", "not a digest")):
        d2 = pickle.loads(pickle.dumps(doc))
        plant(d2)
        assert X.K7.privacy_path(d2) is not None
    rows = sc["sets"]["gForce"]["parts"]["leak_variants"]
    assert set(rows) == {"A1", "frozen_rule", "reserve_only", "a1_extra"}
    assert "leak_variants_tier_A" in sc["sets"]["myo"]["report"] and "testing_grid" in sc["sets"]["myo"]["report"]
