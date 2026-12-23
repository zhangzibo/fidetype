"""F2.2.3 replay epoch sampler: rules R1-R9 and checks G2-G10 on synthetic labels (no real data)."""

from __future__ import annotations

import hashlib
import importlib.util
from pathlib import Path

import numpy as np
import pytest

PATH = Path(__file__).resolve().parents[1] / "experiments" / "2026-12-23-firewall-replay-pairing" / "sampler.py"
spec = importlib.util.spec_from_file_location("replay_sampler", PATH)
sm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sm)

MASTER = 2026122300


def synth(n_people=16, err_rate=0.3, seed=7):
    """16 people x 3 sessions x 10 runs x 40 trials; S3 has some small rotations."""
    rng = np.random.default_rng(seed)
    P, S, R, T, rot = [], [], [], [], []
    for p in range(n_people):
        for s in (1, 2, 3):
            for r in range(1, 11):
                for t in range(40):
                    P.append(p); S.append(s); R.append(r); T.append(t)
                    if rng.random() < err_rate:
                        rot.append(float(rng.choice([3.0, 9.0, 12.0, 20.0, 40.0, 60.0]) if s == 3 else rng.choice([20.0, 40.0, 60.0])))
                    else:
                        rot.append(0.0)
    lab = {"person": np.array(P), "session": np.array(S), "run": np.array(R), "trial_in_run": np.array(T), "rot": np.array(rot)}
    scores = rng.random(len(P))
    return lab, scores


@pytest.fixture(scope="module")
def data():
    return synth()


def test_seed_formula_matches_harness():
    h = hashlib.sha256(b"fidetype.f2.v1|pair|2026122300").digest()
    ref = np.random.Generator(np.random.PCG64(np.random.SeedSequence(int.from_bytes(h[:8], "big")))).permutation(16)
    assert np.array_equal(sm.pair(MASTER), ref)
    assert sorted(sm.pair(MASTER).tolist()) == list(range(16))


def test_standin_truth_count():
    for rho, n_w in ((0.05, 2), (0.10, 4), (0.20, 8)):
        w = sm.standin_truth(MASTER, 0, 3, 40, rho)
        assert w.sum() == n_w and len(w) == 40
    assert np.array_equal(sm.standin_truth(MASTER, 0, 3), sm.standin_truth(MASTER, 0, 3))


@pytest.mark.parametrize("cond", ["clean", "drift"])
def test_trace_checks_pass(data, cond):
    lab, scores = data
    tr = sm.build_trace(lab, scores, MASTER, cond)
    chk = sm.check_trace(tr, lab, MASTER)
    assert all(chk.values()), chk
    assert len(tr["subjects"]) == 16


def test_class_follows_truth_and_no_reuse(data):
    lab, scores = data
    y = (lab["rot"] != 0).astype(int)
    tr = sm.build_trace(lab, scores, MASTER, "clean")
    for sub in tr["subjects"]:
        rows = []
        for s in sub["slots"]:
            assert y[s["primary"]["row"]] == (s["truth"] == "wrong")
            assert y[s["reserve_error"]["row"]] == 1 and y[s["reserve_correct"]["row"]] == 0
            assert s["primary"]["e"] == scores[s["primary"]["row"]]
            rows += [s["primary"]["row"], s["reserve_error"]["row"], s["reserve_correct"]["row"]]
        assert len(set(rows)) == len(rows)


def test_clean_split_whole_runs(data):
    lab, _ = data
    for p in range(16):
        cal, test = sm.pools(lab, "clean", MASTER, p)
        rc, rt = set(lab["run"][cal].tolist()), set(lab["run"][test].tolist())
        assert len(rc) == 5 and len(rt) == 5 and not (rc & rt)
        assert len(cal) == 200 and len(test) == 200
        assert set(lab["session"][np.r_[cal, test]].tolist()) == {2}


def test_drift_excludes_small_rotations(data):
    lab, _ = data
    ar = np.abs(lab["rot"])
    for p in range(16):
        cal, test = sm.pools(lab, "drift", MASTER, p)
        assert set(lab["session"][cal].tolist()) == {2} and set(lab["session"][test].tolist()) == {3}
        assert not np.any((ar[test] > 0) & (ar[test] < 20))


def test_xperson_not_built(data):
    lab, _ = data
    with pytest.raises(ValueError):
        sm.pools(lab, "xperson", MASTER, 0)


def test_deterministic_and_replicates_differ(data):
    lab, scores = data
    a = sm.canonical(sm.build_trace(lab, scores, MASTER, "clean"))
    b = sm.canonical(sm.build_trace(lab, scores, MASTER, "clean"))
    c = sm.canonical(sm.build_trace(lab, scores, MASTER + 1, "clean"))
    assert sm.sha(a) == sm.sha(b) and sm.sha(a) != sm.sha(c)


def test_pairing_independent_of_draws(data):
    lab, scores = data
    tr = sm.build_trace(lab, scores, MASTER, "drift")
    assert [s["errp_person"] for s in tr["subjects"]] == sm.pair(MASTER).tolist()


def test_pool_exhausted_raises(tmp_path):
    lab, scores = synth(err_rate=0.05)  # clean half B holds about 10 errors < 44 needed
    with pytest.raises(sm.PoolExhausted):
        sm.build_trace(lab, scores, MASTER, "clean")


def test_build_and_write_writes_nothing_when_a_pool_runs_out(tmp_path, monkeypatch):
    """Drive the build-and-write step of main(): a (replicate, condition) after a good one runs out, so no file at all."""
    monkeypatch.setattr(sm, "OUT", tmp_path)
    lab, scores = synth(err_rate=0.30)
    # drift pools are fine; make the clean test pool of one person run out of errors
    lab = {k: v.copy() for k, v in lab.items()}
    p0 = int(sm.pair(MASTER + 1)[0])
    cal_runs = sm.clean_cal_runs(MASTER + 1, p0, np.arange(1, 11))
    m = (lab["person"] == p0) & (lab["session"] == 2) & ~np.isin(lab["run"], cal_runs)
    lab["rot"][m] = 0.0
    res = sm.build_and_write(lab, scores, {"r0": MASTER, "r1": MASTER + 1}, ("drift", "clean"), sm.OUT, log=lambda s: None)
    assert res["stopped"] and res["failed"][1] == "clean" and not res["written"]
    assert "r0_drift" in res["traces"]  # an earlier build succeeded in memory, yet nothing was written
    assert not list(tmp_path.glob("trace_*.json")) and not (tmp_path / "manifest.json").exists()


def test_build_and_write_writes_all_when_checks_pass(tmp_path, data):
    lab, scores = data
    res = sm.build_and_write(lab, scores, {"r0": MASTER, "r1": MASTER + 1}, ("clean", "drift"), tmp_path, log=lambda s: None, extra={"x_sha256": "0"})
    assert res["written"] and not res["stopped"]
    assert len(list(tmp_path.glob("trace_*.json"))) == 4 and (tmp_path / "manifest.json").exists()


def raw_gen(purpose, master, key=()):
    h = hashlib.sha256(f"fidetype.f2.v1|{purpose}|{master}".encode()).digest()
    return np.random.Generator(np.random.PCG64(np.random.SeedSequence(int.from_bytes(h[:8], "big"), spawn_key=key)))


@pytest.mark.parametrize("c,v", [(0, 0), (1, 5), (0, 15)])
def test_draws_rebuilt_from_raw_seedsequence(c, v):
    """Prereg 4.2-4.4 rebuilt from raw SeedSequence(..., spawn_key=(c, v)) for every purpose string."""
    rng = np.random.default_rng(3)
    y = (rng.random(200) < 0.3).astype(int)
    rows = np.arange(200)
    w_ref = np.zeros(40, bool)
    w_ref[np.sort(raw_gen("truth_standin", MASTER, (c, v)).choice(40, 4, replace=False))] = True
    w = sm.standin_truth(MASTER, c, v)
    assert np.array_equal(w, w_ref)
    err, cor = rows[y == 1], rows[y == 0]
    pe = err[raw_gen("errp_error", MASTER, (c, v)).permutation(len(err))]
    pc = cor[raw_gen("errp_correct", MASTER, (c, v)).permutation(len(cor))]
    prim = np.empty(40, int)
    prim[w], prim[~w] = pe[:4], pc[:36]
    re_, rc_ = np.sort(pe[4:]), np.sort(pc[36:])
    g = raw_gen("reserve", MASTER, (c, v))
    re_, rc_ = re_[g.permutation(len(re_))][:40], rc_[g.permutation(len(rc_))][:40]
    d = sm.draw_subject(rows, y, w, MASTER, c, v)
    assert np.array_equal(d["primary"], prim) and np.array_equal(d["reserve_error"], re_) and np.array_equal(d["reserve_correct"], rc_)
    for p in (0, 7):
        perm = raw_gen("split_errp", MASTER, (0, p)).permutation(10)
        assert np.array_equal(sm.clean_cal_runs(MASTER, p, np.arange(1, 11)), np.sort(perm[:5] + 1))
    assert np.array_equal(sm.pair(MASTER), raw_gen("pair", MASTER).permutation(16))


def test_correct_epochs_run_out_while_errors_suffice():
    y = np.r_[np.ones(44, int), np.zeros(75, int)]  # 44 errors is enough; 76 correct are needed
    with pytest.raises(sm.PoolExhausted):
        sm.draw_subject(np.arange(119), y, sm.standin_truth(MASTER, 0, 0), MASTER, 0, 0)


def test_privacy_check():
    assert sm.privacy_ok({"traces": {"r0_clean": {"slots": 640, "sha256": "ab"}}})
    assert not sm.privacy_ok({"per": {"a1": 3}})
    assert not sm.privacy_ok({"x": ["b6"]})
    assert not sm.privacy_ok({"subjects": []})
    assert not sm.privacy_ok({"scores": list(range(100))})
