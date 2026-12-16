"""Use the repository adapter over an in-memory pylsl substitute. No real LSL import."""

from copy import deepcopy
from dataclasses import replace
import json
from types import SimpleNamespace
from xml.etree import ElementTree as ET

import pytest
from fidetype.adapters import lsl
from fidetype.trust.frozen import FrozenTrustConfig

from caller import Admission, Decoder, manifest_digest, preflight
from parity import batch_key
from test_parity import CONFIG, KEYS, sample, toy, trial


class Node:
    def __init__(self, element):
        self.element = element

    def append_child(self, name):
        return Node(ET.SubElement(self.element, name))

    def append_child_value(self, name, value):
        ET.SubElement(self.element, name).text = value


class FakeLSL:
    IRREGULAR_RATE = 0
    util = SimpleNamespace(LostError=ConnectionError, TimeoutError=TimeoutError)

    def __init__(self):
        self.streams = {}
        self.inlets = []
        self.attempted = []
        self.closed = []
        self.issue = ""
        self.now = 10.0

    def local_clock(self):
        return self.now

    def sleep(self, delay):
        self.now += delay

    def StreamInfo(self, name, kind, count, rate, fmt, sid):
        info = lsl.LSLStreamInfo(name, kind, count, rate, fmt, sid, sid)
        xml = ET.fromstring(lsl.info_to_xml(info))
        return SimpleNamespace(uid=lambda: sid, desc=lambda: Node(xml.find("desc")),
                               as_xml=lambda: ET.tostring(xml, encoding="unicode"), queue=[])

    def StreamOutlet(self, info, **kwargs):
        if self.issue == "second_outlet" and info.uid().endswith(".events"):
            raise TimeoutError("private sentinel")
        assert info.uid() not in self.streams
        self.streams[info.uid()] = info

        def push(sample, ts, flush):
            if self.issue == "send":
                raise RuntimeError("private sentinel")
            if self.issue == "missing_end" and info.uid().endswith(".events"):
                return
            info.queue.append((sample, ts))
            if self.issue == "extra" and info.uid().endswith(".events"):
                info.queue.append((sample, ts + 0.01))

        return SimpleNamespace(push_sample=push, wait_for_consumers=lambda t: self.issue != "consumers")

    def resolve_bypred(self, query, minimum, timeout):
        assert 0 < timeout <= 3
        sid = query.split("'")[1]
        if self.issue == "resolve" and sid.endswith(".events"):
            return []
        return [self.streams[sid]]

    def StreamInlet(self, info, **kwargs):
        sid = info.uid()
        self.inlets.append(sid)
        role = "markers" if sid.endswith(".events") else "frames"

        def get_info(timeout):
            if self.issue == "info_" + role:
                raise TimeoutError("private sentinel")
            return info

        def open_stream(timeout):
            if self.issue == "open_" + role:
                raise TimeoutError("private sentinel")

        def close_stream():
            self.attempted.append(sid)
            if self.issue in ("close_all", "close_" + role):
                raise RuntimeError("private sentinel")
            self.closed.append(sid)

        def pull_chunk(timeout, max_samples):
            if self.issue == "pull":
                raise RuntimeError("private sentinel")
            if self.issue == "tail" and max_samples == 1:
                return [[0]], [42.0]
            rows = info.queue[:max_samples]
            del info.queue[:max_samples]
            return [r for r, t in rows], [t for r, t in rows]

        return SimpleNamespace(info=get_info, open_stream=open_stream,
                               pull_chunk=pull_chunk, close_stream=close_stream)


@pytest.fixture
def wire(monkeypatch):
    net = FakeLSL()
    net.monotonic = net.local_clock
    monkeypatch.setattr(lsl, "require_pylsl", lambda: net)
    monkeypatch.setattr(lsl, "time", net)
    closed = []
    original = lsl.NTSOutlet.close

    def close(out):
        closed.append(out.frames_source_id)
        original(out)
        assert not out.outlets and out.frames_out is None and out.events_out is None
        if net.issue == "close_outlet":
            raise RuntimeError("private sentinel")

    monkeypatch.setattr(lsl.NTSOutlet, "close", close)
    yield net
    assert sorted(net.attempted) == sorted(net.inlets)
    if net.issue not in ("close_all", "close_frames", "close_markers"):
        assert sorted(net.closed) == sorted(net.inlets)
    assert sorted(closed) == sorted(s for s in net.streams if not s.endswith(".events"))


def inputs():
    streams, files = sample()
    rows = []
    for key, stream in zip(KEYS, streams):
        d, x, risk = batch_key(CONFIG, toy, stream)
        rows.append((key, dict(action=d.action.value, shown=list(d.shown_candidates),
                               p_top1=x.p_top1, guard_risk=risk, set=list(x.set_indices), top=x.texts[0])))
    return dict(admission=Admission(manifest_digest(KEYS), CONFIG.config_id, "toy", True, True),
                manifest=KEYS, batch_streams=streams[::-1], event_files=files[1:] + files[:1],
                config=CONFIG, decoder_factory=lambda: Decoder("toy", lambda s: toy(s), lambda: True),
                keyed_reference=rows[::-1], network=lsl)


def test_pair_and_batch_reference(wire):
    args = inputs()
    checks = []

    def factory():
        def check():
            checks.append(True)
            return True
        return Decoder("toy", lambda s: toy(s), check)

    report = preflight(**dict(args, decoder_factory=factory))
    assert report == {"scope": "preflight", "measured": False, "pass": True, "trials": 3,
                      "faults": {}, "counts": {"completed": 3, "reference": 3, "lsl_local": 3,
                                                "lsl_batch": 3, "local_batch": 3}}
    assert len(checks) == 18 and len(wire.closed) == 6
    assert all(not info.queue for info in wire.streams.values())


@pytest.mark.parametrize("field,bad", [
    ("authorized", 1), ("cache_disabled", False), ("config_id", "other"),
    ("manifest_sha256", "other"), ("decoder_id", " "),
])
def test_untrusted_admission_never_opens(wire, field, bad):
    args = inputs()
    args["admission"] = replace(args["admission"], **{field: bad})
    assert preflight(**args)["faults"] == {"admission": 1}
    assert not wire.streams


def test_mutating_input_cannot_change_the_config_used_by_any_route(wire, monkeypatch):
    args = inputs()
    original = args["config"] = deepcopy(CONFIG)
    streams = args["batch_streams"]
    pinned = args["admission"].config_id
    seen = []
    build = FrozenTrustConfig.build

    def record(config):
        seen.append(config.config_id)
        return build(config)

    def mutating_streams():
        original.policy["commit_p"] = 0.701
        yield from streams

    monkeypatch.setattr(FrozenTrustConfig, "build", record)
    report = preflight(**dict(args, batch_streams=mutating_streams()))
    assert report["pass"] and original.config_id != pinned
    assert seen == [pinned] * (3 * len(KEYS))


def test_already_changed_config_fails_before_use(wire):
    args = inputs()
    args["config"] = deepcopy(CONFIG)
    args["config"].policy["commit_p"] = 0.701
    assert preflight(**args)["faults"] == {"admission": 1}
    assert not wire.streams


@pytest.mark.parametrize("bad", ["duplicate", "missing", "swapped", "bool", "extra"])
def test_strict_reference_join(wire, bad):
    args = inputs()
    rows = args["keyed_reference"]
    if bad == "duplicate":
        rows.append(rows[0])
    elif bad == "missing":
        rows.pop()
    elif bad == "swapped":
        (a, x), (b, y) = rows[:2]
        rows[:2] = [(a, y), (b, x)]
    elif bad == "bool":
        rows[0][1]["set"] = [False, True]
    else:
        rows.append((("other", 7), rows[0][1]))
    report = preflight(**args)
    assert not report["pass"] and report["faults"] == {"reference": 2 if bad == "swapped" else 1}
    assert len(wire.inlets) == (2 if bad == "swapped" else 0)


@pytest.mark.parametrize("field,value", [("action", "unknown"), ("top", "other"), ("shown", ["other"]),
                                          ("p_top1", -0.1), ("guard_risk", -0.1), ("set", [99])])
def test_every_original_field_is_checked(wire, field, value):
    args = inputs()
    args["keyed_reference"][1][1][field] = value
    report = preflight(**args)
    assert not report["pass"] and report["faults"] == {"reference": 1}


@pytest.mark.parametrize("bad", ["reused", "id", "cached", "after", "truthy"])
def test_provenance(wire, bad):
    args = inputs()

    def factory():
        answers = iter([1 if bad == "truthy" else bad != "cached", bad != "after"])
        return Decoder("other" if bad == "id" else "toy", toy if bad == "reused" else lambda s: toy(s),
                       lambda: next(answers))

    report = preflight(**dict(args, decoder_factory=factory))
    assert not report["pass"] and report["faults"] == {"decoder_provenance": 3}
    assert not wire.streams


@pytest.mark.parametrize("issue", ["resolve", "consumers", "send", "missing_end", "extra", "tail", "pull"])
def test_close_on_partial_setup_and_failure(wire, issue):
    wire.issue = issue
    report = preflight(**inputs())
    assert not report["pass"] and report["measured"] is False
    assert sum(report["faults"].values()) == 3
    assert len(wire.inlets) == (3 if issue == "resolve" else 6)
    assert "sentinel" not in json.dumps(report)


@pytest.mark.parametrize("issue,acquired", [
    ("second_outlet", 0), ("info_frames", 1), ("open_frames", 1),
    ("info_markers", 2), ("open_markers", 2),
])
def test_partial_construction_closes_every_acquired_handle(wire, issue, acquired):
    wire.issue = issue
    report = preflight(**inputs())
    assert not report["pass"] and report["faults"] == {"transport": 3}
    assert len(wire.closed) == acquired * len(KEYS)
    assert "sentinel" not in json.dumps(report)


@pytest.mark.parametrize("issue,successful", [
    ("close_all", 0), ("close_frames", 3), ("close_markers", 3), ("close_outlet", 6),
])
def test_native_close_failure_is_visible_and_other_handles_still_close(wire, issue, successful):
    wire.issue = issue
    report = preflight(**inputs())
    assert not report["pass"] and report["faults"] == {"cleanup": 3}
    assert len(wire.closed) == successful
    assert wire.attempted == [sid for i in range(0, 6, 2) for sid in reversed(wire.inlets[i:i + 2])]
    assert "sentinel" not in json.dumps(report)


def test_manifest_size_cannot_upgrade_a_generated_check(wire):
    args = inputs()
    keys = [(f"generated-{i % 14}", i) for i in range(816)]
    streams, files = zip(*(trial(key, 0.83) for key in keys))
    row = dict(args["keyed_reference"])[KEYS[0]]
    args.update(manifest=keys, batch_streams=streams, event_files=files,
                keyed_reference=[(k, row) for k in keys])
    # A substituted manifest with the old pin must fail before opening any pair.
    assert preflight(**args)["faults"] == {"admission": 1}
    assert not wire.streams
    args["admission"] = replace(args["admission"], manifest_sha256=manifest_digest(keys))
    report = preflight(**args)
    assert report["pass"] and report["scope"] == "preflight" and report["measured"] is False
    assert report["counts"] == dict.fromkeys(
        ("completed", "reference", "local_batch", "lsl_batch", "lsl_local"), 816)
    assert len(wire.closed) == 1632
