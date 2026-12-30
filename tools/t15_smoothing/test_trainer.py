"""Source-only M4-13 checks and generated metadata. No trainer execution."""
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
import sys
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.t15_smoothing import trainer as t  # noqa: E402


def pin(args):
    return t.input_digest(args["sessions"], args["train"], args["val_select"])


@pytest.fixture(scope="module")
def inputs():
    def rows(n):
        return tuple((45 * i // n, i, 21, 2, sha256(f"{n}-{i}".encode()).hexdigest()) for i in range(n))

    data = dict(sessions=tuple(f"generated-{i}" for i in range(45)),
                train=rows(8065), val_select=rows(722), train_config=t._recipe())
    return dict(data, expected_sha256=pin(data))


def test_schedule_and_call_site(inputs):
    tc = inputs["train_config"]
    assert (tc["seed"], tc["sampler"], tc["batch"], tc["max_batch_bins"]) == (0, "bucket", 64, 86400)
    assert tc["warmup_steps"] == 1000 and not tc["fast_gru"]
    every = round(tc["total_steps"] * tc["eval_fraction"])
    assert range(every, tc["total_steps"] + 1, every) == t.selection.STEPS == range(5750, 115001, 5750)
    with patch.object(t.checkpoint, "_model", return_value=object()) as raw:
        factory = t.preflight("centered", **inputs)
        raw.assert_not_called()
        assert factory(t.checkpoint._CFG) is raw.return_value
        raw.assert_called_once_with("centered")


@pytest.mark.parametrize("file", ["train.py", "config.json", "t15.py", "lookahead_gru.py",
                                  "comparison.py", "checkpoint.py"])
def test_source_drift(file):
    read = Path.read_bytes
    with patch.object(Path, "read_bytes", lambda p: read(p) + (b" " if p.name == file else b"")):
        with pytest.raises(ValueError):
            t._recipe()


@pytest.mark.parametrize("override", [dict(total_steps=57500), dict(eval_fraction=.1), dict(seed=False),
                                      dict(sampler="days"), dict(fast_gru=True), dict(max_batch_bins=1234)])
def test_smoke_overrides_rejected_even_after_preflight(inputs, override):
    args = dict(inputs, train_config=inputs["train_config"].copy())
    factory = t.preflight("causal", **args)
    args["train_config"].update(override)
    with patch.object(t.checkpoint, "_model") as raw:
        with pytest.raises(ValueError):
            factory(t.checkpoint._CFG)
        with pytest.raises(ValueError):
            t.preflight("causal", **args)
        raw.assert_not_called()


@pytest.mark.parametrize("change", ["session_order", "duplicate", "day", "cut", "trial_order",
                                    "train", "val_select", "payload", "digest", "bool"])
def test_metadata_refusals(inputs, change):
    args = inputs.copy()
    tr, ss = args["train"], args["sessions"]
    if change == "session_order":
        args["sessions"] = ss[::-1]
    elif change == "duplicate":
        args["sessions"] = ss[:-1] + ss[:1]
    elif change == "trial_order":
        args["train"] = tr[1:2] + tr[:1] + tr[2:]
    elif change in ("train", "val_select"):
        args[change] = args[change][:-1]
    else:
        field, value = {"day": (0, 45), "cut": (2, 20), "bool": (1, False),
                        "payload": (4, "a" * 64), "digest": (4, "bad")}[change]
        last = list(tr[-1])
        last[field] = value
        args["train"] = tr[:-1] + (tuple(last),)
    if change not in ("session_order", "payload"):
        args["expected_sha256"] = pin(args)
    with pytest.raises(ValueError):
        t.preflight("centered", **args)


def test_model_scope(inputs):
    with pytest.raises(ValueError):
        t.preflight("other", **inputs)
    factory = t.preflight("causal", **inputs)
    with patch.object(t.checkpoint, "_model") as model, pytest.raises(ValueError):
        factory(replace(t.checkpoint._CFG, n_sessions=44))
    model.assert_not_called()


@pytest.mark.parametrize("arm", ["causal", "centered"])
def test_tiny_factory_before_move_and_patch(arm, inputs, monkeypatch):
    torch = pytest.importorskip("torch")
    if getattr(torch, "__version__", None) != "2.9.1+cpu":
        pytest.skip("isolated CPU Torch required")
    from fidetype.decoders import lookahead_gru as gru

    cfg = t.checkpoint._CFG
    tiny = replace(cfg, n_in=2, hidden=4, layers=1, la_proj=2)
    build = gru.build_torch_model
    calls = []

    def reduced(actual):
        assert actual == cfg
        calls.append("build")
        m = build(tiny)
        move = m.to

        def to(device):
            calls.append("move")
            return move(device)
        m.to = to
        return m

    def patch_model(model):
        assert ("offline_centered_kernel" in model.state_dict()) == (arm == "centered")
        assert model.training and "forward" not in model.grus[0].__dict__
        calls.append("patch")

    monkeypatch.setattr(gru, "build_torch_model", reduced)
    monkeypatch.setattr(t.checkpoint, "build_torch_model", reduced)
    factory = t.preflight(arm, **inputs)
    with torch.random.fork_rng(devices=[]):
        torch.random.default_generator.manual_seed(0)
        model = factory(cfg).to("cpu")
        patch_model(model)
    assert calls == ["build", "move", "patch"]
