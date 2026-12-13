"""One generated NTS file through file replay and both live transport bindings."""

import json
import threading
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import numpy as np
import pytest

from fidetype.adapters import lsl, ws
from fidetype.trust.frozen import FrozenTrustConfig
from fidetype.trust.streaming import StreamingConfig, StreamingTrustLayer, replay
from fidetype.trust.testing import greedy_nbest


@pytest.mark.skipif(not lsl.pylsl_available(), reason="requires pylsl and native liblsl")
@pytest.mark.skipif(not ws.websockets_available(), reason="requires websockets")
def test_file_lsl_websocket_decision_parity(tmp_path):
    path = tmp_path / "generated.jsonl"
    events = [{"type": "header", "spec_version": "0.1", "vocab": ["_", "a", "b"],
               "vocab_type": "char", "blank_id": 0, "source": "generated", "meta": {}}]
    for i, label in enumerate((1, 2)):
        for j, token in enumerate((0, label, label, 0)):
            probs = np.full(3, 0.005)
            probs[token] = 0.99
            events.append({"type": "frame", "t": i + j / 10, "log_probs": np.log(probs).tolist()})
        events.append({"type": "segment_end" if i == 0 else "end"})
    path.write_text("".join(json.dumps(e) + "\n" for e in events), encoding="utf-8")
    cfg = FrozenTrustConfig(name="transport-parity").with_policy(commit_p=0.3, commit_max_risk=1.0,
                                                                 abstain_risk=1.01)

    def layer():
        return StreamingTrustLayer(cfg, decode_fn=greedy_nbest, streaming=StreamingConfig(max_attempts=1))

    reference = replay(path, layer())
    assert [d.shown for d in reference if d.final] == [("a",), ("b",)]
    name = f"fidetype-parity-{uuid4().hex}"
    ready = threading.Event()
    with ThreadPoolExecutor(max_workers=1) as pool:
        sent = pool.submit(lsl.replay_to_lsl, path, name, speed=0, channel_format="double64",
                           wait_consumers_s=10, ready=ready)
        assert ready.wait(10)
        source = lsl.open_source(name=name, timeout=10, mapping=lsl.LSLMapping(merge_window_s=0.05))
        try:
            lsl_runner = lsl.LSLTrustRunner(layer(), source, keep=True)
            ls = lsl_runner.run(duration_s=15)
        finally:
            source.close()
        sent_lsl = sent.result(timeout=10)
    assert sent_lsl.consumers and sent_lsl.frames == 8
    assert ls.stop_reason == "end" and ls.rejected_events == ls.aborted_utterances == 0

    server = ws.WSServer(settings=ws.ServerSettings(host="127.0.0.1", port=0)).start()
    try:
        ws_runner = ws.WSTrustRunner(layer(), server, keep=True)
        with ThreadPoolExecutor(max_workers=1) as pool:
            sent = pool.submit(ws.replay_to_ws, path, server.url + "/nts", speed=0)
            summary = ws_runner.run(duration_s=15, max_streams=1)
            assert sent.result(timeout=10).frames == 8
    finally:
        server.stop()
    assert summary.stop_reason == "max_streams" and summary.rejected_events == summary.aborted_utterances == 0

    def decisions(rows):
        return [(d.seq, d.utterance, d.final, d.route, d.attempt, d.final_attempt, d.decision, d.inputs, d.guard)
                for d in rows]

    assert decisions(reference) == decisions(lsl_runner.kept) == decisions(ws_runner.kept)
