"""Loopback typing checks with real BrainFlow synthetic-board timestamps.

The generated decoder exercises the server source API and audit plumbing.
Its words and scripted answers are not evidence about human responses.
"""

import json
import threading
import time
from contextlib import ExitStack, closing
from urllib.request import ProxyHandler, Request, build_opener

import pytest

from fidetype.adapters.brainflow_bridge import open_board
from fidetype.typing_ui import feedback
from fidetype.typing_ui.accept_audit import accept_audit
from fidetype.typing_ui.server import TypingServer
from fidetype.typing_ui.session import CheckItems, TypingSession


class _BoardSource:
    """Mark a new EEG sample after the client sees each check prompt."""

    name = "BrainFlow synthetic board"
    reacts_to_prompts = True

    def __init__(self):
        self.prompt_seen = threading.Event()
        self.timestamps = []
        self.released = False

    @staticmethod
    def _sample(board, desc, marker, stop):
        board.insert_marker(marker)
        deadline = time.monotonic() + 5
        while not stop.wait(0.02):
            samples = board.get_board_data()
            marked = samples[:, samples[desc["marker_channel"]] == marker]
            if marked.shape[1]:
                return marked[:, 0]
            if time.monotonic() >= deadline:
                raise TimeoutError("no marked synthetic board sample")
        return None

    def run(self, session, stop):
        with ExitStack() as cleanup:
            board, desc = open_board(-1)  # BrainFlow SYNTHETIC_BOARD only
            board.prepare_session()
            cleanup.callback(board.release_session)
            board.start_stream()
            cleanup.callback(board.stop_stream)
            session.set_source(status="running")
            for seq in range(4):
                # Free use triggers a rate-1 check. Wait a real reaction
                # interval before marking the sample that answers it.
                if session.check_status()["prompt"] is not None:
                    if not self.prompt_seen.wait(5):
                        raise TimeoutError("prompt was never observed")
                    self.prompt_seen.clear()
                    if stop.wait(CheckItems.min_lead_s + 0.2):
                        return
                sample = self._sample(board, desc, seq + 1, stop)
                if sample is None:
                    return
                stamp = float(sample[desc["timestamp_channel"]])
                self.timestamps.append(stamp)
                word = "up" if sample[desc["eeg_channels"][0]] >= 0 else "down"
                session.add_decision({
                    "type": "trust_decision", "is_final": True, "action": "COMMIT",
                    "shown": [word], "complete": True, "seq": seq, "session": "generated",
                    "input": {"kind": "hypothesis", "t_start": stamp, "t_end": stamp},
                })
        self.released = True
        session.set_source(status="finished")


def test_brainflow_check_answers_and_accept_gate(tmp_path):
    pytest.importorskip("brainflow.board_shim")
    path = tmp_path / "generated.jsonl"
    prompt = "open the door"
    source = _BoardSource()
    client = build_opener(ProxyHandler({}))

    def request(route, **action):
        body = json.dumps(action).encode() if action else None
        req = Request(server.url + "api/" + route, data=body, headers={"Content-Type": "application/json"})
        with client.open(req, timeout=3) as response:
            return json.load(response)

    def wait_for(predicate):
        deadline = time.monotonic() + 10
        state = request("state")
        while not predicate(state):
            assert not server.source_error, server.source_error
            assert time.monotonic() < deadline, state["source"]
            state = request(f"state?since={state['version']}")
        return state

    checks = CheckItems(rate=1, sentences=[prompt], seed=7)
    with closing(feedback.FeedbackWriter(path, fsync=False)) as writer:
        session = TypingSession(check_items=checks, feedback=writer)
        server = TypingServer(session, source, host="127.0.0.1", port=0, long_poll_s=0.1).start()
        ids = []
        try:
            for index, op in enumerate(("correct", "accept")):
                state = wait_for(lambda s: s["check"]["id"] is not None and s["check"]["done"] == index)
                check = state["check"]
                assert check["on"] and check["prompt"] == prompt
                ids.append(check["id"])
                free = state["entries"][-1]
                assert free["check"] is None
                assert request("action", op="accept", id=free["id"])["ok"]
                source.prompt_seen.set()
                state = wait_for(lambda s: s["check"]["done"] == index + 1)
                pos = 2 * index + 1
                entry = state["entries"][pos]
                link = entry["check"]
                assert link["id"] == check["id"] and link["prompt"] == prompt
                assert source.timestamps[pos] - link["t"] >= checks.min_lead_s
                assert link["link"] == "sure" and link["lead_s"] >= checks.min_lead_s
                answer = {"text": prompt} if op == "correct" else {}
                result = request("action", op=op, id=entry["id"], **answer)
                assert result["ok"] and result["entry"]["state"] == op + "ed"
            final = wait_for(lambda s: s["source"]["status"] == "finished")
            assert final["check"]["id"] is None and len(final["entries"]) == 4
            assert not server.source_error and not session.feedback_lost
        finally:
            source.prompt_seen.set()
            server.stop()

    assert source.released and len(set(ids)) == 2
    rows = feedback.export_calibration(path, audit=True)
    assert [r["ref"]["input"]["t_start"] for r in rows] == source.timestamps
    assert [r["check_item"] for r in rows] == [None, ids[0], None, ids[1]]
    assert [r["answer"] for r in rows] == ["accept", "correction", "accept", "accept"]
    audit = accept_audit(path)
    assert audit["check_links"]["committed"] == 2 and audit["check_links"]["uncertain"] == 0
    assert audit["has_audit_data"] and audit["counts"]["answered_wrong"] == 2
    assert audit["miss"]["missed"] == 1
    assert not audit["informative"] and "min_wrong" in audit["problem"]
    with pytest.raises(feedback.AcceptAuditError):
        feedback.calibrate_args(rows)
    with pytest.raises(feedback.AcceptAuditError):
        feedback.export_calibration(path, min_reliability="low")
    safe = feedback.export_calibration(path)
    assert [(r["check_item"], r["text"], r["label_source"]) for r in safe] == [
        (item, prompt, feedback.PROMPTED_TRUTH) for item in ids
    ]
    assert feedback.calibrate_args(safe)[1] == [prompt, prompt]
