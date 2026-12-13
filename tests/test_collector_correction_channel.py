"""Generated file receiver -> personal guard -> private host feedback -> real proposal gate."""

import json
from concurrent.futures import ThreadPoolExecutor
from threading import Event

import numpy as np
import pytest

from fidetype.collector.config import ConfigError, parse
from fidetype.collector.service import Collector
from fidetype.trust.personal import UserProfile
from fidetype.trust.privacy import ConsentRecord
from fidetype.typing_ui.feedback import RECORD_SCHEMA, label_for
from test_trust_dropin import nbest_data, nbest_guard, noise_nbest


def settings():
    return {
        "receivers": {"src": {"type": "file", "paths": ["stream.jsonl"], "batch": 1, "fan_out": True}},
        "processors": {"personal": {"type": "guard", "profile": "profile.json", "corrections": True,
                                    "recalibrate_every": 1, "save_profile": True}},
        "exporters": {k: {"type": "jsonl", "path": k + ".jsonl", "types": [typ]}
                      for k, typ in (("public", "trust_decision"), ("raw", "hypothesis"))},
        "pipelines": {"typing": {"receivers": ["src"], "processors": ["personal"], "exporters": ["public"]},
                      "mirror": {"receivers": ["src"], "exporters": ["raw"]}},
    }


def setup_stream(tmp_path, guard, n):
    profile = UserProfile.new("generated", guard, salt="fixture", consent_ref="ref-fixture")
    profile.save(tmp_path / "profile.json")
    auth = dict(user_hash=profile.user_hash, session="src-0")
    consent = ConsentRecord("ref-fixture", ["personalise", "calibrate"], "1", "2000-01-01T00:00:00Z")
    inputs, truths = nbest_data(n, 14)
    rows = [{"type": "header"}]
    for candidates in inputs:
        rows.extend([dict(type="hypothesis", is_final=True, nbest=[dict(text=t, score=s) for t, s in candidates]),
                     {"type": "segment_end"}])
    rows.append({"type": "end"})
    (tmp_path / "stream.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows))
    return auth, consent, truths


def correction(event, receipt, truth):
    seq, utterance, token = receipt
    assert (seq, utterance) == (event["seq"], event["utterance"])
    commit = event["action"] == "COMMIT"
    action = "corrected" if commit else "typed_myself"
    label = label_for("full" if commit else "offer", action, text=truth)
    return dict(schema=RECORD_SCHEMA, rev=1, decision_token=token, decision=event, action=action, label=label)


@pytest.mark.parametrize("with_controls", [True, False])
def test_config_to_gated_recalibration(tmp_path, nbest_guard, with_controls):
    auth, consent, truths = setup_stream(tmp_path, nbest_guard, 300)
    logs = []
    cfg = settings()
    cfg["receivers"]["other"] = {"type": "file", "paths": ["stream.jsonl"], "batch": 1,
                                 "stream_id": "src-0"}
    cfg["pipelines"]["typing"]["receivers"].append("other")
    auth["session"] = "src/src-0"
    collector = Collector(parse(cfg, base_dir=tmp_path), log=logs.append).start()
    rng = np.random.default_rng(1)
    controls = [noise_nbest(rng) for _ in range(60)] if with_controls else None
    tokens = []
    try:
        channel = collector.bind_corrections("typing", **auth, consent=consent, null_inputs=controls)
        collector.step(0)  # header
        with (tmp_path / "public.jsonl").open() as exported:
            for truth in truths:
                collector.step(0)
                collector.step(0)
                receipt, = channel.take_receipts()
                tokens.append(receipt[-1])
                event = json.loads(exported.readline())
                assert event["session"] == auth["session"]
                assert not exported.readline()  # other receiver completed the same segment
                record = correction(event, receipt, truth)
                assert channel.submit(record, **{**auth, "user_hash": "another"}) == "ignored"
                outcome = channel.submit(record, **auth)
                assert channel.submit(record, **auth) == "ignored"
                if outcome != "labelled":
                    break
        assert outcome == ("accepted" if with_controls else "rejected")
        saved = json.loads((tmp_path / "profile.json").read_text())
        assert saved["history"][-1]["event"] == "recalibrate_" + outcome
        assert len(tokens) >= 201  # separate calibration and check blocks
        if with_controls:
            collector.step(0)
            collector.step(0)
            events = list(map(json.loads, (tmp_path / "public.jsonl").read_text().splitlines()))
            assert len(events) == len(tokens) + 1
            assert events[-1]["config_id"] == saved["history"][-1]["config_id"] != nbest_guard.config_id
            assert events[-1]["session"] == auth["session"]
            channel.close()
            collector.step(0)
            collector.step(0)
            assert len((tmp_path / "public.jsonl").read_text().splitlines()) == len(events)
            assert len((tmp_path / "raw.jsonl").read_text().splitlines()) == len(events) + 1
    finally:
        collector.stop()
    assert channel.take_receipts() == []
    assert channel.submit(record, **auth) == "ignored"
    surfaces = str(logs) + json.dumps(collector.metrics()) + "".join(
        (tmp_path / name).read_text() for name in ("raw.jsonl", "public.jsonl", "profile.json"))
    assert "decision_token" not in surfaces
    assert all(token not in surfaces for token in tokens)


def test_opt_in_consent_and_end_retirement(tmp_path, nbest_guard):
    auth, consent, _ = setup_stream(tmp_path, nbest_guard, 1)
    cfg = settings()
    guard = cfg["processors"]["personal"]
    guard["online"] = "aci"
    with pytest.raises(ConfigError, match="without an online"):
        parse(cfg, base_dir=tmp_path)
    del guard["online"]
    collector = Collector(parse(cfg, base_dir=tmp_path), log=lambda _: None).start()
    try:
        with pytest.raises(ValueError, match="enabled pipeline"):
            collector.bind_corrections("mirror", **auth, consent=consent)
        with pytest.raises(ValueError, match="consent"):
            collector.bind_corrections("typing", **{**auth, "user_hash": "another"}, consent=consent)
        with pytest.raises(ValueError, match="consent"):
            collector.bind_corrections("typing", **auth, consent=None)
        channel = collector.bind_corrections("typing", **auth, consent=consent)
        assert channel.submit(None, **auth) == "ignored"
        for _ in range(3):
            collector.step(0)
        receipt, = channel.take_receipts()
        event = json.loads((tmp_path / "public.jsonl").read_text())
        record = correction(event, receipt, "generated correction")
        collector.step(0)  # end, before service stop
        assert channel.submit(record, **auth) == "ignored"
        assert collector.pipelines[0].processors[0].personal is None
    finally:
        collector.stop()


def test_private_feedback_waits_for_step_and_rechecks_consent(tmp_path, nbest_guard, monkeypatch):
    auth, consent, _ = setup_stream(tmp_path, nbest_guard, 2)
    collector = Collector(parse(settings(), base_dir=tmp_path), log=lambda _: None).start()
    try:
        channel = collector.bind_corrections("typing", **auth, consent=consent)
        for _ in range(3):
            collector.step(0)
        receipt, = channel.take_receipts()
        record = correction(json.loads((tmp_path / "public.jsonl").read_text()), receipt, "private-label")
        proc = collector.pipelines[0].processors[0]
        personal = proc.personal
        processing, submitting, release = Event(), Event(), Event()
        original = proc.process

        def hold(items):
            processing.set()
            assert release.wait(5)
            return original(items)

        def submit():
            submitting.set()
            return channel.submit(record, **auth)

        monkeypatch.setattr(proc, "process", hold)
        with ThreadPoolExecutor(2) as pool:
            step = pool.submit(collector.step, 0)
            assert processing.wait(5)
            feedback = pool.submit(submit)
            try:
                assert submitting.wait(5) and not feedback.done()
                consent.withdraw()
            finally:
                release.set()
            step.result(5)
            assert feedback.result(5) == "ignored"
        assert personal.n_labels == personal.monitor.risk.n == 0
        assert proc.personal is None and channel.take_receipts() == []
    finally:
        collector.stop()


def test_only_bound_receiver_drives_profile_and_receipts(tmp_path, nbest_guard):
    auth, consent, _ = setup_stream(tmp_path, nbest_guard, 1)
    cfg = settings()
    cfg["receivers"]["other"] = {"type": "file", "paths": ["stream.jsonl"], "batch": 1,
                                  "stream_id": "src-0"}
    cfg["pipelines"]["typing"]["receivers"].append("other")
    auth["session"] = "src/src-0"
    collector = Collector(parse(cfg, base_dir=tmp_path), log=lambda _: None).start()
    try:
        channel = collector.bind_corrections("typing", **auth, consent=consent)
        for _ in range(3):
            collector.step(0)
        receipt, = channel.take_receipts()
        events = list(map(json.loads, (tmp_path / "public.jsonl").read_text().splitlines()))
        assert [ev["session"] for ev in events] == ["src/src-0"]
        other = {**events[0], "session": "other/src-0"}
        assert channel.submit(correction(other, receipt, "generated"), **auth) == "ignored"
        personal = collector.pipelines[0].processors[0].personal
        assert len(personal._pending) == 1
        with pytest.raises(ValueError, match="correction channel"):
            collector.pipelines[0].processors[0].feedback(auth["session"], receipt[1], "generated")
        assert personal.n_labels == personal.monitor.risk.n == 0
        record = correction(events[0], receipt, "generated")
        assert channel.submit(record, **auth) == "labelled"
        channel.close()
        assert channel.submit(record, **auth) == "ignored"
    finally:
        collector.stop()


def test_ambiguous_receiver_prefix_rejected_before_startup():
    cfg = settings()
    cfg["receivers"]["src"]["stream_id"] = "nested/stream"
    cfg["receivers"]["src/nested"] = {"type": "file", "paths": ["other.jsonl"], "stream_id": "stream"}
    cfg["pipelines"]["typing"]["receivers"].append("src/nested")
    with pytest.raises(ConfigError, match="ambiguous qualified correction sessions"):
        parse(cfg)
    # A slash inside the stream alone is unambiguous with independent receiver prefixes.
    cfg["receivers"]["other"] = cfg["receivers"].pop("src/nested")
    cfg["pipelines"]["typing"]["receivers"][-1] = "other"
    parse(cfg)
