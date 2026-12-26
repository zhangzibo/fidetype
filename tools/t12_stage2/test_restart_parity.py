"""Run the real CPU optimizer across a generated session restart.

The small decoder retains all five GRUs. The guard and predictions are
fixed fixtures, so this checks recovery and accounting only.
"""
from pathlib import Path
import sys

import numpy as np
import pytest

torch = pytest.importorskip("torch")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import optimizer
import recovery
from optimizer import _fit as native_fit
from test_recovery import both, build, checkpoint, decoder, inputs, sources, tiny, tmp_path


def test_restart_after_one_optimizer_window(build, tmp_path, monkeypatch):
    # The shared recovery fixture normally substitutes an inexpensive update.
    monkeypatch.setattr(optimizer, "_fit", native_fit)
    original, factory = build("FB")
    completed, observations = [], []

    def wire(replay):
        replay.b.run.kw.update(signal=lambda k: np.full((48, 512), .1, np.float16),
                               record=completed.append, observe=observations.append)
        return replay

    def fresh():
        return wire(factory())

    wire(original.replay)
    original.day(*inputs(8, n=1), both)
    pins = checkpoint(original, tmp_path)
    expected = original.day(*inputs(9, n=1), both)
    expected_rng = torch.get_rng_state()

    def pause():
        event = observations[-1]
        return event["mode"] == "day" and event["completed_steps"] == 25

    interrupted = recovery.restore(tmp_path, fresh=fresh, **pins)
    interrupted.replay.b.run.kw["stop"] = pause
    with pytest.raises(InterruptedError):
        interrupted.day(*inputs(9, n=1), both)
    with pytest.raises(ValueError):
        interrupted.save(tmp_path)

    resumed = recovery.restore(tmp_path, fresh=fresh, **pins)
    assert resumed.day(*inputs(9, n=1), both) == expected
    assert torch.equal(torch.get_rng_state(), expected_rng)
    for attr in ("live", "night"):
        left = getattr(original.replay.b.run, attr)
        right = getattr(resumed.replay.b.run, attr)
        assert left.trained_on == right.trained_on
        a, b = left.model.state_dict(), right.model.state_dict()
        assert a.keys() == b.keys() and all(torch.equal(v, b[k]) for k, v in a.items())

    pair = [("done", 100), ("done", 150)]
    assert [(r["status"], r["completed_steps"]) for r in completed] == pair * 2 + [("paused", 25)] + pair
    assert len({r["attempt_id"] for r in completed}) == 7
    for record in completed:
        ends = list(range(25, record["completed_steps"] + 1, 25))
        assert [window["end_step"] for window in record["windows"]] == ends
        tracked = [x for x in observations if x["attempt_id"] == record["attempt_id"]]
        assert tracked[-1] == record
        assert [x["completed_steps"] for x in tracked if x["status"] == "running"] == ends
    for original_fit, retry in zip(completed[2:4], completed[-2:], strict=True):
        assert retry["seed"] == original_fit["seed"]
        assert retry["mean_loss"] == original_fit["mean_loss"]
