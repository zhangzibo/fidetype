"""CPU tests for the Plan B runner emgseeds.py (no data, no GPU): config = plan, run order, output-folder guard,
launcher arguments, the outcome glue over the frozen rules, caps, the commit gate, the smoke guard, and an
end-to-end tiny run on a fake store with an exact pause / resume."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pytest
import torch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import emg_seeds_rules as RU  # noqa: E402
import emgseeds as B  # noqa: E402

_spec = importlib.util.spec_from_file_location("planb_launch", HERE / "launch.py")  # not P15-54's launch.py
L = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(L)

f3s = B.f3s
CFG = B.load_config()
TINY = f3s.e1.TrunkCfg(d=16, dilations=(1, 2), ff_mult=2, vocab=98)


def test_config_matches_plan():
    assert B.check_cfg(CFG) == [] and B.check_lr(CFG) == []
    assert Path(CFG["out"]).resolve() == B.OUT.resolve() and B.OUT.name == "f3-emg-seeds"
    assert CFG["target"]["steps"]["12"] == 800 and CFG["stability"]["blank_bias"] == 9.6
    bad = json.loads(json.dumps(CFG)); bad["caps"]["total_hours"] = 20.0; bad["target"]["steps"]["12"] = 500
    assert len(B.check_cfg(bad)) == 2


def test_plan_slots_order_and_counts():
    groups = RU.roles(json.loads((HERE.parent / "2026-11-25-f3-small-data-falcon/results/session_roles.json")
                                 .read_text(encoding="utf-8"))["counts"])
    p = B.plan_slots(groups, CFG)
    assert len([x for x in p if x["group"] == "F"]) == 60 and len([x for x in p if x["group"] == "O"]) == 40
    assert [x["group"] for x in p] == ["F"] * 60 + ["O"] * 40
    assert [(x["arm"], x["j"]) for x in p[:5]] == [("R", None), ("E", None), ("E0", None), ("E", 0), ("R", 0)]
    assert [x["dir"] for x in p[:5]] == ["F/R-b12-s40", "F/E-b12-s40", "F/E0-b12-s40", "F/E-b12-s40-d0",
                                         "F/R-b12-s40-d0"]
    assert sorted({x["seed"] for x in p if x["group"] == "F"}) == list(range(40, 52))
    assert sorted({x["seed"] for x in p if x["group"] == "O"}) == list(range(40, 48))
    assert len({x["dir"] for x in p}) == 100 and all(x["budget"] == 12 for x in p)


def test_output_folder_guard_and_launcher_args(tmp_path):
    d = B.DERIVED
    assert B.F3.check_out(d / "f3-emg-seeds", d, own=B.OWN)
    for other in ("p15-54", "p15-49", "f3-same-user", ""):
        assert not B.F3.check_out(d / other if other else d, d, own=B.OWN)
    assert B.main(["smoke", "--out", str(B.OUT)]) == B.REFUSED
    assert B.main(["prep", "--out", str(d / "p15-49")]) == B.REFUSED
    assert L.parse([]) == ("all", L.OUT) and L.OUT == B.OUT
    assert L.parse(["smoke", "--out", str(tmp_path)]) == ("smoke", tmp_path.resolve())
    assert L.parse(["smoke", "--out", str(L.OUT)]) is None and L.parse(["pilot"]) is None


def test_smoke_stand_ins_are_no_test_session():
    sm = CFG["planb"]["smoke"]["groups"]
    used = {x for g in sm.values() for x in g["test"]}
    counts = json.loads((HERE.parent / "2026-11-25-f3-small-data-falcon/results/session_roles.json")
                        .read_text(encoding="utf-8"))["counts"]
    real = RU.roles(counts)
    assert not used & (set(real["F"]["test"]) | set(real["O"]["test"]) | set(RU.SAME_USER_F_TEST))
    assert all(counts[x] >= RU.BUDGET + RU.TEST_LAST for x in used)


def test_committed_session_roles_matches_rules():
    p = HERE / "results" / "session_roles.json"
    if not p.exists():
        pytest.skip("stage 0 not run yet")
    rec = json.loads(p.read_text(encoding="utf-8"))
    assert rec["smoke"] is False and rec["groups"] == json.loads(json.dumps(RU.roles(rec["counts"])))
    assert rec["groups"]["F"]["test"] == ["20220901", "20220929", "20221006", "20221018", "20221025"]
    def keys(x):
        if isinstance(x, dict):
            return set(x) | set().union(*(keys(v) for v in x.values()))
        return set().union(*(keys(v) for v in x)) if isinstance(x, list) else set()
    assert not keys(rec) & {"text", "cue", "x", "edits"}  # no sentence text, no neural value
    assert {f.name for f in p.parent.iterdir()} <= {"session_roles.json", "results.json", "summary.json"}


# --- outcome glue over the frozen rules ----------------------------------------------------------------------------


def _res(arm, s, cer_shift, ref, base, trained=True, c1=0.95):
    e = (base + cer_shift).clip(0)
    return {"arm": arm, "seed": s, "test_ref": ref.tolist(), "test_edits_final": e.tolist(),
            "test_cer_final": float(e.sum() / ref.sum()), "trained": trained, "c1_shuffled_cer": c1}


def _world(seeds, gain_e=0.0, gain_e0=0.0, der=0.95, untrained=()):
    rng = np.random.default_rng(1)
    ref = rng.integers(20, 40, 50).astype(float)
    normal, derd = {}, {}
    for s in seeds:
        base = (ref * 0.7 + rng.normal(0, 1, 50)).round()
        normal[("R", 12, s)] = _res("R", s, 0, ref, base, trained=("R", s) not in untrained)
        normal[("E", 12, s)] = _res("E", s, -np.round(gain_e * ref), ref, base)
        normal[("E0", 12, s)] = _res("E0", s, -np.round(gain_e0 * ref), ref, base)
        for a in ("E", "R"):
            derd[(a, 12, s, 0)] = der
    return normal, derd


def test_group_eval_labels():
    seeds = list(range(40, 52))
    r = CFG["rules"]
    n, d = _world(seeds, gain_e=0.1, gain_e0=0.1)
    g = B.group_eval(n, d, set(), seeds, 12, r)
    assert g["E_vs_R"]["verdict"] == "WIN" and g["label"] == "E-trunk" and g["reads_R"] == "R-reads"
    assert g["E0_label"] == "win-no-control" and g["C2_E"]["n_seeds_fail"] == 0
    n, d = _world(seeds, gain_e=0.1, gain_e0=0.0)
    g = B.group_eval(n, d, set(), seeds, 12, r)
    assert g["label"] == "E-head" and g["E0_vs_R"]["verdict"] == "NULL"
    n, d = _world(seeds, gain_e=0.0)
    assert B.group_eval(n, d, set(), seeds, 12, r)["label"] == "E-null"
    n, d = _world(seeds, gain_e=0.1, gain_e0=0.1, der=0.6)  # deranged runs do as well: C2 fails
    g = B.group_eval(n, d, set(), seeds, 12, r)
    assert g["label"] == "E-invalid-win" and g["reads_R"] == "R-no-read" and g["C2_E"]["n_seeds_fail"] == 12
    n, d = _world(seeds, gain_e=-0.1)
    assert B.group_eval(n, d, set(), seeds, 12, r)["label"] == "E-neg"
    n, d = _world(seeds, gain_e=0.1, gain_e0=0.1, untrained={("R", 45)})
    g = B.group_eval(n, d, set(), seeds, 12, r)
    assert g["label"] == "E-unstable" and g["E0_label"] == "unstable"
    n, d = _world(seeds, gain_e=0.1)
    g = B.group_eval(n, d, {("E", 12, 41, 0)}, seeds, 12, r)  # S4: untrained deranged run fails its C2 seed
    assert g["C2_E"]["pass"] is False and g["label"] == "E-invalid-win"


def test_group_eval_missing_gives_no_label_and_outcome():
    seeds = list(range(40, 48))
    n, d = _world(seeds, gain_e=0.1, gain_e0=0.1)
    del n[("E0", 12, 47)]
    g = B.group_eval(n, d, set(), seeds, 12, CFG["rules"], ["E0-b12-s47"])
    assert g["label"] is None and g["no_label_reasons"] and g["missing_runs"] == ["E0-b12-s47"]
    n2, d2 = _world(list(range(40, 52)), gain_e=0.1, gain_e0=0.0)
    f = B.group_eval(n2, d2, set(), list(range(40, 52)), 12, CFG["rules"])
    o = B.experiment_outcome({"F": f, "O": g})
    assert o["primary"] == "E-head" and o["secondary"] is None and o["agree"] is None
    n3, d3 = _world(seeds, gain_e=0.0)
    o2 = B.experiment_outcome({"F": f, "O": B.group_eval(n3, d3, set(), seeds, 12, CFG["rules"])})
    assert o2 == RU.outcome("E-head", "E-null", "pass", "pass", "null-no-control", "null-no-control")


def test_c2_band_triggers_extra_need_three():
    seeds = [40]
    n, d = _world(seeds, gain_e=0.1)
    need = f3s.c2_need(n[("E", 12, 40)]["test_cer_final"], CFG["rules"])
    d[("E", 12, 40, 0)] = need + 0.01  # inside the band: 3 runs needed
    g = B.group_eval(n, d, set(), seeds, 12, CFG["rules"])
    assert g["C2_E"]["pass"] is None and g["label"] is None
    d[("E", 12, 40, 1)] = need + 0.02; d[("E", 12, 40, 2)] = need - 0.01
    g = B.group_eval(n, d, set(), seeds, 12, CFG["rules"])
    assert g["C2_E"]["pass"] is True and g["C2_E"]["seeds"]["40"]["n_runs"] == 3


def test_committed_gate_fails_without_files(tmp_path):
    ok, why = f3s.committed(tmp_path / "x.json", tmp_path / "y.json")
    assert not ok


# --- end to end on a fake store ------------------------------------------------------------------------------------


def _fake_store(n_sess=4, n_trials=24, C=8):
    rng = np.random.default_rng(0)
    meta, arrays = [], {}
    for s in range(n_sess):
        d = f"2022010{s + 1}"
        xs, off = [], [0]
        for t in range(n_trials):
            nb = int(rng.integers(10, 20))
            xs.append(rng.integers(0, 4, (nb, C)).astype(np.uint8)); off.append(off[-1] + nb)
            meta.append({"date": d, "trial": t, "block": 0, "n_bins": nb, "row": t, "text": f"ab {t % 7}"})
        arrays[d] = (np.concatenate(xs), np.asarray(off))
    return f3s.H2Store(meta, arrays)


def _tiny_env(out: Path, ckpt: Path) -> f3s.Env:
    cfg = json.loads(json.dumps(CFG))
    cfg["model"]["n_h2"] = 8
    cfg["target"]["steps"] = {k: 3 for k in cfg["target"]["steps"]}
    cfg["target"]["warmup"] = 1
    cfg["sources"]["e_checkpoint"] = str(ckpt)
    groups = {"F": {"test": ["20220101", "20220102"], "seeds": [40, 41]},
              "O": {"test": ["20220103", "20220104"], "seeds": [40]}}
    out.mkdir(parents=True, exist_ok=True)
    return f3s.Env(cfg=cfg, out=out, device="cpu", trunk=TINY, roles={"test_last": 10, "groups": groups, "smoke": True},
                   h2=_fake_store(), max_frames_override=200)


def _fake_ckpt(tmp_path) -> Path:
    p = tmp_path / "fake_e.pt"
    with torch.random.fork_rng(devices=[]):
        torch.random.default_generator.manual_seed(123)
        m = f3s.Net(TINY, {"h2": (8, 1)}, per_session=False, vocab=98)
        torch.save({"model": m.state_dict()}, p)
    return p


def test_fake_ckpt_preserves_cpu_rng(tmp_path, monkeypatch):
    before = torch.get_rng_state()
    _fake_ckpt(tmp_path)
    assert torch.equal(torch.get_rng_state(), before)

    def fail_save(*args):
        raise OSError("checkpoint write failed")

    monkeypatch.setattr(torch, "save", fail_save)
    with pytest.raises(OSError, match="checkpoint write failed"):
        _fake_ckpt(tmp_path)
    assert torch.equal(torch.get_rng_state(), before)


def _records(out: Path) -> dict:
    keep = ("test_cer_final", "test_edits_final", "final_train_loss", "loss_curve", "c1_shuffled_cer", "trained",
            "init_seed", "attempt", "steps")
    return {p.parent.relative_to(out).as_posix(): {k: json.loads(p.read_text(encoding="utf-8")).get(k) for k in keep}
            for p in sorted(out.glob("*/*/result.json"))}


def test_conditional_c2_log_on_resume(tmp_path, monkeypatch):
    env = _tiny_env(tmp_path / "resume", tmp_path / "unused.pt")
    env.roles["groups"]["F"]["seeds"] = [40]
    attempts, messages = [], []
    env.log = messages.append

    def target(env, spec, max_steps):
        name = spec["dir"]
        attempts.append(name)
        if name.endswith("E-b12-s40-d2") and attempts.count(name) == 1:
            return {"partial": True}
        # E triggers the pair at exactly 0.75. R's first deranged CER is outside the band.
        cer = 0.60 if spec["j"] is None else (0.75 if spec["arm"] == "E" else 0.90)
        result = {"final_train_loss": 1.0, "prior_loss": 1.0, "test_cer_final": cer}
        (env.out / name).mkdir(parents=True, exist_ok=True)
        f3s.e1.save_json(result, env.out / name / "result.json")
        return result

    monkeypatch.setattr(f3s, "target_run", target)
    assert not B.run_group(env, "F", "core")
    assert [m.split("]")[0] for m in messages] == ["[F/E-b12-s40-d1", "[F/E-b12-s40-d2"]
    messages.clear()
    before = len(attempts)
    # Resume just the unfinished extra run; the first deranged result still determines the schedule.
    assert B.run_group(env, "F", "core")
    assert attempts[before:] == ["F/E-b12-s40-d2", "F/R-b12-s40-d0"]
    assert len(messages) == 1 and messages[0].startswith("[F/E-b12-s40-d2]")
    attempts.clear()
    messages.clear()
    assert B.run_group(env, "F", "core") and not attempts and not messages


def _restart_case(out, phase):
    B.RESULTS = out / "unused-public"
    env = _tiny_env(out, out.parent / "fake_e.pt")
    assert B.run_all(env) == 0 and (out / "DONE").exists()


def test_plan_b_fresh_interpreter(tmp_path):
    from f3_restart_test import compare_restart

    _fake_ckpt(tmp_path)
    full, resumed = compare_restart(_restart_case, tmp_path)
    expected = _records(full)
    assert "O/R-b12-s40-d0" in expected and expected == _records(resumed)
    summaries = [json.loads((p / "summary.json").read_text(encoding="utf-8")) for p in (full, resumed)]
    for summary in summaries:
        summary.pop("time")
    assert summaries[0] == summaries[1]


def test_end_to_end_and_pause_resume_exact(tmp_path, monkeypatch):
    monkeypatch.setattr(B, "RESULTS", tmp_path / "public")
    ck = _fake_ckpt(tmp_path)
    a = _tiny_env(tmp_path / "a", ck)
    assert B.run_all(a) == 0 and (a.out / "DONE").exists()
    s = json.loads((a.out / "summary.json").read_text(encoding="utf-8"))
    assert s["smoke"] is True and set(s["groups"]) == {"F", "O"}
    rules = s["stability_rules"].copy()
    assert rules.pop("_comment") == "Plan B rules S1-S4 (plan.md section 6.1)."
    assert rules == {k: v for k, v in a.cfg["stability"].items() if k != "_comment"}
    for g in ("F", "O"):
        lab = s["groups"][g]["label"]
        assert lab in RU.E_LABELS or (lab is None and s["groups"][g]["no_label_reasons"])
    ra = _records(a.out)
    assert {"F/R-b12-s40", "F/E-b12-s40", "F/E0-b12-s40", "F/E-b12-s40-d0", "F/R-b12-s41-d0", "O/R-b12-s40-d0"} <= set(ra)
    assert not B.RESULTS.exists()  # a scratch run only publishes under its own output folder
    # E copies trunk + head; E0 copies the trunk only and has the head of R at the same seed
    e = torch.load(a.out / "F/E-b12-s40/final.pt", weights_only=True)
    assert e["model"]["head.weight"].shape == (98, 16)
    r0 = f3s.init_target(a, "R", 40, 2); e0 = f3s.init_target(a, "E0", 40, 2)
    sr, se, sc = r0.state_dict(), e0.state_dict(), torch.load(ck, weights_only=True)["model"]
    assert torch.equal(sr["head.weight"], se["head.weight"]) and torch.equal(sr["head.bias"], se["head.bias"])
    assert all(torch.equal(se[k], sc[k]) for k in se if k.startswith(("blocks.", "out_norm.")))
    assert not all(torch.equal(sr[k], se[k]) for k in se if k.startswith("blocks."))
    # pause after the first step of a run, then resume until done: equal records
    b = _tiny_env(tmp_path / "b", ck)
    n_pause = 0
    while True:
        (b.out / "pause").write_text("")
        try:
            rc = B.run_all(b)
        except f3s.R8.Paused:
            n_pause += 1
            (b.out / "pause").unlink()
            continue
        break
    assert rc == 0 and n_pause >= 10
    assert _records(b.out) == ra


def test_e_d_and_r_d_use_the_same_labels(tmp_path):
    st = _fake_store()
    pool, _ = st.split(["20220101", "20220102"], 12, 10)
    perm = f3s.e1.derangement(len(pool), np.random.default_rng([40, 77]))
    assert not np.any(perm == np.arange(len(pool)))  # derangement depends on the pool and [seed, 77 + j] only


def test_caps_move_from_group_f_to_o(tmp_path):
    env = _tiny_env(tmp_path / "c", _fake_ckpt(tmp_path))

    class Clk:
        h = 6.0

        def hours(self):
            return self.h

        def save(self):
            pass

    env.clock = Clk()
    assert B.run_all(env) == 0
    s = json.loads((env.out / "summary.json").read_text(encoding="utf-8"))
    assert s["groups"]["F"]["label"] is None and len(s["groups"]["F"]["missing_runs"]) == 10
    assert not s["groups"]["O"]["missing_runs"]
    env2 = _tiny_env(tmp_path / "d", _fake_ckpt(tmp_path))
    env2.clock = Clk(); env2.clock.h = 11.0
    with pytest.raises(f3s.CapReached):
        B.run_all(env2)
