"""Generated signals only. Exercise the real local application exporter."""
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest


spec = importlib.util.spec_from_file_location("paired_t12", Path(__file__).with_name("paired_t12.py"))
bench = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bench)


class Model:
    def __init__(self, action="commit", top="generated"):
        self.action = action
        self.top = top
        self.clock = 0
        self.inputs = []
        self.reads = 0
        self.manifest = SimpleNamespace(
            input={"bin_s": .02, "normalisation": {"window_trials": 20, "clip_abs_z": 10.}},
            architecture={"sessions": [f"day-{i:02}" for i in range(24)]},
        )

    def text_decoder(self):
        def readout(scores):
            assert scores == "calibrated"
            self.clock += 20
            self.reads += 1
            return [{"text": self.top}] if self.top else []
        return readout

    def guard(self, decode_fn, audit_text):
        assert audit_text is False
        return decode_fn

    def decode_array(self, x, session):
        self.clock += 10
        self.inputs.append((x.copy(), session))
        return "uncalibrated"

    def decide(self, stream, *, guard):
        assert stream == "uncalibrated"
        self.clock += 3
        candidates = guard("calibrated")
        self.clock += 7
        action = {"commit": "COMMIT", "offer": "OFFER", "withhold": "ABSTAIN"}[self.action]
        shown = [row["text"] for row in candidates]
        event = {"type": "trust_decision", "is_final": True, "action": action, "shown": shown}
        return SimpleNamespace(event=event, action=self.action, complete=self.action == "commit",
                               text=self.top if self.action == "commit" else None)


def item(day="generated-session"):
    return SimpleNamespace(session=day, x=np.ones((50, 3), dtype=np.float32), truth="GENERATED!")


@pytest.mark.parametrize("action", ["commit", "offer", "withhold"])
def test_shared_timing_includes_delivery_or_hold(monkeypatch, action):
    model = Model(action)
    delivered = []

    class Exporter(bench.OsTextExporter):
        def deliver(self, items):
            super().deliver(items)
            delivered.append(self.counts["typed"])
            model.clock += 5 if self.typed else 2

    monkeypatch.setattr(bench, "OsTextExporter", Exporter)
    replay = bench.Replay(model, None, clock_ns=lambda: model.clock * 1_000_000)
    pair = replay.decide(item())
    assert len(model.inputs) == model.reads == 1
    assert delivered == [int(action == "commit"), 1]
    assert (pair.decode_ms, pair.frame_prep_ms, pair.readout_ms) == (10, 3, 20)
    assert pair.unguarded == bench.Decision("commit", True, False, 38., 33.)
    assert pair.guarded == bench.Decision(action, action == "commit", False,
                                         45. if action == "commit" else 42.,
                                         40. if action == "commit" else None)
    assert pair.overhead_ms == (7. if action == "commit" else 4.)
    assert "generated" not in repr(pair)


def test_zero_control_precedes_decoder_and_keeps_session_and_length():
    model = Model(top="different")
    replay = bench.Replay(model, None)
    trial = item()
    real = replay.decide(trial)
    null = replay.decide(trial, zero=True)
    assert real.unguarded.wrong and real.guarded.wrong
    assert null.guarded.wrong is null.unguarded.wrong is None
    assert null.seconds == real.seconds == 1.
    assert [day for _, day in model.inputs] == [trial.session] * 2
    np.testing.assert_array_equal(model.inputs[0][0], np.ones_like(trial.x))
    np.testing.assert_array_equal(model.inputs[1][0], np.zeros_like(trial.x))
    assert model.inputs[1][0].dtype == trial.x.dtype
    assert model.reads == 2


def test_no_candidates_and_missed_callback(monkeypatch):
    pair = bench.Replay(Model("withhold", ""), None).decide(item())
    assert not pair.unguarded.committed and not pair.guarded.committed
    assert pair.unguarded.typed_ms is pair.guarded.typed_ms is None
    monkeypatch.setattr(bench.OsTextExporter, "deliver", lambda *_: None)
    with pytest.raises(ValueError, match="application delivery"):
        bench.Replay(Model(), None).decide(item())


def test_split_and_smoke_use_same_reader(tmp_path, monkeypatch):
    from fidetype.pretrained import readers

    seen = []

    def read(path, window, clip):
        assert (window, clip) == (20, 10.)
        assert path.parent == tmp_path / "raw/b2t24/extracted/competitionData/test"
        seen.append(path.stem)
        return [item(path.stem) for _ in range(40)]

    monkeypatch.setattr(readers, "read_b2t24_session", read)
    model = Model()
    replay = bench.Replay(model, tmp_path)
    assert [len(group) for group in replay.sessions()] == [40] * 10
    assert seen == model.manifest.architecture["sessions"][-10:]
    assert [len(group) for group in bench.collect(replay, smoke=True)] == [2, 2]
    assert seen[-2:] == seen[:2]
    assert len(model.inputs) == model.reads == 9  # warm-up plus four matched pairs
    assert [bool(x.any()) for x, _ in model.inputs[1:]] == [True, False, False, True] * 2
    monkeypatch.setattr(readers, "read_b2t24_session", lambda *a, **kw: [item()] * 39)
    with pytest.raises(ValueError, match="inventory"):
        list(replay.sessions())


def row(plain, guarded, commit, wrong, seconds):
    def pair(null):
        a = bench.Decision("commit", True, None if null else wrong, plain, plain - 2.)
        b = bench.Decision("commit" if commit else "offer", commit,
                           None if null else commit and wrong, guarded, guarded - 3. if commit else None)
        return bench.Pair(a, b, 1., 2., 3., seconds)
    return pair(False), pair(True)


def test_paired_cluster_resampling_and_rate_denominators():
    # The median difference of these paired latencies differs from the
    # difference of their medians. The two sessions have unequal exposure.
    rows = [[row(20, 61, True, True, 3.)],
            [row(50, 51, False, False, 1.), row(100, 107, False, True, 2.)]]
    report = bench.summarize(rows, draws=200, seed=17)
    assert report["exposure_seconds_per_input"] == 6.
    a = report["recorded"]["metrics"]
    assert a["unguarded_p50_ms"]["value"] == 50
    assert a["guarded_p50_ms"]["value"] == 61
    assert a["paired_overhead_p50_ms"]["value"] == 7
    assert a["paired_overhead_p95_ms"]["value"] == pytest.approx(37.6)
    assert a["paired_overhead_p50_ms"]["ci"] == [4., 41.]
    assert a["guarded_wrong_per_commit"]["value"] == 1
    assert a["guarded_wrong_per_opportunity"]["value"] == pytest.approx(1 / 3)
    assert a["unguarded_wrong_per_commit"]["value"] == pytest.approx(2 / 3)
    assert a["paired_delta_wrong_per_opportunity"]["ci"] == [-.5, 0.]
    draws = np.random.default_rng(17).integers(2, size=(200, 2))
    assert a["guarded_wrong_per_commit"]["defined_draws"] == int(np.any(draws == 0, axis=1).sum())
    z = report["zero"]["metrics"]
    assert z["unguarded_false_activation_per_opportunity"]["value"] == 1
    assert z["guarded_false_activation_per_opportunity"]["value"] == pytest.approx(1 / 3)
    assert z["guarded_false_activations_per_hour"]["value"] == 600.
    assert z["paired_delta_false_activation_per_opportunity"]["ci"] == [-1., 0.]
    assert z["paired_overhead_p95_ms"] == a["paired_overhead_p95_ms"]
    assert not any("wrong" in k for k in z)


def test_undefined_precision_is_not_zero():
    day = [row(20, 21, False, True, 1.)]
    with pytest.raises(ValueError, match="sessions"):
        bench.summarize([day])
    result = bench.summarize([day, day], draws=10)
    assert result["recorded"]["metrics"]["guarded_wrong_per_commit"] == {
        "value": None, "ci": None, "defined_draws": 0}
    assert result["recorded"]["metrics"]["guarded_wrong_per_opportunity"]["value"] == 0.
    for source in ("recorded", "zero"):
        for q in (50, 95):
            assert result[source]["metrics"][f"guarded_typed_p{q}_ms"] == {
                "value": None, "ci": None, "defined_draws": 0}
            assert result[source]["metrics"][f"guarded_p{q}_ms"]["value"] == 21.
    json.dumps(result, allow_nan=False)


def test_callback_intervals_resample_sessions_before_filtering_commits():
    rows = [[row(20, 30, True, True, 2.), row(40, 54, True, False, 1.)],
            [row(80, 100, False, True, 3.)], [row(120, 175, True, True, 1.)]]
    result = bench.summarize(rows, draws=300, seed=19)
    draws = np.random.default_rng(19).integers(3, size=(300, 3))
    for arm, days in (("unguarded", [[18., 38.], [78.], [118.]]),
                      ("guarded", [[27., 51.], [], [172.]])):
        replicates = [[t for day in draw for t in days[day]] for draw in draws]
        for q in (50, 95):
            samples = [np.percentile(v, q) for v in replicates if v]
            expected = np.percentile([t for day in days for t in day], q)
            for source in ("recorded", "zero"):
                metric = result[source]["metrics"][f"{arm}_typed_p{q}_ms"]
                assert metric["value"] == pytest.approx(expected)
                assert metric["ci"] == pytest.approx(np.percentile(samples, [2.5, 97.5]))
                assert metric["defined_draws"] == len(samples)


def test_callback_timing_must_match_commits():
    real, null = row(10, 20, False, False, 1.)
    for invalid in (real._replace(unguarded=real.unguarded._replace(typed_ms=None)),
                    real._replace(guarded=real.guarded._replace(typed_ms=3.))):
        with pytest.raises(ValueError, match="callback timing"):
            bench.summarize([[(invalid, null)], [(real, null)]], draws=2)


def test_cli_writes_only_aggregates(tmp_path, monkeypatch, capsys):
    from fidetype.pretrained import readers

    for name in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"):
        monkeypatch.setenv(name, "-1")
    for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS"):
        monkeypatch.setenv(name, "1")
    monkeypatch.setenv("FIDETYPE_PRETRAINED_DIR", "")
    model = Model("offer", "private-sentinel")
    monkeypatch.setattr(bench, "load_replay", lambda root: bench.Replay(model, root))
    monkeypatch.setattr(readers, "read_b2t24_session", lambda path, **kw: [item(path.stem)] * 40)
    output = tmp_path / "summary.json"
    bench.main(["--smoke", "--output", str(output), "--data-root", str(tmp_path), "--draws", "10"])
    assert capsys.readouterr() == ("", "")
    assert list(tmp_path.iterdir()) == [output]
    data = output.read_text(encoding="utf-8")
    assert not any(value in data for value in ("private-sentinel", "GENERATED", "day-", str(tmp_path)))
    summary = json.loads(data)
    assert summary["smoke"] and summary["opportunities_per_input"] == 4
    assert summary["recorded"]["counts"]["guarded"]["offer"] == 4
