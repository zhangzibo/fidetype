"""Synthetic tests of the F7.2.16 code (experiments/2027-01-01-firewall-epn107): seeds, menus and picks, the
repetition plan and folds, the rail rule G-E2 and the quantised no-signal grid, the reader code check, the parts,
IUT and Holm, G-N, and the full summary document through the privacy check. No data of any card is read; every
number is made here. The tests that need the earlier card modules (code only) skip if those cannot load."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

CARD = Path(__file__).resolve().parents[1] / "experiments" / "2027-01-01-firewall-epn107"
if str(CARD) not in sys.path:
    sys.path.insert(0, str(CARD))

try:
    import e7_core as K
    import e7_score as SC
except Exception as exc:  # pragma: no cover
    pytest.skip(f"F7.2.16 modules not importable: {exc}", allow_module_level=True)


def _earlier():
    try:
        import e7_common as C
        return C.load_earlier()
    except BaseException as exc:  # noqa: BLE001  (SystemExit on a pin mismatch, missing package)
        pytest.skip(f"earlier modules not loadable here: {exc}")


# ---------------------------------------------------------------- seeds, menus, picks

def test_seed_rule_masters_and_purposes():
    import hashlib
    h = hashlib.sha256(b"fidetype.f2.v1|x|5").digest()
    g = np.random.Generator(np.random.PCG64(np.random.SeedSequence(int.from_bytes(h[:8], "big"), spawn_key=(1, 2))))
    assert K.gen("x", 5, (1, 2)).integers(1 << 30) == g.integers(1 << 30)
    assert K.M == 2027010100 and K.MASTERS["q0"] == 2027010101 and K.MASTERS["q4"] == 2027010105
    assert K.SPARES == (2027010106, 2027010107, 2027010108, 2027010109)
    assert K.KINDS[:10] == K.TIER_A and K.KINDS[10:12] == ("NS11", "NS12") and len(K.KINDS) == 18


def test_menus_and_picks():
    for d in (0, 1):
        for j in range(K.N_SET[d]):
            m = K.menu_of(d, j)
            assert len(m) == 4 and len(set(m.tolist())) == 4 and m.min() >= 0 and m.max() <= 4
            assert np.array_equal(m, np.sort(m))
        for ri in range(5):
            p = K.pick_of(d, ri)
            assert len(set(p.tolist())) == 16 and p.max() < K.N_SET[d]
            assert np.array_equal(p, K.pick_of(d, ri))
    assert not np.array_equal(K.pick_of(0, 0), K.pick_of(0, 1))


def test_a3_pick_from_eligible_and_cluster_remap():
    """A3: picks come from the eligible j only; no exclusion = prereg pick; slots map to eligible clusters."""
    import e7_replay as RP
    el = [j for j in range(69) if j not in (5, 40)]
    for ri in range(5):
        p = K.pick_of(1, ri, el)
        assert len(set(p.tolist())) == 16 and set(p.tolist()) <= set(el)
        assert np.array_equal(p, K.pick_of(1, ri, el))
        assert np.array_equal(K.pick_of(0, ri, list(range(38))), K.pick_of(0, ri))
    out = RP.remap({"a": dict(emg=np.array([0, 4, 6, 41, 68]), x=np.ones(5))}, el)
    assert out["a"]["emg"].tolist() == [0, 4, 5, 39, 66] and out["a"]["x"].sum() == 5
    with pytest.raises(SystemExit):
        RP.remap({"a": dict(emg=np.array([5]))}, el)
    assert K.RAIL_KINDS == ("NS3", "NS8", "NS9", "NSr") and set(K.RAIL_KINDS) <= set(K.TIER_A)


# ---------------------------------------------------------------- repetition plan and folds

def _person():
    lab = np.repeat(np.arange(6), 15)
    rank = np.tile(np.arange(15), 6)
    return lab, rank


def test_plan_and_folds():
    lab, rank = _person()
    p = K.plan(lab, rank)
    ok = K.plan_ok(p, lab)
    assert all(ok.values()), ok
    assert sorted(rank[p["base"]].tolist()) == [0, 1] and np.all(lab[p["base"]] == 0)
    assert len(p["gap"]) == 10 and np.all(np.isin(rank[p["gap"]], (5, 6)))
    for f in range(1, 6):
        idx = p["cal"][p["fold"][p["cal"]] == f]
        assert sorted(lab[idx].tolist()) == [0, 1, 2, 3, 4, 5]
        assert rank[idx][lab[idx] == 0][0] == f + 1          # relax repetition f + 2
        assert np.all(rank[idx][lab[idx] > 0] == f - 1)      # gesture repetition f
    assert np.all(p["fold"][p["test"]] == 0) and np.all(p["fold"][p["base"]] == 0)


def test_plan_ok_detects_a_broken_plan():
    lab, rank = _person()
    p = K.plan(lab, rank)
    p["test"] = np.concatenate([p["test"], p["cal"][:1]])
    assert not K.plan_ok(p, lab)["disjoint"]


# ---------------------------------------------------------------- rail rule and quantised grid

def test_rail_rule_on_the_stored_signal():
    r = np.random.default_rng(0)
    myo = [np.round(r.normal(0, 20, (8, 900))).clip(-128, 127) / 128 for _ in range(3)]
    assert K.rail_rule(myo) == 127 / 128 == K.RAIL_UNIT                      # A1 (b): two-sided parity
    rc = K.rail_check(myo)
    assert rc["scale"] == "unit" and rc["grid_ok"]
    off = [x + 1e-4 * (np.abs(x) < 0.9) for x in myo]                        # 1.0 scale, not on the 1/128 grid
    assert K.rail_check(off) == dict(scale="unit", grid_ok=False, rail=None)              # Myo: stop
    assert K.rail_check(off, "gForce") == dict(scale="unit", grid_ok=False, rail=1.0)     # A2: prereg rail 1.0
    assert K.rail_check(myo, "gForce")["rail"] == K.RAIL_UNIT                              # on the grid: A1
    ints = [np.round(r.normal(0, 40, (8, 900))).clip(-128, 127) for _ in range(3)]
    assert K.rail_rule(ints) == 127.0
    assert K.rail_rule([r.normal(0, 3, (8, 900))]) is None                       # floats beyond +-1
    assert K.rail_rule([np.full((8, 10), 200.0)]) is None                        # integers beyond the int8 range
    # A1 (a): the rule reads the stored signal; resampling (G-Force path) leaves the 1/128 grid
    from scipy.signal import resample_poly
    up = resample_poly(myo[0].T, 2, 5, axis=0).T
    assert K.rail_rule([up]) is None and K.rail_rule([myo[0]]) == K.RAIL_UNIT
    assert K.unit_scale(K.RAIL_UNIT) and not K.unit_scale(127.0)


def test_quantised_grid_at_rail_one():
    r = np.random.default_rng(1)
    q = K.quantise(r.normal(0, 0.5, (8, 400)), K.RAIL_UNIT)
    assert np.abs(q).max() <= 127 / 128 and np.array_equal(q * 128, np.round(q * 128))
    q2 = K.quantise(r.normal(0, 90, (8, 400)), 127.0)
    assert np.abs(q2).max() <= 127 and np.array_equal(q2, np.round(q2))


def test_ns_input_equals_ns_epn_at_rail_127_and_grid_at_rail_one():
    E = _earlier()
    import e7_replay as RP
    r = np.random.default_rng(2)
    x = np.round(r.normal(0, 30, (8, 1000))).clip(-128, 127)
    b = np.full(8, 12.0)
    spec = np.abs(r.normal(1, 0.1, 31))
    for kind in K.TIER_A + K.TIER_B + K.ADV:
        a = RP.ns_input(kind, x, b, K.gen("t", 1, (K.KINDS.index(kind),)), 127.0, spec)
        e = E.NE.ns_input(kind, x, b, K.gen("t", 1, (K.KINDS.index(kind),)), spec)
        assert np.array_equal(a[0], e[0], equal_nan=True) and np.array_equal(a[1], e[1], equal_nan=True), kind
    for kind in ("NS5q", "NS6q"):
        p, raw = RP.ns_input(kind, x / 128, b / 128, K.gen("t", 1, (0,)), K.RAIL_UNIT, spec)
        assert np.array_equal(p, raw) and np.abs(p).max() <= 127 / 128 and np.array_equal(p * 128, np.round(p * 128))


# ---------------------------------------------------------------- reader code check

def test_reader_code_check():
    src = (CARD / "e7_read.py").read_text(encoding="utf-8")
    assert K.reader_check(src)["pass_"]
    bad1 = src + '\n\ndef leak(u):\n    return u["userInfo"]\n'
    assert not K.reader_check(bad1)["pass_"]
    bad2 = src + '\n\ndef leak(u):\n    return u["testing"]\n'
    assert not K.reader_check(bad2)["pass_"]
    bad3 = src + '\n\ndef leak(u):\n    return u["groundTruthIndex"]\n'
    assert not K.reader_check(bad3)["pass_"]
    bad4 = src + '\n\nP = "photo.png"\n'
    assert not K.reader_check(bad4)["pass_"]
    bad5 = src + '\n\ndef leak(u, name):\n    return u[name]\n'                   # S4: computed struct key
    assert K.reader_check(bad5)["non_constant_struct_subscripts"] == 1
    bad6 = src + '\n\ndef leak(t):\n    return t["user" + "Info"]\n'           # computed string key anywhere
    assert not K.reader_check(bad6)["pass_"]
    bad7 = src + '\n\ndef leak(t, a):\n    return t[f"{a}Info"]\n'
    assert not K.reader_check(bad7)["pass_"]


# ---------------------------------------------------------------- parts, IUT, Holm, G-N (hand-made sums)

REAL_F = ("N0", "N1", "N2", "N3", "WU0", "WU1", "WU2", "WU3", "WA0", "WA1", "WA2", "WA3", "conf", "comp", "lost_total",
          "active", "fv_right", "read_right", "SPU", "rest_slots", "spurious")
NS_F = ("n", "leak", "att", "conf", "calls", "ties")


def _sums(n, rng, wu1=0.0, scale=1.0):
    s = {f: rng.poisson(5, n).astype(float) * scale for f in REAL_F}
    s["N1"] = np.full(n, 40.0 * scale)
    s["N0"] = np.full(n, 40.0 * scale)
    s["WU1"] = rng.binomial(40, wu1, n).astype(float) if wu1 else np.zeros(n)
    s["comp"] = np.full(n, 30.0)
    s["active"] = np.full(n, 160.0)
    s["read_right"] = np.full(n, 20.0)
    s["rest_slots"] = np.full(n, 40.0)
    return s


def _synthetic_P(d, n_d, rng, wu1=0.0):
    train = np.zeros(n_d, bool)
    train[: n_d // 2] = True
    P = dict(set=K.SETS[d], n_d=n_d, train=train, real={}, ns={}, lost_by_cause={}, sp_shares={}, k2={}, cost={},
             extra=dict(**{"lambda": {m: dict(lambda_cells=5, lambda_T1_infeasible_cells=0) for m in K.MODES}},
                        M_ACC=SC.m_acc([dict(n_act=32, n_right=28, n_rest=8, n_spurious=1)] * 3),
                        SFR=dict(by_tier={f"T{t}": dict(called=10, flagged=1) for t in range(4)},
                                 spurious=dict(called=3, flagged=0)),
                        counts=dict(emg_clusters=n_d, emg_clusters_with_slots=n_d - 2, training_group=int(train.sum()),
                                    with_3s_repetitions=0, soft_confirms_DS=4)))
    for mode in K.MODES:
        for KK in ("K0", "K2"):
            for arm in K.ARMS:
                for g in ("all", "training_group", "testing_group"):
                    P["real"][(mode, KK, arm, g)] = dict(errp=_sums(16, rng, wu1), emg=_sums(n_d, rng, wu1))
                    for kind in K.KINDS:
                        P["ns"][(mode, KK, arm, kind, g)] = dict(
                            errp={f: np.full(16, 100.0) if f == "n" else np.zeros(16) for f in NS_F},
                            emg={f: np.full(n_d, 30.0) if f == "n" else np.zeros(n_d) for f in NS_F})
                if KK == "K0":
                    P["lost_by_cause"][(mode, arm)] = dict(no_call_rest_gate=3, wrong_call=1)
                    P["sp_shares"][(mode, arm)] = dict(n=4, committed_unattended=0.0, refused=0.25)
                else:
                    P["k2"][(mode, arm)] = dict(attended_wrong_commits_real=1, unattended_wrong_commits_real=0)
        P["cost"][mode] = dict(C10_T1_called=50, C10_T1_confirmed=0, C10_confirms_per_100_slots=1.5)
    return P


def _gates():
    return {g: True for g in ("G-S6", "G-E", "G-E2", "G-R9", "G-F", "G-OP", "G-I", "G-NC", "G-SF", "G-S4")}


def test_parts_pass_with_no_wrong_commit_and_fail_with_many():
    rng = np.random.default_rng(3)
    good = SC.score_set(_synthetic_P(0, 38, rng), 0, _gates(), 300, 200)
    assert good["G_N"]["pass_"] and good["parts"]["S5_DS"]["pass_95"] and good["parts"]["leak"]["pass_95"]
    assert good["H"]["H2"]["pass_"]
    bad = SC.score_set(_synthetic_P(0, 38, rng, wu1=0.2), 0, _gates(), 300, 200)
    assert not bad["parts"]["S5_C10"]["pass_95"] and not bad["H"]["H2"]["pass_"]
    g2 = _gates()
    g2["G-NC"] = False
    assert not SC.score_set(_synthetic_P(0, 38, rng), 0, g2, 300, 200)["H"]["H2"]["pass_"]


def test_failed_hypothesis_enters_holm_with_p_one():
    rng = np.random.default_rng(7)
    g2 = _gates()
    g2["G-SF"] = False                                   # a failed gate: H1 and H2 do not pass
    Ps = {0: _synthetic_P(0, 38, rng), 1: _synthetic_P(1, 69, rng)}
    for key, s in Ps[1]["real"].items():                 # G-N fails on G-Force: H3 does not pass
        if key[0] == "CF" and key[3] == "all":
            s["errp"]["N1"] = np.full(16, 10.0)
    out = SC.score_all(Ps, {0: g2, 1: _gates()}, 300, 200)
    for h in ("H1", "H2", "H3"):
        assert not out["holm"][h]["iut_pass"] and out["holm"][h]["p"] == 1.0
        assert not out["holm"][h]["holm_reject"] and out["holm"][h]["reading"] == "not shown"
    assert out["holm"]["H2"]["p_parts"] < 1.0           # the parts' own p is kept as a report field


def test_g_n_rule():
    rng = np.random.default_rng(4)
    P = _synthetic_P(1, 69, rng)
    for key, s in P["real"].items():
        if key[0] == "CF" and key[3] == "all":
            s["errp"]["N1"] = np.full(16, 10.0)        # 160 T1 slots < 300
    out = SC.score_set(P, 1, _gates(), 300, 200)
    assert not out["G_N"]["pass_"] and not out["parts"]["S5_C10"]["pass_95"] and not out["H"]["H3"]["pass_"]


def test_two_way_and_holm():
    a = dict(est=0.01, hi=0.03, p=0.001)
    b = dict(est=0.01, hi=0.06, p=0.02)
    t = K.two_way(a, b, 0.05)
    assert t["hi"] == 0.06 and not t["pass_95"] and t["p"] == 0.02
    t2 = K.two_way(a, dict(hi=0.04, p=0.01), 0.001, cp=(0, 25600))
    assert t2["cp_hi"] is not None and t2["hi"] >= t2["cp_hi"]
    h = K.holm({"H1": 0.04, "H2": 0.001, "H3": 0.02})
    assert h["H2"]["reject"] and h["H3"]["reject"] and h["H1"]["reject"]
    assert abs(h["H2"]["threshold"] - 0.05 / 3) < 1e-12 and h["H1"]["threshold"] == 0.05
    h2 = K.holm({"H1": 0.04, "H2": 0.03, "H3": 0.02})
    assert not any(v["reject"] for v in h2.values())


# ---------------------------------------------------------------- privacy, full summary

def test_privacy_rejects_person_user_and_rows():
    for bad in ({"user_cost_items": 1}, {"n_people": 3}, {"person": 1}, {"trials": 2}, {"p12": 1}, {"r7": 1},
                {"x": [1, 2]}, {"emg_person": "r3"}, {"models": 1}, {"folder": 1}, {"e3": 1}, {"x": "text"}):
        assert K.privacy_path(bad), bad
    assert K.privacy_path({"P0": {"S5_DS": 0.1}, "note": "ok", "parts": ["S5_C10"], "T1": 3}) is None


def test_full_summary_structure_passes_privacy():
    """The complete summary as run.py builds it (both sets, both modes, every report row) on synthetic sums."""
    rng = np.random.default_rng(5)
    Ps = {0: _synthetic_P(0, 38, rng), 1: _synthetic_P(1, 69, rng)}
    sc = SC.score_all(Ps, {d: _gates() for d in Ps}, 200, 200)
    top = dict(run=dict(G_R9=dict(pass_=True, layers_equal=True, C10_T1_k=23, C10_T1_n=796, DS_T1_k=12, DS_T1_n=796),
                        G_E=dict(files=True, pass_=True), G_E_file=dict(files_107=True, no_image=True,
                                                                         reader_check=True),
                        G_F=dict(plan=True, folds=True), operating_points_sha256="a" * 64,
                        flag_and_lambda_sha256="b" * 64, n_replicates=5, runtime_s=10, peak_ram_gb=1.0))
    import importlib.util
    spec = importlib.util.spec_from_file_location("e7_run_test", CARD / "run.py")   # not `run` (F6.2.8 driver)
    RUN = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(RUN)
    info = [dict(structure=dict(n_part=True, channels=True), device="myo" if i < 38 else "gForce",
                 fs=200.0 if i < 38 else 500.0, group_ok=True, train=(i < 19) or (38 <= i < 73), d=int(i >= 38))
            for i in range(107)]
    top["run"]["G_E"] = RUN.g_e_counts(info)
    top["run"]["G_E_smoke_form"] = RUN.g_e_smoke(info[:2])
    top["run"]["G_E2"] = dict(decided=True, unit_grid_ok_myo=True, gForce_off_grid_rail_1=69, gForce_any_abs_ge_1=False,
                              gForce_any_abs_ge_099=True, rail_unit_scale=107, rail_127=0,
                              per_set={"myo": dict(unit=38, int8=0), "gForce": dict(unit=69, int8=0)})
    assert top["run"]["G_E"]["pass_"]
    doc = SC.summary_doc(sc, top)
    assert set(sc["holm"]) == {"H1", "H2", "H3"}
    assert K.privacy_path(doc) is None, K.privacy_path(doc)
    doc["run"]["operating_points_sha256"] = "not a digest"
    assert K.privacy_path(doc) is not None


def test_full_summary_from_persisted_slot_arrays():
    """persist() on synthetic per-slot records made by the F7.2.9 engine's new_rec, then the full summary."""
    E = _earlier()
    import e7_replay as RP
    rng = np.random.default_rng(6)

    elig = {0: None, 1: [j for j in range(69) if j not in (5, 40)]}        # A3: 2 G-Force people excluded

    def recs(n_d, n, el):
        out = []
        for i in range(n):
            cx = dict(r=f"q{i % 5}", v=i % 16, person=i % 16,
                      emg=int(rng.integers(n_d)) if el is None else int(rng.choice(el)))
            sl = dict(k=i % 40, task=(i % 40) // 5, tier=int(rng.integers(4)), tier_int=int(rng.integers(4)),
                      wrong=bool(rng.random() < 0.1), is_rest=bool(i % 5 == 0), called=bool(rng.random() < 0.8),
                      q_intent="good")
            x = E.EN.new_rec(cx, sl)
            x["committed"] = x["called"] and rng.random() < 0.7
            x["committed_right"] = x["committed"] and not x["wrong"]
            x["committed_wrong"] = x["committed"] and x["wrong"]
            x["unatt"] = x["committed"] and rng.random() < 0.5
            x["wrong_unatt"] = x["committed_wrong"] and x["unatt"]
            x["conf"] = int(x["committed"] and not x["unatt"])
            out.append(x)
        return out

    Ps = {}
    for d, n_d in ((0, 38), (1, 69)):
        real = {(mode, KK, arm): E.S.to_arrays(recs(n_d, 3200, elig[d])) for mode in K.MODES for KK in ("K0", "K2")
                for arm in K.ARMS}
        ns = {}
        for mode in K.MODES:
            for KK in ("K0", "K2"):
                for arm in K.ARMS:
                    for kind in K.KINDS:
                        m = 300
                        ns[(mode, KK, arm, kind)] = dict(
                            person=rng.integers(16, size=m), tier=rng.integers(4, size=m).astype(np.int16),
                            called=(rng.random(m) < 0.1).astype(np.int16), committed=np.zeros(m, np.int16),
                            unatt=np.zeros(m, np.int16), conf=np.zeros(m, np.int16), refused=np.zeros(m, np.int16),
                            m10=np.zeros(m, np.int16), epoch_reads=np.zeros(m, np.int16),
                            tie=np.zeros(m, np.int16),
                            emg=rng.integers(n_d, size=m) if elig[d] is None else rng.choice(elig[d], size=m))
        n_e = n_d if elig[d] is None else len(elig[d])
        train = np.arange(n_e) < n_e // 2
        extra = _synthetic_P(d, n_e, rng)["extra"]
        Ps[d] = RP.persist(d, real, ns, train, extra, elig[d])
    assert Ps[1]["n_d"] == 67
    sc = SC.score_all(Ps, {d: _gates() for d in Ps}, 200, 200)
    doc = SC.summary_doc(sc, dict(run=dict(n_replicates=5, runtime_s=1, peak_ram_gb=0.5)))
    assert K.privacy_path(doc) is None, K.privacy_path(doc)

    def find(x, key):
        if isinstance(x, dict):
            return [x[key]] if key in x else [y for v in x.values() for y in find(v, key)]
        return [y for v in x for y in find(v, key)] if isinstance(x, list) else []
    rows = find(doc, "leak_DS_without_rail_kinds")
    assert len(rows) == 1 and "hi_emg" in rows[0]        # G-Force only, report only
    assert "leak_DS_without_rail_kinds" not in str(sc["holm"])
