import json
import runpy
import subprocess
import sys
from pathlib import Path

import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "contrib" / "openbci_packet_receiver.py"
pytestmark = pytest.mark.skipif(
    (SCRIPT.parents[1] / "PKG-INFO").is_file() and not SCRIPT.exists(),
    reason="contrib examples are checkout-only",
)


def run_example(cwd, *args):
    return subprocess.run(
        [sys.executable, "-I", "-B", str(SCRIPT), *args],
        cwd=cwd, capture_output=True, text=True, timeout=20,
    )


def recording(path, board="Cyton", indices=(254, 255, 0, 2, 3, 4), interval=.05, start=1700000000):
    path.write_text(
        f"%Board = {board}\n%Sample Rate = 20 Hz\n"
        "Sample Index, EXG Channel 0, Timestamp, Marker Channel\n"
        + "".join(f"{idx}, 876543, {start + i * interval}, 789123\n"
                  for i, idx in enumerate(indices)),
        encoding="utf-8",
    )


@pytest.mark.parametrize("demo", [True, False])
def test_explicit_runner_exports_only_packet_quality(tmp_path, demo):
    path = tmp_path / "synthetic-session.txt"
    recording(path)
    result = run_example(tmp_path, *(["--demo"] if demo else ["--recording", str(path)]))
    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
    header, *quality, end = map(json.loads, result.stdout.splitlines())
    assert header == {"type": "header", "source": "openbci-packet-replay", "spec_version": "1.0",
                      "vocab": [], "vocab_type": "other", "blank_id": None,
                      "meta": {"contrib.quality_measure": "received_sample_fraction"}}
    assert end == {"type": "end"}
    expected = [(2, 0, .05), (1, 0, .1), (2, 1, .25), (1, 0, .3)]
    for event, (received, missing, t) in zip(quality, expected, strict=True):
        assert event == {"type": "signal_quality", "t": pytest.approx(t, abs=2e-7),
                         "value": pytest.approx(received / (received + missing)), "unit": "index",
                         "contrib.received_samples": received, "contrib.missing_samples": missing}


@pytest.mark.parametrize("board,indices,interval,start", [
    ("Ganglion", range(6), .05, 0),
    ("Cyton", range(0, 12, 2), .1, 0),
    ("Cyton+Daisy", range(6), .05, 0),
    ("Cyton", [0, 1, 3], .05, 0),
    ("Cyton", [.2, 1.2, 2.2, 3.2], .05, 0),
    ("Cyton", [0, 1, "2.00000000000000000001"], .05, 0),
    ("Cyton", [-1, 0, 1, 2], .05, 0),
    ("Cyton", [254, 255, 256], .05, 0),
    ("Cyton", [0, "NaN", 2], .05, 0),
    ("Cyton", range(6), .05, float("inf")),
])
def test_invalid_input_refused_before_output(tmp_path, board, indices, interval, start):
    path = tmp_path / "synthetic-session.txt"
    recording(path, board, indices, interval, start)
    result = run_example(tmp_path, "--recording", str(path))
    assert result.returncode == 1
    assert result.stdout == ""
    assert "Cannot replay" in result.stderr
    assert path.name not in result.stderr


@pytest.mark.parametrize("indices,missing,elapsed", [
    ([252, 254, 0, 2, 4, 6], 0, .25),
    ([251, 253, 255, 3, 5, 7], 1, .30),
])
def test_declared_daisy_stride(tmp_path, indices, missing, elapsed):
    path = tmp_path / "generated.txt"
    recording(path, "OpenBCI_GUI$BoardCytonSerialDaisy", indices, start=0)
    result = run_example(tmp_path, "--recording", str(path))
    result.check_returncode()
    header, *chunks, end = map(json.loads, result.stdout.splitlines())
    assert header["type"] == "header" and end == {"type": "end"}
    assert sum(chunk["contrib.missing_samples"] for chunk in chunks) == missing
    assert sum(chunk["contrib.received_samples"] for chunk in chunks) == len(indices)
    assert chunks[-1]["t"] == pytest.approx(elapsed)
    assert min(chunk["value"] for chunk in chunks) == pytest.approx(2/3 if missing else 1)


def test_public_collector_reads_example_output(tmp_path, capsys):
    from fidetype.collector import run_file

    demo = run_example(tmp_path, "--demo")
    demo.check_returncode()
    (tmp_path / "packet-quality.jsonl").write_text(demo.stdout, encoding="utf-8")
    config = tmp_path / "packet-quality.toml"
    config.write_bytes(SCRIPT.with_name(config.name).read_bytes())
    run_file(config)
    assert list(map(json.loads, capsys.readouterr().out.splitlines())) == list(map(json.loads, demo.stdout.splitlines()))


@pytest.mark.parametrize("interrupt", [True, False])
def test_status_order_and_cleanup(tmp_path, interrupt):
    path = tmp_path / "generated.txt"
    recording(path)
    receiver = runpy.run_path(str(SCRIPT))["OpenBCIPacketReceiver"](path)
    try:
        receiver.start()
        _, header = receiver.poll(0)[0]
        assert header["type"] == "header"
        events = []
        if not interrupt:
            while not receiver.done:
                events.extend(event for _, event in receiver.poll(0))
        events.extend(event for _, event in receiver.finish())
        assert [event.get("status", event["type"]) for event in events] == (
            ["lost"] if interrupt else
            ["signal_quality", "signal_quality", "gap", "signal_quality", "signal_quality", "end", "closed"]
        )
        assert receiver.finish() == []
    finally:
        receiver.stop()
    assert receiver.source is None
    assert receiver.poll(0) == []
