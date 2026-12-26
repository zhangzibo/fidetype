"""Generated day-one fit, using only public split metadata and toy arrays."""
from pathlib import Path
import sys
import weakref

import numpy as np
import pytest
from fidetype.adapters.toronto_semg import RhdRecording

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.causal_emg import toronto_eval as ev, toronto_fit as t  # noqa: E402

EVENTS = ((0, " "), (20000, "a"), (79999, "a"))


def recording():
    x = np.full((16, 167), -2, dtype=np.float32)
    x[:, 160:] = 100
    return RhdRecording(2000., [f"ch{i}" for i in range(16)], x, np.arange(167, dtype=np.int64),
                        (2, 0), 0, (1., 500.))


def pinned(entries):
    return t.Pins(entries, t.pins_digest(entries))


@pytest.fixture(scope="module")
def pins():
    x = recording()
    return pinned(tuple(ev.Pin(k, ev.recording_digest(k, x), ev.events_digest(k, x.n_samples, EVENTS))
                        for k in t.roster()))


def forbidden(*args, **kwargs):
    pytest.fail("unexpected access or fit")


def test_real_generated_one_step_and_buffer_reuse(pins, monkeypatch):
    keys = t.roster()
    assert len(set(keys)) == 985 and len({k.participant for k in keys}) == 19
    raw = recording()
    seen, released = [], []
    real_fit = t.model.fit

    def read(key):
        assert len(seen) == len(released)
        seen.append(key)
        raw.amplifier_uv[:, :160] = -2
        raw.amplifier_uv[:, 160:] = 100
        return key, raw

    def events(key):
        assert key == seen[-1]
        released.append(key)
        raw.amplifier_uv.fill(0)
        return key, EVENTS

    def checked(examples, **kwargs):
        assert tuple(seen) == tuple(released) == keys and len(examples) == 985
        assert kwargs == dict(channels=16, classes=28, steps=1, seed=7)
        for x, y in examples:
            assert x.flags.owndata and not x.flags.writeable
            assert x.shape == (4, 16) and np.all(x == 2) and y == (27, 1, 1)
        return real_fit(examples, **kwargs)

    monkeypatch.setattr(t.model, "fit", checked)
    decoder, totals = t.fit(pins, read, events, steps=1, seed=7)
    assert isinstance(decoder, t.model.ConvCTC) and np.isfinite(decoder.head).all()
    assert totals == {"recordings": 985, "frames": 3940, "discarded_samples": 6895}


def test_split_order_checked_even_when_sdk_digest_passes(pins, monkeypatch):
    split = t.tracks.load_split("toronto-semg")
    rows = split["entries"]
    i, j = [i for i, e in enumerate(rows) if (e["u"], e["s"]) == ("recording", "train")][:2]
    rows[i], rows[j] = rows[j], rows[i]
    assert not t.tracks.check_split(split)
    monkeypatch.setattr(t.tracks, "load_split", lambda _: split)
    with pytest.raises(ValueError, match="order"):
        t.fit(pins, forbidden, forbidden, steps=1, seed=0)


def test_all_keys_and_hashes_before_readers(pins):
    entries = pins.entries
    last = entries[-1]
    rows = t.tracks.load_split("toronto-semg")["entries"]
    for role in ("cal", "test"):
        row = next(e for e in rows if e["u"] == "recording" and e["s"] == role)
        foreign = ev.Key(row["h"], row["g"], row["fp"])
        with pytest.raises(ValueError, match="pins"):
            t.fit(pinned((*entries[:-1], last._replace(key=foreign))), forbidden, forbidden, steps=1, seed=0)
    for bad in (entries[:-1], entries + (last,), entries[::-1], entries[:-1] + (entries[0],),
                entries[:-1] + (last._replace(recording_sha256=""),)):
        with pytest.raises(ValueError, match="pins"):
            t.fit(pinned(bad), forbidden, forbidden, steps=1, seed=0)
    for field in ("recording_sha256", "events_sha256"):
        altered = last._replace(**{field: "a" * 64})
        with pytest.raises(ValueError, match="pins"):
            t.fit(pins._replace(entries=(*entries[:-1], altered)), forbidden, forbidden, steps=1, seed=0)


@pytest.mark.parametrize("steps,seed", [(0, 1), (True, 1), (1, -1), (1, 0.5)])
def test_bad_fit_settings_before_access(pins, steps, seed):
    with pytest.raises(ValueError):
        t.fit(pins, forbidden, forbidden, steps=steps, seed=seed)


@pytest.mark.parametrize("wrong_key", [True, False])
def test_observed_recording_before_labels(pins, wrong_key):
    raw = recording()
    if not wrong_key:
        raw.amplifier_uv[0, -1] = 0
    key = pins.entries[int(wrong_key)].key
    with pytest.raises(ValueError, match="recording"):
        t.fit(pins, lambda _: (key, raw), forbidden, steps=1, seed=0)


@pytest.mark.parametrize("fault", ["key", "digest", "suffix", "alignment"])
def test_last_target_failure_prevents_fit_and_raw_retention(pins, fault, monkeypatch):
    monkeypatch.setattr(t.model, "fit", forbidden)
    last = pins.entries[-1]
    bad = {"suffix": ((80000, " "),), "alignment": ((0, "a"), (1, "a"), (2, "a"))}
    if fault in bad:
        digest = ev.events_digest(last.key, 167, bad[fault])
        pins = pinned((*pins.entries[:-1], last._replace(events_sha256=digest)))
    buffers = []

    def read(key):
        raw = recording()
        buffers.append(weakref.ref(raw.amplifier_uv))
        return key, raw

    def events(key):
        assert buffers[-1]() is None
        if key != last.key:
            return key, EVENTS
        if fault == "key":
            return pins.entries[0].key, EVENTS
        return key, bad.get(fault, ((0, "b"),))

    with pytest.raises(ValueError, match="event source|suffix|impossible"):
        t.fit(pins, read, events, steps=1, seed=0)
    assert len(buffers) == 985
