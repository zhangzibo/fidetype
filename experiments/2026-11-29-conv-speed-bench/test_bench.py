"""CPU tests of the conv speed bench (no GPU, no data): the (B, T, d) depthwise conv equals nn.Conv1d, the dw-mode
switch, the split feed equals the f3s target-run step bitwise, the bench step equals f3s.target_run, the prefetch and
buffer-hold helpers, the checks, the output-folder guard and the GPU-job refusal.

Run: C:\\venvs\\fidetype-rocm\\Scripts\\python.exe -m pytest -q experiments/2026-11-29-conv-speed-bench/test_bench.py
"""

from __future__ import annotations

import os
import sys

os.environ["HIP_VISIBLE_DEVICES"] = "-1"
os.environ["CUDA_VISIBLE_DEVICES"] = "-1"

import importlib.util  # noqa: E402
import json  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402
import pytest  # noqa: E402
import torch  # noqa: E402
import torch.nn.functional as F  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bench as Bn  # noqa: E402
import fastconv as FC  # noqa: E402

f3s, e1, ED = Bn.f3s, Bn.e1, Bn.ED
torch.set_num_threads(1)
TINY = e1.TrunkCfg(d=16, dilations=(1, 2, 4, 8), ff_mult=2, vocab=98)

_spec = importlib.util.spec_from_file_location("convbench_launch", HERE / "launch.py")
L = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(L)


# --- the depthwise conv ------------------------------------------------------------------------------------------------


def _ref_conv(x, conv, dil):
    k = conv.weight.shape[-1]
    return conv(F.pad(x.transpose(1, 2), ((k - 1) * dil, 0))).transpose(1, 2)


@pytest.mark.parametrize("dil", [1, 2, 4, 8])
def test_dw_conv_btd_equals_conv1d_forward_backward(dil):
    torch.manual_seed(dil)
    d, k = 6, 5
    conv = torch.nn.Conv1d(d, d, k, dilation=dil, groups=d).double()
    x = torch.randn(3, 23, d, dtype=torch.float64, requires_grad=True)
    a = _ref_conv(x, conv, dil)
    ga = torch.autograd.grad(a.square().sum(), [x, conv.weight, conv.bias])
    b = FC.dw_conv_btd(x, conv, dil)
    gb = torch.autograd.grad(b.square().sum(), [x, conv.weight, conv.bias])
    assert b.shape == a.shape and b.is_contiguous()
    assert torch.allclose(a, b, atol=1e-12)
    for u, v in zip(ga, gb):
        assert u.shape == v.shape and torch.allclose(u, v, atol=1e-10)


def test_dw_conv_btd_gradcheck_and_causal():
    torch.manual_seed(0)
    x = torch.randn(2, 9, 3, dtype=torch.float64, requires_grad=True)
    w = torch.randn(3, 5, dtype=torch.float64, requires_grad=True)
    b = torch.randn(3, dtype=torch.float64, requires_grad=True)
    assert torch.autograd.gradcheck(lambda *t: FC.CausalDWConvBTD.apply(*t, 2), (x, w, b))
    # causal: changing frame 6 leaves frames 0..5 unchanged
    y = FC.CausalDWConvBTD.apply(x, w, b, 2).detach()
    x2 = x.detach().clone()
    x2[:, 6] += 1.0
    y2 = FC.CausalDWConvBTD.apply(x2, w, b, 2).detach()
    assert torch.equal(y[:, :6], y2[:, :6]) and not torch.equal(y[:, 6:], y2[:, 6:])


def _net(seed=0, n_in=8, n_sess=2):
    torch.manual_seed(seed)
    return f3s.Net(TINY, {"h2": (n_in, n_sess)}, vocab=98, blank_bias=9.6)


def test_set_dw_mode_same_function_same_dropout_masks_and_restores():
    m = _net()
    sd = {k: v.clone() for k, v in m.state_dict().items()}
    x = torch.randn(2, 40, 8)
    sess = torch.tensor([0, 1])
    outs = {}
    for mode in ("torch", "fast", "shift", "torch"):
        FC.set_dw_mode(m, mode)
        m.eval()
        ev = m(x, "h2", sess)
        m.train()
        torch.manual_seed(5)
        tr = m(x, "h2", sess)
        outs.setdefault(mode, []).append((ev, tr))
    (e0, t0), (e1_, t1) = outs["torch"][0], outs["fast"][0]
    assert torch.allclose(e0, e1_, atol=1e-5)
    assert torch.allclose(t0, t1, atol=1e-5)  # train mode: the same dropout masks (else O(1) differences)
    assert torch.allclose(outs["shift"][0][1], t0, atol=1e-5)
    assert torch.equal(outs["torch"][1][0], e0)  # restored
    assert all("forward" not in b.__dict__ and b.impl == "torch" for b in FC.blocks_of(m))
    assert all(torch.equal(sd[k], v) for k, v in m.state_dict().items())
    with pytest.raises(ValueError):
        FC.set_dw_mode(m, "nope")


# --- fake data and an f3s env ------------------------------------------------------------------------------------------


def _fake_store(n_sess=3, n_trials=16, C=8):
    rng = np.random.default_rng(0)
    meta, arrays = [], {}
    for s in range(n_sess):
        d = f"2022010{s + 1}"
        xs, off = [], [0]
        for t in range(n_trials):
            nb = int(rng.integers(10, 30))
            xs.append(rng.integers(0, 5, (nb, C)).astype(np.uint8))
            off.append(off[-1] + nb)
            meta.append({"date": d, "trial": t, "block": 0, "n_bins": nb, "row": t, "text": f"ab {t % 7}"})
        arrays[d] = (np.concatenate(xs), np.asarray(off))
    return f3s.H2Store(meta, arrays)


def _env(out: Path, steps: int = 6) -> "f3s.Env":
    cfg = json.loads((Bn.F3S_DIR / "config.json").read_text(encoding="utf-8"))
    cfg["model"]["n_h2"] = 8
    cfg["target"]["steps"] = {k: steps for k in cfg["target"]["steps"]}
    cfg["target"]["warmup"] = 2
    out.mkdir(parents=True, exist_ok=True)
    return f3s.Env(cfg=cfg, out=out, device="cpu", trunk=TINY, roles={"test_last": 4}, h2=_fake_store(),
                   max_frames_override=150)


DATES = ["20220101", "20220102", "20220103"]


def _run_bench_steps(job, steps, feed, dw="torch"):
    model, opt = job.build(dw)
    pre = FC.Prefetch(lambda s: job.host(s), 0, steps) if feed == "prefetch" else None
    hold = FC.HostHold("cpu")
    out = []
    try:
        for s in range(steps):
            model.train()
            for g in opt.param_groups:
                g["lr"] = job.lr_at(s)
            if pre:
                h = pre.get(s)
                loss = job.split_loss(model, h)
                hold.add(h)
                out.append(float(Bn.train_body(model, opt, loss, job.clip, defer=True)))
            else:
                out.append(Bn.train_body(model, opt, job.step_fn(model, s), job.clip, defer=False))
    finally:
        if pre:
            pre.close()
    assert len(hold) == 0  # CPU: released at once
    return out, model


def test_split_feed_equals_f3s_step_fn_bitwise(tmp_path):
    job = Bn.Job(_env(tmp_path / "o"), budget=3, seed=3, lr=1e-3, sessions=DATES)
    for s in range(4):
        model, _ = job.build()
        model.train()
        a = job.step_fn(model, s)
        h = job.host(s)
        b = job.split_loss(model, h)
        assert float(a) == float(b)


def test_bench_steps_equal_f3s_target_run(tmp_path):
    """The bench's A_base (and B_prefetch) step reproduces f3s.target_run: same final train loss to the last bit."""
    steps = 6
    env = _env(tmp_path / "f3s", steps)
    spec = {"stage": "s2", "arm": "R", "budget": 3, "seed": 0, "j": None, "lr": 1e-3, "sessions": DATES,
            "dir": "s2/R-b3-s0"}
    res = f3s.target_run(env, spec)
    job = Bn.Job(_env(tmp_path / "bench", steps), budget=3, seed=0, lr=1e-3, sessions=DATES)
    base, mb = _run_bench_steps(job, steps, "base")
    pref, mp = _run_bench_steps(job, steps, "prefetch")
    assert float(np.mean(base)) == res["final_train_loss"]
    assert pref == base
    sd_f3s = torch.load(tmp_path / "f3s" / "s2" / "R-b3-s0" / "final.pt", weights_only=True)["model"]
    for k, v in mb.state_dict().items():
        assert torch.equal(v, sd_f3s[k]), k
    fast, _ = _run_bench_steps(job, steps, "base", dw="fast")
    assert np.allclose(fast, base, rtol=1e-5)


def test_grad_check_and_parts_run_on_cpu(tmp_path):
    job = Bn.Job(_env(tmp_path / "o"), budget=3, seed=0, lr=1e-3, sessions=DATES)
    r = Bn.grad_check(job, "fast", {"out_rel_tol": 1e-4, "grad_rel_tol": 1e-3})
    assert r["ok"], r
    assert r["train_mode_out_rel"] < 1e-5
    p = Bn.parts(job, 2)
    for k in ("host_prep_ms", "model_fwd_bwd_ms_torch", "model_fwd_bwd_ms_fast", "dwconv_fwd_bwd_ms_fast_dil8",
              "ctc_fwd_bwd_ms", "clip_adamw_ms"):
        assert k in p and p[k] >= 0


# --- helpers -------------------------------------------------------------------------------------------------------------


def test_prefetch_order_and_error():
    p = FC.Prefetch(lambda s: {"s": s}, 2, 6)
    assert [p.get(s)["s"] for s in range(2, 6)] == [2, 3, 4, 5]
    p.close()

    def bad(s):
        raise ValueError("x")
    p = FC.Prefetch(bad, 0, 3)
    with pytest.raises(RuntimeError, match="prefetch failed"):
        p.get(0)
    p.close()
    p = FC.Prefetch(lambda s: {"s": s}, 0, 3)
    with pytest.raises(RuntimeError, match="order"):
        p.get(1)
    p.close()


def test_curve_check():
    ck = {"first_steps": 3, "first_step_rel_tol": 0.01, "window_rel_tol_min": 0.03, "floor_factor": 3.0}
    ref = [3.0, 2.9, 2.8, 2.7, 2.6, 2.5]
    assert Bn.curve_check(ref, ref, 2, ck, None, False)["ok"]
    assert not Bn.curve_check(ref, [x * 1.1 for x in ref], 2, ck, None, False)["ok"]
    assert Bn.curve_check(ref, [x * 1.05 for x in ref], 2, ck, None, True)["ok"]  # loose: 9 %, no first-step rule
    assert not Bn.curve_check(ref, [], 2, ck, None, False)["ok"]


def test_out_guard():
    for bad in (r"C:\Users\zhang\bci-data\derived\p15-49\x", r"C:\Users\zhang\bci-data\derived\p15-54",
                r"C:\Users\zhang\bci-data\derived\f3-emg-seeds", r"C:\Users\zhang\bci-data\derived\speed-bench"):
        with pytest.raises(AssertionError):
            Bn.check_out_dir(Path(bad))
    Bn.check_out_dir(Path(Bn.CFG["out"]))
    Bn.check_out_dir(Path(Bn.CFG["out"]) / "runs" / "a")


def test_other_gpu_jobs(tmp_path):
    alive = tmp_path / "alive.pid"
    alive.write_text(str(os.getppid()), encoding="utf-8")
    dead = tmp_path / "dead.pid"
    dead.write_text("999999", encoding="utf-8")
    junk = tmp_path / "junk.pid"
    junk.write_text("not a pid", encoding="utf-8")
    q = tmp_path / "queue.json"
    q.write_text(json.dumps({"guard_pid_files": [str(dead)], "jobs": [{"pid_file": str(tmp_path / "missing.pid")}]}),
                 encoding="utf-8")
    assert Bn.other_gpu_jobs(q) == []
    live = Bn.other_gpu_jobs(q, [str(alive), str(junk)])
    assert len(live) == 2 and any("unreadable" in x for x in live)
    own = tmp_path / "own.pid"
    own.write_text(str(os.getpid()), encoding="utf-8")
    assert Bn.other_gpu_jobs(q, [str(own)]) == []


def test_config():
    c = Bn.CFG
    assert c["gpu_cap_min"] <= 30
    assert Path(c["out"]).name == "conv-speed-bench"
    assert any("p15-49/run.pid" in f for f in c["refuse_if_alive"])
    names = [v["name"] for v in c["variants"]]
    assert names[0] == "A_base" and len(set(names)) == len(names)
    for v in c["variants"]:
        assert v["dw"] in ("torch", "fast", "shift", "best") and v["feed"] in ("base", "prefetch", "best")
        if v["dw"] in ("fast", "shift"):
            assert "grad" in v["check"]
    worst = sum(v["steps"] for v in c["variants"]) * 0.33 / 60
    assert worst < c["gpu_cap_min"]


def test_main_refusals(tmp_path, monkeypatch):
    assert Bn.main(["--dry-run"]) == 2  # needs --out
    assert Bn.main(["--dry-run", "--out", str(tmp_path / "x"), "--only", "nope"]) == 2
    d = tmp_path / "y"
    d.mkdir()
    (d / "DONE").write_text("x", encoding="utf-8")
    assert Bn.main(["--dry-run", "--out", str(d)]) == 2
    d2 = tmp_path / "z"
    d2.mkdir()
    (d2 / "pause").write_text("", encoding="utf-8")
    assert Bn.main(["--dry-run", "--out", str(d2)]) == 2


def test_launcher_refusals(tmp_path):
    d = tmp_path / "out"
    d.mkdir()
    (d / "DONE").write_text("x", encoding="utf-8")
    assert L.start(d, []) == 2
    (d / "DONE").unlink()
    (d / "stop").write_text("", encoding="utf-8")
    assert L.start(d, []) == 2
    assert L.main(["--run", "bad name!"]) == 2
