"""P19-05 precondition C3: tests of the pure rules (mpdlib.py) and the drop-score file. No torch; CPU only.

Run (repo root): .venv\\Scripts\\python.exe -I -m pytest -q experiments/2026-12-11-multi-person-decoder/test_mpdlib.py
Tests that need local derived data skip when the data are missing.
"""
import hashlib
import json
import os
import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import make_drop_score as mds  # noqa: E402
import mpdlib as L  # noqa: E402

CFG = json.loads((HERE / "config.json").read_text(encoding="utf-8"))
DATA = Path(os.environ.get("FIDETYPE_BCI_DATA", str(Path.home() / "bci-data")))
OWN_ITEMS = DATA / "derived" / "2026-12-11-per-person-input-layer" / "own" / "items.json"
ROWS = DATA / "derived" / "2026-12-11-multi-person-decoder" / "inputs" / "t15_rows_a.json"


# --- configuration = pre-registration ---------------------------------------------------------------------------------

def test_config_matches_preregistration():
    assert CFG["ks"] == [200, 100, 50, 25]
    assert CFG["seeds"] == [1, 2]
    assert CFG["steps"] == {"L": 600, "J": 1000, "O": 1500}
    assert CFG["cap_core_h"] == 10.0
    assert CFG["checkpoint_minutes"] == 4
    r = CFG["recipe"]
    assert r["L"] == {"lr_input": 0.001, "lr_top": 0.0003, "batch": 32}
    assert r["J"] == {"lr_input": 0.001, "lr_rest": 0.0001, "batch_target": 22, "batch_source": 10}
    assert r["O"] == {"lr": 0.001, "batch": 32}
    assert r["warmup"] == 100 and r["weight_decay"] == 0.001 and r["grad_clip"] == 10.0 and r["input_dropout"] == 0.2
    assert CFG["pilot"]["k"] == 100 and CFG["pilot"]["n_dev"] == 400 and CFG["pilot"]["m_grid"] == [0.5, 1.0, 2.0]
    assert CFG["ofull"]["epochs"] == 120 and CFG["ofull"]["batch"] == 64
    assert CFG["t12"]["expected"] == {"calibration_train": 5100, "gate_pool": 1120, "test": 3440, "test_train": 2800,
                                      "phase_c": 3080}


def test_preregistration_hash_matches_config_and_sidecar():
    b = (HERE / "preregistration.md").read_bytes().replace(b"\r\n", b"\n")
    h = hashlib.sha256(b).hexdigest()
    assert h == CFG["preregistration_sha256"]
    assert (HERE / "preregistration.md.sha256").read_text(encoding="utf-8").split()[0] == h


def test_core_only_units_and_order():
    u = L.core_units()
    ids = [x["id"] for x in u]
    assert ids[:2] == ["Z", "OFULL-s1"]
    assert not any(x.startswith(("JFULL", "OFULL-s2", "D2")) for x in ids)  # D-36 Q2: no optional stage
    s1 = ids[2:2 + 13]
    assert s1 == ["L-200-s1", "J-200-s1", "O-200-s1", "LLONG-200-s1", "L-100-s1", "J-100-s1", "O-100-s1",
                  "L-50-s1", "J-50-s1", "O-50-s1", "L-25-s1", "J-25-s1", "O-25-s1"]
    assert ids[-3:] == ["LIN-200-s1", "LSHUF-200-s1", "JSHUF-200-s1"]
    after = {x["id"]: x["after"] for x in u}
    assert after["J-50-s2"] == "L-50-s2" and after["JSHUF-200-s1"] == "LSHUF-200-s1"
    assert len(ids) == 2 + 13 * 2 + 3


def test_torch_seeds():
    assert L.torch_seed(1, "L") == 101 and L.torch_seed(2, "O") == 203 and L.torch_seed(1, "OFULL") == 104
    assert L.torch_seed(1, "JSHUF") == 108 and L.torch_seed(1, "LIN") == 107 and L.torch_seed(2, "LLONG") == 206


# --- draws and splits ---------------------------------------------------------------------------------------------------

def test_nested_draws():
    pool = [(j, "train", i) for j in range(16) for i in range(40)]
    d = L.nested_draws(list(reversed(pool)), 1, [200, 100, 50, 25])
    assert set(d[25]) <= set(d[50]) <= set(d[100]) <= set(d[200])
    assert [len(d[k]) for k in (25, 50, 100, 200)] == [25, 50, 100, 200]
    perm = np.random.default_rng(1001).permutation(len(pool))
    assert d[200] == [sorted(pool)[i] for i in perm[:200]]  # sorted by (session, trial), rng 1000 + seed
    assert L.nested_draws(pool, 1, [50]) == {50: d[50]}
    assert L.nested_draws(pool, 2, [50])[50] != d[50]
    with pytest.raises(ValueError):
        L.nested_draws(pool[:10], 1, [25])


def test_split_builder_no_test_item_in_training_or_gate():
    counts = [{"train": 30, "val": 4, "pool": 4} for _ in range(24)]
    r = L.roles([f"s{j}" for j in range(24)], counts, 16)
    assert len(r["calibration"]) == 16 * 30 and len(r["gate_pool"]) == 16 * 8 and len(r["test"]) == 8 * 38
    assert all(j < 16 for j, _, _ in r["calibration"] + r["gate_pool"])
    assert all(j >= 16 for j, _, _ in r["test"])
    assert L.check_disjoint({"cal": r["calibration"], "gate": r["gate_pool"]}, {"test": r["test"]}) == []
    leak = r["calibration"] + [r["test"][0]]
    assert L.check_disjoint({"cal": leak}, {"test": r["test"]}) == ["1 items of cal are in test"]


def test_stream_check_block_phase_c():
    n = {"train": 360, "val": 40, "pool": 40}
    chk, phc = L.check_and_phase_c(n)
    assert len(chk) == 45 and all(p == "train" for p, _ in chk) and len(phc) == 395
    assert phc[-1] == ("pool", 39) and phc[315] == ("val", 0)
    c2, p2 = L.secondary_layout(n)
    assert len(c2) == 45 and len(p2) == 35 and p2[0] == ("pool", 5)


def test_eligibility_rule_v2():
    assert L.v2_ctc_ok(32 + 4 * 9, 10) and not L.v2_ctc_ok(32 + 4 * 9, 11) and not L.v2_ctc_ok(500, 0)


def test_shuffled_pairs_feasible_only():
    nb = [100, 100, 100, 20]
    nl = [5, 5, 5, 30]

    def ok(b, n):
        return (b - 17) // 4 + 1 >= n

    pairs = L.shuffled_pairs(nb, nl, 1, ok)
    assert all(ok(nb[a], nl[b]) for a, b in pairs)
    assert pairs == L.shuffled_pairs(nb, nl, 1, ok)  # default_rng(2000 + seed): deterministic


# --- budget and cut order -------------------------------------------------------------------------------------------------

def _hours(h):
    return lambda u: h.get(u["arm"], 0.0)


def test_cut_order_applied_in_order_until_fit():
    units = L.core_units()
    h = {"Z": 0.05, "OFULL": 2.1, "L": 0.2, "J": 0.3, "O": 0.35, "LLONG": 0.4, "LIN": 0.2, "LSHUF": 0.2, "JSHUF": 0.3}
    full = sum(_hours(h)(u) for u in units)
    # cap just below the full projection: only cut group 0 is needed
    r = L.apply_cuts(units, _hours(h), 1.0, 1.0 + full - 0.1, L.cut_groups())
    assert [c["group"][0] for c in r["cuts"]] == ["0"] and r["fits"]
    assert "LIN-200-s1" not in [u["id"] for u in r["kept"]]
    # tighter: groups 0, 1, 2 in order
    cap = 1.0 + full - 0.7 - (0.2 + 0.3 + 0.35) - 0.5
    r = L.apply_cuts(units, _hours(h), 1.0, cap, L.cut_groups())
    assert [c["group"][0] for c in r["cuts"]] == ["0", "1", "2"]
    kept = [u["id"] for u in r["kept"]]
    assert "L-25-s2" not in kept and "J-50-s2" not in kept and "LLONG-200-s2" in kept and "L-25-s1" in kept
    # impossible: all four groups removed, still too long -> fits False (job stops, exit 5)
    r = L.apply_cuts(units, _hours(h), 1.0, 2.0, L.cut_groups())
    assert [c["group"][0] for c in r["cuts"]] == ["0", "1", "2", "3"] and not r["fits"]
    # no cut needed
    r = L.apply_cuts(units, _hours(h), 0.0, 100.0, L.cut_groups())
    assert r["cuts"] == [] and r["fits"] and len(r["kept"]) == len(units)


def test_unit_steps_and_hours():
    m = {"L": 2.0, "J": 1.0, "O": 0.5}
    b = {"L": 600, "J": 1000, "O": 1500}
    assert L.unit_steps("L", m, b) == 1200 and L.unit_steps("LLONG", m, b) == 2200 and L.unit_steps("O", m, b) == 750
    assert L.unit_steps("JSHUF", m, b) == 1000 and L.unit_steps("Z", m, b) == 0
    u = {"arm": "L"}
    assert L.unit_hours(u, m, b, {"L": 0.5}, 36.0, 0) == pytest.approx((1200 * 0.5 + 36) / 3600)
    assert L.unit_hours({"arm": "LSHUF"}, m, b, {"L": 0.5}, 36.0, 0) == pytest.approx(1200 * 0.5 / 3600)


def test_cap_check():
    assert L.may_start(9.0, 0.9, 10.0) and not L.may_start(9.5, 0.6, 10.0)


def test_choose_m_tie_rule():
    assert L.choose_m({0.5: 0.80, 1.0: 0.70, 2.0: 0.66}) == 2.0
    assert L.choose_m({0.5: 0.80, 1.0: 0.664, 2.0: 0.660}) == 1.0  # difference < 0.005 -> smaller m
    assert L.choose_m({0.5: 0.70, 1.0: 0.70, 2.0: 0.70}) == 0.5


# --- guard: bounds, gate, labels ---------------------------------------------------------------------------------------

def test_cp_bounds():
    from scipy.stats import beta
    assert L.cp_upper(0, 59) < 0.05 < L.cp_upper(0, 58)  # 59 commits, 0 wrong: the minimum for UB95 < 0.05
    assert L.cp_upper(5, 111) == pytest.approx(beta.ppf(0.95, 6, 106))
    assert L.cp_lower(15, 60) == pytest.approx(beta.ppf(0.05, 15, 46))
    assert L.cp_lower(0, 10) == 0.0 and L.cp_upper(3, 3) == 1.0


def test_strict_gate_rules():
    # 100 items at 0.999 with 0 wrong; 100 at 0.95 with 20 wrong
    s = [0.999] * 100 + [0.95] * 100
    w = [False] * 100 + [True] * 20 + [False] * 80
    g = L.strict_gate(s, w)
    assert g["threshold"] == 0.955 and g["open"]  # passes down to 0.955; 0.950 fails and stops the walk
    # first level with >= 60 commits fails -> closed, even if a lower level would pass
    s2 = [0.999] * 60 + [0.92] * 2000
    w2 = [True] * 6 + [False] * 54 + [False] * 2000
    g2 = L.strict_gate(s2, w2)
    assert g2["threshold"] is None and not g2["open"]
    assert L.scan_gate(s2, w2)["opens"]  # the scan variant would open: strict is the registered rule
    # fewer than 60 commits everywhere: no decision, closed
    assert L.strict_gate([0.99] * 59, [False] * 59)["threshold"] is None
    assert L.GATE_GRID[0] == 0.995 and L.GATE_GRID[-1] == 0.9 and len(L.GATE_GRID) == 20


@pytest.mark.skipif(not OWN_ITEMS.exists(), reason="P19-06 derived items not on this machine")
def test_gate_against_logged_t12_scores():
    """T12 analysis 9c / P19-06 'own' decoder, drop score, all labelled block items (val + first 5 pool, sessions
    5-24): the scan variant gives 0.975, 111 commits, 5 wrong, CP95 9.2 %; the strict variant gives 0 commits
    (closed)."""
    rows = json.loads(OWN_ITEMS.read_text())
    blk = [r for r in rows if r["session"] >= 5 and (r["part"] == "val" or r["i"] < 5) and r["gate"]
           and r["s1_drop"] is not None]
    assert len(blk) == 841
    s = [r["s1_drop"] for r in blk]
    w = [not r["fw"] for r in blk]
    sc = L.scan_gate(s, w)["best"]
    assert (sc["t"], sc["n"], sc["wrong"]) == (0.975, 111, 5) and sc["cp95"] == pytest.approx(0.09237535811691341)
    st = L.strict_gate(s, w)
    assert st["threshold"] is None
    first = [x for x in st["walk"] if x[3] is not None][0]
    assert first[3] > 0.05  # the first level with >= 60 commits already fails


def test_condition_label_order():
    assert L.condition_label(60, 15, 3080)["label"] == "T-F"  # T-F is tested before T-V (60 < 70)
    assert L.condition_label(9, 9, 3080)["label"] == "T-V"  # < 10 commits: never T-F
    assert L.condition_label(0, 0, 3080)["label"] == "T-V"
    assert L.condition_label(70, 0, 3080)["label"] == "T-P"
    assert L.condition_label(100, 2, 3080)["label"] == "T-Q"
    assert L.condition_label(100, 0, 3080, fault=True)["label"] == "T-X"
    lab = L.condition_label(103, 14, 3080)
    assert lab["label"] == "T-F" and lab["lb95"] == pytest.approx(0.084, abs=0.001)  # the cg2 T12 numbers
    assert L.condition_label(10, 3, 3080)["non_vacuous"]


def test_guard_and_decoder_labels():
    assert L.guard_label({"a": "T-V", "b": "T-F"}, True) == "G-F"
    assert L.guard_label({"a": "T-X", "b": "T-F"}, True) == "G-X"
    assert L.guard_label({"a": "T-P", "b": "T-V"}, True) == "G-P"
    assert L.guard_label({"a": "T-V"}, False) == "G-V"
    assert L.guard_label({"a": "T-V"}, None) == "G-N"  # HG2 not determined is N, never G-V
    assert L.guard_label({"a": "T-F"}, None) == "G-F"
    assert L.decoder_label(True, True, None) == "M-N"
    assert L.decoder_label(False, True, True) == "M-V"
    assert L.decoder_label(True, False, True) == "M-0"
    assert L.decoder_label(True, True, False) == "M-T"
    assert L.decoder_label(True, True, True) == "M-P"
    assert L.decoder_label(True, True, True, fault=True) == "M-X"
    assert L.rule_pass(-0.05, -0.01, [-0.04, -0.06], -0.03) is True
    assert L.rule_pass(-0.05, -0.01, [-0.04, 0.001], -0.03) is False
    assert L.rule_pass(-0.05, 0.001, [-0.04, -0.06], -0.03) is False
    assert L.rule_pass(None, -0.01, [-0.1], -0.03) is None


def test_commit_decision():
    assert L.commit_decision(0.97, 0.95, 0.96, True, False)
    assert not L.commit_decision(0.955, 0.95, 0.96, True, False)
    assert not L.commit_decision(0.99, None, 0.9, True, False)  # closed gate: offer only
    assert not L.commit_decision(0.99, 0.9, 0.9, False, False)
    assert not L.commit_decision(0.99, 0.9, 0.9, True, True)


def test_cluster_bootstrap():
    ps = [(-5.0, 100.0)] * 8
    r = L.cluster_bootstrap(ps, 2000, 0)
    assert r["delta"] == pytest.approx(-0.05) and r["upper"] == pytest.approx(-0.05)
    ps = [(-5.0 + i, 100.0) for i in range(8)]
    a, b = L.cluster_bootstrap(ps, 2000, 0), L.cluster_bootstrap(ps, 2000, 0)
    assert a == b and a["lower"] <= a["delta"] <= a["upper"]


# --- drop-score file (section 7c) ---------------------------------------------------------------------------------------

@pytest.mark.skipif(not ROWS.exists(), reason="t15_rows_a.json not on this machine")
def test_drop_score_byte_identical_and_frozen():
    rows = json.loads(ROWS.read_text(encoding="utf-8"))
    a = mds.dump(mds.build(rows)[0])
    b = mds.dump(mds.build(json.loads(ROWS.read_text(encoding="utf-8")))[0])
    assert a == b
    assert a == (HERE / "drop_score.json").read_bytes().replace(b"\r\n", b"\n")  # LF bytes (.gitattributes)
    assert hashlib.sha256(a).hexdigest() == CFG["frozen"]["drop_score"][1]
    d = json.loads(a)
    assert d["threshold"] == 0.92 and d["certification"]["ltt_commit_rate"] == pytest.approx(0.5294, abs=1e-4)
    assert "frames_per_char" in d["dropped"]
    j = d["features"].index("frames_per_char")
    assert d["coef"][j] == 0.0
    assert d["n_fit"] == 1997
