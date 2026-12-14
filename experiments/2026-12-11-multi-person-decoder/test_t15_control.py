"""Tests of t15_control.py (P19-11 T15 control) on synthetic items only: no real data, decoder or text.

The fake engine replaces torch, the word route and the T15 store; the frozen rule (cg2 loop, mpdlib gate and
labels, score helpers) runs unchanged."""
from __future__ import annotations

import copy
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import t15_control as T  # noqa: E402

TRUTH = "alpha beta gamma"
WRONG = "delta beta gamma"


class FakeEngine:
    """Synthetic sessions: 2 prior sessions, ``n_test`` test sessions, ``n_c`` phase-C items each.

    ``scen(seed, d, phase, j) -> (s_1, first word right)`` sets every item. ``decode`` returns the item itself as the
    "log-probability stream"; ``view`` turns it into a cg2-like prefix view."""

    def __init__(self, scen, n_test=2, n_c=40, trained=(), hx0_shift=0.0, hx0_top1_flip=0, stop_after=None,
                 out=None, pool=(), hx0_bad=False, hx0_flip_ids=()):
        import cg2

        self.cg2 = cg2
        self.cfg = cg2.merged_config()
        self.nA, self.nB = int(self.cfg["loop"]["n_phase_a"]), int(self.cfg["loop"]["n_check"])
        self.scen, self.n_test, self.n_c = scen, n_test, n_c
        self.prior = [9, 10]
        self.test = list(range(27, 27 + n_test))
        self.trained = set(trained)
        self.pool = set(trained) | set(pool)
        self.hx0_bad = hx0_bad
        self.hx0_flip_ids = set(hx0_flip_ids)
        self.hx0_shift, self.hx0_top1_flip = hx0_shift, hx0_top1_flip
        self.stop_after, self.out = stop_after, out
        self.seed = None
        self.decoded = []
        self.layers = []
        self.elig = cg2.make_loop(self.cfg, None, "eligibility", 0.90, self.cfg["q_lower"]["U1"])

    def specs(self):
        return self.prior, self.test

    def items(self, si):
        n = self.nA + self.nB + (self.n_c if si >= 27 else 5)
        out = []
        for j in range(n):
            phase = "A" if j < self.nA else "B" if j < self.nA + self.nB else "C"
            out.append({"id": f"sess{si}|item|{j}", "si": si, "j": j, "phase": phase, "text": TRUTH})
        return out

    def truth(self, it):
        return it["text"]

    def branch(self, seed):
        self.seed = seed
        return {"live": None, "trained_on": frozenset(self.trained), "pool_ids": frozenset(self.pool),
                "dir_hash": f"hash{seed}", "name": f"champ-s{seed}", "last_sess": 26}

    def decode(self, br, src, d, items):
        self.decoded.append((self.seed, d, len(items)))
        self.layers.append((d, src))
        if self.stop_after is not None and d == self.stop_after and items and items[0]["phase"] == "C":
            (Path(self.out) / "stop").write_text("", encoding="utf-8")
        return [dict(it, seed=self.seed) for it in items]

    def _view(self, it):
        score, right = self.scen(it["seed"], it["si"], it["phase"], it["j"])
        top1 = TRUTH if right else WRONG
        return {"top1": top1, "words": top1.split(), "mono": np.array([score, score * 0.9, score * 0.8]),
                "score": float(score), "risk": 0.1, "offered": [top1], "action": "offer"}

    def view(self, lp, which):
        return self._view(lp)

    def gate_ok(self, v):
        return bool(self.cg2.gate_ok(self.elig, v))

    def right(self, v, truth):
        return bool(self.cg2.first_word_right(v["words"], truth))

    def word_errors(self, hyp, truth):
        return int(hyp.split()[0] != truth.split()[0]), len(truth.split())

    def reset(self):
        pass

    def hx0_log(self, seed, d):
        if self.hx0_bad:
            raise T.ControlFault(f"S{d:02d}: malformed HX0 log")
        rows = []
        for it in self.items(d):
            v = self._view(dict(it, seed=seed))
            top1 = v["top1"]
            score = float(v["score"]) + self.hx0_shift
            if it["j"] < self.hx0_top1_flip:
                top1 = "x " + top1
            if it["id"] in self.hx0_flip_ids:  # a GPU n-best flip: other top-1, other offers, s_1 far away
                top1, score = "x " + top1, score - 0.0633
            rows.append({"id": it["id"], "phase": it["phase"], "top1": top1, "offered": [top1],
                         "mono": [score], "w_ed": 0, "w_n": 3})
        return rows


def make_cfg(tmp_path, n_test=2, n_c=40, cap_h=24.0):
    cfg = T.load_config()
    cfg = copy.deepcopy(cfg)
    blob = tmp_path / "data" / "frozen.bin"
    blob.parent.mkdir(parents=True, exist_ok=True)
    blob.write_bytes(b"frozen input")
    cfg["frozen"] = {"<bci-data>/frozen.bin": hashlib.sha256(b"frozen input").hexdigest()}
    cfg["expected"] = {"prior_sessions": 2, "test_sessions": n_test, "prior_labels": 90,
                       "phase_a": 24 * n_test, "check": 45 * n_test, "phase_c": n_c * n_test,
                       "decodes_all_seeds": 2 * (90 + 69 * n_test + n_c * n_test)}
    cfg["cpu_cap_hours"] = cap_h
    cfg["registered_pool_prior"] = {"2": 0, "3": 0}
    cfg["timing_items"] = 5
    return cfg


def good(seed, d, phase, j):
    return 0.999, True


def low(seed, d, phase, j):
    return 0.5, True


def wrong_in_c(seed, d, phase, j):
    return (0.999, phase != "C")


def go(tmp_path, scen, name="out", **kw):
    n_test, n_c = kw.pop("n_test", 2), kw.pop("n_c", 40)
    cfg = kw.pop("cfg", None) or make_cfg(tmp_path, n_test, n_c)
    out = tmp_path / name
    eng = FakeEngine(scen, n_test=n_test, n_c=n_c, out=out, **kw)
    code = T.run(out, tmp_path / f"{name}-summary.json", engine_factory=lambda: eng, ccfg=cfg,
                 data=tmp_path / "data")
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8")) if (out / "summary.json").exists() \
        else None
    return code, summary, eng, out


# --- label logic and coverage floor -------------------------------------------------------------------------------


def lab(commits, wrong, n=2191):
    return T.L.condition_label(commits, wrong, n)


def test_control_label_order_and_floor():
    assert T.control_label({2: lab(0, 0), 3: lab(69, 0)}, 70)["label"] == "C-V"
    r = T.control_label({2: lab(70, 0), 3: lab(69, 0)}, 70)
    assert r["label"] == "C-Q" and r["floor_met"] == {"2": True, "3": False}
    assert T.control_label({2: lab(70, 0), 3: lab(80, 0)}, 70)["label"] == "C-P"
    assert T.control_label({2: lab(70, 1), 3: lab(80, 0)}, 70)["label"] == "C-Q"  # T-Q on seed 2
    assert T.control_label({2: lab(10, 10), 3: lab(80, 0)}, 70)["label"] == "C-F"  # T-F before T-V
    assert T.control_label({2: lab(10, 10), 3: lab(80, 0)}, 70, fault=True)["label"] == "C-X"
    tx = dict(lab(80, 0), label="T-X")
    assert T.control_label({2: tx, 3: lab(80, 0)}, 70)["label"] == "C-X"
    # incomplete (cap): C-N, unless an observed T-F already stands
    assert T.control_label({2: lab(80, 0)}, 70, complete=False)["label"] == "C-N"
    assert T.control_label({2: lab(12, 12)}, 70, complete=False)["label"] == "C-F"


def test_label_code_check_and_its_failure(monkeypatch):
    assert T.label_code_check()["ok"]
    real = T.L.condition_label

    def tv_first(c, w, n, fault=False):
        r = real(c, w, n, fault)
        if c < 70:
            r["label"] = "T-V"
        return r

    monkeypatch.setattr(T.L, "condition_label", tv_first)
    with pytest.raises(T.ControlFault, match="T-F before T-V"):
        T.label_code_check()


def test_registration_digest():
    assert T.verify_registration(T.load_config()) == T.CONTROL
    bad = dict(T.load_config(), preregistration_sha256="0" * 64)
    with pytest.raises(T.ControlFault, match="digest"):
        T.verify_registration(bad)


# --- end to end on synthetic items -----------------------------------------------------------------------------


def test_pass_case_c_p_and_no_text(tmp_path):
    code, s, eng, out = go(tmp_path, good)
    assert code == T.DONE_OK and (out / "DONE").read_text().strip() == "C-P"
    assert s["control"]["label"] == "C-P" and s["status"] == "done"
    for seed in ("2", "3"):
        g = s["seeds"][seed]["guard"]
        assert g["label"] == "T-P" and g["commits"] == 80 and g["wrong"] == 0 and g["items"] == 80
        assert s["seeds"][seed]["floor_met"]
        assert s["seeds"][seed]["gate"]["first_open"]["session"] == 27
        assert s["seeds"][seed]["reproduction"]["passed"]
        assert s["seeds"][seed]["secondary"]["s1"]["guard"]["commits"] == 40  # gate opens only at S28 (90 labels)
    text = (out / "summary.json").read_text(encoding="utf-8")
    assert TRUTH not in text and WRONG not in text and "|item|" not in text
    assert json.loads((tmp_path / "out-summary.json").read_text())["control"]["label"] == "C-P"


def test_vacuous_case_c_v(tmp_path):
    code, s, _, _ = go(tmp_path, low)
    assert code == T.DONE_OK
    assert s["control"]["label"] == "C-V" and s["control"]["floor_met"] == {"2": False, "3": False}
    assert all(s["seeds"][k]["guard"]["label"] == "T-V" for k in ("2", "3"))


def test_unsafe_case_c_f(tmp_path):
    code, s, _, _ = go(tmp_path, wrong_in_c, n_test=6, n_c=40)
    assert code == T.DONE_OK
    g = s["seeds"]["2"]["guard"]
    assert g["commits"] >= 10 and g["wrong"] == g["commits"] and g["label"] == "T-F"
    assert s["control"]["label"] == "C-F"


def test_s2_removes_pool_items_and_reports_trained_on(tmp_path):
    trained = {f"sess9|item|{j}" for j in range(24, 54)}  # 30 prior labels trained the champion
    pool = {f"sess10|item|{j}" for j in range(24, 34)}  # 10 more are in the pool only
    cfg = make_cfg(tmp_path)
    cfg["registered_pool_prior"] = {"2": 40, "3": 40}
    code, s, _, _ = go(tmp_path, good, trained=trained, pool=pool, cfg=cfg)
    assert code == T.DONE_OK
    p = s["seeds"]["2"]
    assert p["prior_labels"]["in_trained_on"] == 30 and p["prior_labels"]["in_feedback_pool"] == 40
    assert p["secondary"]["s2"]["labels_at_end"] == 90 - 40 + 2 * 45
    assert p["secondary"]["s2_trained_on"]["labels_at_end"] == 90 - 30 + 2 * 45
    assert p["gate"]["labels_at_end"] == 90 + 2 * 45
    # the registered pool count is required in the full run
    cfg["registered_pool_prior"] = {"2": 41, "3": 40}
    code, s, _, _ = go(tmp_path, good, name="badpool", trained=trained, pool=pool, cfg=cfg)
    assert code == T.FAULTED and "feedback pool" in s["fault"]


def test_day_layer_of_every_decode(tmp_path):
    """H1: prior sessions (d <= 26) use their own layer; S27 onwards use the S26 layer (HX0 path)."""
    code, _, eng, _ = go(tmp_path, good, n_test=3)
    assert code == T.DONE_OK
    assert {d for d, _ in eng.layers} == {9, 10, 27, 28, 29}
    for d, src in eng.layers:
        assert src == (d if d <= 26 else 26)
    assert T.day_source(9, 26) == 9 and T.day_source(26, 26) == 26 and T.day_source(44, 26) == 26


def test_user_stream_index_matches_cg2(tmp_path, monkeypatch):
    """L8: the phase-C user stream is default_rng([seed, USER_ID U1, d, nA + nB + j]) as cg2 rng_user."""
    seen = []
    real = np.random.default_rng

    def spy(arg=None):
        if isinstance(arg, list) and len(arg) == 4:
            seen.append(tuple(arg))
        return real(arg)

    monkeypatch.setattr(T.np.random, "default_rng", spy)
    code, _, _, _ = go(tmp_path, good, n_c=40)
    assert code == T.DONE_OK
    import cg2
    for seed in (2, 3):
        for d in (27, 28):
            idx = sorted({i for s_, u, dd, i in seen if s_ == seed and dd == d})
            assert idx == list(range(69, 109))
    assert {u for _, u, _, _ in seen} == {cg2.USER_ID["U1"]}


# --- checks that give C-X -----------------------------------------------------------------------------------------


def test_input_hash_failure_is_c_x(tmp_path):
    cfg = make_cfg(tmp_path)
    cfg["frozen"]["<bci-data>/frozen.bin"] = "f" * 64
    code, s, eng, out = go(tmp_path, good, cfg=cfg)
    assert code == T.FAULTED and (out / "FAULT").exists()
    assert s["control"]["label"] == "C-X" and "SHA-256 mismatch" in s["fault"]
    assert eng.decoded == []  # no decode before the hash check
    assert T.run(out, None, engine_factory=lambda: eng, ccfg=cfg, data=tmp_path / "data") == T.REFUSED


def test_missing_input_is_c_x(tmp_path):
    cfg = make_cfg(tmp_path)
    cfg["frozen"] = {"<bci-data>/absent.bin": "0" * 64}
    code, s, _, _ = go(tmp_path, good, cfg=cfg)
    assert code == T.FAULTED and "cannot read" in s["fault"]


def test_reproduction_failures_are_c_x(tmp_path):
    code, s, _, _ = go(tmp_path, good, name="shift", hx0_shift=0.003)
    assert code == T.FAULTED and "delta s_1" in s["fault"] and s["control"]["label"] == "C-X"
    code, s, _, _ = go(tmp_path, good, name="ok", hx0_shift=0.0019)
    assert code == T.DONE_OK
    # 2 * (24 + 45 + 40) = 218 items per seed; 1 % allows 2 mismatches; 5 in the first session exceed it
    code, s, _, _ = go(tmp_path, good, name="flip", hx0_top1_flip=5)
    assert code == T.FAULTED and "flips > budget" in s["fault"]


def test_amendment_one_flip_with_large_delta_passes(tmp_path):
    code, s, _, _ = go(tmp_path, good, hx0_flip_ids={"sess28|item|100"})
    assert code == T.DONE_OK
    r = s["seeds"]["2"]["reproduction"]
    assert r["flips"] == 1 and r["flip_budget"] == 2 and r["flips_either_score_ge_0.90"] == 1
    assert r["flip_abs_delta_s1"] == [pytest.approx(0.0633)]
    assert r["max_abs_delta_s1_reproduced"] == 0.0 and r["reproduced"] == r["items"] - 1


def test_amendment_large_delta_on_reproduced_item_fails():
    rep = T.Repro(3433, 0.99, 0.002)
    log = [{"id": "a", "top1": "x y", "offered": ["x y"], "mono": [0.55]}]
    with pytest.raises(T.ControlFault, match="reproduced items"):
        rep.session(["a"], [{"top1": "x y", "offered": ["x y"], "score": 0.61}], log, full=True)
    # same top-1 but another offered list: a flip, not a breach
    rep = T.Repro(3433, 0.99, 0.002)
    rep.session(["a"], [{"top1": "x y", "offered": ["x y", "z"], "score": 0.61}], log, full=True)
    assert rep.result()["flips"] == 1 and rep.result()["flips_top1_differs"] == 0


def test_amendment_flip_budget_34_of_3433():
    def flips(n):
        rep = T.Repro(3433, 0.99, 0.002)
        ids = [f"i{k}" for k in range(n)]
        log = [{"id": i, "top1": "gpu", "offered": ["gpu"], "mono": [0.5]} for i in ids]
        rep.session(ids, [{"top1": "cpu", "offered": ["cpu"], "score": 0.6}] * n, log, full=True)
        return rep

    assert flips(0).allowed_mismatch() == 34
    assert flips(34).result()["flips"] == 34
    with pytest.raises(T.ControlFault, match="35 flips > budget 34"):
        flips(35)


def test_amendment_hash_mismatch_refuses_to_start(tmp_path):
    assert T.verify_amendment(T.load_config()) == T.load_config()["amendment"]["sha256"]
    cfg = make_cfg(tmp_path)
    cfg["amendment"] = dict(cfg["amendment"], sha256="0" * 64)
    code, s, eng, out = go(tmp_path, good, cfg=cfg)
    assert code == T.REFUSED and s is None and eng.decoded == []
    assert not any((out / m).exists() for m in T.MARKERS)


def test_test_item_in_trained_on_is_c_x_before_any_decode(tmp_path):
    code, s, eng, _ = go(tmp_path, good, trained={"sess28|item|70"})
    assert code == T.FAULTED and "check 4" in s["fault"]
    assert eng.decoded == []  # checks 1-2 and 4 for every seed run before the first decode (L1)


def test_bad_hx0_log_leaves_fault_marker(tmp_path):
    code, s, _, out = go(tmp_path, good, hx0_bad=True)
    assert code == T.FAULTED and (out / "FAULT").exists() and s["control"]["label"] == "C-X"


def test_score_fault_leaves_fault_marker(tmp_path, monkeypatch):
    def boom(*a, **k):
        raise T.S.ScoreFault("invalid guard counts")

    monkeypatch.setattr(T.S, "guard_counts", boom)
    code, s, _, out = go(tmp_path, good)
    assert code == T.FAULTED and (out / "FAULT").exists() and "invalid guard counts" in s["fault"]


def test_repro_id_order():
    rep = T.Repro(3, 0.99, 0.002)
    v = {"top1": "a", "offered": ["a"], "score": 0.5}
    log = [{"id": i, "top1": "a", "offered": ["a"], "mono": [0.5]} for i in ("x", "y", "z")]
    with pytest.raises(T.ControlFault, match="order"):
        rep.session(["y", "x", "z"], [v] * 3, log, full=True)
    rep.session(["x", "z"], [v] * 2, log, full=False)
    with pytest.raises(T.ControlFault, match="order"):
        T.Repro(3, 0.99, 0.002).session(["z", "x"], [v] * 2, log, full=False)
    r = T.Repro(3, 0.99, 0.002)
    with pytest.raises(T.ControlFault, match="delta"):  # a lost CPU score where the log has one
        r.session(["x"], [{"top1": "a", "offered": ["a"], "score": float("-inf")}], log, full=False)


# --- resume, checkpoint hash, stop, cap ---------------------------------------------------------------------------


def test_resume_after_stop_equals_uninterrupted(tmp_path):
    _, ref, _, _ = go(tmp_path, wrong_in_c, name="ref", n_test=3)
    out = tmp_path / "res"
    cfg = make_cfg(tmp_path, n_test=3)
    e1 = FakeEngine(wrong_in_c, n_test=3, out=out, stop_after=28)
    assert T.run(out, None, engine_factory=lambda: e1, ccfg=cfg, data=tmp_path / "data") == T.STOPPED
    meta = json.loads((out / "s2" / "state.json").read_text())
    assert meta["test_done"] == 2 and not meta["complete"]  # S27 and S28 saved; stopped before S29
    (out / "stop").unlink()
    e2 = FakeEngine(wrong_in_c, n_test=3, out=out)
    assert T.run(out, None, engine_factory=lambda: e2, ccfg=cfg, data=tmp_path / "data") == T.DONE_OK
    assert not [d for s, d, _ in e2.decoded if s == 2 and d in (9, 10, 27, 28)]  # nothing re-decoded
    got = json.loads((out / "summary.json").read_text())
    for k in ("2", "3"):
        assert got["seeds"][k]["guard"] == ref["seeds"][k]["guard"]
        assert got["seeds"][k]["sessions"] == ref["seeds"][k]["sessions"]
        assert got["seeds"][k]["secondary"] == ref["seeds"][k]["secondary"]
    assert got["control"] == ref["control"]


def test_checkpoint_hash_failure_refuses(tmp_path):
    out = tmp_path / "ck"
    cfg = make_cfg(tmp_path)
    e1 = FakeEngine(good, out=out, stop_after=28)
    assert T.run(out, None, engine_factory=lambda: e1, ccfg=cfg, data=tmp_path / "data") == T.STOPPED
    (out / "stop").unlink()
    meta = json.loads((out / "s2" / "state.json").read_text())
    pkl = out / "s2" / meta["file"]
    pkl.write_bytes(pkl.read_bytes() + b"tamper")
    e2 = FakeEngine(good, out=out)
    assert T.run(out, None, engine_factory=lambda: e2, ccfg=cfg, data=tmp_path / "data") == T.REFUSED
    assert not (out / "DONE").exists() and not (out / "FAULT").exists()
    # a checkpoint of another configuration is refused too
    ck = T.Checkpoint(out, 3, "cfg-a")
    ck.save({"prior_done": [], "test_done": [], "result": None})
    with pytest.raises(T.CheckpointError, match="different configuration"):
        T.Checkpoint(out, 3, "cfg-b").load()


def test_kill_between_pickle_and_index_resumes(tmp_path):
    """L3: a new pickle without its state.json (a kill between the two writes) leaves the old pair intact."""
    out = tmp_path / "kill"
    cfg = make_cfg(tmp_path, n_test=3)
    e1 = FakeEngine(good, n_test=3, out=out, stop_after=28)
    assert T.run(out, None, engine_factory=lambda: e1, ccfg=cfg, data=tmp_path / "data") == T.STOPPED
    (out / "stop").unlink()
    (out / "s2" / "state-99999.pkl").write_bytes(b"half written")
    ck = T.Checkpoint(out, 2, cfg["_config_sha256"])
    assert len(ck.load()["test_done"]) == 2
    e2 = FakeEngine(good, n_test=3, out=out)
    assert T.run(out, None, engine_factory=lambda: e2, ccfg=cfg, data=tmp_path / "data") == T.DONE_OK
    assert len(list((out / "s2").glob("state-*.pkl"))) == 1


def test_cap_at_start_is_c_n(tmp_path):
    cfg = make_cfg(tmp_path, cap_h=0.0)
    code, s, eng, out = go(tmp_path, good, cfg=cfg)
    assert code == T.CAPPED and (out / "CAP").exists()
    assert s["status"] == "cap" and s["control"]["label"] == "C-N" and s["seeds"] == {}


def test_cap_after_first_seed_keeps_it(tmp_path, monkeypatch):
    calls = {"n": 0}

    class LateClock(T.Clock):
        def over(self):
            calls["n"] += 1
            return calls["n"] > 4  # seed 2: 2 prior + 2 test sessions; seed 3 hits the cap

    monkeypatch.setattr(T, "Clock", LateClock)
    code, s, _, out = go(tmp_path, wrong_in_c, n_test=2)
    assert code == T.CAPPED and list(s["seeds"]) == ["2"]
    assert s["control"]["label"] in ("C-N", "C-F")
    assert s["control"]["label"] == ("C-F" if s["seeds"]["2"]["guard"]["label"] == "T-F" else "C-N")


def test_clock_sums_restarts(tmp_path):
    t = {"now": 100.0}
    c = T.Clock(tmp_path / "clock.json", 1.0, now=lambda: t["now"])
    t["now"] += 1800
    c.save()
    c2 = T.Clock(tmp_path / "clock.json", 1.0, now=lambda: t["now"])
    assert not c2.over()
    t["now"] += 1800
    assert c2.over() and c2.used_s() == pytest.approx(3600)


def test_cli_refuses_wrong_out(tmp_path, monkeypatch):
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(tmp_path))
    assert T.main(["run", "--out", str(tmp_path / "elsewhere")]) == T.REFUSED
    assert T.main(["run", "--smoke", "--out", str(tmp_path / "derived" / "x")]) == T.REFUSED
    assert T.main(["launch", "--smoke", "--out", str(tmp_path / "scratch")]) == T.REFUSED
