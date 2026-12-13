from types import SimpleNamespace

import numpy as np
import pytest

from fidetype.benchmark import hallucination as hb
from replay_v2 import ReplayFailure, replay_records, replay_systems


class Capture:
    def __init__(self, decision):
        self.decision = decision
        self.inputs = []

    def decide(self, matrix, *, utterance_id):
        assert utterance_id == "p15-07"
        self.inputs.append(matrix.copy())
        matrix.fill(0)  # Model an in-place preprocessing step.
        return self.decision


def test_shared_draws_and_historical_inputs(monkeypatch):
    signals = [np.array([[1.0, -np.inf, -3.0]], dtype=np.float64),
               np.arange(12, dtype=np.float32).reshape(4, 3)]
    refs = ["  one\t two ", "three"]
    originals = [x.copy() for x in signals]
    tracks = ("real", "noise_mix_5", "noise_mix_10")
    reference = hb.make_signal_checks(signals, refs, seed=0, noise=0.05,
                                      noise_levels=(0.05, 0.10), trunc_levels=())
    guards = {"base": Capture(SimpleNamespace(action="COMMIT", text="one two")),
              "rescore@single": Capture({"action": "offer", "text": "unused"}),
              "grounded": Capture({"action": "withhold"})}
    draws, mixes = [], []
    draw, mix = hb.noise_matrix, hb.mix_noise

    def counted_draw(rng, T, V, noise):
        q = draw(rng, T, V, noise)
        draws.append(q)
        return q

    def counted_mix(x, q, level):
        assert q is draws[-1]
        mixes.append(level)
        return mix(x, q, level)

    monkeypatch.setattr(hb, "noise_matrix", counted_draw)
    monkeypatch.setattr(hb, "mix_noise", counted_mix)
    rows = list(replay_records(iter(signals), iter(refs), guards))
    assert len(draws) == len(signals)
    assert mixes == [0.05, 0.10] * len(signals)
    assert [(r.item, r.track, system) for system, r in rows] == [
        (i, track, system) for i in range(2) for track in tracks for system in guards]
    for system, guard in guards.items():
        own = [r for name, r in rows if name == system]
        for r, actual in zip(own, guard.inputs, strict=True):
            assert r.signal_trial == r.language_trial == r.item
            assert r.language_truth is None
            assert r.truth == ("one two", "three")[r.item]
            assert r.action == {"base": "commit", "rescore@single": "offer", "grounded": "withhold"}[system]
            assert r.text == ("one two" if system == "base" else None)
            assert r.wrong == (system == "base" and r.item == 1)
            expected = originals[r.item] if r.track == "real" else reference.inputs(r.track)[r.item]
            assert actual.dtype == expected.dtype
            assert actual.tobytes() == expected.tobytes()
    assert all(x.tobytes() == y.tobytes() for x, y in zip(originals, signals))


def test_incremental_and_repeatable():
    def source():
        yield np.array([[1., 0.]])
        pytest.fail("second signal fetched before first trial finished")

    first_runs = []
    for names in [("a", "b"), ("b", "a")]:
        guards = {name: Capture({"action": "withhold"}) for name in names}
        stream = replay_records(source(), iter(["generated"]), guards)
        for _ in range(6):
            assert next(stream)[1].item == 0
        stream.close()
        first_runs.append([x.tobytes() for x in guards["a"].inputs])
    assert first_runs[0] == first_runs[1]


@pytest.mark.parametrize("signals,refs", [
    ([], []), ([np.ones((1, 1))], []), ([], ["a"]),
    ([np.ones(2)], ["a"]), ([np.empty((0, 2))], ["a"]),
    ([np.array([[np.nan, 1.]])], ["a"]), ([np.array([[np.inf, 0.]])], ["a"]),
    ([np.array([[-np.inf, -np.inf]])], ["a"]), ([np.ones((1, 1))], [None]),
])
def test_incomplete_or_invalid_inputs(signals, refs):
    with pytest.raises(ValueError):
        list(replay_records(signals, refs, {"a": Capture({"action": "offer"})}))


@pytest.mark.parametrize("decision", [{"action": "commit"}, {"action": "other"}])
def test_invalid_decision_does_not_become_a_withhold(decision):
    rows, failures = replay_systems([np.ones((1, 2))], ["generated"], {"unit": Capture(decision)}, n=1)
    assert rows == {}
    assert failures == {"unit": ReplayFailure(0, "real", "invalid guard decision")}


def test_partial_failure_discards_only_affected_system():
    class FailsOnFifthCall(Capture):
        def decide(self, matrix, *, utterance_id):
            result = super().decide(matrix, utterance_id=utterance_id)
            if len(self.inputs) == 5:
                raise FileNotFoundError("private input sentinel")
            return result

    signals = [np.arange(3 * n).reshape(n, 3).astype(float) for n in range(1, 5)]
    truths = ["generated"] * len(signals)
    guards = {"first": Capture({"action": "offer"}), "broken": FailsOnFifthCall({"action": "withhold"}),
              "last": Capture({"action": "commit", "text": "generated"})}
    rows, failures = replay_systems(iter(signals), iter(truths), guards, n=4)
    assert failures == {"broken": ReplayFailure(1, "noise_mix_5", "guard evaluation failed")}
    assert len(guards["broken"].inputs) == 5
    assert set(rows) == {"first", "last"}
    for name in rows:
        fresh = Capture(guards[name].decision)
        standalone, errors = replay_systems(iter(signals), iter(truths), {name: fresh}, n=4)
        assert not errors and len(rows[name]) == 12 and rows[name] == standalone[name]
        for shared, alone in zip(guards[name].inputs, fresh.inputs, strict=True):
            assert shared.shape == alone.shape and shared.tobytes() == alone.tobytes()


@pytest.mark.parametrize("signals, truths, n", [
    ([np.ones((1, 2))] * 2, ["a", "b"], 1),
    ([np.ones((1, 2))], ["a"], 2),
    ([np.ones((1, 2))] * 2, ["a"], 2),
    ([np.ones((1, 2)), np.array([[np.nan]])], ["a", "b"], 2),
])
def test_shared_failure_aborts_result_even_after_guard_failure(signals, truths, n):
    with pytest.raises(ValueError):
        replay_systems(iter(signals), iter(truths), {"ok": Capture({"action": "offer"}),
                       "broken": Capture({"action": "unknown private value"})}, n=n)
