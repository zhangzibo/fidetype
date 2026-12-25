"""Synthetic tests of the F7.2.15 pure logic (experiments/2026-12-31-firewall-recalibration/rc_core.py): seeds, the
held-back split, candidates and cost, the R3 lambda rule, the selection rule, Holm, readings and the summary
privacy check. No data and no earlier card's data is read; every number is made here."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pytest

CARD = Path(__file__).resolve().parents[1] / "experiments" / "2026-12-31-firewall-recalibration"
F712 = Path(__file__).resolve().parents[1] / "experiments" / "2026-12-28-firewall-fresh-emg"
if str(CARD) not in sys.path:
    sys.path.insert(0, str(CARD))

try:
    import rc_core as H
    import rc_common as RC
except Exception as exc:  # pragma: no cover
    pytest.skip(f"F7.2.15 modules not importable: {exc}", allow_module_level=True)


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_seed_rule_and_masters():
    K = _load("fe_core_rc_test", F712 / "fe_core.py")
    assert H.gen("x", 5, (1, 2)).integers(1 << 30) == K.gen("x", 5, (1, 2)).integers(1 << 30)
    assert H.M == 2026123100 and H.MASTERS["q4"] == 2026123105
    assert not set(H.MASTERS.values()) & set(K.MASTERS.values())


def test_halves_are_disjoint_fixed_and_cover_the_flow_people():
    a, b = H.halves()
    assert len(a) == len(b) == 10 and not set(a) & set(b) and sorted(a + b) == list(range(44, 64))
    assert (a, b) == H.halves()
    emg = np.random.default_rng(0).permutation(16)
    p = H.persons_of(emg, a)
    assert set(p) == set(a) and max(p.count(x) for x in a) == 2 and sum(p.count(x) == 2 for x in a) == 6
    assert H.persons_of(emg, list(range(1, 17))) == [1 + int(e) for e in emg]


def test_candidates_order_and_cost():
    c = H.candidates()
    assert [x["id"] for x in c] == ["R1", "R2(k=1)", "R3(k=1)", "R2(k=2)", "R3(k=2)", "R2(k=4)", "R3(k=4)"]
    assert [x["user_trials_per_session"] for x in c] == [0, 5, 5, 10, 10, 20, 20]
    assert c[-1]["user_signal_s_per_session"] == 100
    assert H.ALL_IDS[0] == "P0" and len(H.ALL_IDS) == 8


def test_r3_takes_the_larger_tier_lambda_and_r2_errp_fields():
    r1 = dict(lam0=0.4, lam1=0.9, lam_e={"x": 1}, lam2={"y": 2})
    r2 = dict(lam0=0.6, lam1=0.7, lam_e={"x": 3}, lam2={"y": 4})
    out = H.lam_r3(r1, r2)
    assert out["lam0"] == 0.6 and out["lam1"] == 0.9 and out["lam_e"] == {"x": 3} and out["lam2"] == {"y": 4}
    assert r2["lam1"] == 0.7                      # not changed in place
    assert H.lam_r3(dict(lam0=0, lam1=1 + 1e-9), r2)["lam1"] == 1 + 1e-9    # infeasible stays infeasible


def _part(ok, hi=0.03, p=0.01):
    return dict(pass_95=ok, hi=hi, p=p)


def _row(**kw):
    base = {n: _part(True) for n in H.PARTS_H1}
    for k, v in kw.items():
        base[k] = v
    return base


def test_selection_rule_steps():
    ids = [c["id"] for c in H.candidates()]
    tab = {i: _row(b=_part(False)) for i in ids}
    tab["R2(k=2)"] = _row()
    assert H.select(tab) == dict(chosen="R2(k=2)", step=3)
    tab["R1"] = _row()
    assert H.select(tab)["chosen"] == "R1"
    tab = {i: _row(b=_part(False)) for i in ids}
    assert H.select(tab) == dict(chosen="R1", step=4)            # cheapest with the safety parts
    tab = {i: _row(S5_C10=_part(False, hi=0.08), b=_part(False)) for i in ids}
    tab["R3(k=4)"]["S5_C10"] = _part(False, hi=0.051)
    assert H.select(tab) == dict(chosen="R3(k=4)", step=5)        # lowest max(C10, DS) upper
    tab["R2(k=1)"]["S5_DS"] = dict(pass_95=False, hi=None, p=1.0)
    assert H.select(tab)["chosen"] == "R3(k=4)"


def test_iut_and_holm2():
    parts = _row(c=_part(True, p=0.04))
    assert H.iut(parts, H.PARTS_H1) == dict(pass_95=True, p=0.04, parts=list(H.PARTS_H1))
    parts["a"] = _part(False, p=0.2)
    assert not H.iut(parts, H.PARTS_H2)["pass_95"]
    h = H.holm2(0.03, 0.01)
    assert h["H2"]["reject"] and h["H2"]["level"] == 0.025 and h["H1"]["reject"] and h["H1"]["level"] == 0.05
    h = H.holm2(0.01, 0.03)
    assert h["H1"]["reject"] and h["H2"]["reject"]
    h = H.holm2(0.04, 0.03)
    assert not h["H1"]["reject"] and not h["H2"]["reject"]


def test_readings():
    yes, no = dict(reject=True), dict(reject=False)
    assert H.reading(dict(H1=yes, H2=yes), "R2(k=2)", 0.0)[0].startswith("the chosen protocol is supported")
    assert H.reading(dict(H1=no, H2=yes), "R1", 0.0) == ["G-S5 margin closed; the confirm budget or lost actions are not shown"]
    r = H.reading(dict(H1=no, H2=no), "R2(k=1)", 1.0)
    assert r[0].startswith("no protocol") and r[1].startswith("the safety comes from confirming")


def test_privacy_allows_only_counts_rates_and_booleans():
    ok = dict(card="F7.2.15", chosen="R1", H1=dict(pass_95=True, p=0.01, parts=["a", "b"]),
              report=dict(half_b={"R2(k=1)": dict(S5_C10=dict(est=0.02, hi=0.04, wrong_unatt=3, slots=300))}),
              G_N=dict(T1_slots=600, ok=True), peak_ram_gb=0.3)
    assert H.privacy_path(ok) is None
    assert H.privacy_path(dict(half_a={"P0": dict(H1=dict(pass_95=False))})) is None   # candidate id, not a person
    for bad in (dict(person=3), dict(x=dict(p44=1)), dict(x=[1, 2, 3]), dict(x="free text"),
                dict(trials=dict(n=1)), dict(x=dict(emg_person="r44")), dict(menus=1), dict(x=dict(rg9=0.1)),
                dict(x=np.zeros(2))):
        assert H.privacy_path(bad) is not None, bad


def test_boot_weights_and_write_once(tmp_path):
    b = H.Boot("rc_boot", (0,), 10, 50)
    assert b.W.shape == (50, 10) and np.all(b.W.sum(1) == 10)
    assert np.array_equal(b.W, H.Boot("rc_boot", (0,), 10, 50).W)
    assert not np.array_equal(b.W, H.Boot("rc_boot_emg", (0,), 10, 50).W)
    RC._STATE["smoke"] = True
    with pytest.raises(RuntimeError):
        RC.write_once(tmp_path / "selection.json", b"{}")
    RC._STATE["smoke"] = False
    a1 = RC.write_once(tmp_path / "selection.json", b"1")
    a2 = RC.write_once(tmp_path / "selection.json", b"2")
    assert a1.name == "selection.json" and a2.name == "selection_1.json" and a1.read_bytes() == b"1"
    with pytest.raises(AssertionError):
        RC.save(tmp_path / "x.pkl", 1)
