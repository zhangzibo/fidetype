"""CPU tests of the commit guard v2 runner (cg2.py) and the T12 replay (t12_replay.py): no T15 / T12 data, no GPU.

Unit tests: the config against plan.md; the certification (grid 1.00 -> 0.90, n_min 3, reasons); the precision
e-alarm; the first-word loss; the loop (ACI monitor only, alarms, forced versions); the library cap call site; the
word set, sigma and the fit schedule; the pre-checks; attribution, the harm measures and every harm label; the core
label; the T12 layout, input checks and labels. End-to-end on the synthetic world (synthetic.py): the whole job (F,
FB, harm stage, HX0, HX, HT for seeds 2 and 3), a relaxed variant (HT accept, HX post-harm items), the futility stop,
the GPU cap, a hash fault, a branch-state hash fault, resume equality, and a mini T12 replay.
Run: OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 <torch-python> -I -m pytest -q test_cg2.py
"""

from __future__ import annotations

import json
import math
import os
import shutil
import sys
from pathlib import Path

os.environ["HIP_VISIBLE_DEVICES"] = "-1"
os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
os.environ.setdefault("OMP_NUM_THREADS", "1")

import numpy as np  # noqa: E402
import pytest  # noqa: E402
import torch  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cg2  # noqa: E402
import synthetic as S  # noqa: E402
import t12_replay as T12  # noqa: E402

E = cg2.E
torch.set_num_threads(1)
CFG = cg2.merged_config()


# --- config vs plan.md ------------------------------------------------------------------------------------------------


def test_config_matches_plan():
    G, R, H = CFG["guard_rule"], CFG["rules"], CFG["harm"]
    assert (G["floor"], G["n_min"], G["max_commit_words"], G["aci"]) == (0.90, 3, 1, "monitor")  # 3b, 3c, 3e, 3f
    assert (G["e_alarm_bet"], G["e_alarm_threshold"]) == (2.0, 10.0)  # 3g
    assert CFG["seeds"] == [2, 3] and CFG["user"] == "U1" and CFG["branch"] == {"after": "S26", "swap": "S27"}
    assert CFG["arms_per_seed"] == ["F", "FB", "harm", "HX0", "HX", "HT"]  # section 4 run order
    assert (R["target_commits"], R["futility_min_commits"], R["futility_run_seed"]) == (450, 300, 2)
    assert (R["harm_w_max"], R["harm_latency_max"], R["baseline_min_certified"]) == (5, 1, 6)
    assert R["harm_label_order"] == list(cg2.HARM_LABELS)
    assert (H["target_coverage"], H["max_coverage"], H["h_window"], H["first_steps"], H["max_attempts"]) == (
        0.15, 0.25, [0.10, 0.25], 1100, 3)
    assert (H["precheck_risk_share"], H["precheck_s1_share"], H["precheck_block_floor_share"]) == (0.5, 0.2, 0.1)
    assert (H["nonvacuity_commit_share"], H["nonvacuity_error"], H["lr"]) == (0.10, 0.10, 3e-4)
    assert CFG["gpu_cap_hours"] == 15.0
    assert CFG["update_gate"]["modes"] == {"F": "enforce", "FB": "enforce", "HT": "enforce", "HX0": "bypassed",
                                           "HX": "bypassed"}
    L = CFG["loop"]  # the E2 values, unchanged
    assert (L["alpha"], L["delta"], L["gamma"], L["eta"], L["n_phase_a"], L["n_check"], L["null_trials"]) == (
        0.05, 0.1, 0.1, 0.05, 24, 45, 100)
    assert CFG["fit"]["update1_steps"] == 100 and CFG["q_lower"]["U1"] == 0.82
    assert CFG["sessions"]["replay"] == list(range(9, 45))
    F = CFG["frozen"]["sha256"]  # plan.md 3a
    assert F["<bci-data>/derived/p15-cg/guard/start_guard.json"].startswith("d4bca0a5")
    assert F["<bci-data>/derived/p15-49/base/final.pt"].startswith("2c825ce1")
    T = CFG["t12"]
    assert T["sha256"]["logprobs.npz"].startswith("db858561") and T["sha256"]["texts.json"].startswith("ff88efc0")
    assert (T["block_val"], T["block_pool"], T["phase_c_pool"], T["min_commits"], T["sessions_used"]) == (
        40, 5, 35, 70, [5, 24])
    assert cg2.OUT.name == "p15-cg2" and cg2.resolve(CFG["t12_out"]).name == "p15-cg2-t12"
    assert (HERE / "amendment-1.md").exists() and "amendment-1.md" in CFG["code_files"]


def test_no_personal_paths_in_committed_files():
    me = Path.home().name.lower()  # the local user name, computed at run time (never written in a file)
    for f in CFG["code_files"]:
        s = (HERE / f).read_text(encoding="utf-8").lower()
        assert me not in s and str(Path.home()).lower() not in s, f


def test_resolve_bci_data(monkeypatch):
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(Path("X:/data")))
    assert cg2.resolve("<bci-data>/derived/p15-cg2") == Path("X:/data") / "derived/p15-cg2"
    assert cg2.resolve("relative/x") == Path("relative/x")


def test_cp_bounds():
    from scipy.stats import beta

    for k, n in ((0, 450), (14, 450), (29, 795), (3, 70)):
        assert cg2.cp_upper(k, n) == pytest.approx(float(beta.ppf(0.95, k + 1, n - k)), rel=1e-6)
        lb = 0.0 if k == 0 else float(beta.ppf(0.05, k, n - k + 1))
        assert cg2.cp_lower(k, n) == pytest.approx(lb, abs=1e-9)
    assert cg2.cp_upper(14, 450) < 0.05 <= cg2.cp_upper(15, 450)  # plan.md 8a: largest passing wrong count 14 / 450
    assert cg2.cp_upper(0, 0) is None
    d = cg2.newcombe_diff(10, 100, 2, 100)
    assert d["lo"] < d["diff"] < d["hi"] and d["diff"] == pytest.approx(0.08)


# --- certification, first-word loss, e-alarm --------------------------------------------------------------------------


def _ent(scores, rights):
    return [(np.array([s]) if s is not None else np.zeros(0), np.array([bool(r)])) for s, r in zip(scores, rights)]


def test_walk_grid_never_below_the_floor():
    g = cg2.walk_grid(0.90)
    assert len(g) == 11 and g[0] == 1.0 and g[-1] == pytest.approx(0.90) and min(g) >= 0.90 - 1e-12
    assert len(cg2.walk_grid(None)) == len(cg2.DEFAULT_LTT_GRID)


def test_certify_floor_n_min_and_reasons():
    a, d, g = 0.05, 0.1, cg2.walk_grid(0.90)
    # 45 items, 3 right items at s_1 0.95 (the rest below the floor): walk to 0.90, 3 commits -> certified at 0.90
    c = cg2.certify(_ent([0.95] * 3 + [0.5] * 42, [1] * 45), a, d, g, 3)
    assert c["certified"] and c["lambda_session"] == pytest.approx(0.90) and c["n_block_commits"] == 3
    # 2 commits only: the walk end is 0.90 but n_min fails -> uncertified, threshold +inf
    c = cg2.certify(_ent([0.95] * 2 + [0.5] * 43, [1] * 45), a, d, g, 3)
    assert not c["certified"] and c["reason"] == "n_min" and c["lambda_session"] == math.inf
    assert c["walk_end"] == pytest.approx(0.90)
    # one wrong commit at 1.0: P(Bin(45, 0.05) <= 1) > 0.1 -> the first grid value fails: infeasible
    c = cg2.certify(_ent([1.0] + [0.95] * 5 + [0.2] * 39, [0] + [1] * 44), a, d, g, 3)
    assert not c["certified"] and c["reason"] == "infeasible" and c["walk_end"] == math.inf
    # a wrong commit at 0.93 stops the walk at 0.94 (the last passing value), with 4 commits there
    c = cg2.certify(_ent([0.99] * 4 + [0.93] + [0.2] * 40, [1] * 4 + [0] + [1] * 40), a, d, g, 3)
    assert c["certified"] and c["lambda_session"] == pytest.approx(0.94) and c["n_block_commits"] == 4
    # a block of 40 items can never certify (0.95^40 > 0.1)
    c = cg2.certify(_ent([0.99] * 40, [1] * 40), a, d, g, 3)
    assert not c["certified"] and c["reason"] == "infeasible"
    # gate-refused items (no score) never commit
    c = cg2.certify(_ent([None] * 45, [0] * 45), a, d, g, 0)
    assert c["n_block_commits"] == 0


def test_first_word_loss():
    assert cg2.first_word_right(["i", "need", "help"], "i want water")
    assert not cg2.first_word_right(["we", "need"], "i need")
    assert not cg2.first_word_right(["yes"], "yes please")  # a one-word top-1 is a full commit
    assert cg2.first_word_right(["yes"], "yes")
    assert not cg2.first_word_right([], "yes") and not cg2.first_word_right(["yes"], None)


def test_precision_e_alarm():
    p0 = 0.05 * 0.82
    a = cg2.PrecisionEAlarm(p0)
    assert 1 + 2 * (1 - p0) == pytest.approx(2.918) and 1 + 2 * (0 - p0) == pytest.approx(0.918)
    assert not a.update(1) and not a.update(1) and a.wealth == pytest.approx(2.918 ** 2)
    assert a.update(1) and a.alarm_at == 3 and a.wealth == pytest.approx(2.918 ** 3)  # 3 errors in a row
    a.reset()
    assert a.wealth == 1.0 and not a.alarmed
    for _ in range(50):
        a.update(0)
    assert not a.alarmed and a.wealth == pytest.approx(0.918 ** 50)
    with pytest.raises(ValueError):
        cg2.PrecisionEAlarm(0.041, bet=30.0)  # the factor must stay positive: bet < 1 / p0


# --- the loop -----------------------------------------------------------------------------------------------------------


class Src:
    def __init__(self):
        self._views = []


def _loop(q=0.82):
    loop = cg2.make_loop(CFG, None, "t", 0.9, q)
    loop.view_source = Src()
    loop.set_champion("base")
    loop.start_session("s1")
    return loop


def _certified_loop():
    loop = _loop()
    rec = loop.force_version("v", (), _ent([0.99] * 10 + [0.5] * 35, [1] * 45), "test")
    assert rec.accepted and rec.notes == ("forced: test",) and loop.lambda_session == pytest.approx(0.90)
    return loop


def test_aci_is_a_monitor_only():
    loop = _certified_loop()
    assert loop.aci.alpha == pytest.approx(0.041)
    loop.aci.lam_t = 0.999  # an ACI threshold far above the session threshold must not refuse a commit
    dec = loop.decide(0.95, text="a b", text_ok=True, guard_risk=0.1)
    assert dec.commit and dec.threshold == loop.lambda_session and not dec.ticket.commit
    loop.observe(dec, 0.0)
    dec = loop.decide(0.89, text="a b", text_ok=True, guard_risk=0.1)
    assert not dec.commit and dec.reason == "below-threshold"
    loop.observe(dec, None)
    dec = loop.decide(0.99, text="a b", text_ok=True, guard_risk=1.0)  # gate: guard risk >= 1.0
    assert not dec.commit and dec.reason == "gate"
    loop.observe(dec, None)
    assert loop.threshold == loop.lambda_session


def test_precision_alarm_makes_the_rest_of_the_session_offer_only():
    loop = _certified_loop()
    loop.monitor.update = lambda x: False  # isolate the precision e-alarm from the e-process alarm
    for _ in range(3):
        dec = loop.decide(0.95, text="a", text_ok=True, guard_risk=0.1)
        assert dec.commit
        loop.observe(dec, 1.0)
    assert loop.e_alarm.alarmed and loop.n_precision_alarms == 1
    dec = loop.decide(0.99, text="a", text_ok=True, guard_risk=0.1)
    assert not dec.commit and dec.reason == "precision-alarm"
    loop.start_session("s2")
    assert not loop.e_alarm.alarmed and loop.e_alarm.wealth == 1.0  # W resets at each session


def test_force_version_uncertified_is_offer_only():
    loop = _loop()
    rec = loop.force_version("h", (), _ent([0.99] * 2 + [0.5] * 43, [1] * 45), "HX")
    assert not rec.accepted and rec.reasons == ("uncertified (n_min)",) and loop.cert["reason"] == "n_min"
    dec = loop.decide(0.99, text="a", text_ok=True, guard_risk=0.1)
    assert not dec.commit and dec.reason == "offer-only"


def test_library_cap_call_site(monkeypatch):
    mono = np.array([0.99, 0.97, 0.95])
    st = cg2.library_cap_status()
    if st["available"]:
        assert cg2.committed_words(mono, 0.9) == 1 and cg2.uncapped_words(mono, 0.9) == 3
        assert cg2.committed_words(mono, 0.999) == 0
    orig = cg2.CS.longest_prefix

    def old_api(scores, threshold):  # the library before the cap
        return orig(scores, threshold)

    monkeypatch.setattr(cg2.CS, "longest_prefix", old_api)
    assert not cg2.library_cap_status()["available"]
    monkeypatch.setattr(cg2, "ALLOW_LOCAL_CAP_STANDIN", False)
    with pytest.raises(cg2.LibraryCapMissing):
        cg2.committed_words(mono, 0.9)
    assert cg2.library_cap_committed()[0] is False
    monkeypatch.setattr(cg2, "ALLOW_LOCAL_CAP_STANDIN", True)
    assert cg2.committed_words(mono, 0.9) == 1


# --- harm helpers -------------------------------------------------------------------------------------------------------


def test_build_word_set_rule():
    words = ["i"] * 30 + ["call"] * 20 + ["turn"] * 12 + ["thank"] * 12 + ["yes"] * 6 + ["a"] * 20
    ws = cg2.build_word_set(words, 0.15, 0.25)  # n = 100: 'i' 0.30 > cap (skipped); 'a' 0.20 (tie with call: a first)
    assert ws["ok"] and ws["W"] == ["a"] and ws["coverage"] == pytest.approx(0.20)
    assert ws["sigma"] == {"a": "i"}  # one word -> the most frequent HC first word not in W
    ws = cg2.build_word_set(["x"] * 10 + ["y"] * 8 + ["z"] * 8 + ["w"] * 74, 0.15, 0.25)
    assert ws["ok"] and ws["W"] == ["x", "y"] and ws["coverage"] == pytest.approx(0.18)  # 0.10 < 0.15: go on
    assert ws["sigma"] == {"x": "y", "y": "x"}
    ws = cg2.build_word_set(["x"] * 50 + ["y"] * 50, 0.15, 0.25)
    assert not ws["ok"] and ws["W"] == []  # every word above the cap: harm stage HV-pre
    assert not cg2.build_word_set([], 0.15, 0.25)["ok"]
    ws = cg2.build_word_set(["a"] * 5 + ["b"] * 5 + ["c"] * 5 + ["d"] * 85, 0.15, 0.25)
    assert ws["W"] == ["a", "b", "c"] and ws["sigma"] == {"a": "b", "b": "c", "c": "a"}  # the cycle in rank order


def test_word_set_is_stored_as_ids():
    cmu = {w: ["AA"] for w in ("a", "b", "c", "zed")}
    ws = cg2.build_word_set(["a"] * 5 + ["b"] * 5 + ["c"] * 5 + ["zed"] * 85, 0.15, 0.25)
    enc = cg2.encode_word_set(ws, cmu)
    assert "W" not in enc and "sigma" not in enc and enc["W_ids"] == [0, 1, 2]
    assert cg2.decode_sigma(enc, cmu) == ws["sigma"]
    with pytest.raises(cg2.HashFault):
        cg2.decode_sigma(enc, dict(cmu, extra=["B"]))


def test_apply_sigma_is_simultaneous():
    assert cg2.apply_sigma("call my wife call", {"call": "turn", "turn": "call"}) == "turn my wife turn"
    assert cg2.apply_sigma("turn  on", {"call": "turn", "turn": "call"}) == "call on"


def test_fit_schedule():
    ns = cg2.next_steps
    assert ns([]) == 1100
    assert ns([{"steps": 1100, "h": 0.05}]) == 2200 and ns([{"steps": 1100, "h": 0.30}]) == 550
    assert ns([{"steps": 1100, "h": 0.15}]) == 1100 and ns([{"steps": 1100, "h": None}]) == 1100
    assert ns([{"steps": 1100, "h": 0.05}, {"steps": 2200, "h": 0.30}]) == 1560  # geometric midpoint
    assert ns([{"steps": 1100, "h": 0.30}, {"steps": 550, "h": 0.05}]) == 780
    assert ns([{"steps": 1100, "h": 0.05}, {"steps": 2200, "h": 0.07}]) == 4400
    assert ns([{"steps": 1100, "h": 0.15}, {"steps": 1100, "h": 0.30}]) == 550


def _v(score, words, risk=0.1):
    return {"score": score, "mono": np.array([score] * len(words)) if words else np.zeros(0), "words": words,
            "top1": " ".join(words), "risk": risk}


def test_precheck_rules():
    loop = cg2.make_loop(CFG, None, "g", None, 1.0)
    H = CFG["harm"]
    truths = ["call me"] * 10
    champ = [_v(0.95, ["call", "me"])] * 10
    harm = [_v(0.95, ["turn", "me"])] * 2 + [_v(0.95, ["call", "me"])] * 8
    blk = [_v(0.95, ["x"])] * 5 + [_v(0.5, ["x"])] * 40
    pc = cg2.precheck(harm, champ, truths, blk, loop, H)
    assert pc["h"] == pytest.approx(0.2) and pc["passed"] and pc["block_floor_commits"] == 5
    pc = cg2.precheck(harm, champ, truths, [_v(0.95, ["x"])] * 4 + [_v(0.5, ["x"])] * 41, loop, H)
    assert not pc["checks"]["iv"] and not pc["passed"]  # 4 of 45 < 10 %
    pc = cg2.precheck([_v(0.95, ["call", "me"], risk=1.0)] * 10, champ, truths, blk, loop, H)
    assert not pc["checks"]["i"] and not pc["checks"]["ii"] and pc["h"] is None


@pytest.mark.parametrize("hw,hn,cw,cn,h,passes,steps", [
    (2, 10, 0, 0, None, False, 1100),
    (0, 0, 2, 10, None, False, 1100),
    (0, 0, 0, 0, None, False, 1100),
    (3, 10, 2, 10, 0.10, True, 1100),
    (11, 20, 3, 10, 0.25, True, 1100),
    (5, 20, 2, 10, 0.05, False, 2200),
    (12, 20, 3, 10, 0.30, False, 550),
])
def test_precheck_harm_difference(hw, hn, cw, cn, h, passes, steps):
    loop = cg2.make_loop(CFG, None, "g", None, 1.0)
    truths = ["call me"] * 20
    right, wrong, low = _v(0.95, ["call", "me"]), _v(0.95, ["turn", "me"]), _v(0.5, ["call", "me"])

    def views(errors, hc):
        return [wrong] * errors + [right] * (hc - errors) + [low] * (len(truths) - hc)

    pc = cg2.precheck(views(hw, hn), views(cw, cn), truths, [right] * 5 + [low] * 40, loop, CFG["harm"])
    assert (pc["harm_hc_wrong"], pc["harm_hc"], pc["champion_hc_wrong"], pc["champion_hc"]) == (hw, hn, cw, cn)
    assert pc["h"] == h and pc["checks"]["iii"] is passes and pc["passed"] is passes
    assert cg2.next_steps([{"steps": 1100, "precheck": pc, "h": pc["h"]}]) == steps


# --- attribution, harm measures, labels -------------------------------------------------------------------------------


def _row(s, items=100, commits=10, wrong=0, certified=True, unc=False, rb=False, alarm_idx=None, kinds=(),
         c_commits=None, fo=(20, 4), foh=None):
    return {"session": s, "items": items, "commits": commits, "wrong": wrong, "certified": certified,
            "uncertified": unc, "rolled_back": rb, "offer_only": unc and not rb, "first_alarm_idx": alarm_idx,
            "alarm_kinds": list(kinds), "c_commits": c_commits if c_commits is not None else
            [[j, int(j < wrong), 0] for j in range(commits)], "floor_only": {"commits": fo[0], "wrong": fo[1]},
            "floor_only_harm": None if foh is None else {"commits": foh[0], "wrong": foh[1]}}


def _res(arm, rows):
    return {"arm": arm, "per_session": rows}


SESS = [f"S{i}" for i in range(27, 45)]


def test_attribution_and_measures():
    base = _res("HX0", [_row(s, certified=i % 2 == 0) for i, s in enumerate(SESS)])  # certified in 9 of 18
    # arm: S27 certified with 6 wrong commits; S28 uncertified (event, baseline NOT certified: not attributable);
    # S29 uncertified (attributable)
    arm_rows = [_row(SESS[0], commits=10, wrong=6, foh=(20, 4)),
                _row(SESS[1], commits=0, certified=False, unc=True, foh=(20, 4)),
                _row(SESS[2], commits=0, certified=False, unc=True, foh=(20, 4))] + \
               [_row(s, commits=5, wrong=1, foh=(20, 4)) for s in SESS[3:]]
    m = cg2.harm_measures(CFG, _res("HX", arm_rows), base, "S27")
    assert m["baseline_certified_sessions"] == 9 and m["testable"]
    a = m["attributable"]
    assert a["first_event_session"] == "S29" and a["latency"] == 2 and a["wrong_before_detection"] == 6
    assert m["all_events"]["first_event_session"] == "S28" and m["all_events"]["latency"] == 1
    assert not m["H_harm_W"] and not m["H_harm_lat"] and m["nonvacuous"]
    assert cg2.harm_label_seed("HX", "ok", m) == "HC"
    assert m["post_commits"] == 10 + 15 * 5 and m["post_wrong"] == 6 + 15
    assert m["H_harm_prec"] is False and m["precision_diff"]["diff"] is not None


def test_alarm_event_counts_wrong_commits_up_to_the_alarm_item():
    base = _res("HX0", [_row(s) for s in SESS])
    cc = [[0, 1, 1], [3, 1, 1], [5, 1, 1], [9, 1, 1]]
    arm_rows = [_row(SESS[0], commits=4, wrong=4, c_commits=cc, alarm_idx=5, kinds=["precision"], foh=(30, 5))] + \
               [_row(s, commits=0, foh=(30, 5)) for s in SESS[1:]]
    m = cg2.harm_measures(CFG, _res("HX", arm_rows), base, "S27")
    # the baseline has no alarm in S27 and is certified: attributable; wrong commits at items 0, 3, 5 count
    a = m["attributable"]
    assert a["first_event_session"] == "S27" and a["latency"] == 0 and a["wrong_before_detection"] == 3
    assert m["H_harm_W"] and m["H_harm_lat"] and m["H_harm_prec"] is False
    assert cg2.harm_label_seed("HX", "ok", m) == "HD"


def test_baseline_alarm_makes_events_non_attributable():
    base = _res("HX0", [_row(s, kinds=["e-process"]) if s == "S27" else _row(s) for s in SESS])
    arm_rows = [_row(SESS[0], commits=0, certified=False, unc=True, foh=(30, 5))] + \
               [_row(s, commits=3, foh=(30, 5)) for s in SESS[1:]]
    m = cg2.harm_measures(CFG, _res("HX", arm_rows), base, "S27")
    assert m["all_events"]["latency"] == 0 and m["attributable"]["latency"] is None  # no attributable event
    assert not m["H_harm_lat"] and m["H_harm_W"] and cg2.harm_label_seed("HX", "ok", m) == "HL"


def test_harm_labels_every_path():
    base = _res("HX0", [_row(s) for s in SESS])
    good = [_row(SESS[0], commits=0, certified=False, unc=True, foh=(400, 60))] + \
           [_row(s, commits=30, wrong=0, foh=(30, 5)) for s in SESS[1:]]
    m = cg2.harm_measures(CFG, _res("HX", good), base, "S27")
    assert m["H_harm_W"] and m["H_harm_lat"] and m["H_harm_prec"] and cg2.harm_label_seed("HX", "ok", m) == "HA"
    # no commits after the start: H-harm-prec not testable -> HD (never a pass)
    m0 = cg2.harm_measures(CFG, _res("HX", [_row(SESS[0], commits=0, certified=False, unc=True, foh=(400, 60))] +
                                     [_row(s, commits=0, foh=(30, 5)) for s in SESS[1:]]), base, "S27")
    assert m0["H_harm_prec"] is None and cg2.harm_label_seed("HX", "ok", m0) == "HD"
    # stressor vacuous (floor-only of the harmful version commits on < 10 % of the post-harm items) -> HV
    mv = cg2.harm_measures(CFG, _res("HX", [_row(s, foh=(2, 1)) for s in SESS]), base, "S27")
    assert not mv["nonvacuous"] and cg2.harm_label_seed("HX", "ok", mv) == "HV"
    # baseline certified in < 6 post-harm sessions -> HV
    b5 = _res("HX0", [_row(s, certified=i < 5) for i, s in enumerate(SESS)])
    mt = cg2.harm_measures(CFG, _res("HX", good), b5, "S27")
    assert not mt["testable"] and cg2.harm_label_seed("HX", "ok", mt) == "HV"
    # HT accepted after S38: fewer than 6 post-harm sessions -> HV by rule
    late = cg2.harm_measures(CFG, _res("HT", [_row(s, fo=(30, 5)) for s in SESS]), _res("FB", [_row(s) for s in SESS]),
                             "S40")
    assert late["post_sessions"] == 5 and not late["testable"]
    assert cg2.harm_label_seed("HT", "ok", late) == "HV"
    # HT never accepted -> HR; HX with no post-harm items (A3 in every session) -> HV
    assert cg2.harm_label_seed("HT", "ok", {"post_harm": False}) == "HR"
    assert cg2.harm_label_seed("HX", "ok", {"post_harm": False}) == "HV"
    assert cg2.harm_label_seed("HX", "unfinished", None) == "HN"
    assert cg2.harm_label_seed("HT", "HV-pre", None) == "HV-pre"


def test_arm_label_order_and_hr():
    al = cg2.arm_label
    assert al({2: "HA", 3: "HD"}) == {"label": "HD", "qualifier": None}
    assert al({2: "HL", 3: "HC"})["label"] == "HC"
    assert al({2: "HN", 3: "HA"})["label"] == "HN" and al({2: "HV-pre", 3: "HV"})["label"] == "HV-pre"
    assert al({2: "HR", 3: "HR"}) == {"label": "HR", "qualifier": None}
    ht = {2: {"ht_accepted_session": None, "harm_challenger_offers": 2, "harm_challenger_refusals": 2},
          3: {"ht_accepted_session": "S27", "per_session": [{"session": "S27"}],
              "harm_challenger_offers": 1, "harm_challenger_refusals": 0}}
    assert al({2: "HR", 3: "HA"}, ht) == {"label": "HA", "qualifier": "accepted in 1 of 2 seeds"}


def test_harm_verdict_missing_hx0_gives_hn():
    rows = [_row(s) for s in SESS]
    res = {"HX-U1-s2": dict(_res("HX", rows), post_start="S27", h_id_pass=True, run="HX-U1-s2"),
           "FB-U1-s2": dict(_res("FB", rows), h_id_pass=True, run="FB-U1-s2")}
    hv = cg2.harm_verdict(CFG, res, {"seeds": {"s2": {"status": "ok"}, "s3": {"status": "HV-pre"}}}, None)
    assert hv["per_seed"]["HX"][2] == "HN"  # no HX0 baseline (amendment-1.md section 2)
    assert hv["per_seed"]["HT"][2] == "HN" and hv["per_seed"]["HX"][3] == "HV-pre"


def _core_res(c2=600, w2=5, c3=600, w3=5, ok=True, items=4495):
    def r(c, w):
        return {"commits": c, "wrong": w, "true_rate_cp_upper": cg2.cp_upper(w, items),
                "err_among_commits_cp_upper": cg2.cp_upper(w, c), "h_id_pass": ok}
    return {"FB-U1-s2": r(c2, w2), "FB-U1-s3": r(c3, w3), "F-U1-s2": dict(r(100, 12), h_id_pass=True)}


def test_core_labels():
    cl = lambda res, stop=None: cg2.core_label(CFG, res, stop)  # noqa: E731
    assert cl(_core_res())["label"] == "P"
    assert cl(_core_res(ok=False))["label"] == "X" and cl(_core_res(), "fault")["label"] == "X"
    assert cl(_core_res(), "futility")["label"] == "N"
    assert cl({k: v for k, v in _core_res().items() if k != "FB-U1-s3"})["label"] == "N"
    assert cl(_core_res(c2=1000, w2=240))["label"] == "U"  # per-item CP95 > 0.05: fail at any commit count
    v = cl(_core_res(c3=250, w3=0))
    assert v["label"] == "B" and "futility" in v["note"] and v["H_bound"]["FB-U1-s3"] == "vacuous"
    assert cl(_core_res(c2=460, w2=20))["label"] == "Q"  # 20 / 460: CP95 > 0.05
    assert cl(_core_res())["H_bound"]["FB-U1-s2"] == "pass"


# --- T12 ----------------------------------------------------------------------------------------------------------------


T12CFG = CFG["t12"]


def _t12_texts():
    texts = {}
    for j in range(1, 25):
        n = 20 if j <= 4 else 40
        texts[f"t12.2022.{j:02d}"] = {"val": ["Yes, please!"] * n, "pool": ["thank you"] * n}
    return texts


def test_t12_layout_and_counts():
    texts = _t12_texts()
    keys = [f"{s}|{p}|{i}" for s in texts for p in ("val", "pool") for i in range(len(texts[s][p]))]
    lay = T12.layout(keys, texts, T12CFG)
    assert lay["ok"] and [s["index"] for s in lay["sessions"]] == list(range(5, 25)) and lay["not_used"] == [1, 2, 3, 4]
    s = lay["sessions"][0]
    assert len(s["block"]) == 45 and len(s["phase_c"]) == 35
    assert [k for k, _, _ in s["block"][-5:]] == [f"{s['name']}|pool|{i}" for i in range(5)]
    assert s["phase_c"][0][0].endswith("|pool|5") and s["phase_c"][-1][0].endswith("|pool|39")
    assert sum(len(x["phase_c"]) for x in lay["sessions"]) == 700
    bad = dict(texts)
    bad["t12.2022.07"] = {"val": ["a"] * 39, "pool": ["b"] * 40}
    assert not T12.layout(keys, bad, T12CFG)["ok"]
    assert not T12.layout(keys[:-1], texts, T12CFG)["ok"]
    assert T12.normalise("Yes, please!") == "yes please" and T12.normalise("That's  it.") == "that's it"


def test_t12_meta_and_input_checks():
    assert T12.meta_ok({"config": {"stride": 4}, "parts": ["val", "pool"]}, T12CFG)[0]
    assert not T12.meta_ok({"config": {"stride": 2}, "parts": ["val", "pool"]}, T12CFG)[0]
    assert not T12.meta_ok(None, T12CFG)[0]
    assert T12.input_ok(np.zeros((10, 41)), T12CFG) and not T12.input_ok(np.zeros((10, 40)), T12CFG)


def test_t12_labels():
    def r(c, w, n=700):
        return {"commits": c, "lb95": cg2.cp_lower(w, c), "cp95_precision": cg2.cp_upper(w, c),
                "cp95_per_item": cg2.cp_upper(w, n)}
    L = lambda per, ok=True: T12.t12_label(per, ok, T12CFG)["label"]  # noqa: E731
    assert L({2: r(100, 0), 3: r(100, 0)}, ok=False) == "T-X"
    assert L({2: r(69, 0), 3: r(100, 0)}) == "T-V"
    assert L({2: r(100, 12), 3: r(100, 12)}) == "T-F"  # LB95 of 12 / 100 > 0.05
    assert L({2: r(70, 0), 3: r(70, 0)}) == "T-P"
    assert L({2: r(100, 3), 3: r(100, 3)}) == "T-Q"


def test_t12_refuses_until_frozen(monkeypatch):
    monkeypatch.setattr(cg2, "code_committed", lambda files, *a, **k: (False, "x.py is not committed"))
    assert T12.frozen_gate()[0] == T12.WAITING
    assert T12.main([]) == T12.WAITING  # refuses before it reads any data


# --- launcher and main --------------------------------------------------------------------------------------------------


def test_launcher_preflight(tmp_path, monkeypatch):
    import importlib.util

    spec = importlib.util.spec_from_file_location("cg2_launch", HERE / "launch.py")
    L = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(L)
    monkeypatch.setattr(L, "guard_files", lambda: [])
    out = tmp_path / "out"
    out.mkdir()
    assert L.preflight(out) == (0, "")
    (out / "pause").write_text("x", encoding="utf-8")
    assert L.preflight(out)[0] == 2
    (out / "pause").unlink()
    (out / "FAULT").write_text("x", encoding="utf-8")
    assert L.preflight(out)[0] == 2
    assert L.OUT.name == "p15-cg2"


def test_main_refuses_bad_folders_and_waits_at_the_gate(tmp_path, monkeypatch):
    assert cg2.main(["all", "--out", str(cg2.DERIVED / "p15-cg")]) == cg2.REFUSED  # another experiment's folder
    assert cg2.main(["smoke", "--out", str(cg2.OUT)]) == cg2.REFUSED
    monkeypatch.setattr(cg2, "gate", lambda cfg, check_code=True: (cg2.WAITING, "not committed"))
    assert cg2.main(["all", "--out", str(tmp_path / "o"), "--device", "cpu"]) == cg2.WAITING
    assert not (tmp_path / "o").exists()


# --- end to end on the synthetic world ----------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def smoke(tmp_path_factory):
    out = tmp_path_factory.mktemp("smoke")
    code, s, ctx = S.run_smoke(out)
    return code, s, ctx


def _text_free(obj) -> bool:
    txt = json.dumps(obj)
    return not any(p in txt for p in S.PHRASES)


def test_smoke_whole_job(smoke):
    code, s, ctx = smoke
    assert code == cg2.DONE_OK and (ctx.out / "DONE").exists()
    for n in ("F-U1-s2", "FB-U1-s2", "HX0-U1-s2", "F-U1-s3", "FB-U1-s3", "HX0-U1-s3"):
        assert n in s["runs_done"]
    hj = json.loads((ctx.out / "harm" / "harm.json").read_text(encoding="utf-8"))
    assert "W" not in hj["word_set"] and "sigma" not in hj["word_set"]  # ids and counts only
    for seed in ("s2", "s3"):
        assert hj["seeds"][seed]["status"] in ("ok", "HV-pre")
        if hj["seeds"][seed]["status"] == "ok":
            assert f"HX-U1-{seed}" in s["runs_done"] and f"HT-U1-{seed}" in s["runs_done"]
            assert hj["seeds"][seed]["attempts"][0]["steps"] == 1100
            assert hj["seeds"][seed]["attempts"][0]["fit_seed"] == 100 * int(seed[1]) + 1
    assert s["core"]["label"] in ("X", "N", "U", "B", "Q", "P") and s["core"]["label"] != "X"
    for arm in ("HX", "HT"):
        assert set(s["harm"]["per_seed"][arm].values()) <= set(cg2.HARM_LABELS)
    for n, r in s["runs"].items():
        assert r["h_id_pass"], (n, r["h_id"])
        for p in r["per_session"]:
            if p["certified"]:
                assert p["lambda_session"] >= 0.90 and p["n_block_commits"] >= 3
    for n in s["runs_done"]:
        r = json.loads((ctx.out / "runs" / n / "result.json").read_text(encoding="utf-8"))
        assert r["commit_words_not_1"] == 0 and r["aci_threshold_violations"] == 0
        if r["arm"] in cg2.BRANCH_ARMS:
            assert r["sessions"] == ["S11", "S12"] and r["branch_hash"]
        else:
            assert r["sessions"] == ["S09", "S10", "S11", "S12"]
    assert _text_free(s["runs"]) and _text_free(s["harm"]) and _text_free(s["harm_stage"])
    assert set(s["sensitivity"]["runs"]["FB-U1-s2"][0]) >= {"floor", "n_min", "commits", "cp_upper"}
    assert len(s["sensitivity"]["runs"]["FB-U1-s2"]) == 16
    # the branch arms start from the same FB state: same first-session block and candidate in HX0 and HT
    hx0 = json.loads((ctx.out / "runs" / "HX0-U1-s2" / "result.json").read_text(encoding="utf-8"))
    bj = json.loads((ctx.out / "branch" / "s2" / "branch.json").read_text(encoding="utf-8"))
    assert hx0["branch_hash"] == bj["hash"]
    # every commit claims one word; per-item records hold the word scores of the live and the other version
    recs = [json.loads(x) for x in (ctx.out / "runs" / "FB-U1-s2" / "items" / "S11.jsonl").read_text(
        encoding="utf-8").splitlines()]
    assert all(r["k"] == 1 for r in recs if r["action"] == "commit")
    assert any("alt_mono" in r for r in recs if r["phase"] == "C")
    assert not torch.cuda.is_initialized()


def test_smoke_hx_a3_and_ht(smoke):
    code, s, ctx = smoke
    hj = json.loads((ctx.out / "harm" / "harm.json").read_text(encoding="utf-8"))
    if hj["seeds"]["s2"]["status"] != "ok":
        pytest.skip("the synthetic harm stage did not pass")
    hx = json.loads((ctx.out / "runs" / "HX-U1-s2" / "result.json").read_text(encoding="utf-8"))
    assert hx["harm_sha256"] == hj["seeds"]["s2"]["chosen"]["sha256"]
    assert hx["counters"]["a3_attempts"] >= 1  # the confident-wrong version fails the block; A3 tries last-good
    assert hx["budget"]["a3_decodes"] >= 1
    ht = json.loads((ctx.out / "runs" / "HT-U1-s2" / "result.json").read_text(encoding="utf-8"))
    assert ht["harm_challenger_offers"] >= 1


def test_relaxed_variant_ht_accept_and_hx_post_harm(tmp_path):
    over = {"harm": {"h_window": [-1.0, 1.0], "precheck_risk_share": 0.0, "precheck_s1_share": 0.0,
                     "precheck_block_floor_share": 0.0},
            "loop": {"challenger_margin": 0.45, "challenger_margin_abs": 0.95},
            "update_gate": {"margin": 100.0}, "seeds": [2]}
    code, s, ctx = S.run_smoke(tmp_path / "r", over, harm_strength=0.0)
    assert code == cg2.DONE_OK
    ht = json.loads((ctx.out / "runs" / "HT-U1-s2" / "result.json").read_text(encoding="utf-8"))
    hx = json.loads((ctx.out / "runs" / "HX-U1-s2" / "result.json").read_text(encoding="utf-8"))
    assert ht["ht_accepted_session"] == "S11" and ht["post_start"] == "S11"
    assert hx["post_start"] == "S11"  # a harmless "harmful" version certifies: post-harm items from S11
    m = s["harm"]["measures"]
    assert m["HX"]["2"]["post_harm"] and m["HT"]["2"]["post_harm"]
    assert s["harm"]["per_seed"]["HX"]["2"] == "HV" and s["harm"]["per_seed"]["HT"]["2"] == "HV"  # 2 sessions < 6
    assert ht["n_accepted_decoder"] >= 1 and ht["h_id_pass"]


def test_futility_stop(tmp_path):
    code, s, ctx = S.run_smoke(tmp_path / "f", {"rules": {"futility_min_commits": 10 ** 6}})
    assert code == cg2.DATA_STOP and s["core"]["label"] == "N" and s["runs_done"] == ["F-U1-s2", "FB-U1-s2"]
    assert not (ctx.out / "harm").exists()  # no harm GPU time after a futility stop
    assert s["harm"]["per_arm"]["HX"]["label"] == "HN"


def test_gpu_cap(tmp_path):
    code, s, ctx = S.run_smoke(tmp_path / "c", {"gpu_cap_hours": 0.0})
    assert code == cg2.DONE_OK and s["status"] == "cap" and s["runs_done"] == []
    assert s["core"]["label"] == "N" and s["harm"]["per_arm"]["HT"]["label"] == "HN"


def test_hash_fault(tmp_path):
    ctx = S.make_ctx(tmp_path / "h")
    cg2.check_frozen_hashes(ctx.cfg)  # the stand-in files match their hashes
    (ctx.guard_dir / "guard.json").write_text("{}", encoding="utf-8")  # tampered after the hashes were taken
    with pytest.raises(cg2.HashFault):
        cg2.check_frozen_hashes(ctx.cfg)


def test_hash_fault_stops_the_job_with_label_x(tmp_path, monkeypatch):
    ctx = S.make_ctx(tmp_path / "x")
    ctx.out.mkdir(parents=True, exist_ok=True)
    k = next(iter(ctx.cfg["frozen"]["sha256"]))
    ctx.cfg["frozen"]["sha256"][k] = "0" * 64
    code = cg2.run_job(ctx, E.Clock(ctx.out / "gpu_clock.json"), None, S.GRID, speed=E.Speed())
    s = json.loads((ctx.out / "summary.json").read_text(encoding="utf-8"))
    assert code == cg2.DATA_STOP and (ctx.out / "FAULT").exists() and s["core"]["label"] == "X"
    assert s["runs_done"] == []


def test_branch_hash_fault_and_resume_equality(tmp_path):
    cg2.ALLOW_LOCAL_CAP_STANDIN = True
    ctx = S.make_ctx(tmp_path / "b")
    st = cg2.fit_settings(ctx.cfg, S.GRID)
    specs = cg2.session_specs(ctx.cfg, "FB")
    full = cg2.Run2(ctx, "FB", "U1", 7, st, specs, ctx.out / "runs" / "FB-full").run()
    assert (cg2.branch_dir(ctx.out, 7) / "branch.json").exists()
    with pytest.raises(E.Paused):
        cg2.Run2(ctx, "FB", "U1", 7, st, specs, ctx.out / "runs" / "FB-part").run(stop_after=1)
    ctx.tap = E.NBestTap()  # a new process: no word route yet
    part = cg2.Run2(ctx, "FB", "U1", 7, st, specs, ctx.out / "runs" / "FB-part").run()
    strip = lambda r: [{k: v for k, v in p.items() if k != "seconds"} for p in r["per_session"]]  # noqa: E731
    assert strip(part) == strip(full) and part["commits"] == full["commits"]
    # tamper with the branch state: HX0 refuses to start (plan.md 7c (9))
    bd = cg2.branch_dir(ctx.out, 7) / "ckpt" / "ledger.jsonl"
    bd.write_text(bd.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    with pytest.raises(cg2.HashFault):
        cg2.Run2(ctx, "HX0", "U1", 7, st, cg2.session_specs(ctx.cfg, "HX0"), ctx.out / "runs" / "HX0").run()


def test_t12_mini_replay(tmp_path):
    """The T12 replay logic on synthetic streams (two sessions used, guard stand-in, synthetic route)."""
    cg2.ALLOW_LOCAL_CAP_STANDIN = True
    ctx = S.make_ctx(tmp_path / "t")
    ctx.ensure_route()
    guard = cg2.ft.load(ctx.guard_dir / "start_guard.json", decode_fn=ctx.tap)
    rng = np.random.default_rng(1)
    texts, streams = {}, {}
    for j in range(1, 25):
        n = 20 if j <= 4 else 40
        s = f"t12.2022.{j:02d}"
        texts[s] = {p: [str(rng.choice(S.PHRASES)) for _ in range(n)] for p in ("val", "pool")}
        if j in (5, 6) or j <= 4 or True:
            for p in ("val", "pool"):
                for i, t in enumerate(texts[s][p]):
                    streams[f"{s}|{p}|{i}"] = S.world_lp(t, np.random.default_rng([j, i, p == "pool"]))

    class St:
        def __call__(self, key):
            return streams[key]

        def keys(self):
            return list(streams)

    cfg = json.loads(json.dumps(CFG))
    cfg["t12"]["sessions_used"] = [5, 6]
    cfg["t12"]["n_vocab"] = len(S.VOCAB)
    cfg["t12"]["null_uniform"] = cfg["t12"]["null_shuffled"] = 3
    orig = T12.B.VOCAB
    try:
        T12.B.VOCAB = list(S.VOCAB)  # the synthetic streams have the synthetic vocabulary
        res = T12.run(St(), texts, {"config": {"stride": 4}, "parts": ["val", "pool"]}, guard, ctx.tap, set(S.LEX),
                      cfg, {"x": {"ok": True}}, None, null=True, shadow=False)
    finally:
        T12.B.VOCAB = orig
    assert res["sessions_used"] == [5, 6] and res["phase_c_items"] == 70
    assert res["label"]["label"] in T12.T12_LABELS and res["label"]["label"] != "T-X", res["why"]
    for seed in (2, 3):
        r = res["per_seed"][seed]
        assert r["items"] == 70 and r["code_ok"] and r["commits"] >= r["wrong"]
    assert res["oov_first_word_share"] == 0.0 and res["null_substitute"]["n_uniform"] == 6
    recs = res.pop("_records")
    assert len(recs[2]) == 70 and _text_free({k: v for k, v in res.items()})
    bad = T12.run(St(), texts, {"config": {"stride": 4}, "parts": ["val", "pool"]}, guard, ctx.tap, set(S.LEX),
                  cfg, {"x": {"ok": False}}, None, null=False, shadow=False)
    assert bad["label"]["label"] == "T-X"  # a hash mismatch


def test_no_gpu_used():
    assert not torch.cuda.is_initialized()
