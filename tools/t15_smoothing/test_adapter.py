"""Generated CPU observer, simulated independent retention, no checkpoint I/O."""
from pathlib import Path
import sys
from unittest.mock import Mock

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.t15_smoothing import adapter as a  # noqa: E402
from tools.t15_smoothing.test_validation import case as case, token  # noqa: E402


@pytest.fixture
def setup(case, monkeypatch):
    torch, model, data = case
    tc = {"generated": True}
    monkeypatch.setattr(a.checkpoint, "_TRAIN", a.selection._digest(tc))
    sessions = [f"generated-{i}" for i in range(45)]
    va = [(d, x, np.array(ref.phones, np.int64), f"{sessions[d]}|val_select|{i}")
          for (d, i, *_), x, ref in zip(data["val_select"], data["features"], data["references"])]
    with torch.no_grad():
        model.out.weight.zero_()
        model.out.bias.zero_()
    return dict(model=model, va=va, state=dict(step=5750, best_step=-1, best_per=float("inf")),
                sessions=sessions, train_config=tc, validation_set=data["validation"],
                val_select=data["val_select"], references=data["references"],
                expected_sha256=data["expected_sha256"], retain=Mock(), publish=Mock())


@pytest.fixture
def active(setup):
    def retain(payload, point):
        pin = token(point.step)
        return pin, a.validation.binding(payload["model"], point, pin)

    setup["retain"].side_effect = retain
    setup["publish"].side_effect = lambda step, pin, prev: pin
    return a.Adapter(**setup)


def evaluate(adapter, setup):
    return adapter.evaluate(setup["model"], setup["va"], "cpu", 0)


def test_all_points_and_strict_best(active, setup):
    model, state = setup["model"], setup["state"]
    pins = []
    for i, step in enumerate(a.selection.STEPS):
        state["step"] = step
        # Blank, then a single matching token. Later ties have different losses.
        model.out.bias.detach()[2] = float(i)
        ev = evaluate(active, setup)
        assert set(ev) == {"loss", "per"} and ev["per"] == (.75 if i else 1.)
        payload, provisional = setup["retain"].call_args.args
        assert provisional.step == step and provisional.checkpoint_sha256 is None
        assert payload.keys() == {"model", "sessions", "model_config", "train_config",
                                  "which", "step", "epoch", "val_per"}
        assert payload["sessions"] == setup["sessions"] and payload["model_config"] == model.cfg.to_dict()
        assert payload["train_config"] == setup["train_config"] and payload["which"] == "dedicated_0"
        assert payload["epoch"] is None and payload["val_per"] == {"0": ev["per"]} and payload["step"] == step
        assert setup["publish"].call_count == min(i, 2)
        active.update_best(ev)
        assert state["best_step"] == min(step, 11500)
        pins.append(token(step))
    assert setup["retain"].call_count == 20
    assert float(setup["retain"].call_args_list[0].args[0]["model"]["out.bias"][2]) == 0.
    assert [call.args for call in setup["publish"].call_args_list] == [
        (5750, pins[0], None), (11500, pins[1], pins[0])]
    points = active.finish(checkpoint_sha256s=tuple(pins), best_sha256=pins[1])
    assert tuple(p.checkpoint_sha256 for p in points) == tuple(pins)
    assert points[1].edits == points[-1].edits == 2166


@pytest.mark.parametrize("fault", ["role", "index", "labels", "sessions", "train_config", "pin"])
def test_refuse_wrong_source_before_observation(setup, fault):
    va = setup["va"]
    d, x, y, key = va[-1]
    if fault == "role":
        va[-1] = d, x, y, key.replace("val_select", "val_eval")
    elif fault == "index":
        va[-1] = d, x, y, key + "0"
    elif fault == "labels":
        y[0] += 1
    elif fault == "sessions":
        setup["sessions"].reverse()
    elif fault == "train_config":
        setup["train_config"].clear()
    else:
        setup["expected_sha256"] = token(0)
    with pytest.raises(ValueError):
        a.Adapter(**setup)
    setup["retain"].assert_not_called()


@pytest.mark.parametrize("fault", ["model", "va", "role", "labels", "step", "best", "device",
                                   "lookahead", "dtype", "sessions"])
def test_recheck_live_call(active, setup, fault):
    model, va = setup["model"], setup["va"]
    if fault == "model":
        model = object()
    elif fault == "va":
        va = va.copy()
    elif fault == "role":
        va.reverse()
    elif fault == "labels":
        va[-1][2][0] += 1
    elif fault == "dtype":
        d, x, y, key = va[-1]
        va[-1] = d, x.view(np.int16), y, key  # Same bytes, different interpretation.
    elif fault == "sessions":
        setup["sessions"].reverse()
    elif fault == "step":
        setup["state"]["step"] = 11500
    elif fault == "best":
        setup["state"]["best_per"] = 0.
    with pytest.raises(ValueError):
        active.evaluate(model, va, "other" if fault == "device" else "cpu", 1 if fault == "lookahead" else 0)
    setup["retain"].assert_not_called()


@pytest.mark.parametrize("fault", ["missing", "duplicate", "model", "step", "result", "retention",
                                   "no_ack", "wrong_ack", "uncertain", "copy", "mutation"])
def test_publication_failure_stops_without_retry(active, setup, fault):
    publish = setup["publish"]
    if fault == "retention":
        setup["retain"].side_effect = lambda payload, point: (token(1), token(2))
    with pytest.raises(ValueError) as err:
        ev = evaluate(active, setup)
        if fault == "missing":
            setup["state"]["step"] = 11500
            evaluate(active, setup)
        elif fault == "duplicate":
            active.update_best(ev)
        elif fault == "model":
            setup["model"].out.bias.detach()[0] += 1
        elif fault == "step":
            setup["state"]["step"] += 1
        elif fault == "result":
            ev["per"] = 0.
        elif fault == "copy":
            ev = ev.copy()
        elif fault == "mutation":
            def mutate(step, pin, prev):
                setup["model"].out.bias.detach()[0] += 1
                return pin
            publish.side_effect = mutate
        elif fault == "no_ack":
            publish.side_effect = lambda *_: None
        elif fault == "wrong_ack":
            publish.side_effect = lambda *_: token(1)
        elif fault == "uncertain":
            publish.side_effect = OSError("private marker")
        active.update_best(ev)
    assert err.value.__context__ is err.value.__cause__ is None and "marker" not in str(err.value)
    with pytest.raises(ValueError):
        active.update_best({})
    with pytest.raises(ValueError):
        evaluate(active, setup)
    assert publish.call_count == int(fault in ("duplicate", "no_ack", "wrong_ack", "uncertain", "mutation"))
    assert setup["state"]["best_step"] == (5750 if fault == "duplicate" else -1)
    assert setup["retain"].call_count == 1


@pytest.mark.parametrize("fault", ["incomplete", "pending", "best", "nonwinner"])
def test_independent_final_readback(active, setup, monkeypatch, fault):
    # Keep real Capture and receipts, skip repeated model forwards for readback faults.
    monkeypatch.setattr(a.validation, "_measure", lambda *_: (1, 2888, 1.))
    pins = tuple(map(token, a.selection.STEPS))
    for step in a.selection.STEPS:
        setup["state"]["step"] = step
        ev = evaluate(active, setup)
        if fault == "pending" and step == 115000:
            break
        active.update_best(ev)
        if fault == "incomplete":
            break
    if fault == "nonwinner":
        pins = pins[:-1] + (token(9),)
    with pytest.raises(ValueError):
        active.finish(checkpoint_sha256s=pins, best_sha256=pins[1 if fault == "best" else 0])
