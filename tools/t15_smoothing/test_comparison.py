import ast
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import types

import pytest
import torch
from fidetype.decoders.lookahead_gru import LookaheadGRUConfig, build_torch_model

spec = spec_from_file_location("smoothing", Path(__file__).with_name("comparison.py"))
c = module_from_spec(spec)
spec.loader.exec_module(c)


def config():
    return LookaheadGRUConfig(n_in=2, n_sessions=2, hidden=5, n_out=4, layers=1, patch=4, stride=2,
                              la_max=2, la_proj=2, dropout=0)


def test_centered_impulse_and_channel_isolation():
    m = c.centered_model(config())
    x = torch.zeros(1, 24, 2)
    x[0, 10, 0] = 1
    y = m.features(x, torch.tensor([0]))[0]
    t = torch.arange(-4, 5, dtype=torch.float32)
    expected = torch.softmax(-(t ** 2) / 8, 0)
    torch.testing.assert_close(y[6:15, 0], expected / (1 + expected))
    assert y.count_nonzero() == 9


def test_no_padded_input_or_later_context():
    m = c.centered_model(config()).eval()
    x = torch.zeros(2, 20, 2)
    sess, lens = torch.tensor([0, 1]), torch.tensor([8, 20])
    y = m(x, sess, 0, lens)
    x[0, 8:] = float("nan")
    x[1, 8:] = 100.
    changed = m(x, sess, 0, lens)
    torch.testing.assert_close(y[0], changed[0])
    # End of patch 0 is bin 3. Even offline it cannot observe bin 8.
    torch.testing.assert_close(y[1, 0], changed[1, 0])
    assert torch.isfinite(changed).all()


def test_training_gradient_and_checkpoint_separation():
    cfg = config()
    m = c.centered_model(cfg)
    x = torch.randn(2, 16, 2, requires_grad=True)
    out = m(x, torch.tensor([0, 1]), 0, torch.tensor([10, 16]))
    out.square().sum().backward()
    assert torch.isfinite(x.grad).all() and x.grad[0, :10].abs().sum() > 0
    assert not x.grad[0, 10:].count_nonzero()
    assert m.day_W.grad is not None
    ordinary = build_torch_model(cfg)
    with pytest.raises(RuntimeError):
        ordinary.load_state_dict(m.state_dict())
    with pytest.raises(RuntimeError):
        m.load_state_dict(ordinary.state_dict())
    c.centered_model(cfg).load_state_dict(m.state_dict())


def test_trainer_patch_and_isolated_centered_reload():
    # Use only these two definitions. Importing train would change process
    # priority, thread limits and global Torch backend settings.
    folder = c.ROOT / "experiments/2026-11-15-m4-13-long-train"
    tree = ast.parse((folder / "train.py").read_text(encoding="utf-8"))
    tree.body = [node for node in tree.body if isinstance(node, ast.FunctionDef)
                 and node.name in ("fast_gru_forward", "patch_model")]
    env = dict(torch=torch, nn=torch.nn, F=torch.nn.functional, types=types,
               TC=json.loads((folder / "config.json").read_bytes())["train"])
    exec(compile(tree, "train.py", "exec"), env)
    torch.manual_seed(0)
    model = c.centered_model(config())
    assert env["patch_model"](model) < 1e-4
    batch = (torch.randn(2, 24, 2), torch.tensor([1, 0]), 0, torch.tensor([12, 24]))
    model(*batch).square().mean().backward()
    assert model.day_W.grad.abs().sum().item() > 0
    plain = c.centered_model(config()).eval()
    plain.load_state_dict(model.state_dict())
    torch.testing.assert_close(model.eval()(*batch), plain(*batch), atol=1e-5, rtol=1e-5)


@pytest.mark.parametrize("la,n", [(1, 10), (0, 3), (0, 17), (False, 12)])
def test_protocol_limits(la, n):
    with pytest.raises(ValueError):
        c.centered_model(config())(torch.zeros(1, 16, 2), torch.tensor([0]), la, torch.tensor([n]))


def data():
    return dict(definition="safe-wpm/0.1", method="ltt", status="certified", alpha=0.05, delta=0.1,
                n_cal=271, controls=dict(passed=True, shuffled="pass", zeros="pass", null_commit="pass"),
                n_trials=701, n_correct_commits=2, total_words=4675, measured_wrong_commit=1 / 701,
                timing=c.TIMING, correction_rule=dict(name="rewrite", overhead_s=2, s_per_char=120 / 152),
                n_wrong_commits=1, n_commits=3, committed_correct_words=10,
                minutes_neural=9, minutes_correction=1, value=1)


def test_fixed_guard_projection():
    assert c.baseline()["exact_fraction"] == pytest.approx(0.662291618)
    assert c.target(data(), 10)["exact_fraction"] == pytest.approx(4.02 * 10 / 701)
    assert c.target(data(), 700)["status"] == "out_of_range"
    none = dict(data(), n_correct_commits=0, committed_correct_words=0, n_commits=1, value=0)
    assert c.target(none, 50)["exact_fraction"] is None


@pytest.mark.parametrize("change", [dict(n_trials=700), dict(n_commits=2), dict(status="failed"),
                                     dict(controls=dict(passed=False)), dict(value=2)])
def test_unusable_projection(change):
    with pytest.raises(ValueError):
        c.target(dict(data(), **change), 20)


@pytest.mark.parametrize("change", [
    dict(timing="speech only"),
    dict(correction_rule=dict(name="none", overhead_s=0, s_per_char=0)),
    dict(correction_rule=dict(name="rewrite", overhead_s=2, s_per_char=0)),
    dict(minutes_correction=0, value=10 / 9),
    dict(n_wrong_commits=36, n_commits=38, measured_wrong_commit=36 / 701, minutes_correction=2,
         value=10 / 11),
    dict(measured_wrong_commit=0),
    dict(controls=dict(passed=True, shuffled="fail", zeros="pass", null_commit="pass")),
])
def test_contradictory_certification(change):
    with pytest.raises(ValueError):
        c.target(dict(data(), **change), 20)
