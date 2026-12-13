"""A recorded-format trial through the example's actual Collector and AAC processes."""

import json
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

import numpy as np
import pytest

from fidetype.adapters import b2t25
from fidetype.benchmark.submission import write_trial


def test_generated_trial_reaches_aac_app(tmp_path):
    pytest.importorskip("websockets")
    from websockets.sync.client import connect
    from fidetype.adapters.ws import BINDING_VERSION, SUBPROTOCOL, WS_SUBSCRIBE
    root = Path(__file__).resolve().parents[1]
    path = tmp_path / "trial.jsonl"
    scores = np.full((2, len(b2t25.VOCAB)), -np.log(len(b2t25.VOCAB)))
    trial = b2t25.CopyTaskTrial(0, 0, 50, "unused reference", [], scores, [], "open door", [], 0.4)
    write_trial(path, b2t25.trial_stream(trial), [trial.decoded_sentence], [0.0], action="abstain")
    with socket.socket() as aac, socket.socket() as ws:
        aac.bind(("127.0.0.1", 0))
        ws.bind(("127.0.0.1", 0))
        port = aac.getsockname()[1]
        ws_port = ws.getsockname()[1]
    command = [sys.executable, "-IB", str(root / "examples/aac-bridge/replay.py"), "--trial", str(path),
               "--trust", str(root / "examples/collector/trust-example.json"), "--port", str(port),
               "--ws-port", str(ws_port), "--serve-seconds", "30"]
    with subprocess.Popen(command) as process:
        deadline = time.monotonic() + 60
        while process.poll() is None and time.monotonic() < deadline:
            try:
                with urlopen(f"http://127.0.0.1:{port}/text", timeout=1) as response:
                    segment = json.load(response)
                if segment["seq"]:
                    break
            except URLError:
                pass
            time.sleep(0.1)
        else:
            pytest.fail("AAC bridge did not receive a committed segment")
        assert (segment["seq"], segment["shown"], segment["partial"]) == (1, "open door", False)
        with connect(f"ws://127.0.0.1:{ws_port}/decisions", subprotocols=[SUBPROTOCOL],
                     origin="https://unrelated.invalid") as outsider:
            outsider.send(json.dumps({"type": WS_SUBSCRIBE, "binding": BINDING_VERSION, "from_seq": 1,
                                      "types": ["trust_decision"]}))
            assert json.loads(outsider.recv(timeout=2))["code"] == "auth"
        assert process.wait(timeout=35) == 0
