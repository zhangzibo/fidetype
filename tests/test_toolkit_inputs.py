"""Separate-process replay of the two documented toolkit exports using generated inputs."""

import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import uuid

import pytest

from fidetype.conformance import check_file
from fidetype.conformance.binding_producers import LSL_LOOPBACK_CFG


def events(path):
    assert not check_file(path).failures("trust-ready")
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_speller_datagrams_to_nts(tmp_path):
    output = tmp_path / "selections.jsonl"
    command = [sys.executable, "-Bm", "fidetype.toolkit_inputs.bci2000", "--port", "0", "--out", str(output),
               "--decoder-version", "generated", "--duration", "8", "--max-selections", "4"]
    with subprocess.Popen(command, stderr=subprocess.PIPE, text=True) as receiver:
        try:
            listening = receiver.stderr.readline().strip()
            assert listening.startswith("Listening on 127.0.0.1:"), listening
            address = ("127.0.0.1", int(listening.rsplit(":", 1)[1]))
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sender:
                for packet in (b"ResultCode 1\r\n", b"P3Speller_Output <BS>\r\n", b"P3Speller_Output A<UNDO>\r\n",
                               b"P3Speller_Output \xff\r\n", b"P3Speller_Output X\n", b"P3Speller_Output A\nB\r\n"):
                    sender.sendto(packet, address)
                for text in ("A", "A", " go ", " "):
                    sender.sendto(f"P3Speller_Output {text}\r\n".encode(), address)
            assert receiver.wait(timeout=12) == 0
        finally:
            if receiver.poll() is None:
                receiver.kill()
    rows = events(output)
    assert [r["type"] for r in rows] == ["header"] + ["hypothesis", "segment_end"] * 4 + ["end"]
    hypotheses = rows[1:-1:2]
    assert [h["nbest"][0]["text"] for h in hypotheses] == ["A", "A", " go ", " "]
    assert len({h["id"] for h in hypotheses}) == 4
    assert all(h["is_final"] and h["score_semantics"] == "none" for h in hypotheses)
    before = output.read_bytes()
    assert subprocess.run(command, capture_output=True, timeout=10).returncode != 0
    assert output.read_bytes() == before


def test_designer_signal_to_decoded_nts(tmp_path):
    # Both processes load liblsl with machine-only discovery, independently of pytest.
    config = tmp_path / "lsl.cfg"
    config.write_text(LSL_LOOPBACK_CFG, encoding="utf-8")
    env = dict(os.environ, LSLAPICFG=str(config))
    probe = subprocess.run([sys.executable, "-Bc", "from pylsl import library_version; library_version()"],
                           env=env, capture_output=True, timeout=10)
    if probe.returncode:
        pytest.skip("pylsl or its native liblsl is unavailable")
    name = "generated-" + uuid.uuid4().hex
    output = tmp_path / "decoded.jsonl"
    example = Path(__file__).resolve().parents[1] / "examples/toolkit-inputs/signal_outlet.py"
    with subprocess.Popen([sys.executable, "-B", str(example), "--stream-name", name], env=env) as sender:
        try:
            run = subprocess.run(
                [sys.executable, "-Bm", "fidetype.toolkit_inputs.openvibe", "--stream-name", name,
                 "--model", "builtin:synthetic-keys", "--guard", "builtin:synthetic-keys", "--segment-s", "1",
                 "--max-decisions", "1", "--out", str(output)], env=env, capture_output=True, text=True, timeout=25,
            )
            assert run.returncode == 0, run.stderr
            assert sender.wait(timeout=10) == 0
        finally:
            if sender.poll() is None:
                sender.kill()
    rows = events(output)
    frames = [r for r in rows if r["type"] == "frame"]
    assert frames and all(a["t"] < b["t"] for a, b in zip(frames, frames[1:]))
    assert rows[0]["meta"]["device.modality"] == "eeg"
    assert any(r["type"] == "hypothesis" and r["is_final"] for r in rows)
    assert [r["type"] for r in rows[-2:]] == ["segment_end", "end"]
