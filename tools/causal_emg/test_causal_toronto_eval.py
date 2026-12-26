"""Generated fixtures only, using the public Toronto recording split."""
from collections import Counter
from pathlib import Path
import sys

import numpy as np
import pytest
from fidetype.adapters.toronto_semg import RhdRecording

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.causal_emg import toronto_eval as t  # noqa: E402


def decoder():
    # Fixed two-channel toy readout. No fitting.
    kernel = np.zeros((48, 2))
    kernel[-16:-14] = np.eye(2)
    head = np.zeros((2, 28))
    head[0, 27] = head[1, 1] = 4
    offset = np.zeros(28)
    offset[0] = 1
    return t.model.ConvCTC(16, kernel, np.zeros(2), head, offset)


def recording():
    raw = np.zeros((16, 327), dtype=np.float32)
    # Repeated space and repeated letter separated by blanks, plus a trailing space.
    for i, channel in enumerate((0, None, 0, 1, 1, None, 1, 0)):
        if channel is not None:
            raw[channel, i * 40:(i + 1) * 40] = 2
    raw[:, 320:] = 99
    return RhdRecording(2000., [f"ch{i}" for i in range(16)], raw, np.arange(100, 427, dtype=np.int64),
                        (2, 0), 0, (1., 500.))


@pytest.fixture(scope="module")
def fixture():
    keys = t.roster()
    x = recording()
    events = {k: tuple((i * 20000, c) for i, c in enumerate(
        "a" if k.participant == keys[0].participant else "  aa ")) for k in keys}
    pins = tuple(t.Pin(k, t.recording_digest(k, x), t.events_digest(k, x.n_samples, events[k]))
                 for k in keys)
    return keys, events, pins


def test_real_replay_seals_literal_outputs_and_bootstraps_whole_people(fixture, monkeypatch):
    keys, events, pins = fixture
    sizes = Counter(k.participant for k in keys)
    assert len(keys) == len(set(keys)) == 490 and len(sizes) == 19
    seen, checked, sealed, released = [], [], [], []
    check, greedy = t.replay.check, t.ctc_greedy_decode

    def observe(key):
        seen.append(key)
        return key, recording()

    def verify(stream, level):
        assert level == "trust-ready" and stream.n_frames == 8
        checked.append(check(stream, level).passes(level))

    def decode(stream):
        hyp = greedy(stream)
        sealed.append(hyp == "  aa ")
        return hyp

    def read(key):
        assert len(sealed) == len(checked) == 490
        released.append(key)
        return key, events[key]

    monkeypatch.setattr(t.replay, "check", verify)
    monkeypatch.setattr(t, "ctc_greedy_decode", decode)
    out = t.evaluate(decoder(), pins, observe, read)
    assert tuple(seen) == tuple(released) == keys and all(checked) and all(sealed)
    bad = sizes[keys[0].participant]
    chars = 5 * (490 - bad) + bad
    ci = out.pop("participant_ci95")
    assert out == dict(input="generated", recordings=490, participants=19, frames=3920,
                       discarded_samples=3430, character_edits=4 * bad, reference_characters=chars,
                       exact_matches=490 - bad, cer=4 * bad / chars, exact_match=(490 - bad) / 490)
    # Independent resampling of participant totals, preserving unequal group sizes.
    groups = sorted(sizes)
    draws = np.random.default_rng(0).integers(0, 19, (2000, 19))
    n = np.array([sizes[g] for g in groups])[draws].sum(axis=1)
    b = bad * (draws == groups.index(keys[0].participant)).sum(axis=1)
    np.testing.assert_allclose(ci["cer"], np.percentile(4 * b / (5 * n - 4 * b), [2.5, 97.5]))
    np.testing.assert_allclose(ci["exact_match"], np.percentile((n - b) / n, [2.5, 97.5]))


def forbidden(_):
    pytest.fail("unexpected reader access")


@pytest.mark.parametrize("change", ["order", "participant", "role"])
def test_pinned_split_before_access(fixture, monkeypatch, change):
    split = t.tracks.load_split("toronto-semg")
    rows = split["entries"]
    i, j = [i for i, e in enumerate(rows) if (e["u"], e["s"]) == ("recording", "test")][:2]
    if change == "order":
        rows[i], rows[j] = rows[j], rows[i]
    elif change == "participant":
        rows[i]["g"] = "0" * 12
    else:
        rows[i]["s"] = "cal"
    split["counts"] = t.tracks.counts_of(rows)
    split["digest"] = t.tracks.entries_digest(rows)
    monkeypatch.setattr(t.tracks, "load_split", lambda _: split)
    with pytest.raises(ValueError, match="split|roster"):
        t.evaluate(decoder(), fixture[2], forbidden, forbidden)


def test_all_pins_before_callbacks(fixture):
    pins = fixture[2]
    for bad in (pins[:-1], pins[::-1], pins[:-1] + (pins[0],),
                pins[:-1] + (pins[-1]._replace(events_sha256=""),)):
        with pytest.raises(ValueError, match="pinned"):
            t.evaluate(decoder(), bad, forbidden, forbidden)


@pytest.mark.parametrize("change", ["identity", "counters", "signal", "channels", "suffix"])
def test_observed_recording_and_independent_content_binding(fixture, change):
    keys, _, pins = fixture
    x = recording()
    if change == "counters":
        x.timestamps[:] += 1
    elif change == "channels":
        x.channel_names.reverse()
    elif change in ("signal", "suffix"):
        x.amplifier_uv[0, -1 if change == "suffix" else 0] += 1
    observed = keys[1] if change == "identity" else keys[0]
    with pytest.raises(ValueError, match="unexpected recording"):
        t.evaluate(decoder(), pins, lambda _: (observed, x), forbidden)


@pytest.mark.parametrize("change", ["rejection", "clock"])
def test_last_stream_failure_withholds_every_label(fixture, monkeypatch, change):
    checks = 0

    def fail_last(stream, level):
        nonlocal checks
        checks += 1
        if checks == 490:
            if change == "clock":
                stream.frame_times += 0.01
            else:
                raise ValueError("rejected stream")

    monkeypatch.setattr(t.replay, "check", fail_last)
    with pytest.raises(ValueError, match="rejected stream|unexpected replay stream"):
        t.evaluate(decoder(), fixture[2], lambda k: (k, recording()), forbidden)


@pytest.mark.parametrize("change", ["identity", "content", "length", "suffix"])
def test_observed_reference_and_original_sample_count(fixture, change):
    keys, events, pins = fixture
    k = keys[0]
    observed = keys[1] if change == "identity" else k
    ref = events[k]
    if change == "content":
        ref = ((1, "a"),)
    elif change in ("length", "suffix"):
        if change == "suffix":
            ref = ((160000, "a"),)
        digest = t.events_digest(k, 320 if change == "length" else 327, ref)
        pins = (pins[0]._replace(events_sha256=digest), *pins[1:])
    with pytest.raises(ValueError, match="suffix" if change == "suffix" else "event source"):
        t.evaluate(decoder(), pins, lambda key: (key, recording()), lambda _: (observed, ref))
