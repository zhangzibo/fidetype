import json
import pytest

pytest.importorskip("cryptography")
from fidetype.ghost.io.privacy import Consent
from fidetype.ghost.io.webcam import Bridge, features, synthetic_face, MARKERS, WIDTH


class Recorder(list):
    def push_sample(self, values, timestamp):
        self.append((values, timestamp))


def test_common_clock_no_camera_files(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    consent = Consent({"gaze", "face", "ai", "behaviour"})
    streams = {key: Recorder() for key in WIDTH}
    bridge = Bridge(consent, streams, iter(range(10, 16)).__next__)
    for i, marker in enumerate(MARKERS):
        bridge.receive(json.dumps(features(synthetic_face(i), consent)))
        bridge.receive(marker)
    for name in ("gaze", "face", "blink"):
        assert [t for _, t in streams[name]] == [10, 12, 14]
    assert streams["blink"] == [([0], 10), ([1], 12), ([0], 14)]
    assert streams["marker"] == [([k], 11 + 2*i) for i, k in enumerate(MARKERS)]
    assert not list(tmp_path.iterdir())


def test_no_unrequested_signals():
    consent = Consent({"gaze"})
    assert set(features(synthetic_face(0), consent)) == {"gaze"}
    bridge = Bridge(consent, {"gaze": Recorder()}, lambda: 1)
    for value in ("key_press", "ai_action", '{"blink":[1]}'):
        with pytest.raises(PermissionError):
            bridge.receive(value)
    for value in ('{"frame":[0]}', '{"gaze":[1,NaN]}', '{"marker":["text"]}', b"bytes"):
        with pytest.raises(ValueError):
            bridge.receive(value)
    assert not bridge.streams["gaze"]

def test_lsl_recording(tmp_path):
    import importlib.util
    import subprocess
    import sys

    if not importlib.util.find_spec("pylsl"):
        pytest.skip("requires lsl extra")
    code = """
import json
from fidetype.ghost.io.webcam import Bridge, Consent, MARKERS, features, local_lsl, outlets, synthetic_face
lsl = local_lsl()
consent = Consent({"gaze","face","ai","behaviour"})
streams = outlets(lsl, consent)
inlets = {}
for name, outlet in streams.items():
    resolved = lsl.resolve_byprop("source_id", outlet.get_info().source_id(), timeout=3)
    inlet = lsl.StreamInlet(resolved[0], processing_flags=0)
    inlet.open_stream(timeout=3)
    assert outlet.wait_for_consumers(3)
    inlets[name] = inlet
b = Bridge(consent, streams, lsl.local_clock)
t = b.receive(json.dumps(features(synthetic_face(0), consent)))
for name in ("gaze", "blink", "face"):
    row, timestamp = inlets[name].pull_sample(timeout=3)
    assert row and timestamp == t
for kind in MARKERS:
    stamp = b.receive(kind)
    assert stamp >= t
    assert inlets["marker"].pull_sample(timeout=3) == ([kind], stamp)
"""
    subprocess.run([sys.executable, "-I", "-B", "-c", code], cwd=tmp_path, check=True, timeout=35)
    assert not list(tmp_path.iterdir())
