"""Three generated adapter exports through the example, Collector and local typing page."""

import json
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import urlopen

import numpy as np
import pytest

from fidetype.adapters import b2t25, kt_semg, spanishbcbl_meg
from fidetype.benchmark.submission import write_trial
from fidetype.typing_ui.server import TypingServer
from fidetype.typing_ui.session import TypingSession
from fidetype.typing_ui.sources import DecisionLogSource

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples/three-device-replay/replay.py"
CONFIG = ROOT / "examples/collector/trust-example.json"


def scores(vocab, tokens):
    values = np.full((len(tokens), len(vocab)), -7.0)
    for i, token in enumerate(tokens):
        values[i, vocab.index(token)] = 0
    return values - np.logaddexp.reduce(values, axis=1, keepdims=True)


@pytest.fixture
def inputs(tmp_path):
    implant = tmp_path / "implant.jsonl"
    trial = b2t25.CopyTaskTrial(0, 0, 50, "unused cue", [], scores(b2t25.VOCAB, ["AH", "P"]),
                                [], "up", [], 0.4)
    write_trial(implant, b2t25.trial_stream(trial), [trial.decoded_sentence], action="abstain")
    wrist = tmp_path / "wrist.npz"
    key_scores = scores(kt_semg.KEY_VOCAB, ["KeyB", "KeyE", "KeyE"])
    kt_semg.keypress_stream(key_scores, [0.1, 0.23, 0.43]).to_npz(wrist)
    meg = tmp_path / "meg.npz"
    char_scores = scores(spanishbcbl_meg.VOCAB, ["s", "s", "i"])
    spanishbcbl_meg.segment_stream(char_scores, 0.02, subject="generated", session="fixture").to_npz(meg)
    return implant, wrist, meg


def command(inputs, out):
    implant, wrist, meg = inputs
    return subprocess.run([sys.executable, "-B", "-I", str(EXAMPLE), "--implant", str(implant),
                           "--wrist", str(wrist), "--meg", str(meg), "--trust", str(CONFIG),
                           "--out", str(out), "--log-only"], capture_output=True, text=True, timeout=45)


def test_three_device_replay_in_typing_page(inputs, tmp_path):
    out = tmp_path / "replay"
    run = command(inputs, out)
    assert run.returncode == 0, run.stderr
    path = out / "decisions.jsonl"
    events = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert len(events) == 3
    assert all(e["type"] == "trust_decision" and e["is_final"] for e in events)
    assert len({e["config_id"] for e in events}) == 1
    shown = {e["session"]: e["shown"][0] for e in events}
    assert shown == {"implant/segment": "up", "wrist/segment": "bee", "meg/segment": "si"}
    assert "unused cue" not in path.read_text(encoding="utf-8")
    server = TypingServer(TypingSession(), DecisionLogSource(path, speed=0), port=0).start()
    try:
        with urlopen(server.url, timeout=3) as response:
            assert response.status == 200 and b"<title>Fidetype typing page</title>" in response.read()
        deadline = time.monotonic() + 5
        while True:
            with urlopen(server.url + "api/state", timeout=3) as response:
                state = json.load(response)
            if len(state["entries"]) == 3 or time.monotonic() >= deadline:
                break
        assert {entry["utterance"] for entry in state["entries"]} == {
            f"{e['session']}#{e['utterance']}" for e in events}
    finally:
        server.stop()
    assert command(inputs, out).returncode != 0
    assert path.read_text(encoding="utf-8").count('"trust_decision"') == 3


def test_wrong_adapter_or_open_trial_cannot_publish_log(inputs, tmp_path):
    implant, wrist, meg = inputs
    swapped = tmp_path / "swapped"
    assert command((implant, meg, wrist), swapped).returncode != 0
    assert not (swapped / "decisions.jsonl").exists()
    lines = implant.read_text(encoding="utf-8").splitlines()
    implant.write_text("\n".join(lines[:-1]) + "\n", encoding="utf-8")
    truncated = tmp_path / "truncated"
    assert command(inputs, truncated).returncode != 0
    assert not (truncated / "decisions.jsonl").exists()


def test_ambiguous_keys_and_blank_meg_use_the_same_policy(inputs, tmp_path):
    _, wrist, meg = inputs
    # With three equally likely letters at both presses there are nine possible texts.
    rows = np.full((2, len(kt_semg.KEY_VOCAB)), -20.0)
    for key in ("KeyA", "KeyB", "KeyC"):
        rows[:, kt_semg.KEY_VOCAB.index(key)] = 0
    kt_semg.keypress_stream(rows, [0.1, 0.3]).to_npz(wrist)
    blank = spanishbcbl_meg.VOCAB[spanishbcbl_meg.BLANK_ID]
    spanishbcbl_meg.segment_stream(scores(spanishbcbl_meg.VOCAB, [blank] * 3), 0.02,
                                   subject="generated", session="fixture").to_npz(meg)
    out = tmp_path / "mixed"
    run = command(inputs, out)
    assert run.returncode == 0, run.stderr
    log = out / "decisions.jsonl"
    events = {e["session"]: e for e in map(json.loads, log.read_text(encoding="utf-8").splitlines())}
    assert events["implant/segment"]["action"] == "COMMIT"
    assert events["wrist/segment"]["action"] == "OFFER"
    assert len(events["wrist/segment"]["shown"]) > 1
    assert events["meg/segment"]["action"] == "ABSTAIN"
