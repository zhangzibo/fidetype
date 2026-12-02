"""CPU unit tests of the speed bench (no GPU, no data): the hybrid GRU equals nn.GRU, the split collate equals the
M4-13 collate, the curve check, the output-folder guard.

Run: C:\\venvs\\fidetype-rocm\\Scripts\\python.exe -m pytest -q experiments/2026-11-28-training-speed-bench/test_bench.py
(the GPU is hidden: the module sets HIP_VISIBLE_DEVICES=-1 when it sees --dry-run; pytest sets it below)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ["HIP_VISIBLE_DEVICES"] = "-1"
os.environ["CUDA_VISIBLE_DEVICES"] = "-1"

import numpy as np  # noqa: E402
import pytest  # noqa: E402
import torch  # noqa: E402
import torch.nn as nn  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bench as Bn  # noqa: E402

torch.set_num_threads(1)


def test_hybrid_gru_equals_nn_gru_forward_backward_and_layout():
    torch.manual_seed(0)
    g = nn.GRU(24, 10, 1, batch_first=True)
    x = torch.randn(3, 17, 24, requires_grad=True)
    a, ha = nn.GRU.forward(g, x)
    (a.square().sum() + ha.sum()).backward()
    ga = [p.grad.clone() for p in g.parameters()] + [x.grad.clone()]
    for p in g.parameters():
        p.grad = None
    x.grad = None
    b, hb = Bn.hybrid_gru_forward(g, x)
    (b.square().sum() + hb.sum()).backward()
    gb = [p.grad for p in g.parameters()] + [x.grad]
    assert b.shape == a.shape and hb.shape == ha.shape
    assert b.stride() == a.stride()  # same layout -> same dropout mask after the GRU
    assert torch.allclose(a, b, atol=1e-6)
    for u, v in zip(ga, gb):
        assert torch.allclose(u, v, atol=1e-5)


def test_set_gru_mode_switches_and_restores():
    from fidetype.decoders.lookahead_gru import LookaheadGRUConfig
    cfg = LookaheadGRUConfig(n_sessions=2, hidden=8, layers=2, la_max=3, la_proj=4)
    model, _ = Bn.build(cfg, "cpu", 0, "hybrid")
    assert all("forward" in g.__dict__ for g in model.grus)
    Bn.set_gru_mode(model, "native")
    assert all("forward" not in g.__dict__ for g in model.grus)
    Bn.set_gru_mode(model, "fused")
    assert all(g.__dict__["forward"].__func__ is Bn.FGU.fused_gru_forward for g in model.grus)
    Bn.set_gru_mode(model, "native")
    assert all("forward" not in g.__dict__ for g in model.grus)


def _items(n=5, seed=0):
    r = np.random.default_rng(seed)
    out = []
    for i in range(n):
        T = int(r.integers(120, 260))
        out.append((i % 2, r.standard_normal((T, 512)).astype(np.float16), r.integers(1, 41, 10).astype(np.int64),
                    f"s|train|{i}"))
    return out


def test_split_collate_equals_m413_collate():
    from fidetype.decoders.lookahead_gru import LookaheadGRUConfig
    cfg = LookaheadGRUConfig(n_sessions=2)
    items = _items()
    torch.manual_seed(3)
    X, sess, lens, tg, tl = Bn.M.collate(items, "cpu", True, np.random.default_rng(7))
    torch.manual_seed(3)
    h = Bn.host_collate(items, np.random.default_rng(7), cfg, pin=False)
    X2, sess2, lens2, tg2 = Bn.device_collate(h, "cpu")
    assert torch.equal(X, X2) and torch.equal(sess, sess2) and torch.equal(lens, lens2) and torch.equal(tg, tg2)
    assert torch.equal(tl, h["tl_host"])
    fl = torch.clamp((lens - cfg.patch) // cfg.stride + 1, min=0)
    assert torch.equal(fl, h["fl_host"])


def test_curve_check():
    ck = {"first_steps": 3, "first_step_rel_tol": 0.01, "window_rel_tol_min": 0.03, "floor_factor": 3.0}
    ref = [10.0, 9.0, 8.0, 7.0]
    assert Bn.curve_check(ref, ref, 2, ck, None, False)["ok"]
    assert not Bn.curve_check(ref, [11.0, 9.0, 8.0, 7.0], 2, ck, None, False)["ok"]
    assert Bn.curve_check(ref, [10.05, 9.0, 8.4, 7.3], 2, {**ck, "first_steps": 1}, 0.02, False)["ok"]  # tol = 3 x 0.02
    # a non-finite window after a finite one fails (Python max() used to skip the NaN and report ok)
    nan = float("nan")
    bad = Bn.curve_check(ref, [10.0, 9.0, nan, 7.0], 2, ck, None, False)
    assert not bad["ok"] and bad["finite"] is False and np.isnan(bad["window_rel_max"])
    assert not Bn.curve_check(ref, [10.0, 9.0, float("inf"), 7.0], 2, ck, None, True)["ok"]  # loose mode too


def test_out_refuses_the_e2_folders(tmp_path):
    with pytest.raises(AssertionError):
        Bn.Out(tmp_path / "p15-49")
    o = Bn.Out(tmp_path / "speed-bench")
    o.log("hello")
    o.close()
    assert (tmp_path / "speed-bench" / "run.log").read_text(encoding="utf-8").strip().endswith("hello")


def test_g_hybrid_sync_variant_is_a_with_the_hybrid_gru():
    v = {x["name"]: x for x in Bn.CFG["variants"]}
    a, g = v["A_base"], v["G_hybrid_sync"]
    assert g["gru"] == "hybrid" and g["feed"] == a["feed"] == "base" and g["amp"] is None and "batch" not in g
    assert g["check"] == "grad+curve" and g["steps"] == a["steps"]


def test_i_fused_sync_variant_is_g_with_the_fused_gru():
    v = {x["name"]: x for x in Bn.CFG["variants"]}
    g, i = v["G_hybrid_sync"], v["I_fused_sync"]
    assert i["gru"] == "fused" and {k: i[k] for k in ("feed", "amp", "steps", "check")} == {
        k: g[k] for k in ("feed", "amp", "steps", "check")} and "batch" not in i


def test_fused_gru_equals_nn_gru_on_cpu():
    torch.manual_seed(1)
    g = nn.GRU(24, 10, 1, batch_first=True)
    x = torch.randn(3, 17, 24, requires_grad=True)
    a, ha = nn.GRU.forward(g, x)
    (a.square().sum() + ha.sum()).backward()
    ga = [p.grad.clone() for p in g.parameters()] + [x.grad.clone()]
    for p in g.parameters():
        p.grad = None
    x.grad = None
    b, hb = Bn.FGU.fused_gru_forward(g, x)
    (b.square().sum() + hb.sum()).backward()
    gb = [p.grad for p in g.parameters()] + [x.grad]
    assert b.stride() == a.stride() and torch.allclose(a, b, atol=1e-6)
    for u, w in zip(ga, gb):
        assert torch.allclose(u, w, atol=1e-5)


def test_named_run_folder_and_only_filter():
    base = Path(Bn.CFG["out"])
    assert Bn.out_dir_of(Bn.parse_args([])) == base
    assert Bn.out_dir_of(Bn.parse_args(["--run", "g-hybrid-sync"])) == base / "runs" / "g-hybrid-sync"
    with pytest.raises(AssertionError):
        Bn.out_dir_of(Bn.parse_args(["--run", "../p15-49"]))
    assert Bn.main(["--only", "A_base,NoSuch"]) == 2


def test_launcher_passes_run_only_cap(monkeypatch):
    import importlib.util
    spec = importlib.util.spec_from_file_location("bench_launch", HERE / "launch.py")
    L = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(L)
    got = {}
    monkeypatch.setattr(L, "start", lambda out, extra: got.update(out=out, extra=extra) or 0)
    assert L.main(["--run", "g1", "--only", "A_base,A_repeat,G_hybrid_sync", "--cap-min", "30"]) == 0
    assert got["out"] == L.OUT / "runs" / "g1"
    assert got["extra"] == ["--run", "g1", "--only", "A_base,A_repeat,G_hybrid_sync", "--cap-min", "30.0"]
    assert L.main(["--run", "a/b"]) == 2
    assert L.main(["--bogus"]) == 2


# --- feed "nosync2" (PinnedRing: the fix of the nosync race) -------------------------------------------------------------


class _MockEvent:
    """A CUDA event stand-in: not done until the test says so; records every call."""

    def __init__(self, journal, done=False):
        self.journal, self.done, self.recorded = journal, done, False
        self.id = len([j for j in journal if j[0] == "new"])
        journal.append(("new", self.id))

    def record(self, stream=None):
        self.recorded = True
        self.journal.append(("record", self.id))

    def query(self):
        return self.done

    def synchronize(self):
        assert self.recorded, "waited on an event that was never recorded"
        self.journal.append(("sync", self.id))
        self.done = True


def _host(seed, n=3, T=200, L=7):
    r = np.random.default_rng(seed)
    return {"X": torch.from_numpy(r.standard_normal((n, T, 512)).astype(np.float16)),
            "sess": torch.tensor(r.integers(0, 2, n)), "lens": torch.tensor(r.integers(50, T, n)),
            "tg": torch.from_numpy(r.integers(1, 41, n * L).astype(np.int64)), "tl": torch.tensor([L] * n),
            "fl_host": torch.tensor([3] * n), "tl_host": torch.tensor([L] * n), "n": n}


def test_pinned_ring_reuses_a_slot_only_after_its_event():
    journal = []
    ring = Bn.PinnedRing(3, "cpu", make_event=lambda: _MockEvent(journal), pin=False)
    slots_used = []
    for i in range(7):
        journal.append(("stage", i))
        hs = ring.stage(_host(i))
        slots_used.append(ring.cur)
        assert all(torch.equal(hs[k], _host(i)[k]) for k in Bn.PinnedRing.KEYS)  # same bytes
        assert hs["fl_host"] is not None and hs["n"] == 3  # the host-side lengths pass through
        ring.record()
    assert slots_used == [0, 1, 2, 0, 1, 2, 0]  # round robin
    # stage i >= 3 waits (sync) on the event of stage i - 3 before it writes the slot
    for i in range(3, 7):
        k = journal.index(("stage", i))
        assert journal[k + 1] == ("sync", i - 3), journal[k:k + 3]
    for i in range(3):
        k = journal.index(("stage", i))
        assert journal[k + 1][0] == "new"  # no wait on a fresh slot
    assert ring.waits == 4  # every reuse found the mock copy not done
    ring.drain()
    assert all(s["event"] is None for s in ring.slots)


def test_pinned_ring_no_wait_counted_when_copy_done_and_record_after_error():
    journal = []
    ring = Bn.PinnedRing(1, "cpu", make_event=lambda: _MockEvent(journal, done=True), pin=False)
    ring.stage(_host(0))
    ring.record()
    ring.stage(_host(1))
    assert ring.waits == 0
    with pytest.raises(AssertionError):
        ring.stage(_host(2))  # stage twice without record: refused
    ring.record()
    ring.record()  # a second record without a stage is a no-op
    assert sum(1 for j in journal if j[0] == "record") == 2


def test_pinned_ring_grows_only_after_the_wait_and_keeps_views_alive():
    journal = []
    ring = Bn.PinnedRing(2, "cpu", make_event=lambda: _MockEvent(journal), pin=False)
    a = ring.stage(_host(0, T=100))
    ring.record()
    b = ring.stage(_host(1, T=100))
    ring.record()
    assert ring.allocs == 8  # 4 keys x 2 slots
    n_sync = sum(1 for j in journal if j[0] == "sync")
    c = ring.stage(_host(2, T=300))  # bigger X: slot 0 grows, after the sync of its event
    assert sum(1 for j in journal if j[0] == "sync") == n_sync + 1
    assert ring.allocs == 9  # X only (the other keys keep their size)
    assert torch.equal(c["X"], _host(2, T=300)["X"])
    assert torch.equal(b["X"], _host(1, T=100)["X"])  # the other slot is untouched
    assert ring.slots[1]["staged"] is not None  # its views stay referenced until its event wait
    ring.record()
    ring.stage(_host(3, T=100))  # smaller: no new buffer
    assert ring.allocs == 9
    ring.record()
    del a


def test_pinned_ring_feed_equals_sync_feed_on_cpu():
    from fidetype.decoders.lookahead_gru import LookaheadGRUConfig
    cfg = LookaheadGRUConfig(n_sessions=2)
    items = _items()
    torch.manual_seed(3)
    X, sess, lens, tg, tl = Bn.M.collate(items, "cpu", True, np.random.default_rng(7))
    torch.manual_seed(3)
    ring = Bn.PinnedRing(2, "cpu")
    h = Bn.host_collate(items, np.random.default_rng(7), cfg, pin=False)
    hs = ring.stage(h)
    X2, sess2, lens2, tg2 = Bn.device_collate(hs, "cpu")
    ring.record()
    assert torch.equal(X, X2) and torch.equal(sess, sess2) and torch.equal(lens, lens2) and torch.equal(tg, tg2)


def test_step_nosync2_equals_step_base_on_cpu(monkeypatch):
    from fidetype.decoders.lookahead_gru import LookaheadGRUConfig
    monkeypatch.setitem(Bn.TC, "micro_bins", 400)  # several micro-chunks per step
    cfg = LookaheadGRUConfig(n_sessions=2, hidden=8, layers=2, la_max=3, la_proj=4)
    items = _items(6)
    amp = lambda: torch.autocast("cpu", enabled=False)  # noqa: E731
    res = []
    for feed in ("base", "nosync2"):
        model, opt = Bn.build(cfg, "cpu", 0, "native")
        model.train()
        ring = Bn.PinnedRing(2, "cpu")
        torch.manual_seed(5)
        ls = []
        for s in range(3):
            b_rng = np.random.default_rng([1, s])
            if feed == "base":
                ls.append(Bn.step_base(model, opt, items, b_rng, "cpu", 0, 1e-3, amp))
            else:
                hosts = [Bn.host_collate(ch, b_rng, cfg, pin=False) for ch in Bn.M.micro_chunks(items)]
                assert len(hosts) > 1
                ls.append(Bn.step_nosync2(model, opt, len(items), hosts, "cpu", 0, 1e-3, amp, ring))
        res.append((ls, {k: p.detach().clone() for k, p in model.named_parameters()}))
    (la, pa), (lb, pb) = res
    assert la == lb and all(torch.equal(pa[k], pb[k]) for k in pa)
    assert all(isinstance(x, float) for x in lb)


def test_fixed_variants_are_b_h_i_with_feed_nosync2():
    v = {x["name"]: x for x in Bn.CFG["variants"]}
    for new, old in (("B2_nosync_fixed", "B_nosync"), ("H2_hybrid_nosync_fixed", "H_hybrid_nosync"),
                     ("I2_fused_nosync_fixed", "I_fused_sync")):
        assert v[new]["feed"] == "nosync2" and v[new]["gru"] == v[old]["gru"] and v[new]["amp"] is None
        assert v[new]["check"] == v[old]["check"] and v[new]["steps"] == v[old]["steps"]
    assert v["B_nosync"]["feed"] == v["H_hybrid_nosync"]["feed"] == "nosync"  # the old variants stay
    names = [x["name"] for x in Bn.CFG["variants"]]
    assert names.index("B2_nosync_fixed") > names.index("P_best_load_below")  # appended: old order kept


def test_stress_feed_part_on_cpu():
    import importlib.util
    spec = importlib.util.spec_from_file_location("stress_nosync2", HERE / "stress_nosync2.py")
    S = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(S)
    from fidetype.decoders.lookahead_gru import LookaheadGRUConfig
    cfg = LookaheadGRUConfig(n_sessions=3)
    pool = S.synth_pool(10, 100, 250, 0)
    for feed in ("nosync2", "nosync"):
        r = S.feed_stress(feed, 5, 4, pool, cfg, "cpu", window=2, busy=0, ring_slots=2, log=lambda *a: None)
        assert r["ok"] and r["chunks"] >= 5 and r["mismatch_chunks"] == 0, r
    assert r["feed"] == "nosync" and "ring_waits" not in r
    x = torch.arange(10, dtype=torch.int64)
    assert not torch.equal(S.checksum(x), S.checksum(x.flip(0)))  # order-sensitive
