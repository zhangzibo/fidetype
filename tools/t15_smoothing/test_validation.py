"""Tiny CPU evidence only. No trainer invocation, storage or real weights."""
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
import sys
from unittest.mock import Mock

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.t15_smoothing import validation as v  # noqa: E402


def token(i):
    return sha256(str(i).encode()).hexdigest()


@pytest.fixture
def case(monkeypatch):
    torch = pytest.importorskip("torch")
    if getattr(torch, "__version__", None) != "2.9.1+cpu":
        pytest.skip("isolated single-thread CPU Torch required")
    cfg = replace(v.checkpoint._CFG, n_in=2, hidden=4, layers=1, la_proj=2)
    monkeypatch.setattr(v.checkpoint, "_CFG", cfg)
    with torch.random.fork_rng(devices=[]):
        torch.random.default_generator.manual_seed(0)
        model = v.checkpoint._model("centered")
    refs, features, meta, trials = [], [], [], []
    for i in range(722):
        n = 34 + 4 * (i % 2)
        r = v.scoring.Reference(token(i), i // 17, (2, 2, 1, 3), "a b")
        x = np.full((n, 2), i, np.float16)
        digest = sha256(x)
        digest.update(np.asarray(r.phones, np.int64))
        meta.append((r.session, i % 17, n, 4, digest.hexdigest()))
        refs.append(r)
        features.append(x)
        trials.append(v.paired.Trial(r.unit, r.digest(), 4, 2, 3, n))
    val = v.selection.Validation(tuple(r.unit for r in refs), v.selection._digest(trials), 722 * 4)
    args = dict(validation=val, val_select=tuple(meta), references=tuple(refs), features=tuple(features),
                expected_sha256=v.manifest(val, tuple(meta)))
    return torch, model, args


def receipt(model, point):
    pin = token(point.step)
    return pin, v.binding(model.state_dict(), point, pin)


def test_curve_counting_and_first_minimum(case):
    torch, model, args = case
    capture = v.Capture(**args)
    calls, best = [], []
    # The final 3 repeats on long trials. Padded frames predict a different phone.
    path = torch.tensor([2, 2, 0, 2, 1, 3, 3])

    def forward(x, sess, la, lens):
        assert not model.training and not torch.is_grad_enabled() and la == 0
        assert x.shape == (len(sess), 100, 2) and len(sess) <= 32
        assert not x[torch.arange(100)[None, :] >= lens[:, None]].count_nonzero()
        positions = x[:, 0, 0].long()
        assert torch.equal(positions // 17, sess)
        calls.extend(positions.tolist())
        ids = torch.full((len(sess), 22), 5)
        ids[:, :7] = path
        ids[positions < errors, 5:7] = 4
        return torch.nn.functional.one_hot(ids, 41).float() * scale

    def retain(point, improved):
        assert model.training and point.checkpoint_sha256 is None
        if improved:
            best.append(point.step)
        return receipt(model, point)

    model.grus[0].eval()
    model.forward = forward
    # Integer edits must survive a floating PER whose product is inexact.
    first = next(n for n in range(20, 722) if n / 2888 * 2888 != n)
    for i, step in enumerate(v.selection.STEPS):
        errors = first if i == 0 else 3 if i in (1, 5) else 7
        scale = 10 if i == 5 else 5
        p = capture.observe(model, step, retain=retain)
        assert type(p) is v.selection.Point and p.edits == errors and type(p.edits) is int
        assert p.phones == 2888 and p.trials == 722 and p.per == errors / 2888
        assert p.val_select_sha256 == args["validation"].digest() and p.checkpoint_sha256 == token(step)
        assert calls == [j for start, end in ((0, 640), (640, 722))
                         for j in sorted(range(start, end), key=lambda k: k % 2)]
        calls.clear()
    assert model.training and not model.grus[0].training
    assert best == [5750, 11500]
    with pytest.raises(ValueError):
        capture.finish(best_sha256=token(34500))  # later tie, lower loss
    points = capture.finish(best_sha256=token(11500))
    assert tuple(p.step for p in points) == tuple(v.selection.STEPS)
    assert points[5].loss < points[1].loss and len({p.checkpoint_sha256 for p in points}) == 20


def test_real_tiny_centered_model_loss(case):
    torch, model, args = case
    capture = v.Capture(**args)
    model.eval()
    with torch.no_grad():
        model.out.weight.zero_()
        model.out.bias.zero_()
        model.out.bias[2] = 2.
    p = capture.observe(model, 5750, retain=lambda point, _: receipt(model, point))
    assert not model.training and p.edits == 3 * 722
    lp = model.out.bias.detach().log_softmax(0).expand(7, 2, 41).contiguous()
    ref = torch.nn.functional.ctc_loss(lp, torch.tensor([[2, 2, 1, 3]] * 2),
                                       torch.tensor([6, 7]), torch.tensor([4, 4]), reduction="sum")
    assert p.loss == pytest.approx(float(ref) / 2, rel=1e-6)
    with pytest.raises(ValueError):
        capture.finish(best_sha256=token(5750))


def test_padded_cap():
    rows = [(i, range(2701)) for i in range(32)]
    assert [len(batch) for batch in v._batches(rows)] == [30, 2]


@pytest.mark.parametrize("issue", ["order", "missing", "session", "text", "identity", "labels", "pin"])
def test_roster_faults(case, issue):
    _, _, args = case
    refs = args["references"]
    if issue == "order":
        args["references"] = refs[::-1]
    elif issue == "missing":
        args["features"] = args["features"][:-1]
    elif issue == "pin":
        args["expected_sha256"] = token(0)
    else:
        change = dict(session=dict(session=0), text=dict(words="other"), identity=dict(unit=token(999)),
                      labels=dict(phones=(2, 3, 1, 3)))[issue]
        args["references"] = refs[:-1] + (replace(refs[-1], **change),)
    with pytest.raises(ValueError):
        v.Capture(**args)


@pytest.mark.parametrize("issue", ["step", "float", "kernel", "state", "features", "logits", "loss", "frames"])
def test_refuse_before_retention(case, issue, monkeypatch):
    torch, model, args = case
    capture = v.Capture(**args)
    model.drop.eval()
    if issue == "kernel":
        model.offline_centered_kernel[0] += .1
    elif issue == "state":
        model.out.bias.detach()[0] = torch.inf
    elif issue == "features":
        args["features"][-1][0, 0] = np.nan
    elif issue == "logits":
        model.forward = lambda x, *_: torch.full((len(x), 22, 41), torch.nan)
    elif issue == "loss":
        monkeypatch.setattr(torch.nn.functional, "ctc_loss", lambda *a, **k: torch.tensor(torch.inf))
    elif issue == "frames":
        model.n_frames = lambda lens: torch.ones_like(lens)
    retain = Mock()
    step = {"step": 11500, "float": 5750.0}.get(issue, 5750)
    with pytest.raises(ValueError):
        capture.observe(model, step, retain=retain)
    assert model.training and not model.drop.training
    retain.assert_not_called()


@pytest.mark.parametrize("issue", ["missing", "duplicate", "step", "swapped", "model", "exception"])
def test_nonwinner_needs_independent_evidence(case, issue):
    _, model, args = case
    capture = v.Capture(**args)
    first = capture.observe(model, 5750, retain=lambda point, _: receipt(model, point))
    flags = []

    def wrong(point, improved):
        flags.append(improved)
        if issue == "exception":
            raise OSError("private marker")
        if issue == "step":
            pin = token(point.step)
            return pin, v.binding(model.state_dict(), replace(point, step=first.step), pin)
        if issue == "model":
            model.out.bias.detach()[0] += 1.
        pin, binding = receipt(model, point)
        if issue == "duplicate":
            pin = first.checkpoint_sha256
            binding = v.binding(model.state_dict(), point, pin)
        if issue == "swapped":
            pin = token(0)
        return (None if issue == "missing" else pin), binding

    with pytest.raises(ValueError) as err:
        capture.observe(model, 11500, retain=wrong)
    assert flags == [False] and err.value.__context__ is err.value.__cause__ is None
    assert "marker" not in str(err.value)
    with pytest.raises(ValueError):
        capture.observe(model, 11500, retain=lambda point, _: receipt(model, point))
