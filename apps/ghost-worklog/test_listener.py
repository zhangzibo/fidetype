"""Generated webcam features only. The real LSL test runs in a fresh process."""

import importlib.util
import json
import math
from pathlib import Path
import subprocess
import sys
import time
from types import SimpleNamespace

import pytest

pytest.importorskip("cryptography")
sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import listener
finally:
    sys.path.pop(0)
from fidetype.ghost.io.privacy import Consent


BASE = {"synthetic", "gaze", "face"}
ALL = BASE | {"ai", "behaviour"}


class Log:
    def __init__(self, signals=ALL):
        self.consent = Consent(signals)
        self.saved = []

    def record(self, kind, stamp, frames):
        self.saved.append((kind, stamp, frames))


def info(name, session="a" * 32):
    return SimpleNamespace(
        name=lambda: "ghost-" + name,
        source_id=lambda: session + "-" + name,
        hostname=lambda: "local",
        type=lambda: "Markers" if name == "marker" else "Features",
        channel_count=lambda: listener.WIDTH[name],
        nominal_srate=lambda: 0,
        channel_format=lambda: 3 if name == "marker" else 1,
    )


class Inlet:
    def __init__(self, fail):
        self.queue = []
        self.closed = False
        self.fail = fail

    def open_stream(self, timeout):
        assert 0 <= timeout <= 0.2
        if self.fail:
            raise TimeoutError

    def pull_chunk(self, timeout, max_samples):
        assert timeout == 0 and 0 < max_samples <= 200
        batch, self.queue = self.queue[:max_samples], self.queue[max_samples:]
        return [row for _, row in batch], [stamp for stamp, _ in batch]

    def close_stream(self):
        self.closed = True


class Local:
    cf_string = 3
    cf_float32 = 1
    now = 10.0
    fail = None
    imports = 0

    def __init__(self):
        self.infos = [info(name) for name in listener.WIDTH]
        self.inputs = {}

    def resolve_bypred(self, query, minimum, timeout):
        assert minimum == 5 and timeout <= 0.8
        return self.infos

    def StreamInlet(self, source, max_buflen, recover, processing_flags):
        assert not recover and processing_flags == 0 and max_buflen == 2
        name = source.name()[6:]
        self.inputs[name] = inlet = Inlet(name == self.fail)
        return inlet

    def local_clock(self):
        return self.now

    def send(self, name, stamp, *row):
        self.inputs[name].queue.append((stamp, list(row)))

    def frame(self, stamp, offset=0.0, width=0.4):
        self.send("gaze", stamp, 0.1, 0.2)
        self.send("blink", stamp + offset, 1.0)
        self.send("face", stamp, 0.3, 0.5, width)


@pytest.fixture
def local(monkeypatch):
    lsl = Local()

    def load():
        lsl.imports += 1
        return lsl

    listener._local_lsl.cache_clear()
    monkeypatch.setattr(listener, "local_lsl", load)
    yield lsl
    listener._local_lsl.cache_clear()


@pytest.mark.parametrize("signals", [BASE, ALL - {"face"}, ALL - {"gaze"}, ALL - {"synthetic"}])
def test_requires_consent_before_loading_lsl(local, signals):
    with pytest.raises(PermissionError):
        listener.Listener(Log(signals)).start()
    assert local.imports == 0
    assert not local.inputs


@pytest.mark.parametrize("problem", ["missing", "duplicate", "mixed", "host", "suffix", "width", "format"])
def test_requires_one_complete_session(local, problem):
    if problem == "missing":
        local.infos.pop()
    elif problem == "duplicate":
        local.infos.append(info("gaze", "b" * 32))
    elif problem == "mixed":
        local.infos[0] = info("gaze", "b" * 32)
    elif problem == "host":
        local.infos[1].hostname = lambda: "other"
    elif problem == "suffix":
        local.infos[0].source_id = local.infos[1].source_id
    elif problem == "width":
        local.infos[0].channel_count = lambda: 7
    else:
        local.infos[0].channel_format = lambda: 3
    with pytest.raises(RuntimeError):
        listener.Listener(Log()).start()
    assert not local.inputs


def test_failed_open_and_reconnect(local):
    log = Log()
    client = listener.Listener(log)
    local.fail = "face"
    with pytest.raises(TimeoutError):
        client.start()
    assert local.inputs and all(i.closed for i in local.inputs.values())
    local.fail = None
    client.start()
    local.send("marker", 10, "ai_action")
    assert client.poll() == ""
    old = list(local.inputs.values())
    client.stop()
    assert all(i.closed for i in old)
    client.start()
    assert local.imports == 1
    for j in range(8):
        local.frame(10 + j / 10)
    local.now = 11
    assert client.poll() == "" and not log.saved
    client.stop()
    client.stop()
    assert client.poll() == "" and all(i.closed for i in local.inputs.values())


@pytest.mark.parametrize("signal,expected", [("ai", "ai_action"), ("behaviour", "screen_change")])
def test_exact_join_half_open_window_and_marker_allowlist(local, signal, expected):
    log = Log(BASE | {signal})
    client = listener.Listener(log)
    client.start()
    for kind in ("key_press", "other text", "ai_action", "screen_change", expected):
        local.send("marker", 10.0, kind)
    local.send("marker", 10.0, expected, "extra")
    local.frame(9.99)
    local.frame(10.1, offset=0.00001)
    local.frame(10.3, width=math.nan)
    local.frame(10.2)
    local.frame(10.0)
    local.now = 10.4
    assert client.poll() == ""
    for stamp in (10.7, 10.4, 10.6, 10.6):
        local.frame(stamp)
    local.now = 10.799
    assert client.poll() == ""
    local.frame(10.8)
    local.now = 10.8
    assert client.poll()
    assert log.saved == [(expected, 10.0, [
        (t, [0.1, 0.2, 1.0, 0.3, 0.5, 0.4]) for t in (10.0, 10.2, 10.4, 10.6, 10.7)
    ])]
    local.send("marker", 10.0, expected)
    assert client.poll() == "" and len(log.saved) == 1
    client.stop()


def test_coverage_and_expiry(local):
    log = Log()
    client = listener.Listener(log)
    client.start()
    local.now = 11.0
    for stamp in (10.0, 5.0, math.inf, math.nan, 999.0):
        local.send("marker", stamp, "ai_action")
    for t in (10.0, 10.1, 10.2, 10.6, 10.7):
        local.frame(t)
    assert client.poll() == "" and not log.saved
    local.now = 14.0
    assert client.poll() == "" and not client._parts and not client._markers
    client.stop()


def test_overlapping_windows_and_bounded_writes(local):
    log = Log()
    client = listener.Listener(log)
    client.start()
    local.now = 11
    markers = [(10 + i / 100, "screen_change" if i % 2 else "ai_action") for i in range(10)]
    for stamp, kind in reversed(markers):
        local.send("marker", stamp, kind)
    for j in range(10):
        local.frame(10 + j / 10)
    assert client.poll() and len(log.saved) == 8
    local.now += 0.25
    assert client.poll() and len(log.saved) == 10
    assert [(stamp, kind) for kind, stamp, frames in log.saved] == markers
    for _, stamp, frames in log.saved:
        assert all(stamp <= t < stamp + 0.8 for t, _ in frames)
    assert not client.poll()
    client.stop()


def test_lost_stream_clears_pending_window(local):
    def lost(**kwargs):
        raise ConnectionError

    client = listener.Listener(Log())
    client.start()
    local.send("marker", 10, "ai_action")
    local.frame(10)
    assert not client.poll()
    local.inputs["blink"].pull_chunk = lost
    with pytest.raises(ConnectionError):
        client.poll()
    assert all(i.closed for i in local.inputs.values())
    assert not client._parts and not client._markers


def test_revocation_while_pending(local):
    log = Log()
    client = listener.Listener(log)
    client.start()
    local.send("marker", 10, "screen_change")
    assert client.poll() == ""
    log.consent = Consent(BASE | {"ai"})
    local.now = 11
    for j in range(8):
        local.frame(10 + j / 10)
    assert client.poll() == "" and not log.saved
    log.consent = Consent()
    with pytest.raises(PermissionError):
        client.poll()
    assert all(i.closed for i in local.inputs.values())


@pytest.mark.skipif(importlib.util.find_spec("pylsl") is None, reason="requires pylsl")
def test_generated_local_bridge():
    subprocess.run([sys.executable, "-I", "-B", str(Path(__file__).resolve())], check=True, timeout=12)


def _generated_loopback():
    from fidetype.ghost.io.webcam import Bridge, features, outlets, synthetic_face

    lsl = listener._local_lsl()
    log = Log()
    streams = outlets(lsl, log.consent)
    # Scope real discovery to this process's outlets even if another bridge is running.
    generated = {out.get_info().uid() for out in streams.values()}
    ids = " or ".join(f"uid='{uid}'" for uid in generated)
    resolve = lsl.resolve_bypred

    def generated_only(query, **kwargs):
        matches = resolve(f"({query}) and ({ids})", **kwargs)
        assert all(info.uid() in generated for info in matches)
        return matches

    lsl.resolve_bypred = generated_only
    client = listener.Listener(log)
    try:
        client.start()
        assert all(out.wait_for_consumers(1) for out in streams.values())
        bridge = Bridge(log.consent, streams, lsl.local_clock)
        # Consumer registration can precede delivery on a new connection.
        # Establish flow with an ignored marker and a pre-window feature row.
        deadline = time.monotonic() + 1
        while not all(inlet.samples_available() for inlet in client._inlets.values()):
            assert time.monotonic() < deadline
            bridge.receive("key_press")
            bridge.receive(json.dumps(features(synthetic_face(0), log.consent)))
            time.sleep(0.025)
        assert not client.poll()
        stamp = bridge.receive("ai_action")
        bridge.receive("key_press")
        stamps = []
        for i in range(8):
            time.sleep(max(0, stamp + i / 10 - lsl.local_clock()))
            stamps.append(bridge.receive(json.dumps(features(synthetic_face(i), log.consent))))
            if i in (2, 5):
                assert not client.poll()
        time.sleep(max(0, stamp + 0.9 - lsl.local_clock()))
        assert client.poll()
        assert len(log.saved) == 1
        kind, t, frames = log.saved[0]
        assert (kind, t) == ("ai_action", stamp)
        assert [when for when, row in frames] == stamps
        assert all(len(row) == 6 for when, row in frames)
        assert not client.poll()
    finally:
        client.stop()


if __name__ == "__main__":
    _generated_loopback()
