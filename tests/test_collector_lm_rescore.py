"""Exercise the collector CLI with a generated LSL source and a real local guard and ranker."""

import hashlib
import json
import os
import struct
import subprocess
import threading
import time
import zipfile
import zlib

import pytest

from fidetype.adapters import lsl
from fidetype.cli import main
from fidetype.lm.ngram import CharNgramLM
from fidetype.trust.offer_provider import LocalRanker
from fidetype.trust.offer_provider_controls import check_evidence, measure
from test_offer_provider import calibrated  # noqa: F401 -- generated guard fixture
from test_trust_dropin import nbest_data


@pytest.fixture
def setup_session(calibrated, tmp_path):
    guard, _, offer = calibrated
    guard.save(tmp_path / "guard.json")
    model = tmp_path / "local.npz"
    CharNgramLM(order=2).train([offer[1][0]] * 3).save(model)
    xs, _ = nbest_data(300, 0)
    null = [("one", 0), ("two", 0)]
    batches = {k: [null] * 30 for k in ("lag", "sequence_shuffle")}
    provider = LocalRanker(model)
    report = measure(guard, provider, xs, null_inputs=batches)
    check_evidence(guard, provider, report)
    (tmp_path / "controls.json").write_text(json.dumps(report))
    commit = next(x for x in xs if guard._decide_quiet(x).action == "commit")
    cfg = {"service": {"log": "quiet", "latency": True, "metrics_file": "metrics.json"},
           "receivers": {"input": {"type": "lsl", "source_id": "generated"}},
           "processors": {"g": {"type": "guard", "guard": "guard.json"},
                          "rank": {"type": "lm_rescore", "model": "local.npz", "controls": "controls.json",
                                   "controls_sha256": hashlib.sha256((tmp_path / "controls.json").read_bytes()).hexdigest()}},
           "exporters": {"out": {"type": "stdout"}},
           "pipelines": {"live": {"receivers": ["input"], "processors": ["g", "rank"], "exporters": ["out"]}}}
    path = tmp_path / "collector.json"
    path.write_text(json.dumps(cfg))
    return path, cfg, [offer, commit, null]


def test_cli_rank_only_authorized_live_offers(setup_session, monkeypatch, capsys):
    path, _, samples = setup_session
    header = {"type": "header", "vocab": ["_", "a"], "vocab_type": "char"}
    batches = [[header]]
    for sample in samples:
        batches.append([{"type": "hypothesis", "is_final": True,
                         "nbest": [{"text": t, "score": s} for t, s in sample]}, {"type": "segment_end"}])
        batches.extend([[]] * 3)
    # A second header ends authorization even if the receiver reuses its stream id.
    batches.extend([[header], batches[1], [], [{"type": "end"}]])

    class Source:
        def __init__(self):
            self.batches = iter(batches)
            self.stats = lsl.SourceStats()

        def poll(self, timeout):
            events = next(self.batches)
            if not events:
                time.sleep(min(0.01, timeout))
            return events

        def close(self):
            pass

    monkeypatch.setattr(lsl, "pylsl_available", lambda: True)
    monkeypatch.setattr(lsl, "open_source", lambda *args, **kwargs: Source())
    calls = []
    rank = LocalRanker.rank

    def counted(self, choices, request):
        calls.append(choices)
        return rank(self, choices, request)

    monkeypatch.setattr(LocalRanker, "rank", counted)
    argv = ["collector", "--config", str(path)]

    def run(extra):
        assert main(argv + extra) == 0
        return [json.loads(s) for s in capsys.readouterr().out.splitlines()]

    baseline = run([])
    assert calls == []
    ranked = run(["--rank-local-offers"])
    assert [e["action"] for e in ranked] == ["OFFER", "COMMIT", "ABSTAIN", "OFFER"]
    assert calls == [tuple(baseline[0]["shown"])]
    assert sorted(ranked[0]["offer_display_order"]) == [0, 1]
    assert all("offer_display_order" not in ev for ev in ranked[1:])
    metrics = json.loads((path.parent / "metrics.json").read_text())
    assert metrics["pipelines"]["live"]["processors"]["rank"]["ranked"] == 1
    assert metrics["pipelines"]["live"]["latency_ms"]["decision_steps"] == 4
    for a, b in zip(baseline, ranked):
        for key in ("action", "config_id", "p_top1", "shown", "complete", "input", "seq"):
            assert a.get(key) == b.get(key)
    release = threading.Event()

    def delayed(self, choices, request):
        release.wait(2)
        return rank(self, choices, request)

    monkeypatch.setattr(LocalRanker, "rank", delayed)
    try:
        busy = run(["--rank-local-offers"])
        assert [ev["action"] for ev in busy] == [ev["action"] for ev in baseline]
        assert all("offer_display_order" not in ev for ev in busy)
    finally:
        release.set()
    monkeypatch.setattr(LocalRanker, "rank", counted)
    normal_batches = batches
    batches = [[header], [*normal_batches[1], {"type": lsl.LSL_STATUS, "status": "lost"}], [{"type": "end"}]]
    closed = run(["--rank-local-offers"])
    assert len(closed) == 1 and closed[0]["action"] == "OFFER" and "offer_display_order" not in closed[0]
    assert len(calls) == 1
    batches = normal_batches
    model = path.parent / "local.npz"
    original_model = model.read_bytes()
    with zipfile.ZipFile(model) as archive:
        member = archive.getinfo("header_json.npy")
    offset = member.header_offset
    name_size, extra_size = struct.unpack_from("<HH", original_model, offset + 26)
    block = offset + 30 + name_size + extra_size
    damaged = bytearray(original_model)
    damaged[block] |= 6  # Reserved block type in DEFLATE. Keep the ZIP directory intact.
    model.write_bytes(damaged)
    with pytest.raises(zlib.error):
        LocalRanker(model)
    damaged_run = run(["--rank-local-offers"])
    assert len(calls) == 1 and all("offer_display_order" not in ev for ev in damaged_run)
    assert [(ev["action"], ev["shown"], ev["input"]) for ev in damaged_run] == [
        (ev["action"], ev["shown"], ev["input"]) for ev in baseline]
    model.write_bytes(original_model)
    evidence = path.parent / "controls.json"
    changed = json.loads(evidence.read_text())
    changed["nulls"]["lag"][2] += 1
    evidence.write_text(json.dumps(changed))
    fallback = run(["--rank-local-offers"])
    assert len(calls) == 1 and all("offer_display_order" not in ev for ev in fallback)


def test_config_refuses_replay_adaptive_guard_and_text_suppression(setup_session, capsys):
    path, cfg, _ = setup_session
    for change in ("file", "online", "redact", "events"):
        candidate = json.loads(json.dumps(cfg))
        if change == "file":
            candidate["receivers"]["input"] = {"type": "file", "paths": ["saved.jsonl"]}
        elif change == "online":
            candidate["processors"]["g"]["online"] = "aci"
        elif change == "events":
            candidate["receivers"]["input"]["events"] = "unbound-by-name"
        else:
            candidate["processors"]["hide"] = {"type": "redact"}
            candidate["pipelines"]["live"]["processors"].append("hide")
        path.write_text(json.dumps(candidate))
        assert main(["collector", "--config", str(path), "--check"]) == 2
        assert "lm_rescore" in capsys.readouterr().err


@pytest.mark.parametrize("asset", ["local.npz", "controls.json"])
@pytest.mark.parametrize("writer", ["metrics", "jsonl", "os_text", "arrow", "parquet", "subject_index", "provenance",
                                    "session_template", "hard_link", "template_hard_link", "template_decoy"])
def test_cli_refuses_output_alias_before_opening_any_file(tmp_path, capsys, asset, writer):
    cfg = {"receivers": {"in": {"type": "lsl", "source_id": "generated", "stream_id": "generated"}},
           "processors": {"g": {"type": "guard", "guard": "guard.json"},
                          "r": {"type": "lm_rescore", "model": "local.npz", "controls": "controls.json",
                                "controls_sha256": "0" * 64}},
           "exporters": {"out": {"type": "stdout"}},
           "pipelines": {"p": {"receivers": ["in"], "processors": ["g", "r"], "exporters": ["out"]}}}
    for name in ("local.npz", "controls.json"):
        (tmp_path / name).write_bytes(name.encode())
    alias = "./" + asset
    if writer == "metrics":
        cfg["service"] = {"metrics_file": alias}
    elif writer == "subject_index":
        cfg["processors"]["index"] = {"type": "privacy", "subject_index": alias, "key_env": "GENERATED_UNUSED"}
        cfg["pipelines"]["p"]["processors"].append("index")
    elif writer == "provenance":
        cfg["processors"]["audit"] = {"type": "provenance", "path": alias}
        cfg["pipelines"]["p"]["processors"].append("audit")
    else:
        kind = writer
        if writer == "session_template":
            kind, alias = "jsonl", "{session}" + (tmp_path / asset).suffix
        elif writer in ("hard_link", "template_hard_link"):
            (tmp_path / "other.log").hardlink_to(tmp_path / asset)
            kind, alias = "jsonl", "other.log" if writer == "hard_link" else "{session}.log"
        elif writer == "template_decoy":
            kind, alias = "jsonl", "{session}.log"
            (tmp_path / "decoy.log").touch()
            try:
                (tmp_path / alias).symlink_to(tmp_path / "decoy.log")
            except OSError as exc:
                if os.name != "nt" or exc.winerror != 1314:
                    raise
                # Directory junctions exercise the same resolution order without symlink privileges.
                alias = "{session}/out.log"
                (tmp_path / "decoy").mkdir()
                subprocess.run(["cmd", "/c", "mklink", "/J", "{session}", "decoy"], cwd=tmp_path,
                               capture_output=True, check=True)
                (tmp_path / "generated").mkdir()
            (tmp_path / alias.replace("{session}", "generated")).hardlink_to(tmp_path / asset)
        cfg["exporters"]["out"] = {"type": kind, "path": alias}
    path = tmp_path / "collector.json"
    path.write_text(json.dumps(cfg))
    for flags in (["--check"], [], ["--rank-local-offers"]):
        assert main(["collector", "--config", str(path), *flags]) == 2
        assert "output aliases" in capsys.readouterr().err
        for name in ("local.npz", "controls.json"):
            assert (tmp_path / name).read_bytes() == name.encode()
