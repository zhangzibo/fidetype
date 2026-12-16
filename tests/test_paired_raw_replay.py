"""Generated raw EMG only, including the packaged CPU runtime."""

import hashlib
import importlib.util
import io
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest


path = Path(__file__).resolve().parents[1] / "tools/benchmark/paired_raw_replay.py"
spec = importlib.util.spec_from_file_location("paired_raw_replay", path)
raw = importlib.util.module_from_spec(spec)
spec.loader.exec_module(raw)


def test_packaged_raw_replay(monkeypatch):
    from fidetype.pretrained import CrtCtcDecoder

    original = CrtCtcDecoder.decode_array
    seen = []

    def observe(self, x, **kwargs):
        assert x.shape == (320, 32) and not x.flags.writeable
        seen.append(x.tobytes())
        return original(self, x, **kwargs)

    monkeypatch.setattr(CrtCtcDecoder, "decode_array", observe)
    report = raw.measure(batches=3, per_batch=4, draws=40)
    assert len(seen) == 64 + 24 + 2 + 24
    assert len(set(seen[:-24])) == 89
    assert set(seen[:-24]).isdisjoint(seen[-24:])
    assert seen[-24::2] == seen[-23::2] and len(set(seen[-24:])) == 12
    assert report["trials_per_arm"] == 12
    assert report["typed_per_arm"] == {"unguarded": 12, "guarded": 0}
    assert "generated" in report["source"]
    assert len(report["metrics"]) == 8
    for arm in ("guarded", "unguarded"):
        assert 0 < report["metrics"][arm+"_p50_ms"]["value"] <= report["metrics"][arm+"_p95_ms"]["value"]
    json.dumps(report, allow_nan=False)


def test_paired_intervals_keep_batches_and_signed_differences():
    times = np.array([[[[10, 2], [11, 1]], [[20, 2], [21, 1]]],
                      [[[30, 2], [31, 1]], [[40, 2], [41, 1]]]], dtype=float)
    times = times.reshape(4, 2, 2)
    sessions = np.array([1, 1, 2, 2])
    metrics = raw._intervals(times, sessions, 200)
    assert metrics["unguarded_p50_ms"] == {"value": 25, "ci": [15, 35]}
    for q in (50, 95):
        assert metrics[f"paired_total_delta_p{q}_ms"] == {"value": 1, "ci": [1, 1]}
        assert metrics[f"paired_policy_and_sink_delta_p{q}_ms"] == {"value": -1, "ci": [-1, -1]}
    times[0, 1, 0] = 50
    assert metrics["guarded_p95_ms"]["value"] == pytest.approx(39.5)
    assert raw._intervals(times, sessions, 200)["paired_total_delta_p95_ms"]["value"] == pytest.approx(34.15)
    with pytest.raises(ValueError, match="two sessions"):
        raw._intervals(times[:1], sessions[:1], 10)


def test_unequal_interleaved_sessions_are_resampled_whole():
    times = np.zeros((4, 2, 2))
    times[:, 0, 0] = [1, 100, 2, 3]
    times[:, 1, 0] = times[:, 0, 0] + 5
    metrics = raw._intervals(times, np.array([90, 12, 90, 90]), 200)
    assert metrics["unguarded_p50_ms"] == {"value": 2.5, "ci": [2, 100]}
    # Two copies of the longer session produce [1, 1, 2, 2, 3, 3].
    assert metrics["unguarded_p95_ms"]["ci"] == pytest.approx([3, 100])
    assert metrics["paired_total_delta_p95_ms"] == {"value": 5, "ci": [5, 5]}


def test_timing_boundaries_order_and_mismatched_candidates(monkeypatch):
    clock = [0]
    order = []
    original = raw.paired.OsTextExporter.deliver

    def sink(self, items):
        order.append(items[0][1]["action"])
        clock[0] += 2
        original(self, items)

    def decode(x):
        clock[0] += 7
        return [{"text": "a", "score": 1.0}]

    def decide(candidates):
        clock[0] += 3
        return SimpleNamespace(event={"type": "trust_decision", "action": "ABSTAIN"}, choices=[])

    monkeypatch.setattr(raw.paired, "time", SimpleNamespace(perf_counter_ns=lambda: clock[0] * 10**6))
    monkeypatch.setattr(raw.paired.OsTextExporter, "deliver", sink)
    guard = SimpleNamespace(decide=decide)
    windows = raw._windows(3, 2)
    times, typed = raw._collect(windows, decode, guard)
    assert order == ["COMMIT", "ABSTAIN", "COMMIT", "ABSTAIN", "ABSTAIN", "COMMIT"]
    assert typed == {"unguarded": 2, "guarded": 0}
    np.testing.assert_array_equal(times, [[[9, 2], [12, 5]]] * 2)
    with pytest.raises(ValueError, match="mismatched"):
        raw._collect(windows, lambda x: [{"text": str(clock[0]), "score": 1.0}], guard)


def _digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture
def local_files(tmp_path, monkeypatch):
    # A generated registry confined to this test. Exercise the real local loader.
    from fidetype.pretrained import manifest

    package = raw.pretrained.make_toy_manifest(tmp_path, runtime="crt-ctc", name=raw.MODEL)
    spec = json.loads(package.read_text())
    spec["task"] = "generated test release"
    spec["licence"]["data.research_only"] = True
    package.write_text(json.dumps(spec), encoding="utf-8")
    monkeypatch.setattr(manifest, "manifest_dir", lambda: tmp_path)
    weights = tmp_path / spec["files"][0]["name"]
    model = raw.pretrained.load(raw.MODEL, weights=weights, accept_research_only=True)
    decode = raw._decoder(model)
    guard = raw.trust.calibrate([decode(x) for x in raw._windows(1, 64)], ["generated"] * 64,
                                null_inputs=[decode(x) for x in raw._windows(2, 24)], null_trials=24,
                                decoder_name=raw.MODEL, decoder_version="1", modality="emg")
    profile = raw.paired.UserProfile.new("private-fixture", guard, calibration={
        "weights_sha256": _digest(weights), "readout": raw.READOUT})
    profile_file = profile.save(tmp_path / "private-profile.json")
    inputs = tmp_path / "private-input.npz"
    np.savez_compressed(inputs, windows=raw._windows(9, 5)[:, :160],
                        session_ids=np.array([987654321, 5, 6, 5, 5], dtype=np.int64))
    return dict(weights=weights, inputs=inputs, input_sha256=_digest(inputs), profile=profile_file,
                profile_sha256=_digest(profile_file), accept_research_only=True)


def test_offline_command_aggregate_only(local_files, monkeypatch, capsys):
    args = ["offline", "--accept-research-only"]
    for key, value in local_files.items():
        if value is not True:
            args.extend(["--" + key.replace("_", "-"), str(value)])
    monkeypatch.setattr(raw, "toy_model", lambda *a, **k: pytest.fail("toy fallback"))
    monkeypatch.setattr(raw.trust, "calibrate", lambda *a, **k: pytest.fail("refit"))
    original = raw.pretrained.load

    def checked(name, **kwargs):
        assert name == raw.MODEL and kwargs["verify"] is True and kwargs["download"] is False
        assert kwargs["weights"] == local_files["weights"] and kwargs["accept_research_only"] is True
        return original(name, **kwargs)

    monkeypatch.setattr(raw.pretrained, "load", checked)
    raw.main(args)
    output = capsys.readouterr().out
    report = json.loads(output)
    assert report["trials_per_arm"] == 5 and report["ci"]["sessions"] == 3
    assert report["window"]["samples"] == 160 and report["research_only"] is True
    assert report["weights_sha256"] == _digest(local_files["weights"])
    assert report["profile_sha256"] == local_files["profile_sha256"]
    assert report["input_sha256"] == local_files["input_sha256"]
    assert len(report["metrics"]) == 8
    assert all(s not in output for s in ("private-", "987654321", "session_ids", "user_hash", "candidates"))
    with pytest.raises(SystemExit, match="2"):
        raw.main(args[0:1] + args[2:])
    capsys.readouterr()
    with pytest.raises(SystemExit, match="2"):
        raw.main(args[:-1] + ["0" * 64])
    failure = capsys.readouterr()
    assert not failure.out and "private-" not in failure.err


def test_offline_pins_licence_and_guard(local_files):
    for flag in (False, "true", 1):
        with pytest.raises(ValueError, match="licence"):
            raw.offline(**dict(local_files, accept_research_only=flag))
    for key in ("profile_sha256", "input_sha256"):
        with pytest.raises(ValueError, match="SHA-256"):
            raw.offline(**dict(local_files, **{key: "0" * 64}))
    profile = local_files["profile"]
    saved = profile.read_bytes()
    for field in ("name", "version", "modality", "weights_sha256", "readout", "policy_class", "use_guard"):
        doc = json.loads(saved)
        if field in ("policy_class", "use_guard"):
            config = doc["guard"]["config"]
            config.pop("config_id", None)
            config[field] = "always_commit" if field == "policy_class" else False
        elif field in ("weights_sha256", "readout"):
            doc["calibration"][field] = "incorrect"
        else:
            doc["guard"]["input"]["decoder"][field] = "incorrect"
        profile.write_text(json.dumps(doc), encoding="utf-8")
        with pytest.raises(ValueError):
            raw.offline(**dict(local_files, profile_sha256=_digest(profile)), draws=2)
    profile.write_bytes(saved)
    weights = local_files["weights"]
    payload = weights.read_bytes()
    weights.write_bytes(payload[:-1] + bytes([payload[-1] ^ 1]))
    with pytest.raises(raw.pretrained.WeightsMismatch):
        raw.offline(**local_files, draws=2)


def test_offline_rejects_tutorial_even_with_matching_pins(local_files):
    path = local_files["weights"].parent / (raw.MODEL + ".json")
    spec = json.loads(path.read_bytes())
    spec["task"] = "tutorial"
    path.write_text(json.dumps(spec), encoding="utf-8")
    with pytest.raises(ValueError, match="registered research release"):
        raw.offline(**local_files, draws=2)


def test_text_free_window_contract():
    good = raw._windows(3, 2)
    ids = np.array([0, 1], dtype=np.int64)
    for change in ({"text": ["x"]}, {"windows": good[:, :83]}, {"windows": good[:, :, :31]},
                   {"windows": good.astype(float)}, {"windows": good * np.nan},
                   {"session_ids": ids[:1]}, {"session_ids": ids * 0}, {"session_ids": -ids},
                   {"session_ids": ids.astype(str)}, {"session_ids": ids.astype(object)}):
        archive = io.BytesIO()
        np.savez(archive, **dict({"windows": good, "session_ids": ids}, **change))
        with pytest.raises(ValueError):
            raw._read_windows(archive.getvalue())
