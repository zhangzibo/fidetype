"""Synthetic board and local loopback only. No physical device or tool service."""
import importlib.util
import json
import math
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import numpy as np
import pytest

pytest.importorskip("cryptography")
from fidetype.ghost.io import kit, live
from fidetype.ghost.io.events import loads
from fidetype.ghost.io.privacy import Consent

TOOL = Path(__file__).resolve().parents[1] / "tools/ghost/kit.py"


def test_synthetic_kit_end_to_end(tmp_path):
    if not all(importlib.util.find_spec(pkg) for pkg in ("brainflow", "pylsl")):
        pytest.skip("requires brainflow and lsl extras")
    process = subprocess.run([sys.executable, "-I", "-B", str(TOOL)], cwd=tmp_path,
                             capture_output=True, timeout=35, text=True, check=True)
    report, = [json.loads(line) for line in process.stdout.splitlines() if line.startswith("{")]
    assert report["board"] == "synthetic"
    assert (report["channels"], report["rate_hz"]) == (4, 250)
    assert (report["window_ms"], report["max_after_window_ms"]) == (800, 250)
    trials = report["trials"]
    assert [(r["tier"], r["decision"]) for r in trials] == [
        ("safe", "confirm"), ("undoable", "confirm"), ("irreversible", "block")]
    assert any(r["quality"] == "good" and r["reason"] is None for r in trials)
    assert report["session_ms"] >= report["setup_ms"] + sum(r["marker_to_decision_ms"] for r in trials)
    for row in trials:
        assert set(row) == {"tier", "decision", "invocations", "source", "model", "abstain",
                            "quality", "reason", "samples", "stages_ms", "after_window_ms",
                            "marker_to_decision_ms"}
        assert row["source"] == "synthetic" and row["model"] == "constant-stub"
        assert row["samples"] == 200 and row["abstain"] is True and row["invocations"] == 0
        stages = row["stages_ms"]
        assert set(stages) == {"board_window", "eeg_lsl", "quality_detector", "state_lsl", "firewall"}
        assert all(math.isfinite(t) and t >= 0 for t in stages.values())
        assert stages["board_window"] >= 799.999 and stages["eeg_lsl"] > 0 and stages["state_lsl"] > 0
        assert sum(stages.values()) == pytest.approx(row["marker_to_decision_ms"])
        assert row["after_window_ms"] == pytest.approx(row["marker_to_decision_ms"] - 800)
    assert not list(tmp_path.iterdir())


def test_no_device_selector(tmp_path):
    result = subprocess.run([sys.executable, "-I", "-B", str(TOOL), "--board", "unsupported"],
                            cwd=tmp_path, capture_output=True, timeout=10, text=True)
    assert result.returncode == 2 and "unrecognized arguments" in result.stderr


@pytest.mark.parametrize("names", ["", "A,B,C", "A,B,C,A", "A,B, ,D"])
def test_missing_board_metadata_rejected(names):
    with pytest.raises(ValueError, match="metadata"):
        kit._layout({"eeg_channels": [1, 2, 3, 4], "eeg_names": names})


@pytest.mark.parametrize("fault", [None, "flat", "packet_loss", "lost_state"])
def test_marker_inlet_and_failed_delivery(monkeypatch, fault):
    now = 100.

    def advance(dt):
        nonlocal now
        now += dt

    timer = SimpleNamespace(monotonic=lambda: now, sleep=advance)
    monkeypatch.setattr(kit, "time", timer)
    monkeypatch.setattr(live, "time", timer)
    ticks = np.arange(200)
    waves = np.tile(np.sin(2 * np.pi * ticks / 25), (4, 1))
    counters = ticks.copy()
    if fault == "packet_loss":
        counters[100:] += 1
    samples = np.vstack((counters, waves, 1000 + ticks / 250))
    desc = dict(eeg_channels=[1, 2, 3, 4], eeg_names="A,B,C,D", sampling_rate=250,
                timestamp_channel=5, package_num_channel=0)
    stopped = []
    board = SimpleNamespace(start_stream=lambda count: None, stop_stream=lambda: stopped.append(True),
                            get_board_data_count=lambda: 200, get_board_data=lambda count: samples[:, :count])

    class Pipe:
        def push_sample(self, row, stamp):
            self.row, self.stamp = row, stamp

        def pull_sample(self, timeout):
            if self is eeg:
                advance(.0001)
                return ([1.] * 4 if fault == "flat" else [2 * x for x in self.row]), self.stamp
            advance(.003)
            return (None, None) if fault == "lost_state" else (self.row, self.stamp)

    eeg, states = Pipe(), Pipe()
    evaluate = kit.pipeline.evaluate

    def inspect(detector, epoch, *args, **kwargs):
        assert epoch.marker == "ai_action" and epoch.channels == ("A", "B", "C", "D")
        assert (epoch.t0, epoch.t1) == (100., 100.8)
        np.testing.assert_array_equal(epoch.data, np.ones_like(waves) if fault == "flat" else 2 * waves)
        advance(.002)
        return evaluate(detector, epoch, *args, **kwargs)

    monkeypatch.setattr(kit.pipeline, "evaluate", inspect)
    args = ("undoable", board, desc, (eeg, eeg), (states, states), timer.monotonic, Consent({"synthetic"}))
    if fault == "lost_state":
        with pytest.raises(RuntimeError, match="delivery failed"):
            kit._trial(*args)
    else:
        row = kit._trial(*args)
        event = loads(states.row[0])
        assert event.provenance["marker"] == "ai_action" and event.provenance["call_id"]
        assert event.sources == ("synthetic",) and event.abstain
        assert row["reason"] == fault and row["decision"] == "confirm" and row["invocations"] == 0
        assert row["quality"] == ("good" if fault is None else "bad")
        assert row["stages_ms"] == pytest.approx(dict(board_window=800, eeg_lsl=20,
                                                     quality_detector=2, state_lsl=3, firewall=0))
        assert row["marker_to_decision_ms"] == pytest.approx(825)
    assert stopped == [True]
