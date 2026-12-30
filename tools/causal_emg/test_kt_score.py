"""Synthetic KT streams with the real SDK conformance, greedy IDs and edits."""
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
import sys

import numpy as np
import pytest
from fidetype.streams.spec import NeuralTextStream

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
try:
    from tools.causal_emg import kt_controls, kt_score as ks, kt_stream
    from tools.e1_c2 import kt_split
finally:
    sys.path.pop(0)


ARMS = ("signal", "noise", "zero", "shuffled")
IDS = tuple(range(1, 21))
N = 64 + 20 * 23 + 19


def held_run(samples):
    def pin(i):
        return sha256(bytes([i])).hexdigest()

    train = tuple(kt_split.Run(i, "train", True, k * 5_000_000, 8064,
                               pin(k), pin(k+20), pin(k+40), pin(k+60))
                  for k, i in enumerate((*range(1, 14), 17, 18)))
    held = kt_split.Run(20, "holdout", True, 80_000_000, len(samples), pin(99), sha256(samples).hexdigest())
    runs = (held, *train)
    return kt_split.split(runs, reserved=(), expected_sha256=kt_split.digest(runs, reserved=()))[1]


def stream(arm, path):
    times = np.arange(64, N + 1, 20) / 2000
    scores = np.full((len(times), 98), -60., np.float32)
    scores[np.arange(len(times)), list(path) + [0] * (len(times) - len(path))] = 0
    online = arm != "shuffled"
    meta = {"kt.arm": arm, "decoder.causal": online, "decoder.name": "kt-causal-ctc",
            "device.channel_count": 32, "device.modality": "emg", "language": "und",
            "data.derived": True, "calibration.applied": False}
    if online:
        meta["decoder.lookahead_s"] = 0.
    nts = NeuralTextStream(scores, times, kt_stream.VOCAB, source="generated-kt-semg",
                           meta=meta, frame_period=.01, latency=0. if online else None)
    return kt_stream.Result(nts, N, 19)


@pytest.fixture
def case(monkeypatch):
    x = np.zeros((N, 32), dtype="<f4")
    held = held_run(x)
    fits = tuple(kt_controls.Fit(object(), np.zeros((32, 12), np.float32),
                                 np.ones((32, 12), np.float32)) for _ in range(2))
    outputs = [stream(a, IDS[:4 if a == "signal" else 3]) for a in ARMS]
    calls = []

    def four(signal, noise, samples, *, samples_sha256):
        assert signal is fits[0] and noise is fits[1]
        assert samples is x and samples_sha256 == held.samples_sha256
        calls.append("four")
        return tuple(outputs)

    monkeypatch.setattr(kt_controls, "four", four)
    return (*fits, held, x), outputs, calls


def run(args, ids=IDS):
    held = args[2]
    return ks.score(*args, lambda: (held.source_sha256, ids), expected_sha256=ks.reference_digest(held, ids))


def test_seal_before_reference_and_inclusive_boundaries(case, monkeypatch):
    args, outputs, calls = case
    greedy = ks.ctc_greedy_ids

    def observe(s):
        calls.append(s.meta["kt.arm"])
        return greedy(s)

    def reference():
        assert calls == ["four", *ARMS]
        calls.append("truth")
        for result in outputs:
            result.stream.log_probs.fill(np.nan)
        return args[2].source_sha256, IDS

    monkeypatch.setattr(ks, "ctc_greedy_ids", observe)
    result = ks.score(*args, reference, expected_sha256=ks.reference_digest(args[2], IDS))
    assert calls == ["four", *ARMS, "truth"]
    assert result == dict(frames=24, discarded_samples=19, reference_tokens=20, passed=True,
                          edits=dict(signal=16, noise=17, zero=17, shuffled=17))


@pytest.mark.parametrize("arm", ARMS)
def test_single_failed_condition(case, arm):
    args, outputs, _ = case
    # Signal alone exceeds 80%, or exactly one control misses the gap.
    if arm == "signal":
        outputs[:] = [stream(a, IDS[:3 if a == arm else 2]) for a in ARMS]
    else:
        outputs[ARMS.index(arm)] = stream(arm, IDS[:4])
    assert run(args)["passed"] is False


def test_fractional_threshold_and_literal_edit_ids(case):
    args, outputs, _ = case
    assert run(args, IDS + (21,))["passed"] is False  # 17/21 exceeds 80%
    outputs[:] = [stream(a, IDS if i == 0 else IDS[:-1]) for i, a in enumerate(ARMS)]
    assert run(args, IDS + (21,))["passed"] is False  # one extra edit is less than 5%
    ids = (1, 1, 96, 97)
    outputs[:] = [stream(a, path) for a, path in zip(ARMS, (
        (1, 1, 0, 1, 96, 97), (1, 1, 96, 97), (), (1, 0, 1, 96, 97, 3)))]
    assert run(args, ids)["edits"] == dict(signal=0, noise=1, zero=4, shuffled=1)


def forbidden(*args, **kwargs):
    pytest.fail("premature access")


def test_control_exception_is_private_and_blocks_truth(case, monkeypatch):
    args, _, _ = case

    def fail(*inputs, **kwargs):
        raise RuntimeError(args[2].source_sha256)

    monkeypatch.setattr(kt_controls, "four", fail)
    with pytest.raises(ValueError) as exc:
        ks.score(*args, forbidden, expected_sha256=ks.reference_digest(args[2], IDS))
    assert args[2].source_sha256 not in str(exc.value) and exc.value.__context__ is None


@pytest.mark.parametrize("fault", ["missing", "extra", "swap", "tail", "count", "time", "period",
                                   "latency", "offline", "online", "arm", "source", "lookahead",
                                   "blank", "vocab", "nan", "mass", "truncated", "sdk"])
def test_bad_output_never_opens_truth(case, fault, monkeypatch):
    args, out, calls = case
    s = out[-1].stream
    if fault == "missing":
        out.pop()
    elif fault == "extra":
        out.append(out[-1])
    elif fault == "swap":
        out[1], out[2] = out[2], out[1]
    elif fault == "tail":
        out[-1] = replace(out[-1], discarded_samples=18)
    elif fault == "count":
        out[-1] = replace(out[-1], n_samples=N-1)
    elif fault == "time":
        s.frame_times[-1] += 1e-8
    elif fault == "period":
        s.frame_period = .02
    elif fault == "latency":
        s.latency = 0.
    elif fault == "offline":
        s.meta["decoder.causal"] = True
    elif fault == "online":
        out[2].stream.meta["decoder.causal"] = False
    elif fault == "arm":
        s.meta["kt.arm"] = "signal"
    elif fault == "source":
        s.source = "other"
    elif fault == "lookahead":
        out[0].stream.meta["decoder.lookahead_s"] = .01
    elif fault == "blank":
        s.blank_id = 1
    elif fault == "vocab":
        s.vocab.reverse()
    elif fault == "nan":
        s.log_probs[0, 1] = np.nan
    elif fault == "mass":
        s.log_probs[0] = 0.
    elif fault == "truncated":
        s.log_probs = s.log_probs[:-1]
        s.frame_times = s.frame_times[:-1]
    elif fault == "sdk":
        def reject(stream, *, level):
            assert level == "trust-ready"
            if stream is s:
                raise ValueError("private")
        monkeypatch.setattr(ks, "check", reject)
    with pytest.raises(ValueError, match="rejected") as exc:
        ks.score(*args, forbidden, expected_sha256=ks.reference_digest(args[2], IDS))
    assert calls == ["four"] and exc.value.__context__ is None


@pytest.mark.parametrize("fault", ["role", "clearance", "short", "mutation", "type", "nonfinite", "pin"])
def test_bad_input_stops_before_four(case, fault):
    args, _, calls = case
    signal, noise, held, x = args
    pin = ks.reference_digest(held, IDS)
    if fault == "role":
        held = replace(held, role="train")
    elif fault == "clearance":
        held = replace(held, cleared=False)
    elif fault == "short":
        x = x[:-1]
        held = replace(held, samples_sha256=sha256(x).hexdigest())
    elif fault == "mutation":
        x[-1, -1] = 1.
    elif fault == "type":
        x = x.astype(np.float64)
    elif fault == "nonfinite":
        x[-1, -1] = np.nan
        held = replace(held, samples_sha256=sha256(x).hexdigest())
    elif fault == "pin":
        pin = None
    with pytest.raises(ValueError):
        ks.score(signal, noise, held, x, forbidden, expected_sha256=pin)
    assert not calls


@pytest.mark.parametrize("bad", [(), (0,), (98,), (-1,), (True,), (1.,), [1], (1,) * 13, tuple(range(1, 26))])
def test_infeasible_or_invalid_even_if_pinned(case, bad, monkeypatch):
    args, _, _ = case
    monkeypatch.setattr(ks, "edit_distance", forbidden)
    with pytest.raises(ValueError):
        run(args, bad)


@pytest.mark.parametrize("fault", ["source", "ids", "clock", "reader"])
def test_wrong_reference_or_supplier_error(case, fault, monkeypatch):
    args, _, _ = case
    held = args[2]
    pin = ks.reference_digest(replace(held, origin_us=1) if fault == "clock" else held, IDS)

    def read():
        if fault == "reader":
            raise RuntimeError(held.source_sha256)
        return ("a" * 64 if fault == "source" else held.source_sha256, IDS[::-1] if fault == "ids" else IDS)

    monkeypatch.setattr(ks, "edit_distance", forbidden)
    with pytest.raises(ValueError) as exc:
        ks.score(*args, read, expected_sha256=pin)
    assert held.source_sha256 not in str(exc.value) and exc.value.__context__ is None
