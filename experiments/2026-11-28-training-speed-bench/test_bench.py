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
