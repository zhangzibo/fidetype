"""Generated arrays and decoder doubles with the public SDK split metadata only."""
from pathlib import Path
import sys

import numpy as np
import pytest
from fidetype.benchmark.timing_only import noise_samples
from fidetype.conformance import check

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.causal_emg import model, replay, toronto, toronto_controls as c  # noqa: E402
from tools.causal_emg import toronto_eval as ev, toronto_fit, toronto_stream as ts  # noqa: E402
from tools.causal_emg.test_toronto_stream import recording  # noqa: E402


def decoder(seed):
    rng = np.random.default_rng(seed)
    return model.ConvCTC(16, rng.normal(size=(48, 32)), np.zeros(32),
                         rng.normal(size=(32, 28)), np.zeros(28))


def inputs(ordinal=985, n=327):
    rec = recording(n)
    key = ev.roster()[ordinal - 985]
    args = dict(signal=decoder(1), clock=decoder(2), key=key, ordinal=ordinal,
                read_recording=lambda k: (k, rec), expected_sha256=ev.recording_digest(key, rec))
    return rec, args


def forbidden(*args, **kwargs):
    pytest.fail("unexpected access")


@pytest.mark.parametrize("ordinal,n", [(985, 40), (1037, 327), (1474, 439)])
def test_packet_and_offline_parity(ordinal, n, monkeypatch):
    rec, args = inputs(ordinal, n)
    original = rec.amplifier_uv.copy()
    monkeypatch.setattr(toronto, "labels", forbidden)
    monkeypatch.setattr(ev, "events_digest", forbidden)
    calls, pushes = [], []
    push = ts.StreamingDecoder.push

    def observe(self, samples, *, start_sample, emit):
        pushes.append((start_sample, len(samples)))
        push(self, samples, start_sample=start_sample, emit=emit)

    monkeypatch.setattr(ts.StreamingDecoder, "push", observe)
    args["read_recording"] = lambda k: (calls.append(k) or k, rec)
    outputs = c.four(**args)
    assert len(calls) == 1 and calls[0] == args["key"]
    assert type(outputs) is tuple and len(outputs) == 4
    assert c.ARMS == ("signal", "clock", "shuffled", "zero")
    end = n - n % 40
    assert pushes == [(i, min(end-i, 37)) for i in range(0, end, 37)] * 4
    x = original[:, :end].T.copy()
    noise = noise_samples(ordinal, 0, n, 16, seed=0)[:end]
    index = np.random.default_rng([1, ordinal]).permutation(n // 40)
    shuffled = np.concatenate([x[40*i:40*i+40] for i in index])
    for arm, out, data in zip(c.ARMS, outputs, (x, noise, shuffled, x*0), strict=True):
        assert type(out) is ts.Result and (out.n_samples, out.discarded_samples) == (n, n % 40)
        ref = replay.replay(args["clock" if arm == "clock" else "signal"], data,
                            source="toronto-semg", sample_rate_hz=2000)
        stream = out.stream
        assert check(stream).passes("trust-ready")
        assert stream.source == "generated-toronto-semg" and stream.meta["toronto.arm"] == arm
        assert stream.meta["decoder.causal"] is (arm != "shuffled")
        if arm == "shuffled":
            assert stream.latency is None and "decoder.lookahead_s" not in stream.meta
        else:
            assert stream.latency == stream.meta["decoder.lookahead_s"] == 0
        np.testing.assert_array_equal(stream.frame_times, np.arange(40, end+1, 40)/2000)
        np.testing.assert_allclose(stream.log_probs, ref.log_probs, rtol=0, atol=1e-6)
    np.testing.assert_array_equal(rec.amplifier_uv, original)


def test_full_noise_clock_and_frozen_models(monkeypatch):
    rec, args = inputs()
    expected = c.four(**args)
    calls = []

    def noise(*a, seed):
        calls.append((a, seed))
        return noise_samples(*a, seed=seed)

    def read(k):
        for name in ("signal", "clock"):
            args[name].head.fill(0)
        return k, rec

    monkeypatch.setattr(c, "noise_samples", noise)
    actual = c.four(**(args | dict(read_recording=read)))
    assert calls == [((985, 0, 327, 16), 0)]
    for before, after in zip(expected, actual, strict=True):
        np.testing.assert_array_equal(before.stream.log_probs, after.stream.log_probs)


@pytest.mark.parametrize("ordinal", [0, 984])
def test_train_clock(ordinal):
    key = toronto_fit.roster()[ordinal]
    noise = c.training_clock(key, ordinal=ordinal, n_samples=4097)
    np.testing.assert_array_equal(noise, noise_samples(ordinal, 0, 4097, 16, seed=0), strict=True)
    for bad, n in [(True, 80), (-1, 80), (985, 80), (1, 80), (ordinal, 39), (ordinal, 80.)]:
        with pytest.raises(ValueError):
            c.training_clock(key, ordinal=bad, n_samples=n)


@pytest.mark.parametrize("fault", ["low", "high", "float", "order", "pin", "same", "alias", "nan", "width", "profile"])
def test_before_reader(fault):
    _, args = inputs()
    args["read_recording"] = forbidden
    clock = args["clock"]
    if fault in ("low", "high", "float", "order"):
        args["ordinal"] = dict(low=984, high=1475, float=985., order=986)[fault]
    elif fault == "pin":
        args["expected_sha256"] = ""
    elif fault == "same":
        args["clock"] = args["signal"]
    elif fault == "alias":
        clock.head = args["signal"].head.view()
    elif fault == "nan":
        clock.kernel[0, 0] = np.nan
    elif fault == "width":
        clock.bias = clock.bias[:-1]
    else:
        clock.channels = 32
    with pytest.raises(ValueError):
        c.four(**args)


@pytest.mark.parametrize("fault", ["key", "suffix", "pin", "counter", "channels", "rate", "nan"])
def test_before_inference(fault, monkeypatch):
    rec, args = inputs()
    monkeypatch.setattr(ts, "_pack", forbidden)
    if fault == "key":
        args["read_recording"] = lambda k: (ev.roster()[1], rec)
    elif fault == "suffix":
        rec.amplifier_uv[:, -1] += 1
    elif fault == "pin":
        args["expected_sha256"] = "a"*64
    else:
        if fault == "counter":
            rec.timestamps[-1] += 1
        elif fault == "channels":
            rec.amplifier_uv = rec.amplifier_uv[:-1]
        elif fault == "rate":
            rec.sample_rate = 1000
        else:
            rec.amplifier_uv[0, -1] = np.nan
        args["expected_sha256"] = ev.recording_digest(args["key"], rec)
    with pytest.raises(ValueError):
        c.four(**args)


@pytest.mark.parametrize("fault", ["reader", "times", "scores", "meta", "greedy", "sdk"])
def test_fail_closed(fault, monkeypatch):
    _, args = inputs()
    original = replay.replay
    seen = []

    def fail(*a, **kw):
        raise RuntimeError("sensitive marker")

    def offline(*a, **kw):
        out = original(*a, **kw)
        seen.append(1)
        if len(seen) == 4:
            if fault == "times":
                out.frame_times[-1] += .001
            if fault == "scores":
                out.log_probs[0, 0] += .001
            if fault == "meta":
                out.meta["decoder.causal"] = False
        return out

    monkeypatch.setattr(replay, "replay", offline)
    if fault == "reader":
        args["read_recording"] = fail
    elif fault == "greedy":
        monkeypatch.setattr(c, "ctc_greedy_decode", lambda s: object())
    elif fault == "sdk":
        monkeypatch.setattr(c, "check", fail)
    with pytest.raises(ValueError) as err:
        c.four(**args)
    assert str(err.value) == "generated Toronto controls rejected"
    assert err.value.__cause__ is err.value.__context__ is None
