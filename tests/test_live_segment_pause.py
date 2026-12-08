"""Generated recording and CLI checks for marker-free segment ends."""

import json

import numpy as np
import pytest

from fidetype.conformance import check_file
from fidetype.live.__main__ import main
from fidetype.live.model import load_model
from fidetype.live.runner import LiveDecoder
from fidetype.live.sources import ArraySource, Chunk


class DelayedPulseDetector:
    """The first channel confirms each onset 0.125 seconds after its timestamp."""

    lag = -0.125
    kind = "generated-pulse"
    params = {}

    def process(self, samples, times):
        return times[samples[:, 0] > 0] + self.lag

    def reset(self):
        pass


def decoder(n=3100):
    model = load_model("builtin:synthetic-keys")
    samples = np.zeros((n, model.channels), dtype=np.float32)
    source = ArraySource(samples, model.sample_rate, speed=0)
    return LiveDecoder(model, None, source, timing="detect", detector=DelayedPulseDetector(),
                       segment_pause=0.5)


@pytest.mark.parametrize("chunks", [[17, 1, 250, 341], [3100]])
def test_delayed_onsets_chunking_equality_idle_and_eof(chunks):
    dec = decoder()
    signal = dec.source.x
    # Second pulse arrives exactly at the first silence deadline in onset time.
    signal[[250, 375, 850, 910, 3090], 0] = 1
    t = 40 + np.arange(len(signal)) / dec.fs
    i = 0
    k = 0
    while i < len(t):
        j = min(i + chunks[k % len(chunks)], len(t))
        dec.feed(Chunk(signal[i:j], t[i:j], [(t[j - 1], "segment_end")]))
        i, k = j, k + 1
    assert [r[2] for r in dec.collected] == pytest.approx([41.875, 44.015])
    dec.source.i = len(t)
    dec.run()
    assert [r[1] for r in dec.collected] == pytest.approx([40.875, 43.275, 52.235])
    assert dec.collected[-1][2] == t[-1]
    assert dec.stats.frames == 5 and dec.stats.empty_segments == 0


def test_no_decision_on_gap_or_its_continuation():
    dec = decoder(1000)
    x = dec.source.x
    x[[180, 290, 470, 800], 0] = 1
    t = np.arange(len(x)) / dec.fs
    dec.feed(Chunk(x[:250], t[:250]))
    dec.feed(Chunk(x[250:], t[250:] + 2, gap={"t_start": t[249], "t_end": 3.0}))
    assert dec.stats.dropped_segments == 1
    assert [r[1] for r in dec.collected] == pytest.approx([3.755, 5.075])
    assert dec.stats.empty_segments == 0


def test_silent_run_and_incomplete_window_at_eof():
    dec = decoder(900)
    dec.detector.lag = 0
    dec.source.x[-1, 0] = 1
    dec.run()
    assert dec.stats.onsets == 1 and dec.stats.frames == 0
    assert not dec.collected and dec.stats.empty_segments == 0


@pytest.mark.parametrize("step", [5, 1300])
def test_max_decisions_stops_inside_poll(step, monkeypatch, tmp_path):
    from fidetype.cli import main as cli

    dec = decoder(1300)
    dec.source.step = step
    dec.source.x[[200, 420, 660, 990], 0] = 1
    monkeypatch.setattr("fidetype.live.__main__._open_source", lambda args: dec.source)
    monkeypatch.setattr("fidetype.live.onset.load_onset", lambda *args: dec.detector)
    out = tmp_path / "capped.jsonl"
    summary = tmp_path / "stats.json"
    assert cli(["live", "--segment-pause", ".5", "--max-decisions", "1", "--no-text",
                "--out", str(out), "--summary", str(summary)]) == 0
    stats = json.loads(summary.read_bytes())
    assert stats["stop_reason"] == "max decisions" and stats["frames"] == stats["decisions"] == 1
    assert len(out.with_suffix(".decisions.jsonl").read_bytes().splitlines()) == 1


def test_pause_cli(tmp_path):
    out, summary = tmp_path / "out.jsonl", tmp_path / "summary.json"
    args = ["--source", "synthetic", "--utterances", "4", "--speed", "0", "--no-text",
            "--segment-pause", "0.35", "--summary", str(summary), "--out", str(out)]
    assert main(args) == 0
    stats = json.loads(summary.read_text())
    assert stats["segment_pause_s"] == 0.35 and stats["timing"] == "detect"
    assert stats["decisions"] > 0 and stats["empty_segments"] == 0
    events = [json.loads(row) for row in out.read_text().splitlines()]
    assert events[0]["meta"]["fidetype.live"]["segment_pause_s"] == 0.35
    assert sum(e.get("type") == "segment_end" for e in events) == stats["decisions"]
    assert not check_file(out).failures("trust-ready")


@pytest.mark.parametrize("options", [["--timing", "fixed"], ["--timing", "markers"],
                                     ["--segment-s", "1"], ["--hop", "1"], ["--markers", "keyboard"],
                                     ["--segment-pause", "0"], ["--segment-pause", "nan"],
                                     ["--segment-pause", "inf"]])
def test_cli_refuses_incompatible_options(options):
    assert main(["--segment-pause", "0.5", *options]) == 2
