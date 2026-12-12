"""P19-05 precondition C3: torch tests of the runner (mpd.py) on tiny synthetic models. CPU only.

Run (repo root; torch venv):
  set HIP_VISIBLE_DEVICES=-1, CUDA_VISIBLE_DEVICES=-1, OMP_NUM_THREADS=1
  C:\\venvs\\fidetype-rocm\\Scripts\\python.exe -I -m pytest -q experiments/2026-12-11-multi-person-decoder/test_mpd.py
"""
import os
import sys
from pathlib import Path
from types import SimpleNamespace

os.environ["HIP_VISIBLE_DEVICES"] = "-1"
os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
sys.argv = [sys.argv[0], "dry"]  # mpd.py hides the GPU on import for CPU commands

import numpy as np  # noqa: E402
import pytest  # noqa: E402
import torch  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mpd  # noqa: E402

torch.set_num_threads(1)
TINY = dict(mpd.CFG["dry"]["e2_model"])


def fake_ctx(out: Path, pause_at=None):
    ctx = SimpleNamespace(dev="cpu", ck_min=0.0, clock=None, log=lambda *a: None, stop_hook=None,
                          R=mpd.CFG["recipe"], out=out)
    ctx.stop_requested = lambda: "pause" if (out / "pause").exists() else None
    if pause_at is not None:
        def hook(d, step):
            if step == pause_at:
                (out / "pause").write_text("x")
        ctx.stop_hook = hook
    return ctx


def items(n, sess, seed=0):
    r = np.random.default_rng(seed)
    out = []
    for i in range(n):
        T = int(r.integers(60, 90))
        out.append((sess, r.standard_normal((T, 512)).astype(np.float16), r.integers(1, 41, 5).astype(np.int64)))
    return out


def base_sd():
    torch.manual_seed(0)
    m = mpd.build_torch_model(mpd.LookaheadGRUConfig(**TINY))
    mpd.M.patch_model(m)
    return {k: v.detach().clone() for k, v in m.state_dict().items()}


def test_e2net_eval_equals_lookahead_gru_forward():
    sd = base_sd()
    net = mpd.build_e2(TINY, sd, 0, "cpu", 7)
    net.eval()
    X = torch.randn(3, 80, 512)
    lens = torch.tensor([80, 70, 60])
    sess = torch.tensor([7, 7, 7])
    ref = net.m(X, sess, 0, lens)  # LookaheadGRU.forward, eval mode, lookahead 0
    tgt = torch.full((3,), net.target)
    got = net(X, tgt, lens, False)  # target layer = copy of day layer 7
    assert torch.allclose(ref, got, atol=1e-5)
    assert torch.allclose(net(X, sess, lens, False), ref, atol=1e-5)


def test_trainable_sets():
    sd = base_sd()
    R = mpd.CFG["recipe"]
    for arm, want in (("L", {"A", "c", "m.grus.1.", "m.out."}), ("LIN", {"A", "c"})):
        net = mpd.build_e2(TINY, sd, 0, "cpu", 7)
        groups, drop_from = mpd.e2_groups(net, arm, R)
        names = [n for n, p in net.named_parameters() if p.requires_grad]
        assert all(any(n == w or n.startswith(w) for w in want) for n in names), (arm, names)
        assert drop_from == (1 if arm == "L" else 2)
    net = mpd.build_e2(TINY, sd, 0, "cpu", 7)
    groups, drop_from = mpd.e2_groups(net, "J", R)
    assert drop_from == 0 and all(p.requires_grad for p in net.parameters())
    assert groups[0]["lr"] == 0.001 and groups[1]["lr"] == 0.0001 and groups[2]["weight_decay"] == 0.001


def _train_e2(out, arm, steps, pause_at=None, src=False):
    ctx = fake_ctx(out, pause_at)
    sd = base_sd()
    net = mpd.build_e2(TINY, sd, mpd.L.torch_seed(1, arm), "cpu", 7)
    groups, drop_from = mpd.e2_groups(net, arm, ctx.R)
    tgt = items(6, net.target)
    s = items(5, 2, seed=1) if src else []
    fn = mpd.e2_step_fn(ctx, net, tgt, s, 4, 2 if src else 0, mpd.L.torch_seed(1, arm), drop_from)
    return ctx, net, mpd.train_loop(ctx, out / "u", net, groups, fn, steps, mpd.L.torch_seed(1, arm),
                                    lambda k: mpd.lr_factor(k, 3))


@pytest.mark.parametrize("arm,src", [("L", False), ("J", True), ("O", False)])
def test_resume_gives_identical_model(tmp_path, arm, src):
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir()
    b.mkdir()
    _, net_a, st_a = _train_e2(a, arm, 7, src=src)
    with pytest.raises(mpd.Paused):
        _train_e2(b, arm, 7, pause_at=3, src=src)
    assert (b / "u" / "latest.pt").exists() and not (b / "u" / "final.pt").exists()
    (b / "pause").unlink()
    _, net_b, st_b = _train_e2(b, arm, 7, src=src)  # a fresh process would build the same model, then resume
    sa, sb = net_a.state_dict(), net_b.state_dict()
    assert all(torch.equal(sa[k], sb[k]) for k in sa)
    assert st_a["steps"] == st_b["steps"] == 7 and st_a["mean_loss"] == pytest.approx(st_b["mean_loss"], abs=0)
    assert (b / "u" / "final.pt").exists()


def test_v2_resume_identical(tmp_path):
    dc = dict(mpd.V2.DC, hidden=8, gru_layers=1)
    its = items(8, 0) + items(8, 3, seed=2)
    its = [(s, x, ph) for s, x, ph in its]

    def run(out, pause_at=None):
        ctx = fake_ctx(out, pause_at)
        model = mpd.build_v2(dc, 24, 104, "cpu")
        bl = list(mpd.V2.batches(its, 4, np.random.default_rng([104, 0])))

        def fn(step):
            X, sess, lens, tg, tl = mpd.V2.collate(bl[step % len(bl)], "cpu", True, None)
            lp = model(X, sess).log_softmax(-1)
            loss = torch.nn.functional.ctc_loss(lp.transpose(0, 1), tg, model.n_frames(lens), tl, blank=0,
                                                reduction="mean", zero_infinity=True)
            loss.backward()
            return float(loss.detach())

        g = [{"params": list(model.parameters()), "lr": 5e-4, "base_lr": 5e-4, "weight_decay": 1e-5}]
        mpd.train_loop(ctx, out / "u", model, g, fn, 6, 104, lambda k: 1.0)
        return model

    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir()
    b.mkdir()
    ma = run(a)
    with pytest.raises(mpd.Paused):
        run(b, 2)
    (b / "pause").unlink()
    mb = run(b)
    assert all(torch.equal(x, y) for x, y in zip(ma.state_dict().values(), mb.state_dict().values()))


def test_non_finite_loss_is_broken(tmp_path):
    ctx = fake_ctx(tmp_path)
    net = mpd.build_e2(TINY, base_sd(), 0, "cpu", 7)
    groups, _ = mpd.e2_groups(net, "LIN", ctx.R)
    with pytest.raises(mpd.Broken):
        mpd.train_loop(ctx, tmp_path / "u", net, groups, lambda s: float("nan"), 3, 0, lambda k: 1.0)


def test_restart_after_final_does_not_retrain(tmp_path):
    """M1: a kill after final.pt but before done.json: the next start loads final.pt and never trains again."""
    _, net_a, st_a = _train_e2(tmp_path, "L", 5)
    assert (tmp_path / "u" / "final.pt").exists() and (tmp_path / "u" / "latest.pt").exists()  # latest.pt kept
    calls = []
    ctx = fake_ctx(tmp_path)
    net = mpd.build_e2(TINY, base_sd(), mpd.L.torch_seed(1, "L"), "cpu", 7)
    groups, _ = mpd.e2_groups(net, "L", ctx.R)

    def fn(step):
        calls.append(step)
        return 1.0

    st = mpd.train_loop(ctx, tmp_path / "u", net, groups, fn, 5, 0, lambda k: 1.0)
    assert calls == [] and st == st_a
    assert all(torch.equal(a, b) for a, b in zip(net_a.state_dict().values(), net.state_dict().values()))


def test_inf_gradient_is_broken_and_never_saved(tmp_path):
    """M2: a finite loss with an inf gradient raises Broken before opt.step(); no non-finite weight is saved."""
    ctx = fake_ctx(tmp_path)
    net = mpd.build_e2(TINY, base_sd(), 0, "cpu", 7)
    groups, _ = mpd.e2_groups(net, "LIN", ctx.R)

    def fn(step):
        if step < 2:
            (net.A.sum() * 0.0 + net.c.sum() * 1e-3).backward()
        else:
            (net.A.sum() * float("inf")).backward()
        return 1.0

    with pytest.raises(mpd.Broken, match="gradient"):
        mpd.train_loop(ctx, tmp_path / "u", net, groups, fn, 4, 0, lambda k: 1.0)
    assert torch.isfinite(net.A).all() and torch.isfinite(net.c).all()
    ck = torch.load(tmp_path / "u" / "latest.pt", weights_only=False)  # ck_min 0: saved after steps 1 and 2
    assert ck["state"]["step"] == 2
    assert all(bool(torch.isfinite(t).all()) for t in ck["model"].values() if t.is_floating_point())
    assert not (tmp_path / "u" / "final.pt").exists()
    # a non-finite weight is refused before any checkpoint
    with torch.no_grad():
        net.A[0, 0] = float("nan")
    with pytest.raises(mpd.Broken, match="checkpoint"):
        mpd.train_loop(ctx, tmp_path / "v", net, groups, lambda s: 1.0, 3, 0, lambda k: 1.0)
    assert not (tmp_path / "v" / "latest.pt").exists()


def test_pad_batch_multiple_of_pad_bins():
    X, ln = mpd.pad_batch([np.zeros((130, 512), np.float16), np.zeros((70, 512), np.float16)], "cpu")
    assert X.shape[1] % mpd.M.PAD_BINS == 0 and X.shape[1] >= 130 and ln.tolist() == [130, 70]


def test_lr_warmup():
    assert mpd.lr_factor(0, 100) == 0.01 and mpd.lr_factor(99, 100) == 1.0 and mpd.lr_factor(500, 100) == 1.0


T12 = mpd.resolve(mpd.CFG["t12_derived"])


@pytest.mark.skipif(not T12.exists(), reason="T12 derived data not on this machine")
def test_t12_test_labels_never_read():
    t = mpd.T12Data(T12, 16, per_part=2)
    assert len(t.names) == 24
    t.ph(15, "train", 0)
    with pytest.raises(mpd.Fault):
        t.ph(16, "train", 0)
    with pytest.raises(mpd.Fault):
        t.known(23, "pool", 1)
    t.X(23, "pool", 1)  # features of test items are allowed (decode)


@pytest.mark.skipif(not (HERE / "results" / "session_roles.json").exists(), reason="session_roles.json missing")
def test_session_roles_record():
    r = mpd.read_json(HERE / "results" / "session_roles.json")
    tot = r["totals"]
    for k, v in mpd.CFG["t12"]["expected"].items():
        assert tot[k] == v
    assert r["split_problems"] == []
    assert tot["decode_items"] == 4560 and tot["gate_pool"] + tot["test"] == 4560
    assert all(v == {"25": 25, "50": 50, "100": 100, "200": 200} for v in r["k_sizes"].values())
    assert "text" not in json_text(r)


def json_text(r):
    import json
    return json.dumps(r).lower().replace("texts", "")
