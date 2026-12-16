"""Generated trials through the real marker adapter and trust runner, with no sockets."""

from collections import Counter
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from fidetype.adapters import lsl as L
from fidetype.trust.frozen import FrozenTrustConfig
from fidetype.trust.streaming import StreamingConfig, StreamingTrustLayer


spec = importlib.util.spec_from_file_location("paced", Path(__file__).with_name("paced.py"))
P = importlib.util.module_from_spec(spec)
spec.loader.exec_module(P)


def layer():
    return StreamingTrustLayer(FrozenTrustConfig(name="generated"),
                               streaming=StreamingConfig(route="hypothesis", max_attempts=1))


def trial(word, start, end):
    return [
        {"type": "header", "spec_version": "0.1", "vocab": [], "blank_id": None,
         "vocab_type": "char", "source": "generated", "meta": {"session.id": "day"}},
        {"type": "hypothesis", "id": "final", "is_final": True, "t_start": start, "t_end": end,
         "score_semantics": "log", "nbest": [{"text": word, "score": -1.0}]},
        {"type": "end"},
    ]


class Outlet:
    def __init__(self):
        self.now = 100.0
        self.records = []

    def wait_for_consumers(self, timeout):
        return timeout == 5

    def start_clock(self, start, base):
        self.base, self.start = base, start

    def push(self, event, stamp):
        self.records.append((deepcopy(L._to_lsl_clock(event, self.base, self.start, 1.0)), stamp))

    def sleep(self, seconds):
        self.now += seconds


@pytest.fixture
def pair():
    files = {12: trial("private-a", 6, 7), 4: trial("private-b", 3, 5)}
    out = Outlet()
    P.send_day(out, list(files), files, lambda: out.now, out.sleep, 5)
    return files, out.records


def replay(pair, offset=400, wrong_batch=False, wrong_reference=False, host="sender"):
    files, records = pair
    info = L.LSLStreamInfo("test", "Markers", 1, 0.0, "string", "test.events", "uid", host,
                           fidetype={"nts_header": json.dumps(files[12][0]), "event_clock": "lsl"})
    chunks = ["lost" if e is None else ([[json.dumps(e)]], [ts]) for e, ts in records]
    inlet = L.ScriptedInlet(info, chunks, time_correction=offset)

    def clock():
        sent = records[max(0, len(records) - len(inlet.script) - 1)][1]
        return sent + 400 + (0.01 if sent < 102 else 0.03)

    source = L.LSLEventSource(inlet, mapping=L.LSLMapping(clock_refresh_s=0.0), clock=clock)
    P.check_peer(source, "test.events", "receiver")
    expected = P.reference(layer(), {"day": list(files)}, files)
    batch = {t: d.inputs for t, d in expected.items()}
    if wrong_batch:
        batch[4] = None
    if wrong_reference:
        expected[12] = SimpleNamespace(decision=None, inputs=None)
    counts, faults, delays = Counter(), Counter(), []
    ticks = iter(i / 100 for i in range(2000))
    P.receive_day(source, L.LSLTrustRunner, layer(), "day", list(files), files, expected, batch,
                  lambda decision, saved: decision.inputs == saved, counts, faults, delays,
                  timeout=5, monotonic=lambda: next(ticks))
    return P.report(len(files), counts, faults, delays)


def test_corrected_time_and_parity(pair):
    files, records = pair
    assert [t for e, t in records] == [101, 101, 101, 103, 103]
    assert files[12][1]["t_start"] == 6 and P.TAG not in files[12][1]
    result = replay(pair)
    assert result["valid"] and all(result["checks"].values())
    assert result["samples"] == 2 and result["p95_below_budget"]
    assert result["median_ms"] == pytest.approx(20)
    assert result["p95_ms"] == pytest.approx(29)
    assert "private" not in json.dumps(result)


@pytest.mark.parametrize("error", ["drop", "extra", "wrong_id", "bad_marker", "lost", "nbest", "timeout"])
def test_transport_faults(pair, error):
    _, records = pair
    if error == "drop":
        del records[0]
    if error == "extra":
        records.append(records[-2])
    if error == "wrong_id":
        records[0][0][P.TAG] = 4
    if error == "bad_marker":
        records.insert(0, ({"wrong": "shape"}, 100))
    if error == "lost":
        records.insert(1, (None, 101))
    if error == "nbest":
        records[0][0]["nbest"][0]["text"] = "changed"
    if error == "timeout":
        records.pop()
    result = replay(pair)
    assert not result["valid"] and result["median_ms"] is result["p95_ms"] is None
    if error == "nbest":
        assert not result["checks"]["A5"]
    else:
        key = {"drop": "missing_trials", "extra": "extra_events", "wrong_id": "order",
               "bad_marker": "bad_markers"}.get(error, error)
        assert result["faults"][key] > 0


@pytest.mark.parametrize("offset", [float("nan"), float("inf"), 401])
def test_failed_correction_or_negative_latency(pair, offset):
    result = replay(pair, offset)
    assert not result["valid"] and result["faults"]["invalid_latency"] == 2
    assert result["p95_below_budget"] is None


def test_reference_and_batch_are_independent(pair):
    assert not replay(pair, wrong_reference=True)["checks"]["A2"]
    assert not replay(pair, wrong_batch=True)["checks"]["A3"]


def test_same_host_and_consumer_timeout(pair):
    with pytest.raises(ValueError):
        replay(pair, host="Receiver.local")
    files, _ = pair
    out = Outlet()
    with pytest.raises(TimeoutError):
        P.send_day(out, list(files), files, lambda: out.now, out.sleep, 6)
    assert not out.records


def test_strict_budget():
    counts = Counter(finals=1, in_process_equal=1, batch_equal=1, nbest_equal=1)
    assert P.report(1, counts, Counter(), [50.0])["p95_below_budget"] is False


def test_no_burst_or_missing_clock_evidence(pair):
    _, records = pair
    records[3] = (records[3][0], 101.5)
    result = replay(pair)
    assert result["faults"]["pacing"] == 1 and result["p95_ms"] is None
    record = dict(clock="receiver", updates=0, time_correction_s=0.0, failures=0,
                  t_trigger=100, e2e_latency_s=0.001)
    d = SimpleNamespace(provenance={"lsl": record})
    assert P.latency_ms(d, {"lsl_t": 100}) is None
    record.update(updates=1, failures=1)
    assert P.latency_ms(d, {"lsl_t": 100}) is None
    record.update(failures=0)
    assert P.latency_ms(d, {"lsl_t": 101}) is None
    assert P.latency_ms(d, {"lsl_t": 100}) == 1


@pytest.mark.parametrize("end", [None, True, 6, 1, float("nan"), float("inf"), 1000])
def test_invalid_pacing_input(end):
    with pytest.raises(ValueError):
        P.duration(trial("generated", 6, end))


def test_roles_across_session_days(tmp_path, monkeypatch, pair):
    """Only the native boundary is simulated. Use in-memory chunks and a generated batch."""
    files, _ = pair
    files[4][0]["meta"]["session.id"] = "day2"
    groups = {"day": [12], "day2": [4]}
    refs = P.reference(layer(), groups, files)
    batch = {"trials": list(files), "decisions": [refs[t].action.value for t in files]}
    (tmp_path / "batch-ours.json").write_text(json.dumps(batch), encoding="utf-8")
    monkeypatch.setattr(P, "TRIALS", len(files))
    streams = {}
    closed = []

    class MemoryOutlet(Outlet):
        def __init__(self, head, *, name, source_id, frames):
            super().__init__()
            assert not frames and source_id == name
            self.name = name
            streams[name + ".events"] = (head, self)

        def close(self):
            closed.append(self.name)

    def connect(*, source_id, events, mapping, timeout):
        assert events == "none" and timeout == 5 and mapping.clock_refresh_s == 0
        head, out = streams[source_id]
        info = L.LSLStreamInfo("test", "Markers", 1, 0.0, "string", source_id, "uid", "sender",
                               fidetype={"nts_header": json.dumps(head), "event_clock": "lsl"})
        chunks = [([[json.dumps(e)] for e, ts in out.records], [ts for e, ts in out.records])]
        inlet = L.ScriptedInlet(info, chunks, time_correction=-10)
        return L.LSLEventSource(inlet, mapping=mapping, clock=lambda: out.records[-1][1] - 10 + 0.01)

    def current():
        return list(streams.values())[-1][1]

    monkeypatch.setattr(P, "time", SimpleNamespace(sleep=lambda seconds: current().sleep(seconds)))
    monkeypatch.setattr(P, "socket", SimpleNamespace(gethostname=lambda: "receiver"))
    adapter = SimpleNamespace(NTSOutlet=MemoryOutlet, LSLTrustRunner=L.LSLTrustRunner,
                              LSLMapping=L.LSLMapping, open_source=connect)
    base = SimpleNamespace(L=adapter, pylsl=SimpleNamespace(local_clock=lambda: current().now),
                           iter_events=lambda p: files[int(p.stem.split("-")[1])],
                           days=lambda ts, events: groups, make_layer=lambda cfg: layer(),
                           CONFIG=None, FrozenTrustConfig=SimpleNamespace(load=lambda path: None),
                           batch_equal=lambda d, b: d.action.value == b)
    args = SimpleNamespace(root=tmp_path, role="send", run_id="a" * 16, timeout=5)
    assert P.execute(base, args) == {"sent_trials": 2, "sessions": 2}
    assert len(set(closed)) == 2
    args.role = "receive"
    result = P.execute(base, args)
    assert result["valid"] and result["median_ms"] == pytest.approx(10)
    assert all(out.now >= 103 for head, out in streams.values())
