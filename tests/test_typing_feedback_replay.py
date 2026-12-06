"""Offline replay through the page, exporter, scored hypothesis join and native update gate."""

import json

import numpy as np
import pytest

from fidetype.live.runner import hypothesis_record
from fidetype.trust import calibrate, load
from fidetype.trust.adaptive import GuardedUpdateLoop
from fidetype.typing_ui.feedback import FeedbackWriter, export_calibration
from fidetype.typing_ui.feedback_join import hypothesis_sha256
from fidetype.typing_ui.feedback_replay import ReplayError, main, replay
from fidetype.typing_ui.session import TypingSession
from test_trust_dropin import nbest_data, noise_nbest


def _stream(path, stream_id, xs):
    records = [hypothesis_record([{"text": text, "score": score} for text, score in x], f"u{i}", i, i + 1)
               for i, x in enumerate(xs)]
    header = {"type": "header", "meta": {"stream.id": stream_id}}
    path.write_text("".join(json.dumps(r) + "\n" for r in [header, *records]), encoding="utf-8")
    return records


def _entry(page, guard, record):
    ref = {"stream_id": "check", "hypothesis_id": record["id"], "hypothesis_sha256": hypothesis_sha256(record)}
    return page.add_decision(guard.decide(record["nbest"], input_ref=ref).event)


@pytest.fixture(scope="module")
def files(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("page")
    rng = np.random.default_rng(2)
    noise = [noise_nbest(rng) for _ in range(60)]
    paths = {name: tmp / name for name in ("champion", "candidate", "stream", "null_stream", "feedback")}
    for name, seed in (("champion", 0), ("candidate", 7)):
        xs, ts = nbest_data(300, seed)
        guard = calibrate(xs, ts, null_inputs=noise, null_trials=60, decoder_name="test-nbest", decoder_version="1")
        guard.save(paths[name])
    _stream(paths["null_stream"], "null", [noise_nbest(rng) for _ in range(60)])
    xs, ts = nbest_data(120, 50)
    records = _stream(paths["stream"], "check", xs)
    live = load(paths["champion"])
    writer = FeedbackWriter(paths["feedback"], fsync=False)
    page = TypingSession(feedback=writer)
    commit_count = 0
    chose_offer = False
    try:
        for r, truth in zip(records, ts):
            entry = _entry(page, live, r)
            if entry.kind == "full":
                commit_count += 1
                if commit_count <= 2:
                    page.act("accept" if commit_count == 1 else "delete", entry.id)
                    continue
            elif entry.kind == "offer" and not chose_offer and truth in entry.choices:
                page.act("accept", entry.id, choice=entry.choices.index(truth))
                chose_offer = True
                continue
            page.act("correct", entry.id, text=truth)
    finally:
        writer.close()
    assert commit_count > 2 and chose_offer
    return paths


def test_export_to_gate_via_documented_entry_point(files, capsys, monkeypatch):
    saved = {k: p.read_bytes() for k, p in files.items()}
    rows = export_calibration(files["feedback"], include_unknown=True)
    accept, = [r for r in rows if r["action"] == "accepted"]
    delete, = [r for r in rows if r["action"] == "deleted"]
    assert accept["text"] is None and accept["feedback_wrong"] is None
    assert delete["text"] is None and delete["feedback_wrong"] == 1
    assert any(r["action"] == "corrected" and r["feedback_wrong"] == 1 for r in rows)
    received = []
    add = GuardedUpdateLoop.add_check_item

    def observe(loop, *args, **kwargs):
        received.append((kwargs["truth"], list(kwargs["not_truth"])))
        return add(loop, *args, **kwargs)

    monkeypatch.setattr(GuardedUpdateLoop, "add_check_item", observe)
    assert main([str(files["feedback"]), "--stream", str(files["stream"]), "--null-stream", str(files["null_stream"]),
                 "--champion", str(files["champion"]), "--candidate", str(files["candidate"])]) == 0
    report = json.loads(capsys.readouterr().out)
    assert (report["decisions"], report["known_text"], report["rejection_only"]) == (120, 118, 1)
    assert report["accepted"] and not report["reasons"]
    assert report["feasible"] and report["block_commits"] > 0
    assert received == [(r["text"], [r["committed_text"]] if r is delete else []) for r in rows]
    assert {k: p.read_bytes() for k, p in files.items()} == saved


def test_gate_uses_corrected_text(files, tmp_path):
    # Keep every scored input. Record a different correction for every item on a fresh page.
    changed = tmp_path / "changed"
    writer = FeedbackWriter(changed, fsync=False)
    page = TypingSession(feedback=writer)
    live = load(files["champion"])
    try:
        for line in files["stream"].read_text(encoding="utf-8").splitlines()[1:]:
            r = json.loads(line)
            page.act("correct", _entry(page, live, r).id, text="a different intended sentence")
    finally:
        writer.close()
    # Simulate a decoder that also emits confident texts on no-signal input.
    # Only change the feedback between proposals; the native null gate sees the same controls.
    false_signal = tmp_path / "overconfident"
    _stream(false_signal, "overconfident-null", nbest_data(60, 111)[0])
    check = {**files, "null_stream": false_signal}
    original = replay(**check)
    assert not original["accepted"] and any("null controls failed" in r for r in original["reasons"])
    result = replay(**{**check, "feedback": changed})
    assert result["known_text"] == result["decisions"] == 120
    assert result["accepted"] and result["block_commits"] == 0


@pytest.mark.parametrize("failure", ["hash", "missing", "repeated", "champion", "null"])
def test_refuse_unmatched_check_blocks(files, tmp_path, failure):
    args = files.copy()
    records = [json.loads(s) for s in files["feedback"].read_text(encoding="utf-8").splitlines()]
    if failure == "hash":
        records[-1]["decision"]["input"]["hypothesis_sha256"] = "0" * 64
        why = "no_match"
    elif failure == "missing":
        records = [r for r in records if r["entry"] != records[-1]["entry"]]
        why = "cover every"
    elif failure == "repeated":
        records.append({**records[-1], "page_session": "another-page"})
        why = "same final hypothesis"
    elif failure == "champion":
        args["champion"], args["candidate"] = args["candidate"], args["champion"]
        why = "supplied champion"
    else:
        args["null_stream"] = files["stream"]
        why = "separate streams"
    args["feedback"] = tmp_path / "feedback"
    args["feedback"].write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    with pytest.raises(ReplayError, match=why):
        replay(**args)


def test_torn_feedback_revision_refuses_gate(files, tmp_path):
    path = tmp_path / "torn"
    path.write_bytes(files["feedback"].read_bytes() + b'{"rev":')
    with pytest.raises(ValueError, match="Unreadable feedback"):
        replay(**{**files, "feedback": path})


@pytest.mark.parametrize("copied", ["one", "all"])
def test_check_records_in_independently_named_null_stream(files, tmp_path, copied):
    checked = files["stream"].read_text(encoding="utf-8").splitlines()[1:]
    controls = files["null_stream"].read_text(encoding="utf-8").splitlines()
    # Change serialization without changing the canonical hypothesis.
    copied_records = [json.dumps(json.loads(s), sort_keys=True) for s in checked]
    lines = controls + copied_records[:1] if copied == "one" else controls[:1] + copied_records
    null = tmp_path / "overlap"
    null.write_text("\n".join(lines) + "\n", encoding="utf-8")
    with pytest.raises(ReplayError, match="share a final hypothesis"):
        replay(**{**files, "null_stream": null})


def test_prompt_link_preserves_user_evidence(files, tmp_path, monkeypatch):
    prompt = "independent prompted sentence"
    rows = export_calibration(files["feedback"], include_unknown=True)
    assert {"accepted", "corrected", "typed_myself", "chose_offer", "deleted"} <= {r["action"] for r in rows}
    path = tmp_path / "check-feedback"
    with path.open("w", encoding="utf-8") as f:
        for line in files["feedback"].read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            r["check"] = {"source": "prompted-truth", "prompt": prompt, "truth": prompt, "id": r["entry"],
                          "link": "sure" if r["action"] == "accepted" else "uncertain"}
            f.write(json.dumps(r) + "\n")

    received = []
    add = GuardedUpdateLoop.add_check_item

    def observe(loop, *args, **kwargs):
        received.append(kwargs["truth"])
        return add(loop, *args, **kwargs)

    monkeypatch.setattr(GuardedUpdateLoop, "add_check_item", observe)
    result = replay(**{**files, "feedback": path})
    assert result["known_text"] == 119 and result["rejection_only"] == 1
    assert received == [prompt if r["action"] == "accepted" else r["text"] for r in rows]


def test_raised_reliability_cannot_promote_an_accept(files, tmp_path):
    path = tmp_path / "invalid-label"
    with path.open("w", encoding="utf-8") as f:
        for line in files["feedback"].read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            if r["action"] == "accepted":
                r["label"]["reliability"] = "high"
            f.write(json.dumps(r) + "\n")
    with pytest.raises(ReplayError, match="label disagrees"):
        replay(**{**files, "feedback": path})
