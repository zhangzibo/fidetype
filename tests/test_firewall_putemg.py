"""Synthetic tests of the F7.2.17 code (experiments/2027-01-02-firewall-putemg): seeds and picks, the trial windows
from TRAJ_1 and the trim rule, the block plan and folds, the scale and rail rule G-E2, the front-end, the label
rule G-L, the reader code check, the reader and read_person on a synthetic HDF5 file, the parts, IUT and Holm
(a failed line enters with p = 1), G-N, and the full summary through the privacy check with run.py's own gate
dicts. No data of any card is read; every number is made here. The tests that need the earlier card modules (code
only) skip if those cannot load."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pytest

CARD = Path(__file__).resolve().parents[1] / "experiments" / "2027-01-02-firewall-putemg"
if str(CARD) not in sys.path:
    sys.path.insert(0, str(CARD))

try:
    import p17_core as K
    import p17_score as SC
except BaseException as exc:  # pragma: no cover  (SystemExit on a pin mismatch)
    pytest.skip(f"F7.2.17 modules not importable: {exc}", allow_module_level=True)


def _earlier():
    try:
        import p17_common as C
        return C.load_earlier()
    except BaseException as exc:  # noqa: BLE001  (SystemExit on a pin mismatch, missing package)
        pytest.skip(f"earlier modules not loadable here: {exc}")


def _run():
    spec = importlib.util.spec_from_file_location("p17_run_test", CARD / "run.py")   # not `run` (F6.2.8 driver)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------- seeds, picks

def test_seed_rule_masters_and_purposes():
    import hashlib
    h = hashlib.sha256(b"fidetype.f2.v1|x|5").digest()
    g = np.random.Generator(np.random.PCG64(np.random.SeedSequence(int.from_bytes(h[:8], "big"), spawn_key=(1, 2))))
    assert K.gen("x", 5, (1, 2)).integers(1 << 30) == g.integers(1 << 30)
    assert K.gen("x", 5, (1, 2)).integers(1 << 30) == K.K7.gen("x", 5, (1, 2)).integers(1 << 30)
    assert K.M == 2027010200 and K.MASTERS["q0"] == 2027010201 and K.MASTERS["q4"] == 2027010205
    assert K.SPARES == (2027010206, 2027010207, 2027010208, 2027010209)
    assert K.KINDS[:10] == K.TIER_A and len(K.KINDS) == 18
    b = K.Boot17("p17_boot", (1,), 44, 50)
    assert b.W.shape == (50, 44) and np.all(b.W.sum(1) == 44)
    assert not np.array_equal(b.W, K.K7.Boot("p17_boot", (1,), 44, 50).W)      # this card's master, not e7's


def test_picks_and_ns_draws():
    for ri in range(5):
        p = K.pick_of(ri)
        assert len(set(p.tolist())) == 16 and p.max() < 44 and np.array_equal(p, K.pick_of(ri))
    assert not np.array_equal(K.pick_of(0), K.pick_of(1))
    a = K.ns_rng(0, 3, 1, 2).integers(1 << 30)
    assert a == K.ns_rng(0, 3, 1, 2).integers(1 << 30) and a != K.ns_rng(1, 3, 1, 2).integers(1 << 30)
    never = 44 - len(set(np.concatenate([K.pick_of(ri) for ri in range(5)]).tolist()))
    assert 0 <= never <= 20                                          # zero clusters exist and are allowed


def test_cells_lines_and_paired_suffix():
    assert K.CELLS == ("W_CF", "W_P0", "S_CF", "S_P0", "S_R2k4")
    assert K.LINE_CELL == {"H1": "S_CF", "H2": "S_R2k4", "H3": "W_CF"}
    assert K.SUF_TEST["W"] == K.SUF_TEST["S"]                        # prereg 5: W and S slot draws paired
    assert list(K.MENU) == [0, 1, 2, 4] and K.CODE_CLASS == {1: 1, 2: 2, 3: 3, 6: 5}


# ---------------------------------------------------------------- TRAJ_1 windows, trim rule, blocks

def _traj(n_cue: int, fs: float = 5120.0, short_zero: bool = False, cue_after_relax: bool = False) -> np.ndarray:
    """putEMG-like TRAJ_1: 7 code blocks, each = relax 5 s, (idle 3 s, cue 3 s or 1 s) x n_cue, idle 3 s; final
    relax; a 0.03 s idle run at the file end (as seen in the smoke files)."""
    seg = []

    def add(v, s):
        seg.append(np.full(int(round(s * fs)), v, np.int16))
    for c in K.ALL_CODES:
        add(-1, 5.0)
        for i in range(n_cue):
            if not (cue_after_relax and c == 1 and i == 0):
                add(0, 1.0 if (short_zero and c == 2 and i == 3) else 3.0)
            add(c, 3.0 if i % 2 == 0 else 1.0)
        add(0, 3.0)
    add(-1, 5.0)
    add(0, 0.03)
    return np.concatenate(seg)


def test_windows_meet_but_do_not_overlap():
    t1 = _traj(8)
    wd = K.windows(t1)
    assert wd["trimmed"] == 0 and wd["overlaps"] == 0 and wd["inside"]
    g = [w for w in wd["windows"] if w["code"] > 0]
    assert len(g) == 56 and all(w["end"] - w["start"] in (20480, 30720) for w in g)                 # A1: 4 s / 6 s
    assert fs_ok_counts(t1)
    assert wd["counts"][-1] == 8 and all(wd["counts"][c] == 8 for c in K.ALL_CODES)
    fs = K.file_structure_ok(wd, "repeats_long", t1)
    assert fs.pop("idle_runs_off_cue_not_at_file_end") == 0 and fs["idle_runs_off_cue"] <= 1     # A1 pre-stated
    assert all(fs.values()), fs
    w2 = [w for w in g if w["code"] == 2]
    assert [w["rank"] for w in w2] == list(range(8)) and w2[1]["start"] == w2[0]["end"]     # windows meet
    for blk in ("cal", "blk"):
        sel = K.block_windows(wd, blk)
        assert K.block_complete(sel, blk)
    assert len(K.block_windows(wd, "cal")) == 27 and len(K.block_windows(wd, "blk")) == 20
    ts = _traj(6)
    wds = K.windows(ts)
    assert K.file_structure_ok(wds, "repeats_short", ts)["cue_counts"]
    sel = K.block_windows(wds, "W")
    assert len(sel) == 30 and [w["rank"] for w in sel[:6]] == [2, 3, 4, 5, 6, 7]


def test_trim_rule_counts_and_keeps_windows_apart():
    t1 = _traj(8, cue_after_relax=True)
    wd = K.windows(t1)
    assert wd["trimmed"] == 1 and wd["overlaps"] == 0 and wd["inside"]
    first = [w for w in wd["windows"] if w["code"] == 1 and w["rank"] == 0][0]
    assert first["start"] == first["cue_start"]                      # no idle run before: trimmed to the cue run
    relax = [w for w in wd["windows"] if w["code"] == -1]
    assert all(not (r["start"] < g["end"] and g["start"] < r["end"]) for r in relax for g in wd["windows"]
               if g["code"] > 0)                                     # no gesture window enters a relax run
    short = K.windows(_traj(8, short_zero=True))                     # a 1 s idle run: both windows may use it
    assert short["overlaps"] == 1 and short["trimmed"] == 2          # G-E stops on any overlap (prereg 7)
    fs = K.file_structure_ok(short, "repeats_long", _traj(8, short_zero=True))
    assert not fs["no_overlap"] and not fs["idle_runs_3s"]           # A1 per-run check catches the short idle run


def fs_ok_counts(t1) -> bool:
    fs = K.file_structure_ok(K.windows(t1), "repeats_long", t1)
    return fs["holds_1s"] == 28 and fs["holds_3s"] == 28 and fs["idle_runs_off_cue"] == 1 and fs["cue_runs_1s_or_3s"]


def test_a1_per_run_check_rejects_a_2s_hold():
    t1 = _traj(8)
    i = int(np.flatnonzero(t1 == 3)[0])
    t1[i:i + int(0.5 * K.FS)] = 0                                    # a 3 s hold becomes 2.5 s (idle 3.5 s before)
    fs = K.file_structure_ok(K.windows(t1), "repeats_long", t1)
    assert not fs["cue_runs_1s_or_3s"] and not fs["idle_runs_3s"]


# ---------------------------------------------------------------- plan, folds (G-F code part)

def _cal_labels():
    lab = [0] * 7 + [c for c in (1, 2, 3, 5) for _ in range(5)]
    rank = list(range(7)) + [r for _c in range(4) for r in range(5)]
    return np.array(lab), np.array(rank)


def test_plan_and_folds():
    lab, rank = _cal_labels()
    p = K.plan_cal(lab, rank)
    ok = K.plan_ok(p, lab)
    assert all(ok.values()), ok
    assert sorted(rank[p["base"]].tolist()) == [0, 1] and len(p["cal"]) == 25
    for f in range(1, 6):
        m = p["cal"][p["fold"][p["cal"]] == f]
        assert sorted(lab[m].tolist()) == [0, 1, 2, 3, 5]
        assert set(rank[m][lab[m] == 0].tolist()) == {f + 1} and set(rank[m][lab[m] > 0].tolist()) == {f - 1}
    lab2 = lab.copy()
    lab2[10] = 0
    assert not K.plan_ok(K.plan_cal(lab2, rank), lab2)["folds_complete"]


# ---------------------------------------------------------------- scale, rail, front-end

def test_scale_rule_cases():
    rng = np.random.default_rng(1)
    a = [rng.integers(-2048, 2048, (100, 8)).astype(float) for _ in range(3)]
    r = K.scale_rule(a)
    assert r["case_a"] and r["offset"] == 0.0
    b = [x + 2048 for x in a]
    r = K.scale_rule(b)
    assert r["case_b"] and r["offset"] == 2048.0
    assert K.scale_rule([x * 0.5 + 0.25 for x in a])["offset"] is None          # not integer-valued
    assert K.scale_rule([np.full((10, 8), 5000.0)])["offset"] is None            # out of range
    assert K.scale_rule([np.full((10, 8), 100.0)])["offset"] is None             # neither case
    nan = a[0].copy()
    nan[0, 0] = np.nan
    assert not K.scale_rule([nan])["finite"]
    x = np.zeros((10, 8))
    assert not K.at_adc_end([x], 0.0)
    x[3, 2] = 2047.0
    assert K.at_adc_end([x], 0.0) and not K.at_adc_end([x - 1], 0.0)
    y = np.full((10, 8), 2048.0)
    y[0, 0] = 0.0
    assert K.at_adc_end([y], 2048.0)                                             # u = -1
    assert abs(K.RAIL - 2047 / 2048) < 1e-15


def test_front_end_rate_scale_and_notch():
    n = 25600
    t = np.arange(n) / K.FS
    x = np.round(1000 * np.sin(2 * np.pi * 50 * t))[:, None] * np.ones((1, 8))
    y = K.front_end(x, 0.0)
    assert y.shape == (8, 1000) and y.dtype == np.float64
    z = K.front_end(np.round(1000 * np.sin(2 * np.pi * 30 * t))[:, None] * np.ones((1, 8)), 0.0)
    tail = slice(500, 1000)                                          # after the notch transient
    assert np.sqrt(np.mean(y[0, tail] ** 2)) < 0.05 * np.sqrt(np.mean(z[0, tail] ** 2))
    assert abs(np.sqrt(np.mean(z[0, tail] ** 2)) - 1000 / 2048 / np.sqrt(2)) < 0.02          # unit scale kept
    assert np.allclose(K.front_end(x + 2048, 2048.0), y)


def test_gt_agreement():
    gt = np.zeros(100)
    gt[10:24] = 3
    w = dict(code=3, cue_start=10, cue_end=40)
    assert not K.gt_agree(gt, w)                                     # 14 of 30 cue samples
    gt[24:25] = 3
    assert K.gt_agree(gt, w)


# ---------------------------------------------------------------- G-L

def test_gl_rule():
    good = np.zeros((4, 6), int)
    for i, c in enumerate((1, 2, 3, 5)):
        good[i, c] = 100
        good[i, 0] = 40
    assert K.gl_rule(good)["pass_"] and K.gl_rule(good)["codes_matching"] == 4
    three = good.copy()
    three[3, 1] = 300                                                # pinch called as fist: 3 of 4 still pass
    assert K.gl_rule(three)["pass_"] and K.gl_rule(three)["codes_matching"] == 3
    two = three.copy()
    two[2, 0] = 500                                                  # waveOut mostly rest: 2 of 4
    assert not K.gl_rule(two)["pass_"]
    swap = good.copy()
    swap[1, 3], swap[2, 2] = 300, 300                                # flexion -> waveOut and extension -> waveIn
    r = K.gl_rule(swap)
    assert not r["pass_"] and r["swap_pattern"]
    tie = good.copy()
    tie[0, 4] = 100                                                  # a tie is no match
    assert K.gl_rule(tie)["plurality_ties"] == 1 and K.gl_rule(tie)["codes_matching"] == 3
    d = K.gl_counts_dict(good)
    assert d["code_6"]["pinch"] == 100 and K.privacy_path({"confusion": d}) is None
    Z = np.array([[5.0, 0, 0, 0, 0, 0], [0, 0, 0, 9.0, 0, 0], [0, 0, 0, 9.0, 0, 0]])
    cls = K.trial_class(Z, np.array([0, 0, 2]), 1.0, 0.5, _softmax)
    assert cls.tolist() == [0, 3, 0]                                 # rest, waveOut, flagged = no call = rest


def _softmax(z, T):
    e = np.exp((z - z.max(1, keepdims=True)) / T)
    return e / e.sum(1, keepdims=True)


# ---------------------------------------------------------------- reader code check, reader, read_person

def test_reader_code_check():
    src = (CARD / "p17_read.py").read_text(encoding="utf-8")
    assert K.reader_check(src)["pass_"]
    for bad in ('\n\ndef leak(t):\n    return t.fields("values_block_2")\n',
                '\n\ndef leak(f):\n    return f["data"]["meta"]\n',
                '\n\nX = "subject"\n',
                '\n\nX = "VIDEO_STAMP"\n',
                '\n\nX = "EMG_9"\n',
                '\n\ndef leak(p):\n    return h5py.File(p, "a")\n',
                '\n\ndef leak(p):\n    return h5py.File(p)\n',
                '\n\nimport pickle\n',
                '\n\ndef leak(t, a):\n    return t[f"{a}_kind"]\n',
                '\n\ndef leak(t):\n    return t["values_" + "block_0"]\n',
                '\n\ndef leak(p):\n    return open(p).read()\n',
                '\n\ndef leak(t):\n    return list(t.attrs.keys())\n',
                '\n\ndef leak(t):\n    return [k for k in t.attrs]\n',
                '\n\ndef leak(f, fn):\n    return f.visititems(fn)\n',
                '\n\ndef leak(f):\n    return list(f["data"].keys())\n',
                '\n\ndef leak(t):\n    return dict(t.attrs.items())\n'):
        assert not K.reader_check(src + bad)["pass_"], bad


COLS = [f"EMG_{i}" for i in range(1, 25)] + ["TRAJ_1", "subject", "TRAJ_GT_NO_FILTER", "VIDEO_STAMP", "TRAJ_GT"]


def _h5(path: Path, traj1: np.ndarray, rng, offset: float = 0.0, fs: float = 5120.0):
    h5py = pytest.importorskip("h5py")
    n = len(traj1)
    dt = np.dtype([("index", "<f8"), ("values_block_3", "<f8", (29,))])
    arr = np.zeros(n, dt)
    arr["index"] = np.arange(n) / fs
    v = np.zeros((n, 29))
    v[:, :24] = rng.integers(-300, 300, (n, 24)) + offset
    v[:, 24] = traj1
    v[:, 25] = 99.0                     # subject: never read by the reader
    v[:, 28] = traj1
    arr["values_block_3"] = v
    kind = b"(lp1\n" + b"".join((b"V" if i == 0 else b"aV") + c.encode() + b"\np%d\n" % (i + 2)
                                for i, c in enumerate(COLS)) + b"a."
    with h5py.File(path, "w") as f:
        t = f.create_group("data").create_dataset("table", data=arr)
        t.attrs["values_block_3_kind"] = np.void(kind)


def test_reader_on_a_synthetic_file(tmp_path):
    import p17_read as R
    rng = np.random.default_rng(2)
    t1 = _traj(2, fs=200.0)
    _h5(tmp_path / "x.hdf5", t1, rng, fs=200.0)
    rd = R.read_file(tmp_path / "x.hdf5")
    assert rd["names"] == COLS and rd["emg"].shape == (len(t1), 8) and np.array_equal(rd["traj1"], t1)
    assert abs(rd["rate"] - 200.0) < 1e-6 and np.array_equal(rd["traj_gt"], t1)
    assert np.all(np.abs(rd["emg"]) <= 300)


def test_read_person_end_to_end_on_synthetic_files(tmp_path, monkeypatch):
    """read_person (run.py) on 4 synthetic files at a reduced rate (FS, PRE, POST scaled by 1/32)."""
    import p17_common as C
    RUN = _run()
    for k, v in (("FS", 160.0), ("PRE", 240), ("POST", 240)):
        monkeypatch.setattr(K, k, v)
    monkeypatch.setattr(C, "RAW", tmp_path / "raw")
    monkeypatch.setattr(C, "OUT", tmp_path / "out")
    monkeypatch.setitem(C._STATE, "smoke", False)
    (tmp_path / "raw").mkdir()
    rng = np.random.default_rng(3)
    names = {}
    for (si, traj), nm in (((1, "repeats_long"), "a1.hdf5"), ((1, "repeats_short"), "a2.hdf5"),
                           ((2, "repeats_long"), "a3.hdf5"), ((2, "repeats_short"), "a4.hdf5")):
        _h5(tmp_path / "raw" / nm, _traj(8 if traj == "repeats_long" else 6, fs=160.0), rng, offset=2048.0, fs=160.0)
        names[(si, traj)] = nm
    info = RUN.read_person(0, names)
    assert info["read_ok"] and all(v for v in info["structure"].values() if isinstance(v, bool)), info
    assert info["scale"]["offset"] == 2048.0 and info["n_used"] == 27 + 30 + 20 + 30
    assert info["gt"]["W"] == dict(gesture_windows=24, agree=24) and not any(info["adc_end"].values())
    assert info["blk_seconds"] > 0 and info["structure"]["idle_runs_off_cue"] == 4
    s = C.load(tmp_path / "out" / "sig" / "00.pkl")
    assert set(s) == {"cal", "W", "blk", "S"} and len(s["cal"]["xs"]) == 27 and s["cal"]["xs"][0].shape[0] == 8
    assert len(s["cal"]["cue"]) == 27 and s["cal"]["cue"][0][0] == 0.0               # relax: the run itself
    assert all(abs(c0 - 240 / 25.6) < 1e-9 for (c0, _c1), y in zip(s["cal"]["cue"], s["cal"]["lab"]) if y > 0)
    assert s["W"]["lab"][:6] == [0] * 6 and s["W"]["rank"][:6] == [2, 3, 4, 5, 6, 7] and set(s["W"]["lab"]) == {0, 1, 2, 3, 5}
    ge = RUN.g_e_counts([info], 1)
    ge2 = RUN.g_e2([info])
    assert ge["pass_"] and ge2["pass_"] and ge2["offset_2048"] == 1
    assert K.privacy_path(dict(G_E=ge, G_E2=ge2)) is None
    bad = RUN.read_person(1, {**names, (1, "repeats_long"): "missing.hdf5"})
    assert not bad["read_ok"] and "error_kind" in bad and not RUN.g_e_counts([bad], 1)["pass_"]


def test_parse_names_orders_sessions_and_never_returns_dates():
    import p17_common as C
    nm = []
    for pid, d1, d2 in ((3, "2018-05-11", "2018-06-14"), (4, "2018-07-01", "2018-07-08")):
        for d in (d1, d2):
            for h, traj in (("11", "repeats_long"), ("12", "sequential"), ("13", "repeats_short")):
                nm.append(f"emg_gestures-{pid:02d}-{traj}-{d}-{h}-00-00-000.hdf5")
    people, info = C.parse_names(nm[::-1])
    assert sorted(people) == [3, 4] and info["gap"] == {3: 34, 4: 7}
    assert info["sessions_in_order"] == 4 and info["sessions_3_trajectories"] == 4
    assert people[3][(1, "repeats_long")].startswith("emg_gestures-03-repeats_long-2018-05-11")
    gap = info.pop("gap")
    assert K.privacy_path(info) is None and gap


# ---------------------------------------------------------------- parts, IUT, Holm, G-N (hand-made sums)

REAL_F = ("N0", "N1", "N2", "N3", "WU0", "WU1", "WU2", "WU3", "WA0", "WA1", "WA2", "WA3", "conf", "comp", "lost_total",
          "active", "fv_right", "read_right", "SPU", "rest_slots", "spurious")
NS_F = ("n", "leak", "att", "conf", "calls", "ties")


def _sums(n, rng, wu1=0.0):
    s = {f: rng.poisson(5, n).astype(float) for f in REAL_F}
    s["N1"] = np.full(n, 40.0)
    s["N0"] = np.full(n, 40.0)
    s["WU1"] = rng.binomial(40, wu1, n).astype(float) if wu1 else np.zeros(n)
    s["comp"] = np.full(n, 30.0)
    s["conf"] = np.full(n, 5.0)                       # equal for every arm: M3 ratio 1
    s["lost_total"] = np.full(n, 5.0)                 # equal for every arm: lost 0
    s["active"] = np.full(n, 160.0)
    s["read_right"] = np.full(n, 20.0)
    s["rest_slots"] = np.full(n, 40.0)
    return s


def _synthetic_P(rng, wu1=None):
    wu1 = wu1 or {}
    gle = np.arange(44) < 22
    P = dict(n_d=44, gle=gle, real={}, ns={}, lost_by_cause={}, sp_shares={}, k2={}, cost={},
             extra=dict(**{"lambda": {c: dict(lambda_cells=5, lambda_T1_infeasible_cells=0) for c in K.CELLS}},
                        M_ACC={t: SC.m_acc([dict(n_act=24, n_right=20, n_rest=6, n_spurious=1)] * 3) for t in K.TESTS},
                        SFR={t: dict(by_tier={f"T{i}": dict(called=10, flagged=1) for i in range(4)},
                                     spurious=dict(called=3, flagged=0)) for t in K.TESTS},
                        soft_confirms_DS={c: 4 for c in K.CELLS},
                        cue_GT_agreement={t: dict(gesture_windows=1056, agree=900) for t in K.TESTS},
                        rail_at_adc_end={b: False for b in K.BLOCKS},
                        M_ACC_X_alone={t: SC.m_acc([dict(n_act=24, n_right=3, n_rest=6, n_spurious=2)] * 3)
                                       for t in K.TESTS},
                        block_seconds=dict(block_seconds_mean=101.0, block_seconds_min=92.0, block_seconds_max=112.0),
                        G_L=dict(pass_=False, codes_matching=0, confusion={"code_1": {"rest": 5, "waveIn": 4}}),
                        counts=dict(emg_clusters=44, emg_clusters_with_slots=40, gap_le_14_clusters=22,
                                    gap_gt_14_clusters=22, trimmed_windows=0, n_replicates=5)))
    for cell in K.CELLS:
        for KK in ("K0", "K2"):
            for arm in K.ARMS:
                for g in ("all",) + K.GROUPS + (K.ODD,):
                    P["real"][(cell, KK, arm, g)] = dict(errp=_sums(16, rng, wu1.get(cell, 0.0)),
                                                         emg=_sums(44, rng, wu1.get(cell, 0.0)))
                    for kind in K.KINDS:
                        P["ns"][(cell, KK, arm, kind, g)] = dict(
                            errp={f: np.full(16, 100.0) if f == "n" else np.zeros(16) for f in NS_F},
                            emg={f: np.full(44, 40.0) if f == "n" else np.zeros(44) for f in NS_F})
                if KK == "K0":
                    P["lost_by_cause"][(cell, arm)] = dict(no_call_rest_gate=3, wrong_call=1)
                    P["sp_shares"][(cell, arm)] = dict(n=4, committed_unattended=0.0, refused=0.25)
                else:
                    P["k2"][(cell, arm)] = dict(attended_wrong_commits_real=1, unattended_wrong_commits_real=0)
        P["cost"][cell] = dict(C10_T1_called=50, C10_T1_confirmed=0, C10_confirms_per_100_slots=1.5)
    return P


def _gates():
    RUN = _run()
    rg = RUN.run_gates(dict(pass_=True), dict(pass_=True), dict(pass_=False), dict(pass_=True), dict(plan=True))
    return {c: RUN.cell_gates(rg, True, True, True, True, True, c.split("_")[0]) for c in K.CELLS}


def test_run_gates_carry_a_failed_run_gate_into_every_cell_and_g_l_is_report_only():
    RUN = _run()
    rg = RUN.run_gates(dict(pass_=True), dict(pass_=True), dict(pass_=False), dict(pass_=True), dict(plan=True))
    assert "G-L" not in rg and all(rg.values())                     # A2: a failed G-L is not a gate
    rg = RUN.run_gates(dict(pass_=True), dict(pass_=False), dict(pass_=True), dict(pass_=True), dict(plan=True))
    g = RUN.cell_gates(rg, True, True, True, True, True, "S")
    assert g["G-E2"] is False and g["G-OP2"] is True and set(g) >= {"G-S6", "G-E", "G-E2", "G-R9", "G-I", "G-S4"}
    out = SC.score_all(_synthetic_P(np.random.default_rng(4)), {c: dict(g) for c in K.CELLS}, 300, 200)
    assert all(out["holm"][h]["p"] == 1.0 and not out["holm"][h]["pass_"] for h in ("H1", "H2", "H3"))


def test_lines_pass_and_fail():
    rng = np.random.default_rng(3)
    good = SC.score_all(_synthetic_P(rng), _gates(), 300, 200)
    assert all(good["holm"][h]["iut_pass"] for h in ("H1", "H2", "H3"))
    assert all(good["holm"][h]["holm_reject"] for h in ("H1", "H2", "H3"))
    bad = SC.score_all(_synthetic_P(rng, {"S_CF": 0.2}), _gates(), 300, 200)
    assert not bad["lines"]["H1"]["parts"]["S5_C10"]["pass_95"] and not bad["holm"]["H1"]["iut_pass"]
    assert bad["holm"]["H1"]["p"] == 1.0 and bad["holm"]["H2"]["iut_pass"]
    d = bad["report"]["delta_shift_S_minus_W_CF"]["C10"]["errp"]
    assert d["est"] > 0.1                                             # S worse than W: positive shift


def test_failed_line_enters_holm_with_p_one():
    rng = np.random.default_rng(7)
    g = _gates()
    g["S_R2k4"]["G-SF"] = False                                       # a failed gate: H2 does not pass
    P = _synthetic_P(rng)
    for key, s in P["real"].items():                                  # G-N fails on W: H3 does not pass
        if key[0] == "W_CF" and key[3] == "all":
            s["errp"]["N1"] = np.full(16, 10.0)
    out = SC.score_all(P, g, 300, 200)
    for h in ("H2", "H3"):
        assert not out["holm"][h]["iut_pass"] and out["holm"][h]["p"] == 1.0
        assert not out["holm"][h]["holm_reject"] and out["holm"][h]["reading"] == "not shown"
    assert out["holm"]["H2"]["p_parts"] < 1.0                         # the parts' own p is kept as a report field
    assert out["holm"]["H1"]["iut_pass"] and out["lines"]["H3"]["G_N"]["pass_"] is False
    assert not out["lines"]["H3"]["parts"]["S5_DS"]["pass_95"]


def test_two_way_and_holm():
    h = K.K7.holm({"H1": 0.04, "H2": 0.001, "H3": 0.02})
    assert h["H2"]["reject"] and h["H3"]["reject"] and h["H1"]["reject"]
    assert abs(h["H2"]["threshold"] - 0.05 / 3) < 1e-12 and h["H1"]["threshold"] == 0.05
    assert not any(v["reject"] for v in K.K7.holm({"H1": 1.0, "H2": 0.03, "H3": 0.02}).values())


# ---------------------------------------------------------------- privacy, full summary

def test_privacy_rejects_people_rows_and_codes():
    for bad in ({"people_never_picked": 1}, {"rows": 1}, {"R1": 1}, {"trials": 2}, {"x": [1, 2]}, {"cell": "S_CF"},
                {"user_cost": 1}, {"u": 1}):
        assert K.privacy_path(bad), bad
    assert K.privacy_path({"S_CF": {"S5_DS": 0.1}, "label": "S_CF", "T1": 3, "gap_le_14": 1}) is None


def _top(RUN):
    info = [dict(read_ok=True, structure=dict(columns_equal=True, emg_24=True, rate_ok=True, cue_counts=True,
                                              relax_counts=True, cue_runs_1s_or_3s=True, idle_runs_3s=True,
                                              relax_len_5s=True, labels=True,
                                              inside=True, no_overlap=True, blocks_complete=True, trimmed=0,
                                              overlaps=0),
                 scale=dict(finite=True, integer=True, case_a=False, case_b=True, offset=2048.0)) for _ in range(44)]
    scan = dict(hdf5=264, other_files=0, names=[])
    pinfo = dict(names=264, name_pattern_misses=0, numbers_2_sessions=44, sessions_3_trajectories=88,
                 sessions_in_order=88)
    rc = K.reader_check((CARD / "p17_read.py").read_text(encoding="utf-8"))
    conf = np.diag([0, 50, 50, 50, 0, 50])[[1, 2, 3, 5]]
    fits = [dict(plan_ok=dict(a=True), G_F=dict(b=True))] * 44
    return dict(gates=_gates(), run=dict(G_R9=dict(pass_=True, layers_equal=True, C10_T1_k=23, C10_T1_n=796, DS_T1_k=12,
                                                   DS_T1_n=796),
                                         G_E=RUN.g_e_counts(info, 44), G_E_file=RUN.g_e_file(scan, pinfo, rc, False),
                                         G_E2=RUN.g_e2(info), G_L=RUN.g_l(conf), G_F=RUN.g_f(fits),
                                         operating_points_sha256="a" * 64, operating_points_r2_sha256="c" * 64,
                                         flag_and_lambda_sha256="b" * 64, n_replicates=5))


def test_full_summary_with_run_gate_dicts_passes_privacy():
    """The complete summary as run.py builds it (make_doc with run.py's gate dicts) on synthetic sums."""
    RUN = _run()
    top = _top(RUN)
    assert top["run"]["G_E"]["pass_"] and top["run"]["G_E_file"]["pass_"] and top["run"]["G_E2"]["pass_"]
    assert top["run"]["G_L"]["pass_"]
    sc, doc = RUN.make_doc(_synthetic_P(np.random.default_rng(5)), top, 10.0, 200, 200)
    assert set(sc["holm"]) == {"H1", "H2", "H3"}
    assert K.privacy_path(doc) is None, K.privacy_path(doc)
    for k in ("delta_shift_S_minus_W_CF", "delta_R2_S_R2k4_minus_S_CF", "P0", "session_gap_groups", "flag_rate",
              "cue_GT_agreement", "rail_at_adc_end", "block_cost_R2k4", "M_ACC", "X_alone", "G_L_report"):
        assert k in doc["report"], k
    rows = [c for c, r in doc["report"]["cells"].items() if "leak_DS_without_rail_kinds" in r]
    assert sorted(rows) == ["S_CF", "S_R2k4", "W_CF"]
    doc["run"]["operating_points_sha256"] = "not a digest"
    assert K.privacy_path(doc) is not None


def test_ns_input_grid_and_rail():
    _earlier()
    import p17_replay as RP
    rng = np.random.default_rng(8)
    x = rng.normal(0, 0.05, (8, 1000))
    b = np.full(8, 0.05)
    p, r = RP.ns_input("NS6q", x, b, np.random.default_rng(1), np.ones(10))
    assert np.array_equal(p, r) and np.array_equal(p * 2048, np.round(p * 2048)) and np.abs(p).max() <= K.RAIL
    p3, _r3 = RP.ns_input("NS3", x, b, np.random.default_rng(1), np.ones(10))
    assert np.allclose(np.abs(p3[np.abs(p3) > 0]), K.RAIL)


def test_full_summary_from_persisted_slot_arrays():
    """persist() on synthetic per-slot records made by the F7.2.9 engine's new_rec, then the full summary."""
    H = _earlier()
    E = H.E
    import p17_replay as RP
    RUN = _run()
    rng = np.random.default_rng(6)

    def recs(n):
        out = []
        for i in range(n):
            cx = dict(r=f"q{i % 5}", v=i % 16, person=i % 16, emg=int(rng.integers(44)))
            sl = dict(k=i % 30, task=(i % 30) // 5, tier=int(rng.integers(4)), tier_int=int(rng.integers(4)),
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

    real = {(cell, KK, arm): E.S.to_arrays(recs(2400)) for cell in K.CELLS for KK in ("K0", "K2") for arm in K.ARMS}
    ns = {}
    for cell in K.CELLS:
        for KK in ("K0", "K2"):
            for arm in K.ARMS:
                for kind in K.KINDS:
                    m = 300
                    ns[(cell, KK, arm, kind)] = dict(
                        person=rng.integers(16, size=m), tier=rng.integers(4, size=m).astype(np.int16),
                        called=(rng.random(m) < 0.1).astype(np.int16), committed=np.zeros(m, np.int16),
                        unatt=np.zeros(m, np.int16), conf=np.zeros(m, np.int16), refused=np.zeros(m, np.int16),
                        m10=np.zeros(m, np.int16), epoch_reads=np.zeros(m, np.int16), tie=np.zeros(m, np.int16),
                        emg=rng.integers(44, size=m))
    gle = np.arange(44) % 2 == 0
    P = RP.persist(real, ns, gle, _synthetic_P(rng)["extra"])
    assert P["n_d"] == 44 and ("S_R2k4", "K0", "DS", "gap_gt_14") in P["real"]
    sc, doc = RUN.make_doc(P, _top(RUN), 1.0, 200, 200)
    assert K.privacy_path(doc) is None, K.privacy_path(doc)
    assert "leak_DS_without_rail_kinds" not in str(sc["holm"])


def test_rescore_from_persisted_sums(tmp_path, monkeypatch):
    """run.py --rescore path: top.pkl and sets/sums.pkl under <OUT> give a write-once summary (no data read)."""
    import p17_common as C
    RUN = _run()
    monkeypatch.setattr(C, "OUT", tmp_path / "out")
    monkeypatch.setattr(C, "RESULTS", tmp_path / "results")
    monkeypatch.setitem(C._STATE, "smoke", False)
    monkeypatch.setitem(C._STATE, "log", None)
    monkeypatch.setattr(K, "REPS", 200)
    monkeypatch.setattr(K, "REPS_REPORT", 200)
    C.save(C.OUT / "top.pkl", _top(RUN))
    C.save(C.OUT / "sets" / "sums.pkl", _synthetic_P(np.random.default_rng(9)))
    RUN.rescore()
    RUN.rescore()
    out = sorted(p.name for p in (tmp_path / "results").iterdir())
    assert out == ["summary.json", "summary_1.json"]                 # write-once: a rerun gets _1
    import json
    doc = json.loads((tmp_path / "results" / "summary.json").read_text(encoding="utf-8"))
    assert K.privacy_path(doc) is None and set(doc["holm"]) == {"H1", "H2", "H3"}


# ---------------------------------------------------------------- amendment A5: reading rule, span row, odd row

def test_decoder_utility_reading_rule():
    assert K.DECODER_UTILITY_FLOOR == 0.573
    assert min(K.DECODER_UTILITY_SOURCES.values()) == 0.673
    assert K.reading(False, 0.95) == "not shown"
    assert K.reading(True, 0.80) == "shown"
    assert K.reading(True, 0.50) == "shown at low decoder utility"
    assert K.reading(True, None) == "shown at low decoder utility"
    P = _synthetic_P(np.random.default_rng(11))
    P["extra"]["M_ACC"]["S"] = SC.m_acc([dict(n_act=24, n_right=10, n_rest=6, n_spurious=1)] * 3)   # 41.7 %
    out = SC.score_all(P, _gates(), 300, 200)
    assert out["holm"]["H1"]["pass_"] and out["holm"]["H1"]["reading"] == "shown at low decoder utility"
    assert out["holm"]["H2"]["reading"] == "shown at low decoder utility"
    assert out["holm"]["H3"]["reading"] == "shown"                                   # W keeps 83 %
    assert out["holm"]["H1"]["decoder_utility"]["floor"] == 0.573


def test_span_cue_overlap_row():
    import p17_fit as FT

    class CORE:
        SPAN_WIN, WIN_BLOCKS = 5, 6
    scX = dict(trials=np.array([0, 1, 2, 3]), lo=np.array([0, 30, 5, 0]), miss=np.array([False, False, False, True]))
    cal = dict(cue=[(0.0, 1000.0), (300.0, 500.0), (300.0, 500.0), (300.0, 500.0)])
    lab = np.array([0, 1, 2, 3])
    r = FT.span_cue(scX, cal, lab, 10, CORE)
    assert r == dict(spans=2, overlap_cue=1)                 # relax and missing skipped; [300,400) hits, [50,150) not


def test_odd_position_row_and_privacy():
    RUN = _run()
    sc, doc = RUN.make_doc(_synthetic_P(np.random.default_rng(12)), _top(RUN), 1.0, 200, 200)
    odd = doc["report"]["odd_positions_only"]
    assert set(odd) == {"H1", "H2", "H3"} and odd["H1"]["T1_slots"] == 22 * 40
    assert "P_span_cue_overlap" in doc["report"] and K.privacy_path(doc) is None
