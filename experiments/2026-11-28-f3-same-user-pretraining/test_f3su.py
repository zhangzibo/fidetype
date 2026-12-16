"""CPU tests for the Plan A runner f3su.py (no real data, no GPU): config, roles and time order, smoke roles, run order,
source-trial removal, PD derangement, C2 trigger, cell labels, caps, gates, and an end-to-end run on synthetic data
with an exact stop / resume."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest
import torch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import f3su  # noqa: E402

f3s, SR, e1 = f3su.f3s, f3su.SR, f3su.e1
CFG = json.loads((HERE / "config.json").read_text(encoding="utf-8"))
P54 = json.loads((f3su.P54_DIR / "config.json").read_text(encoding="utf-8"))
COUNTS = {"20220518": 30, "20220523": 48, "20220525": 36, "20220601": 48, "20220603": 48, "20220606": 47,
          "20220608": 25, "20220613": 48, "20220615": 36, "20220622": 48, "20220901": 30, "20220929": 24,
          "20221006": 24, "20221018": 24, "20221025": 23, "20221027": 24, "20221101": 24, "20221103": 24,
          "20221208": 24, "20221215": 12, "20230228": 24}
TINY = e1.TrunkCfg(d=16, dilations=(1, 2), ff_mult=2, vocab=98)


# --- config ----------------------------------------------------------------------------------------------------------


def test_config_matches_plan_and_p1554():
    t, pc, s2, r = CFG["target"], CFG["pretrain"], CFG["stage2"], CFG["rules"]
    assert t["lr"] == 1e-3 and t["steps"] == {"3": 500, "12": 800, "24": 1100}
    for k in ("lr_min", "warmup", "weight_decay", "clip", "max_frames", "ckpt_minutes", "noise_sd", "offset_sd",
              "time_masks", "time_mask_max"):
        assert t[k] == P54["target"][k], k
    for k in ("steps", "lr", "lr_min", "warmup", "weight_decay", "clip", "max_frames", "ckpt_minutes", "seed"):
        assert pc[k] == P54["pretrain"][k], k
    assert pc["steps"] == 10000 and pc["perm_seed"] == P54["pretrain"]["P"]["perm_seed"] == 12345
    assert pc["derangement_rng"] == [12345, 77]
    assert pc["order"] == [["P", "F"], ["PD", "F"], ["P", "O"], ["PD", "O"]]
    assert s2["seeds"] == [30, 31, 32, 33, 34] and not set(s2["seeds"]) & set(P54["stage2"]["seeds"] + [10, 20, 21, 22, 23, 24])
    assert s2["track_order"] == ["F", "O"] and s2["normal_arms"] == s2["deranged_arms"] == ["R", "P", "PD"]
    for k, v in r.items():
        assert v == P54["rules"][k], k
    for k, v in CFG["stability"].items():
        if not k.startswith("_"):
            assert v == P54["stability"][k], k
    assert CFG["caps"] == {"track_F_hours": 8.0, "total_hours": 20.0}
    assert CFG["trunk"] == P54["trunk"] and CFG["model"] == P54["model"]
    assert CFG["roles"]["test_last"] == SR.TEST_LAST == 10 and CFG["roles"]["symbol_map"] == P54["roles"]["symbol_map"]
    assert Path(CFG["out"]) == f3su.OUT


# --- roles ------------------------------------------------------------------------------------------------------------


def test_real_roles_time_order_and_smoke_roles():
    r = SR.roles(COUNTS)
    f3su.check_time_order(r)
    bad = json.loads(json.dumps(r))
    bad["O"]["source"].append("20220603")
    with pytest.raises(RuntimeError):
        f3su.check_time_order(bad)
    bad = json.loads(json.dumps(r))
    bad["F"]["source"].append("20221215")  # between two track-F test sessions
    with pytest.raises(RuntimeError):
        f3su.check_time_order(bad)
    sm = f3su.smoke_roles({**r, "test_last": 10}, COUNTS)
    real_test = set(r["F"]["test"]) | set(r["O"]["test"])
    for t in ("F", "O"):
        assert not set(sm[t]["test"]) & real_test and not set(sm[t]["source"]) & real_test
        assert set(sm[t]["test"]) <= set(r[t]["source"]) and max(sm[t]["source"]) < min(sm[t]["test"])
        assert all(COUNTS[d] >= max(sm[t]["budgets"]) + 10 for d in sm[t]["test"])
    assert sm["F"]["test"] == ["20221018", "20221025"] and sm["O"]["test"] == ["20220525", "20220601"]


def test_target_plan_order_and_counts():
    roles = SR.roles(COUNTS)
    p = f3su.target_plan(roles, CFG)
    assert len(p) == 150 and [x["track"] for x in p] == ["F"] * 60 + ["O"] * 90
    head = [(x["arm"], x["budget"], x["seed"], x["j"]) for x in p[:12]]
    assert head == [("R", 12, 30, None), ("P", 12, 30, None), ("PD", 12, 30, None), ("R", 12, 30, 0),
                    ("P", 12, 30, 0), ("PD", 12, 30, 0), ("R", 3, 30, None), ("P", 3, 30, None),
                    ("PD", 3, 30, None), ("R", 3, 30, 0), ("P", 3, 30, 0), ("PD", 3, 30, 0)]
    assert [x["budget"] for x in p[60:78:6]] == [24, 12, 3] and p[-1]["seed"] == 34
    assert f3su.run_dir("F", "PD", 12, 30, 0) == "F/PD-b12-s30-d0"


def test_check_out(tmp_path):
    d = tmp_path / "derived"
    assert f3su.check_out(d / "f3-same-user", d) and f3su.check_out(d / "f3-same-user" / "x", d)
    assert not f3su.check_out(d / "p15-49", d) and not f3su.check_out(d / "p15-54", d) and not f3su.check_out(d, d)
    assert f3su.check_out(tmp_path / "scratch", d)


# --- synthetic store --------------------------------------------------------------------------------------------------

DATES = ["20220101", "20220102", "20220103", "20220104", "20220105", "20220106"]
FAKE_ROLES = {"O": {"source": ["20220101"], "test": ["20220102", "20220103"], "budgets": [3, 12, 24]},
              "F": {"source": ["20220101", "20220102", "20220103"], "test": ["20220104", "20220105"],
                    "budgets": [3, 12]},
              "unused": ["20220106"]}


def fake_store(n_trials=36, C=8):
    rng = np.random.default_rng(0)
    meta, arrays = [], {}
    for s, d in enumerate(DATES):
        xs, off = [], [0]
        for t in range(n_trials):
            nb = int(rng.integers(8, 14))
            xs.append(rng.integers(0, 4, (nb, C)).astype(np.uint8)); off.append(off[-1] + nb)
            text = f"s{s} t{t}"
            if d == "20220101" and t == 0:
                text = f"s1 t{n_trials - 1}"  # equals a test sentence of track O (last trial of 20220102)
            meta.append({"date": d, "trial": t, "block": 0, "n_bins": nb, "row": t, "text": text})
        arrays[d] = (np.concatenate(xs), np.asarray(off))
    return f3s.H2Store(meta, arrays)


def test_source_trials_removal_and_pd_derangement():
    st = fake_store()
    keep_o, rem_o = f3su.source_trials(st, FAKE_ROLES["O"], 10)
    assert rem_o == 1 and len(keep_o) == 35 and st.meta[keep_o[0]]["trial"] == 1
    keep_f, rem_f = f3su.source_trials(st, FAKE_ROLES["F"], 10)
    assert rem_f == 0 and len(keep_f) == 108
    assert [st.meta[i]["date"] for i in keep_f] == sorted(st.meta[i]["date"] for i in keep_f)
    p = f3su.source_targets(st, keep_f, "P", [12345, 77])
    pd = f3su.source_targets(st, keep_f, "PD", [12345, 77])
    assert all(np.array_equal(p[i], st.tgt[i]) for i in keep_f)
    assert not any(np.array_equal(pd[i], st.tgt[i]) for i in keep_f)  # texts are unique: no fixed point
    assert sorted(e1.decode(v) for v in pd.values()) == sorted(e1.decode(v) for v in p.values())  # same text set
    perm = e1.derangement(len(keep_f), np.random.default_rng([12345, 77]))
    assert np.array_equal(pd[keep_f[0]], st.tgt[keep_f[int(perm[0])]])
    with pytest.raises(ValueError):
        f3su.source_targets(st, keep_f, "R", [12345, 77])
    bad = {"source": ["20220101", "20220104"], "test": ["20220104"], "budgets": [3]}
    with pytest.raises(RuntimeError):
        f3su.source_trials(st, bad, 10)
    rec = f3su.build_record(st, {d: 36 for d in DATES}, FAKE_ROLES, 10)
    assert rec["tracks"]["O"]["source_removed"] == 1 and rec["tracks"]["F"]["days_since_last_source"] == {
        "20220104": 1, "20220105": 2}
    assert "time" not in rec and all("text" not in json.dumps(v) for v in rec["tracks"].values())


# --- rules glue ---------------------------------------------------------------------------------------------------------


def test_needs_extra_pd_uses_both_references():
    r = CFG["rules"]
    # need(P normal 0.30) = 0.75; need(PD normal 0.70) = 0.80
    assert f3su.needs_extra({"P": 0.30, "PD": 0.70}, "PD", 0.80, r)  # within band of the PD need only
    assert f3su.needs_extra({"P": 0.30, "PD": 0.30}, "PD", 0.76, r)
    assert not f3su.needs_extra({"P": 0.30, "PD": 0.30}, "PD", 0.90, r)
    assert f3su.needs_extra({"R": 0.70}, "R", 0.81, r) and not f3su.needs_extra({"R": 0.40}, "R", 0.95, r)


def _res(arm, b, s, edits, ref, trained=True, c1=0.95):
    k = len(ref)
    return {"arm": arm, "budget": b, "seed": s, "test_edits_final": list(map(float, edits)), "test_ref": ref,
            "test_cer_final": float(np.sum(edits) / np.sum(ref)), "trained": trained, "c1_shuffled_cer": c1,
            "per_session": {}, "falcon_wer_mean": 0.0, "n": k}


def _cell(p_err, pd_err, r_err, der_err, seeds=(30, 31, 32, 33, 34), b=12, untrained=()):
    ref = [20.0] * 50
    normal, der = {}, {}
    rng = np.random.default_rng(1)
    for s in seeds:
        for a, e in (("P", p_err), ("PD", pd_err), ("R", r_err)):
            ed = np.clip(rng.normal(e * 20, 1.0, 50), 0, None)
            normal[(a, b, s)] = _res(a, b, s, ed, ref, trained=(a, s) not in untrained)
        for a in ("R", "P", "PD"):
            der[(a, b, s, 0)] = der_err[a]
    return normal, der


def test_cell_eval_labels():
    r = {**CFG["rules"], "bootstrap_n": 500}
    seeds = [30, 31, 32, 33, 34]
    n, d = _cell(0.3, 0.7, 0.7, {"R": 0.99, "P": 0.99, "PD": 0.99})
    c = f3su.cell_eval(n, d, set(), 12, r, seeds)
    assert c["verdict"]["P|R"] == "WIN" and c["verdict"]["P|PD"] == "WIN" and c["p_label"] == "P-own-labels"
    assert c["pd_label"] == "null" and c["r_qualifier"] == "R-reads" and c["secondary_rule"]["P|R"]["seed_ci_min"] == 4
    n, d = _cell(0.3, 0.7, 0.7, {"R": 0.99, "P": 0.35, "PD": 0.99})  # P-d still decodes: source-carried
    assert f3su.cell_eval(n, d, set(), 12, r, seeds)["p_label"] == "P-own-labels-source-carried"
    n, d = _cell(0.3, 0.3, 0.7, {"R": 0.99, "P": 0.99, "PD": 0.99})
    c = f3su.cell_eval(n, d, set(), 12, r, seeds)
    assert c["p_label"] == "P-no-label-need" and c["pd_label"] == "valid-win"
    n, d = _cell(0.3, 0.7, 0.7, {"R": 0.99, "P": 0.99, "PD": 0.40})  # C2* fails
    assert f3su.cell_eval(n, d, set(), 12, r, seeds)["p_label"] == "P-invalid-win"
    n, d = _cell(0.8, 0.8, 0.5, {"R": 0.99, "P": 0.99, "PD": 0.99})
    assert f3su.cell_eval(n, d, set(), 12, r, seeds)["p_label"] == "P-neg"
    n, d = _cell(0.3, 0.7, 0.7, {"R": 0.99, "P": 0.99, "PD": 0.99}, untrained=[("PD", 31)])
    c = f3su.cell_eval(n, d, set(), 12, r, seeds)
    assert c["p_label"] == "P-unstable" and c["pd_label"] == "unstable"
    n, d = _cell(0.3, 0.7, 0.7, {"R": 0.99, "P": 0.99, "PD": 0.99}, untrained=[("P", 31)])
    c = f3su.cell_eval(n, d, set(), 12, r, seeds)
    assert c["p_label"] == "P-unstable" and c["pd_label"] != "unstable"
    n, d = _cell(0.3, 0.7, 0.7, {"R": 0.99, "P": 0.99, "PD": 0.99})
    c = f3su.cell_eval(n, d, {("PD", 12, 30, 0)}, 12, r, seeds)  # untrained deranged PD run: C2* fails
    assert c["controls"]["C2*(P)"]["pass"] is False and c["p_label"] == "P-invalid-win"
    del n[("R", 12, 34)]
    c = f3su.cell_eval(n, d, set(), 12, r, seeds)
    assert c["p_label"] is None and c["status"] == "not run (cap)" and c["missing"] == ["R-s34"]
    n, d = _cell(0.3, 0.7, 0.7, {"R": 0.79, "P": 0.99, "PD": 0.99})  # R-d needs 3 runs; only one exists
    c = f3su.cell_eval(n, d, set(), 12, r, seeds)
    assert c["p_label"] is None and c["status"] == "incomplete control"


def test_outcome_from_partial_and_full():
    full = {("F", 12): "P-own-labels", ("F", 3): "P-null", ("O", 3): "P-own-labels", ("O", 12): "P-no-label-need",
            ("O", 24): "P-neg"}
    o = f3su.outcome_from(full)
    assert o == SR.outcome(full) and o["HA3"] == "O-win" and o["agree"] is True
    part = {("F", 12): "P-null"}
    o = f3su.outcome_from(part)
    assert o["primary"] == "P-null" and o["HA2"] == "not run (cap)" and o["HA3"] == "not run (cap)" and o["agree"] is None


class FakeClock:
    def __init__(self, total=0.0, f=0.0):
        self.t, self.f, self.active = total, f, None

    def hours(self):
        return self.t

    def track_hours(self, t):
        return self.f if t == "F" else 0.0

    def set_track(self, t):
        self.active = t

    def save(self):
        pass


def test_cap_check_and_clocks(tmp_path, monkeypatch):
    env = f3su.Env(cfg=CFG, out=tmp_path, device="cpu", trunk=TINY, roles={})
    env.clock = FakeClock(7.9, 7.9)
    f3su.cap_check(env, "F")
    env.clock = FakeClock(8.0, 8.0)
    with pytest.raises(f3su.CapReached, match="F"):
        f3su.cap_check(env, "F")
    f3su.cap_check(env, "F", pretraining=True)
    f3su.cap_check(env, "O")
    env.clock = FakeClock(20.0, 1.0)
    with pytest.raises(f3su.CapReached, match="total"):
        f3su.cap_check(env, "O")
    now = [1000.0]
    monkeypatch.setattr(f3su.time, "time", lambda: now[0])
    c = f3su.Clocks(tmp_path / "clock.json")
    c.set_track("F"); now[0] += 3600
    c.set_track("O"); now[0] += 1800
    c.set_track(None); now[0] += 900
    assert c.hours() == pytest.approx(1.75) and c.track_hours("F") == pytest.approx(1.0)
    assert c.track_hours("O") == pytest.approx(0.5)
    c.save()
    c2 = f3su.Clocks(tmp_path / "clock.json")
    assert c2.hours() == pytest.approx(1.75) and c2.track_hours("F") == pytest.approx(1.0)


# --- end-to-end on synthetic data --------------------------------------------------------------------------------------


def tiny_env(out: Path, st, seeds=(30,)):
    cfg = json.loads(json.dumps(CFG))
    cfg["model"]["n_h2"] = 8
    cfg["target"]["steps"] = {k: 3 for k in cfg["target"]["steps"]}
    cfg["target"]["warmup"] = 1
    cfg["stage2"]["seeds"] = list(seeds)
    cfg["stability"]["trained_margin"] = 1e9
    cfg["rules"]["bootstrap_n"] = 200
    cfg["rules"]["c2_band"] = 10.0  # every C2 pair runs (tests the conditional path)
    roles = {**{t: FAKE_ROLES[t] for t in ("F", "O")}, "test_last": 10}
    out.mkdir(parents=True, exist_ok=True)
    rec = f3su.build_record(st, {d: 36 for d in DATES}, FAKE_ROLES, 10)
    e1.save_json(rec, out / "session_roles.json")
    env = f3su.Env(cfg=cfg, out=out, device="cpu", trunk=TINY, roles=roles, h2=st, max_frames_override=200)
    env.gates = False
    env.extra["pretrain_steps"] = 3
    return env


def records(out: Path) -> dict:
    rec = {}
    for p in sorted(out.rglob("result.json")):
        rec[p.relative_to(out).as_posix()] = json.loads(p.read_text(encoding="utf-8"))
    for p in sorted(out.glob("pretrain-*/DONE.json")):
        rec[p.relative_to(out).as_posix()] = json.loads(p.read_text(encoding="utf-8"))
    s = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    for k in ("time", "gpu_hours", "gpu_hours_track"):
        s.pop(k, None)
    rec["summary.json"] = s
    rec["pretrain.json"] = json.loads((out / "pretrain.json").read_text(encoding="utf-8"))
    return rec


def _restart_case(out, phase):
    f3su.RESULTS = out / "unused-public"
    f3su.p1554_p = lambda: None  # Exclude the historical comparison from synthetic summaries.
    env = tiny_env(out, fake_store())
    if phase == "pretrain":
        env.stop_after = 1
    elif phase == "target":
        # Finish the remaining pretraining updates, then stop in the first target.
        env.stop_after = len(env.cfg["pretrain"]["order"]) * env.extra["pretrain_steps"]
    assert f3su.run_all(env) == 0 and (out / "DONE").exists()


def test_pretrain_and_target_fresh_interpreter(tmp_path):
    from f3_restart_test import compare_restart

    full, resumed = compare_restart(_restart_case, tmp_path, ("pretrain", "target"))
    assert records(full) == records(resumed)


def test_end_to_end_stop_resume_exact(tmp_path, monkeypatch):
    monkeypatch.setattr(f3su, "p1554_p", lambda: None)
    st = fake_store()
    full = tiny_env(tmp_path / "full", st)
    assert f3su.run_all(full) == 0 and (full.out / "DONE").exists()
    a = records(full.out)
    n_runs = sum(k.endswith("result.json") for k in a)
    assert n_runs == 2 * 6 + 2 * 2 * 3 + 3 * 6 + 3 * 2 * 3  # normals + j0 per cell, plus 2 extra per deranged arm
    assert sorted(k for k in a if k.startswith("pretrain-")) == [
        "pretrain-P-F/DONE.json", "pretrain-P-O/DONE.json", "pretrain-PD-F/DONE.json", "pretrain-PD-O/DONE.json"]
    assert a["pretrain-PD-O/DONE.json"]["n_removed"] == 1 and a["pretrain-PD-O/DONE.json"]["derangement_rng"] == [12345, 77]
    s = a["summary.json"]
    assert set(s["cells"]) == {"F|3", "F|12", "O|3", "O|12", "O|24"}
    assert all(c["status"] == "done" and c["p_label"] in SR.P_LABELS for c in s["cells"].values())
    assert s["outcome"]["primary"] == s["cells"]["F|12"]["p_label"]
    lic = json.loads((full.out / "F/PD-b12-s30-d0/licence.json").read_text(encoding="utf-8"))
    assert lic["source_labels_deranged"] and lic["label_deranged"] and not lic["research_only"]
    # P and PD target runs copy trunk + head from their own track's pretraining
    pf = torch.load(full.out / "pretrain-P-F/final.pt", weights_only=True)["model"]
    po = torch.load(full.out / "pretrain-P-O/final.pt", weights_only=True)["model"]
    assert not torch.equal(pf["head.weight"], po["head.weight"])
    # stopped many times (a stop file after every 7th step, in pretraining and target runs), then resumed
    out = tmp_path / "stopped"
    n_stops = 0
    while True:
        env = tiny_env(out, st)
        env.stop_after = 7
        try:
            assert f3su.run_all(env) == 0
            break
        except f3s.R8.Paused:
            n_stops += 1
            (out / "stop").unlink()
    assert n_stops > 10
    b = records(out)
    assert a == b


def test_gates_block_in_order(tmp_path, monkeypatch):
    st = fake_store()
    env = tiny_env(tmp_path / "g", st)
    env.gates = True
    monkeypatch.setattr(f3su, "gate", lambda e, name: False)
    assert f3su.run_all(env) == f3su.WAITING
    assert not list(env.out.glob("pretrain-*"))  # gate 0 blocks everything
    monkeypatch.setattr(f3su, "gate", lambda e, name: name != "pretrain.json")
    assert f3su.run_all(env) == f3su.WAITING
    assert len(list(env.out.glob("pretrain-*/DONE.json"))) == 4 and (env.out / "pretrain.json").exists()
    assert not (env.out / "F").exists() and not (env.out / "O").exists()  # no target run before gate 1


def test_pretraining_s2_failure_stops(tmp_path):
    st = fake_store()
    env = tiny_env(tmp_path / "s", st)
    env.cfg["stability"]["trained_margin"] = -1e9
    with pytest.raises(f3su.PretrainStop):
        f3su.run_all(env)
    assert not (env.out / "F").exists()


def test_track_f_cap_skips_f_runs_only(tmp_path):
    st = fake_store()
    env = tiny_env(tmp_path / "c", st)
    env.clock = FakeClock(9.0, 9.0)
    assert f3su.run_all(env) == 0
    assert not (env.out / "F").exists() and (env.out / "O").exists()
    s = json.loads((env.out / "summary.json").read_text(encoding="utf-8"))
    assert s["cells"]["F|12"]["status"] == "not run (cap)" and s["outcome"]["primary"] == "not run (cap)"
    assert s["cells"]["O|24"]["status"] == "done"


def test_run_target_guards(tmp_path):
    st = fake_store()
    env = tiny_env(tmp_path / "t", st)
    spec = {"stage": "s2", "arm": "R", "budget": 3, "seed": 30, "j": None, "lr": 1e-3,
            "sessions": ["20220102", "20220103"], "dir": "F/x"}
    with pytest.raises(RuntimeError, match="track's test sessions"):
        f3su.run_target(env, "F", spec)
    env.extra["forbidden"] = ["20220104"]
    with pytest.raises(RuntimeError, match="smoke"):
        f3su.run_target(env, "F", {**spec, "sessions": ["20220104", "20220105"]})
    env.extra["forbidden"] = []
    (env.out / "pretrain-P-F").mkdir()
    e1.save_json({"source_last": "20220104", "track": "F"}, env.out / "pretrain-P-F" / "DONE.json")
    with pytest.raises(RuntimeError, match="strictly earlier"):
        f3su.run_target(env, "F", {**spec, "arm": "P", "sessions": ["20220104", "20220105"]})
    assert f3s.init_target is not f3su.init_target and f3s.licence is not f3su.licence  # hooks restored


def test_main_refusals(tmp_path):
    assert f3su.main(["all", "--out", str(tmp_path / "derived-like"), "--device", "cpu"]) == f3su.REFUSED
    assert f3su.main(["smoke", "--out", str(f3su.OUT), "--device", "cpu"]) == f3su.REFUSED
    assert f3su.main(["smoke", "--out", str(tmp_path / "x"), "--device", "cuda"]) == f3su.REFUSED
    assert f3su.main(["smoke", "--out", str(f3su.DERIVED / "p15-49"), "--device", "cpu"]) == f3su.REFUSED
    launch = _launcher()
    assert launch.main(["bogus"]) == 2 and launch.main(["smoke"]) == 2 and launch.main(["all", "x"]) == 2
    assert launch.main(["smoke", "--out", str(f3su.OUT)]) == 2
    assert launch.OUT == f3su.OUT


def _launcher():
    """This plan's launch.py, loaded by path (other experiments also have a module named 'launch')."""
    import importlib.util

    spec = importlib.util.spec_from_file_location("plana_launch", HERE / "launch.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_launcher_registers_viewer_once(tmp_path):
    launch = _launcher()
    launch.register_viewer(tmp_path, "all")
    v = json.loads((tmp_path / "viewer.json").read_text(encoding="utf-8"))
    assert v["kind"] == "f3" and v["pid_file"] == "run.pid" and v["logs"]["run"] == "run.log"
    assert v["total_runs"] == 154 == 4 + len(f3su.target_plan(SR.roles(COUNTS), CFG))
    assert [s["key"] for s in v["stages"]] == ["prep", "gate", "pretrain", "gate1", "F", "O", "summary"]
    assert "P15" not in v["name"]
    first = (tmp_path / "viewer.json").read_text(encoding="utf-8")
    launch.register_viewer(tmp_path, "smoke")  # a resume keeps the first file
    assert (tmp_path / "viewer.json").read_text(encoding="utf-8") == first


def test_committed_session_roles_matches_rules():
    p = HERE / "results" / "session_roles.json"
    if not p.exists():
        pytest.skip("stage 0 not run yet")
    rec = json.loads(p.read_text(encoding="utf-8"))
    real = SR.roles(rec["counts"])
    for t in f3su.TRACKS:
        for k in ("test", "source", "budgets"):
            assert rec["tracks"][t][k] == real[t][k], (t, k)
    assert rec["unused"] == real["unused"] == ["20221215"]
    assert rec["tracks"]["F"]["test"] == ["20221027", "20221101", "20221103", "20221208", "20230228"]
    assert rec["tracks"]["F"]["source_trials_kept"] == 539 and rec["tracks"]["O"]["source_trials_kept"] == 162
    f3su.check_time_order(f3su.roles_for_run(rec))
    assert rec["data"]["sha256_ok"] is True and rec["symbols_ok"] is True
    assert set(rec) == {"note", "test_last", "counts", "tracks", "unused", "h2_clipped_values", "symbols_ok", "data"}
