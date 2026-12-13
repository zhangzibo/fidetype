"""Generated events through the SDK replay server and the collector receiver."""

import runpy
import threading
import time
from pathlib import Path

import pytest

from fidetype.collector.config import ConfigError
from fidetype.collector.grpc_receiver import GrpcReceiver
from fidetype.collector.receivers import STATUS


@pytest.fixture(scope="module")
def sdk(tmp_path_factory):
    pytest.importorskip("grpc")
    pytest.importorskip("grpc_tools")
    scripts = Path(__file__).resolve().parents[1] / "sdk/grpc"
    stubs = tmp_path_factory.mktemp("generated-grpc")
    assert runpy.run_path(str(scripts / "generate.py"))["generate"](stubs) == 0
    with pytest.MonkeyPatch.context() as patch:
        patch.syspath_prepend(str(stubs))
        yield runpy.run_path(str(scripts / "replay.py"))


def collect(sdk, source):
    with sdk["serve"](source) as port:
        receiver = GrpcReceiver("fixture", f"127.0.0.1:{port}", lambda _: None)
        receiver.start()
        rows = []
        try:
            deadline = time.monotonic() + 5
            while not receiver.done:
                assert time.monotonic() < deadline
                for sid, row in receiver.poll(0.05):
                    assert sid == "fixture-0"
                    rows.append(row)
            assert receiver.poll(0) == receiver.finish() == []
            return rows, receiver.stats()
        finally:
            receiver.stop()


@pytest.mark.parametrize("endpoint", ["example.invalid:50051", "0.0.0.0:80", "127.0.0.1:0",
                                     "127.0.0.1:65536", "dns:///127.0.0.1:80"])
def test_reject_endpoint_before_open(endpoint):
    with pytest.raises(ConfigError):
        GrpcReceiver("fixture", endpoint, lambda _: None)


def test_sdk_npz(sdk, tmp_path):
    import fidetype

    path = tmp_path / "generated.npz"
    stream = fidetype.make_stream([[float("-inf"), 0.0]], vocab=["_", "a"], frame_times=[0.0],
                                  frame_period=0.25, blank_id=0, latency=0, meta={"generated": True})
    fidetype.write_stream(stream, path)
    rows, counts = collect(sdk, lambda: sdk["from_npz"](path))
    assert rows[:-1] == list(fidetype.open_stream(path))
    assert rows[-1]["status"] == "closed"
    assert counts["ended_streams"] == 1 and counts["items"] == 3


def test_sdk_serialized_events(sdk, tmp_path):
    from neuraltextstream.v1 import core_pb2, common_pb2
    from neuraltextstream.v1.event_pb2 import Event

    header, hyp, custom, control, end = (Event() for _ in range(5))
    header.header.spec_version = "1.0"
    header.header.vocab_type = core_pb2.VOCAB_TYPE_OTHER
    hyp.hypothesis.id = "generated"
    candidate = hyp.hypothesis.nbest.add(text="a", score=0)
    candidate.ext.update({"type": "fixture", "ext": True})
    hyp.hypothesis.score_semantics = common_pb2.SCORE_SEMANTICS_NONE
    hyp.hypothesis.timing.t_emitted = 0.5
    hyp.hypothesis.ext.update({"fixture.flag": True})
    custom.unknown.type = "fixture.marker"
    custom.unknown.body.update({"index": 1})
    control.control.tick = 2**53 - 1
    control.control.values.extend([0.0, float("nan")])
    control.control.absent.extend([False, True])
    end.end.SetInParent()
    paths = []
    for i, event in enumerate((header, hyp, custom, control, end)):
        path = tmp_path / f"{i}.pb"
        path.write_bytes(event.SerializeToString())
        paths.append(path)
    rows, _ = collect(sdk, lambda: sdk["from_files"](paths))
    assert rows[0] == dict(type="header", spec_version="1.0", blank_id=None, vocab=[], vocab_type="other")
    assert rows[1] == dict(type="hypothesis", id="generated", score_semantics="none", is_final=False,
                           nbest=[{"text": "a", "score": 0, "type": "fixture", "ext": True}],
                           t_emitted=0.5, **{"fixture.flag": True})
    assert rows[2] == {"type": "fixture.marker", "index": 1}
    assert rows[3] == {"type": "control", "t": 0, "tick": 2**53 - 1, "values": [0, None], "absent": [False, True]}
    assert rows[4]["type"] == "end" and rows[5]["status"] == "closed"


def test_inline_wrapper_names_survive_complete_replay(sdk):
    from neuraltextstream.v1 import core_pb2
    from neuraltextstream.v1.event_pb2 import Event

    header, frame, end = Event(), Event(), Event()
    header.header.spec_version = "1.0"
    header.header.vocab_type = core_pb2.VOCAB_TYPE_OTHER
    header.header.vocab.append("_")
    frame.frame.log_probs.append(0)
    frame.frame.timing.t_emitted = 0.25
    frame.frame.binding.ws_seq = 1
    extensions = {"timing": "fixture", "binding": True, "ext": {"flag": False}}
    frame.frame.ext.update(extensions)
    end.end.SetInParent()
    rows, counts = collect(sdk, lambda: iter((header, frame, end)))
    assert [row["type"] for row in rows] == ["header", "frame", "end", STATUS]
    assert {k: rows[1][k] for k in extensions} == extensions
    assert (rows[1]["t_emitted"], rows[1]["ws_seq"]) == (0.25, 1)
    assert rows[-1]["status"] == "closed" and counts["cut_streams"] == 0


@pytest.mark.parametrize("field", ["type", "log_probs", "t_emitted", "ws_seq"])
def test_extensions_cannot_supply_mapped_event_fields(sdk, field):
    from neuraltextstream.v1.event_pb2 import Event

    frame, end = Event(), Event()
    frame.frame.ext.update({field: 1})
    end.end.SetInParent()
    rows, counts = collect(sdk, lambda: iter((frame, end)))
    assert [row["type"] for row in rows] == [STATUS]
    assert rows[0]["status"] == "lost" and counts["cut_streams"] == 1


@pytest.mark.parametrize("fault", ["rpc_after_end", "missing_end", "after_end", "spoof_status", "unsafe_integer",
                                   "shadow_field", "invalid_probability", "unknown_enum"])
def test_cut_on_incomplete_or_unrepresentable_replay(sdk, fault):
    from neuraltextstream.v1.event_pb2 import Event

    def source():
        frame = Event()
        frame.frame.log_probs.append(0)
        yield frame
        extra = Event()
        if fault == "missing_end":
            return
        if fault == "spoof_status":
            extra.unknown.type = STATUS
        elif fault == "unsafe_integer":
            extra.frame.binding.ws_seq = 2**53
        elif fault == "shadow_field":
            extra.frame.ext.update({"ws_seq": 1})
        elif fault == "invalid_probability":
            extra.frame.log_probs.append(float("inf"))
        elif fault == "unknown_enum":
            extra.header.vocab_type = 12345
        else:
            extra.end.SetInParent()
            yield extra
            if fault == "rpc_after_end":
                raise ValueError("fixture server failure")
        yield extra

    rows, counts = collect(sdk, source)
    assert [row["type"] for row in rows] == ["frame", STATUS]
    assert rows[-1]["status"] == "lost" and counts["ended_streams"] == 0 and counts["cut_streams"] == 1


def test_bounded_poll_and_cancel_idle_call(sdk):
    from neuraltextstream.v1.event_pb2 import Event

    started, unblock = threading.Event(), threading.Event()

    def source():
        started.set()
        unblock.wait(5)
        yield Event()

    with sdk["serve"](source) as port:
        receiver = GrpcReceiver("fixture", f"127.0.0.1:{port}", lambda _: None, stream_id="session")
        receiver.start()
        try:
            assert started.wait(2)
            before = time.monotonic()
            assert receiver.poll(0.01) == []
            assert receiver.finish()[0][0] == "session"
            receiver.stop()
            assert receiver.done and time.monotonic() - before < 2
        finally:
            unblock.set()
            receiver.stop()
