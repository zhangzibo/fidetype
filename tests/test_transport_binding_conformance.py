"""Generated NTS inputs across SDK and real loopback paths, before any decisions."""
from contextlib import closing
import importlib.util
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import time
from uuid import uuid4

import pytest

from fidetype import open_stream
from fidetype.conformance import check_file
from fidetype.inprocess import InProcessStream, StreamLost


@pytest.fixture
def events():
    return [
        dict(type="header", spec_version="1.0", vocab=["_", "é", "β"], vocab_type="char",
             blank_id=0, frame_period=.125, latency=0., source="generated",
             meta={"data.derived": True, "fixture.group": ["α", "β"]}),
        dict(type="frame", t=0., log_probs=[None, math.log(.75), math.log(.25)]),
        dict(type="signal_quality", t=.0625, unit="index", value=0., channels=[.25, 0.]),
        dict(type="frame", t=.125, log_probs=[math.log(.5), None, math.log(.5)]),
        dict(type="segment_end", t=.125, unit="trial", reason="generated"),
        dict(type="end"),
    ]


def _write(path, rows):
    path.write_text("".join(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n"
                            for row in rows), encoding="utf-8")
    return path


def _wire_events(rows):
    """Independent typed producer, including presence of optional zero fields."""
    from neuraltextstream.v1 import core_pb2 as core
    from neuraltextstream.v1.event_pb2 import Event

    for row in rows:
        fields = row.copy()
        kind = fields.pop("type")
        if kind == "header":
            fields["vocab_type"] = core.VOCAB_TYPE_CHAR
        elif kind == "frame":
            fields["log_probs"] = [-math.inf if x is None else x for x in fields["log_probs"]]
        elif kind == "signal_quality":
            fields["unit"] = core.SIGNAL_QUALITY_UNIT_INDEX
        elif kind == "segment_end":
            fields["unit"] = core.SEGMENT_UNIT_TRIAL
        yield Event(**{kind: fields})


@pytest.fixture
def server():
    pytest.importorskip("websockets")
    from fidetype.adapters import ws

    listener = ws.WSServer(settings=ws.ServerSettings(host="127.0.0.1", port=0)).start()
    try:
        yield listener
    finally:
        listener.stop()


def _websocket(server, events):
    from fidetype.adapters import ws

    sent = ws.replay_to_ws(events, server.url + "/nts", "generated", speed=0, batch=3)
    assert sent.events == len(events) - 1
    rows = []
    deadline = time.monotonic() + 5
    while not rows or rows[-1]["type"] != "end":
        assert time.monotonic() < deadline
        for stream, event in server.poll(.05):
            assert stream == "generated"
            if event["type"] == ws.WS_STATUS:
                assert event["status"] in ("connected", "closed")
                continue
            if rows:
                assert event.pop("ws_seq") == len(rows)
                assert math.isfinite(event.pop("ws_t_sent"))
                assert math.isfinite(event.pop("ws_t_recv"))
            rows.append(event)
    return rows


def _lsl_loopback(events):
    """Use the JSON frame route so the producer's own times can be recovered."""
    import pylsl
    from fidetype.adapters import lsl

    sid = "generated-" + uuid4().hex
    info = pylsl.StreamInfo(sid, "Markers", 1, 0, "string", sid)
    desc = info.desc().append_child("fidetype")
    desc.append_child_value("nts_header", json.dumps(events[0]))
    desc.append_child_value("binding", "nts-lsl/0.1")
    desc.append_child_value("role", "nts_events")
    desc.append_child_value("event_clock", "source")
    outlet = pylsl.StreamOutlet(info)
    source = lsl.open_source(source_id=sid, type="Markers", timeout=5,
                             mapping=lsl.LSLMapping(clock="sender"))
    with closing(source):
        assert outlet.wait_for_consumers(3)
        origin = pylsl.local_clock()
        stamps = [origin + row.get("t", .125) for row in events[1:]]
        for event, stamp in zip(events[1:], stamps, strict=True):
            if event["type"] == "signal_quality":
                # Neither a heartbeat nor a malformed object may hide the next event.
                outlet.push_sample([" "], stamp)
                outlet.push_sample(['{"type":42}'], stamp)
            outlet.push_sample([json.dumps(event)], stamp)
        rows = []
        deadline = time.monotonic() + 5
        while not rows or rows[-1]["type"] != "end":
            assert time.monotonic() < deadline
            rows.extend(source.poll(.05))
        assert source.stats.bad_markers == source.stats.heartbeats == 1
        assert source.stats.ignored_markers == 0
    assert rows[0].pop("clock_domain") == "lsl"
    metadata = rows[0].pop("lsl")
    assert metadata["stream"]["source_id"] == sid and "hostname" not in metadata["stream"]
    assert metadata["binding"] == "nts-lsl/0.1" and metadata["clock"] == "sender"
    assert metadata["event_clock"] == "source"
    for row, stamp in zip(rows[1:], stamps, strict=True):
        assert row.pop("lsl_t") == stamp
        if row["type"] == "frame":
            assert row["t"] == stamp
            row["t"] = row.pop("t_source")
    return rows


def _lsl(events, tmp_path):
    if not importlib.util.find_spec("pylsl"):
        pytest.skip("requires pylsl and native liblsl")
    # liblsl reads its discovery settings once per process.
    script = Path(__file__).resolve()
    config = script.parents[1] / "src/fidetype/ghost/io/local.cfg"
    assert config.is_file()
    result = subprocess.run([sys.executable, "-I", "-B", str(script)], cwd=tmp_path,
                            input=json.dumps(events), capture_output=True, text=True, timeout=20,
                            env=dict(os.environ, LSLAPICFG=str(config)))
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


@pytest.mark.parametrize("path", ["jsonl", "inprocess", "grpc", "websocket", "lsl"])
@pytest.mark.parametrize("bad_mass", [False, True], ids=["valid", "unnormalized"])
def test_transport_fields_and_core_validation(path, bad_mass, events, tmp_path, request):
    if bad_mass:
        # Two individually legal values, but their total probability is 2.
        events[3]["log_probs"] = [0., None, 0.]
    expected = json.loads(json.dumps(events))
    if path == "jsonl":
        rows = list(open_stream(_write(tmp_path / "input.jsonl", events)))
    elif path == "inprocess":
        stream = InProcessStream(capacity=len(events))
        for index, row in enumerate(events):
            if bad_mass and index == 3:
                with pytest.raises(ValueError, match="invalid in-process"):
                    stream.send(row)
                with pytest.raises(StreamLost):
                    next(stream)
                return
            stream.send(row)
        rows = list(stream)
    elif path == "grpc":
        rows, stats = collect(request.getfixturevalue("sdk"), lambda: _wire_events(events))
        assert stats["ended_streams"] == 1 and stats["cut_streams"] == 0
        assert rows.pop()["status"] == "closed"
    elif path == "websocket":
        rows = _websocket(request.getfixturevalue("server"), events)
    else:
        rows = _lsl(events, tmp_path)

    assert rows == expected
    assert type(rows[0]["blank_id"]) is int and rows[0]["meta"]["data.derived"] is True
    # Successful delivery alone says nothing about the frame's probability mass.
    report = check_file(_write(tmp_path / "received.jsonl", rows))
    failures = {r.check_id for r in report.results if r.status == "fail" and r.blocks("core")}
    assert failures == ({"NTS-NORM"} if bad_mass else set())
    assert report.passes("core") is (not bad_mass)


def test_grpc_extension_cannot_impersonate_quality(sdk, events):
    from neuraltextstream.v1.event_pb2 import Event

    def source():
        wire = list(_wire_events(events))
        fake = Event()
        fake.unknown.type = "signal_quality"
        fake.unknown.body.update({k: v for k, v in events[2].items() if k != "type"})
        wire[2] = fake
        yield from wire

    rows, stats = collect(sdk, source)
    assert rows[:-1] == events[:2] and rows[-1]["status"] == "lost"
    assert stats["cut_streams"] == 1 and stats["ended_streams"] == 0


def test_websocket_invalid_batch_has_no_partial_delivery(server, events):
    from websockets.exceptions import ConnectionClosedError
    from websockets.sync.client import connect
    from fidetype.adapters import ws

    with connect(server.url + "/nts", subprotocols=[ws.SUBPROTOCOL], proxy=None,
                 open_timeout=5, close_timeout=2) as client:
        client.send(json.dumps(events[0]))
        assert json.loads(client.recv(timeout=3))["type"] == "ws_welcome"
        batch = [dict(events[1], ws_seq=1), dict(events[2], ws_seq=3)]
        client.send(json.dumps(dict(type="ws_batch", events=batch)))
        assert json.loads(client.recv(timeout=3))["code"] == "bad_batch"
        with pytest.raises(ConnectionClosedError) as error:
            client.recv(timeout=3)
        assert error.value.rcvd.code == 1007
    assert [e for _, e in server.poll(.5) if e["type"] != ws.WS_STATUS] == events[:1]


if __name__ == "__main__":
    print(json.dumps(_lsl_loopback(json.load(sys.stdin)), allow_nan=False))
else:
    # Reuse the generated bindings and bounded collector subscription.
    from test_collector_grpc import collect, sdk  # noqa: F401
