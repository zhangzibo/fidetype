"""Generated-only Toronto control replay and paired decision checks."""
from collections import Counter
from dataclasses import replace
import json
from pathlib import Path
import sys

import numpy as np
import pytest
from fidetype.adapters.toronto_semg import RhdRecording

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.causal_emg import toronto_controls as controls, toronto_eval as ev, toronto_paired as p


def models():
    def net():
        return p.model.ConvCTC(16, np.zeros((48, 32)), np.zeros(32), np.zeros((32, 28)), np.zeros(28))

    signal, clock = net(), net()
    signal.kernel[32, 0] = signal.kernel[33, 1] = 1
    signal.head[0, 1] = signal.head[1, 27] = 5
    signal.offset[0] = clock.offset[1] = 1
    return signal, clock


@pytest.fixture(scope="module")
def case():
    keys = ev.roster()
    x = np.zeros((16, 125), np.float32)
    x[0, :40] = x[1, 40:80] = x[0, 80:120] = 2
    rec = RhdRecording(2000., [f"x{i}" for i in range(16)], x, np.arange(125, dtype=np.int64),
                       (2, 0), 0, (1., 500.))
    events = {k: ((0, "a"),) if k.participant == keys[0].participant
              else ((0, "a"), (20000, " "), (40000, "a")) for k in keys}
    pins = tuple(ev.Pin(k, ev.recording_digest(k, rec), ev.events_digest(k, 125, events[k])) for k in keys)
    return rec, events, pins, p.pins_digest(*models(), pins)


def forbidden(*args, **kwargs):
    pytest.fail("unexpected reader access")


def test_real_four_and_paired_draws(case, monkeypatch):
    rec, events, pins, digest = case
    signal, clock = models()
    inputs, arms, labels = [], [], []
    greedy, distance = p.ctc_greedy_decode, p.edit_distance
    scored = 0

    def score(ref, hyp):
        nonlocal scored
        assert len(labels) == 490
        scored += 1
        return distance(ref, hyp)

    monkeypatch.setattr(p, "edit_distance", score)

    def read(key):
        inputs.append(key)
        # Even the first callback must be too late to change either model.
        signal.head[:] = clock.offset[:] = np.nan
        return key, rec

    def decode(stream):
        arms.append(stream.meta["toronto.arm"])
        return greedy(stream)

    def reference(key):
        assert len(arms) == 1960 and len(inputs) == 490
        labels.append(key)
        return key, events[key]

    monkeypatch.setattr(p, "ctc_greedy_decode", decode)
    result = p.evaluate(signal, clock, pins, read, reference, expected_sha256=digest)
    assert scored == 1960
    assert inputs == labels == list(events)
    assert arms == list(controls.ARMS) * 490
    assert (result["recordings"], result["participants"]) == (490, 19)
    assert (result["frames"], result["discarded_samples"]) == (1470, 2450)
    public = json.dumps(result, allow_nan=False)
    assert digest not in public and "a a" not in public
    assert all(k.recording not in public and k.participant not in public for k in events)

    # Independently aggregate by participant. Moving the middle block to
    # either end merges the two identical letters into one.
    groups = sorted({k.participant for k in events})
    totals = np.zeros((19, 10), dtype=int)
    for i, (key, ref) in enumerate(events.items(), 985):
        moved = int(np.random.default_rng([1, i]).permutation(3)[1] != 1)
        edits = [2, 0, 2 - moved, 1] if len(ref) == 1 else [0, 2, moved, 3]
        totals[groups.index(key.participant)] += [1, len(ref), *edits, *(e == 0 for e in edits)]
    draws = totals[np.random.default_rng(0).integers(0, 19, (2000, 19))].sum(axis=1)
    point = totals.sum(axis=0)
    assert result["reference_characters"] == point[1]
    ci = result["participant_ci95"]
    for j, arm in enumerate(controls.ARMS):
        entry = result["arms"][arm]
        assert entry["character_edits"] == point[2+j] and entry["exact_matches"] == point[6+j]
        assert entry["cer"] == point[2+j] / point[1] and entry["exact_match"] == point[6+j] / 490
        ratios = {"cer": draws[:, 2+j] / draws[:, 1], "exact": draws[:, 6+j] / draws[:, 0]}
        if j:
            assert entry["cer_gap"] == (point[2+j] - point[2]) / point[1]
            ratios["gap"] = (draws[:, 2+j] - draws[:, 2]) / draws[:, 1]
        for name, values in ratios.items():
            np.testing.assert_allclose(ci[f"{arm}_{name}"], np.percentile(values, [2.5, 97.5]))


@pytest.mark.parametrize("fault", ["missing", "reversed", "duplicate", "wrong_key", "bad_hash",
                                   "pin", "recording", "events", "swap", "weights", "alias",
                                   "nonfinite", "shape", "dtype"])
def test_before_any_read(case, fault):
    _, _, pins, digest = case
    a, b = models()
    if fault in ("missing", "reversed", "duplicate", "wrong_key", "bad_hash"):
        pins = {"missing": pins[:-1], "reversed": pins[::-1], "duplicate": pins[:-1] + pins[:1],
                "wrong_key": pins[:-1] + (pins[-1]._replace(key=tuple(pins[-1].key)),),
                "bad_hash": pins[:-1] + (pins[-1]._replace(events_sha256="!"),)}[fault]
        digest = p.pins_digest(a, b, pins)
    elif fault == "pin":
        digest = "0" * 64
    elif fault in ("recording", "events"):
        pins = pins[:-1] + (pins[-1]._replace(**{fault + "_sha256": "1"*64}),)
    elif fault == "swap":
        a, b = b, a
    elif fault == "weights":
        b.kernel[0, 0] += 1
    elif fault == "alias":
        b.bias = a.bias
    elif fault == "nonfinite":
        a.offset[0] = np.inf
    elif fault == "shape":
        b.head = b.head[:-1]
    else:
        b.bias = b.bias.astype(np.float32)
    with pytest.raises(ValueError, match="rejected"):
        p.evaluate(a, b, pins, forbidden, forbidden, expected_sha256=digest)


@pytest.mark.parametrize("fault", ["missing", "order", "count", "tail", "times", "nan", "columns", "reader"])
def test_no_references_on_invalid_output(case, monkeypatch, fault):
    rec, _, pins, digest = case
    results = controls.four(*models(), pins[0].key, lambda k: (k, rec),
                            expected_sha256=pins[0].recording_sha256, ordinal=985)

    def four(*args, ordinal, **kw):
        if fault == "missing":
            return results if ordinal < 1474 else results[:-1]
        if fault == "reader":
            raise RuntimeError("private-marker")
        if fault == "order":
            return results[::-1]
        last = results[-1]
        if fault == "count":
            last = replace(last, n_samples=126)
        elif fault == "tail":
            last = replace(last, discarded_samples=4)
        elif fault == "columns":
            last.stream.log_probs = last.stream.log_probs[:, :-1]
        elif fault == "times":
            last.stream.frame_times[0] += .01
        else:
            last.stream.log_probs[0, 0] = np.nan
        return (*results[:-1], last)

    monkeypatch.setattr(controls, "four", four)
    with pytest.raises(ValueError, match="rejected") as exc:
        p.evaluate(*models(), pins, forbidden, forbidden, expected_sha256=digest)
    assert exc.value.__context__ is exc.value.__cause__ is None


@pytest.mark.parametrize("fault", ["wrong_key", "changed", "error", "suffix", "empty"])
def test_bad_final_event_rejects_everything(case, monkeypatch, fault):
    _, events, pins, digest = case
    monkeypatch.setattr(p, "_seal", lambda models, pin, read, ordinal: (pin, 125, ("",)*4))

    invalid = {"suffix": ((60000, "a"),), "empty": ()}
    if fault in invalid:
        last = pins[-1]
        pins = (*pins[:-1], last._replace(events_sha256=ev.events_digest(last.key, 125, invalid[fault])))
        digest = p.pins_digest(*models(), pins)

    reads = scores = 0

    def score(ref, hyp):
        nonlocal scores
        scores += 1
        return 0

    monkeypatch.setattr(p, "edit_distance", score)

    def read(key):
        nonlocal reads
        reads += 1
        if key != pins[-1].key:
            return key, events[key]
        if fault == "error":
            raise RuntimeError("private-marker")
        if fault == "wrong_key":
            return pins[0].key, events[key]
        return key, invalid.get(fault, ((0, "z"),))

    with pytest.raises(ValueError, match="rejected") as exc:
        p.evaluate(*models(), pins, forbidden, read, expected_sha256=digest)
    assert reads == 490 and scores == 0
    assert exc.value.__context__ is exc.value.__cause__ is None


@pytest.mark.parametrize("change", ["none", "signal", "clock", "shuffled", "zero", "lower"])
def test_inclusive_rates_strict_lower_bound(case, change):
    _, _, pins, _ = case
    text = "ab" * 10
    events = tuple((i * 20000, c) for i, c in enumerate(text))
    sealed = []
    group = Counter(pin.key.participant for pin in pins).most_common(1)[0][0]
    for i, pin in enumerate(pins):
        lengths = [4, 3, 3, 3]  # 16/20 vs 17/20. Floating subtraction falls below .05.
        if change == "lower":
            lengths = [20, 0 if pin.key.participant == group else 20, 19, 19]
        elif change == "signal":
            lengths = [4 - (i == 0), 2, 2, 2]
        elif i == 0 and change != "none":
            lengths[controls.ARMS.index(change)] += 1
        bound = pin._replace(events_sha256=ev.events_digest(pin.key, 800, events))
        sealed.append((bound, 800, tuple(text[:n] for n in lengths)))
    result = p._summary(sealed, lambda k: (k, events))
    assert result["success"] is (change == "none")
    if change == "lower":
        assert result["arms"]["clock"]["cer_gap"] > .05
        assert result["participant_ci95"]["clock_gap"][0] == 0
    if change == "signal":
        assert all(result["arms"][a]["separated"] for a in controls.ARMS[1:])
    assert result["timing_unclear"] is (change in ("clock", "lower"))


@pytest.mark.parametrize("fault", ["key", "suffix", "error"])
def test_real_control_reader_fault_before_labels(case, fault):
    rec, _, pins, digest = case

    def read(key):
        if fault == "error":
            raise ValueError("private-marker")
        if fault == "key":
            return pins[1].key, rec
        x = rec.amplifier_uv.copy()
        x[0, -1] = 1
        return key, replace(rec, amplifier_uv=x)

    with pytest.raises(ValueError, match="rejected") as exc:
        p.evaluate(*models(), pins, read, forbidden, expected_sha256=digest)
    assert exc.value.__context__ is exc.value.__cause__ is None
