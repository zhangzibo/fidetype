"""Synthetic, CPU-only checks of the proposal, independent of gate policy."""

import ast
import importlib.util
from pathlib import Path

import numpy as np
import pytest

torch = pytest.importorskip("torch")
F = torch.nn.functional

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("update_v2", HERE / "update_v2.py")
v2 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v2)


def original_update():
    # Execute the actual v1 kernel and its constants, without importing the study
    # launcher (which imports the historical data stack and changes process settings).
    tree = ast.parse((HERE / "run.py").read_text(encoding="utf-8"))
    constants = {"VIEWS", "VIEW_DROPOUT", "WEIGHT_DECAY", "GRAD_CLIP"}
    tree.body = [n for n in tree.body if (isinstance(n, ast.FunctionDef) and n.name == "update")
                 or (isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)
                     and n.targets[0].id in constants)]
    ns = {"torch": torch, "F": F, "np": np}
    exec(compile(tree, "run.py", "exec"), ns)
    return ns["update"]


@pytest.fixture
def case():
    rng = torch.Generator().manual_seed(120)
    w = torch.randn((5, 4), generator=rng)
    b = torch.randn(5, generator=rng)
    trials = [(torch.randn((8 + i, 4), generator=rng), np.array(p))
              for i, p in enumerate(([1], [3, 3], [4, 1, 2]))]
    return w, b, trials


@pytest.mark.parametrize("seed", [(11, 17, 0), (15, 26, 1)])
def test_finite_parity_and_determinism(case, seed):
    w, b, trials = case
    saved = (w.clone(), b.clone())
    feats = {i: h for i, (h, _) in enumerate(trials)}
    data = [({"id": i}, ph) for i, (_, ph) in enumerate(trials)]
    expected_w, expected_b, broken, loss = original_update()(w, b, feats, data, 3e-4, seed)
    assert not broken
    for _ in range(2):
        result = v2.propose(w, b, trials, seed)
        assert result.failure is None and result.steps_completed == 3 and result.dropped == 0
        assert result.mean_loss == loss
        assert torch.equal(result.candidate[0], expected_w)
        assert torch.equal(result.candidate[1], expected_b)
    assert not torch.equal(expected_w, w)
    assert torch.equal(w, saved[0]) and torch.equal(b, saved[1])


def test_drop_infeasible_before_consuming_random_views(case):
    w, b, trials = case
    h = trials[0][0][:2]
    rejected = [(h, None), (h, np.array([])), (h, np.array([1, 1])), (h, np.array([1, 2, 3]))]
    seed = (12, 17, 0)
    empty = v2.propose(w, b, rejected, seed)
    assert empty == v2.Proposal(None, "no_eligible_steps", 0, 4, None)
    mixed = v2.propose(w, b, rejected + trials, seed)
    clean = v2.propose(w, b, trials, seed)
    assert mixed.dropped == 4 and mixed.steps_completed == 3
    assert all(torch.equal(a, b) for a, b in zip(mixed.candidate, clean.candidate))


@pytest.mark.parametrize("stage", ["view_loss", "mean_view_loss", "gradients", "clip_norm",
                                   "clipped_gradients", "updated_parameters", "optimizer_state"])
def test_discard_entire_proposal_after_intermediate_fault(case, monkeypatch, stage):
    w, b, trials = case
    original = (w.clone(), b.clone())
    if stage in ("view_loss", "mean_view_loss", "gradients"):
        fn = F.ctc_loss

        def corrupt(*args, **kwargs):
            assert kwargs["reduction"] == "none" and kwargs["zero_infinity"] is False
            raw = fn(*args, **kwargs)
            if calls == 2:
                if stage == "view_loss":
                    raw[0] = float("inf")
                elif stage == "mean_view_loss":
                    raw = torch.full_like(raw, torch.finfo(raw.dtype).max)
                else:
                    raw.register_hook(lambda grad: grad * float("nan"))
            return raw

        monkeypatch.setattr(F, "ctc_loss", corrupt)
    elif stage in ("clip_norm", "clipped_gradients"):
        clip = torch.nn.utils.clip_grad_norm_

        def corrupt(params, limit):
            norm = clip(params, limit)
            if calls == 2:
                if stage == "clip_norm":
                    return torch.tensor(float("inf"))
                params[0].grad[0, 0] = float("nan")
            return norm

        monkeypatch.setattr(torch.nn.utils, "clip_grad_norm_", corrupt)
    else:
        step = torch.optim.AdamW.step

        def corrupt(opt):
            step(opt)
            if calls == 2:
                p = opt.param_groups[0]["params"][0]
                t = p.detach() if stage == "updated_parameters" else opt.state[p]["exp_avg"]
                t[0, 0] = float("nan")

        monkeypatch.setattr(torch.optim.AdamW, "step", corrupt)

    calls = 0

    def stream():
        nonlocal calls
        for pair in trials:
            calls += 1
            yield pair

    result = v2.propose(w, b, stream(), (11, 17, 0))
    assert result == v2.Proposal(None, stage, 1, 0, None)
    assert calls == 2
    assert torch.equal(w, original[0]) and torch.equal(b, original[1])


def test_nonfinite_inputs_and_logits(case):
    w, b, trials = case
    seed = (11, 17, 0)
    assert v2.propose(w, b * float("nan"), trials, seed).failure == "initial_parameters"
    h, ph = trials[0]
    assert v2.propose(w, b, [(h * float("inf"), ph)], seed).failure == "features"
    huge = torch.full_like(h, torch.finfo(h.dtype).max)
    assert v2.propose(w, b, [(huge, ph)], seed).failure == "logits"
    extreme = torch.full_like(b, torch.finfo(b.dtype).max)
    extreme[0] = -extreme[0]
    assert v2.propose(w, extreme, [(h, ph)], seed).failure == "log_probs"
