"""P14-109: join typing-page feedback rows to the decoder output (fidetype.typing_ui.feedback_join).

End to end on the synthetic source: ``fidetype live`` writes a stream and a decision log, the typing session
replays the log and records simulated user actions, the rows are exported and joined, and calibrate() runs.
"""

from __future__ import annotations

import json
import threading
from pathlib import Path

import pytest

from fidetype.typing_ui import feedback as F
from fidetype.typing_ui import feedback_join as J
from fidetype.typing_ui.session import TypingSession
from fidetype.typing_ui.sources import DecisionLogSource

N = 24


def _live(tmp: Path, name: str, *extra: str) -> tuple[Path, Path, list[str]]:
    from fidetype.live.__main__ import _open_source, _run_parser, main

    s, d = tmp / f"{name}.nts.jsonl", tmp / f"{name}.decisions.jsonl"
    argv = ["--source", "synthetic", "--utterances", str(N), "--seed", "7", "--speed", "0", *extra]
    assert main([*argv, "--out", str(s), "--decisions-out", str(d)]) == 0
    truth = [u.text for u in _open_source(_run_parser().parse_args(argv)).utterances]
    return s, d, truth


def _simulate(decisions: Path, truth: list[str], fb: Path) -> None:
    """Replay the decision log on the page and act as a user who knows the true text of each utterance."""
    w = F.FeedbackWriter(fb, fsync=False)
    sess = TypingSession(feedback=w)
    DecisionLogSource(decisions, interval_s=0, speed=0).run(sess, threading.Event())
    assert len(sess.entries) == len(truth)
    for e, t in zip(list(sess.entries), truth):
        if e.kind == "full" and e.committed == t:
            sess.act("accept", e.id)
        elif e.kind == "offer" and t in e.choices:
            sess.act("accept", e.id, choice=e.choices.index(t))
        else:
            sess.act("correct", e.id, text=t)
    w.close()


@pytest.fixture(scope="module")
def run(tmp_path_factory: pytest.TempPathFactory) -> dict:
    tmp = tmp_path_factory.mktemp("join")
    s, d, truth = _live(tmp, "a")
    fb = tmp / "a.feedback.jsonl"
    _simulate(d, truth, fb)
    rows = F.export_calibration(fb, min_reliability="low", unaudited_accepts=True)  # accepts too: a test of the join, not of the policy
    return {"tmp": tmp, "stream": s, "decisions": d, "truth": truth, "feedback": fb, "rows": rows}


def test_live_decisions_point_at_the_stream_records(run: dict) -> None:
    evs = [json.loads(x) for x in run["stream"].read_text(encoding="utf-8").splitlines()]
    sid = evs[0]["meta"]["stream.id"]
    hyps = {e["id"]: e for e in evs if e["type"] == "hypothesis"}
    for line in run["decisions"].read_text(encoding="utf-8").splitlines():
        inp = json.loads(line)["input"]
        assert inp["stream_id"] == sid
        assert J.hypothesis_sha256(hyps[inp["hypothesis_id"]]) == inp["hypothesis_sha256"]


def test_end_to_end_join_and_calibrate(run: dict) -> None:
    rows = run["rows"]
    assert len(rows) == N
    res = J.join(rows, J.stream_source(run["stream"]))
    rep = res.report
    assert rep["join_rate"] == 1.0 and rep["refused_by_reason"] == {}
    assert rep["joined_by_key"] == {"hash": N}
    assert all(isinstance(it["score"], float) for x in res.inputs for it in x)  # real scores, not texts
    # the same through calibrate_args (lookup)
    lk = J.make_lookup(J.stream_source(run["stream"]))
    inputs, texts = F.calibrate_args(rows, lookup=lk)
    assert texts == res.texts and len(inputs) == N
    # null inputs: the decoder output of a no-signal run with the same timing
    sn, _, _ = _live(run["tmp"], "null", "--null")
    null = J.stream_nbests(sn)
    assert len(null) == N
    from fidetype.trust import calibrate

    guard = calibrate(res.inputs, res.texts, input_kind="nbest", null_inputs=null, null_trials=50,
                      alpha=0.2, delta=0.2, seed=0)
    assert guard.input_kind == "nbest" and guard.config_id.startswith("tcfg-")


def test_two_runs_with_the_same_hypotheses_need_the_stream_id(run: dict) -> None:
    s2, _, _ = _live(run["tmp"], "b")  # same seed: the same hypothesis records, another stream id
    src = J.stream_source(run["stream"], s2)
    assert J.join(run["rows"], src).report["join_rate"] == 1.0
    stripped = [dict(r, ref=dict(r["ref"], input={k: v for k, v in r["ref"]["input"].items() if k != "stream_id"}))
                for r in run["rows"]]
    rep = J.join(stripped, src).report
    assert rep["joined"] == 0 and rep["refused_by_reason"] == {"ambiguous": N}


def test_two_recordings_with_the_same_session_join_by_run_and_hypothesis(tmp_path: Path) -> None:
    from fidetype.live.__main__ import main as live

    streams, rows = [], []
    for name in ("first", "second"):
        stream, decisions = tmp_path / f"{name}.nts.jsonl", tmp_path / f"{name}.decisions.jsonl"
        assert live(["--source", "synthetic", "--null", "--utterances", "1", "--speed", "0",
                     "--out", str(stream), "--decisions-out", str(decisions)]) == 0
        streams.append(stream)
        feedback = tmp_path / f"{name}.feedback.jsonl"
        _simulate(decisions, ["corrected text"], feedback)
        row, = F.export_calibration(feedback)
        inp = row["ref"]["input"]
        assert inp["stream_id"] == json.loads(stream.read_text(encoding="utf-8").splitlines()[0])["meta"]["stream.id"]
        del inp["hypothesis_sha256"]  # exercise the ID-only export
        rows.append(row)

    first, second = (row["ref"] for row in rows)
    assert first["session"] == second["session"]
    assert first["input"]["hypothesis_id"] == second["input"]["hypothesis_id"]
    assert first["input"]["stream_id"] != second["input"]["stream_id"]
    source = J.stream_source(*reversed(streams))
    joined = J.join(rows, source)
    assert joined.report["joined_by_key"] == {"recording+hypothesis": 2}
    assert [row["join"]["where"].split(":")[0] for row in joined.rows] == [s.name for s in streams]
    first["input"].pop("stream_id_kind")
    assert J.join([rows[0]], source).report["refused_by_reason"] == {"no_text_check": 1}


def test_text_mismatch_and_bad_refs_are_refused(run: dict) -> None:
    rows = [dict(r) for r in run["rows"]]
    i = next(k for k, r in enumerate(rows) if r["committed_text"])
    rows[i]["committed_text"] = "zz " + rows[i]["committed_text"]
    j = next(k for k, r in enumerate(rows) if k != i)
    rows[j]["ref"] = dict(rows[j]["ref"], input={"kind": "hypothesis", "hypothesis_id": "u1",
                                                 "hypothesis_sha256": "0" * 64})
    rows[(j + 1) % N if (j + 1) % N != i else (j + 2) % N]["ref"] = {"session": "default"}
    rows.append(dict(rows[0], text=None, id="x#0"))
    rep = J.join(rows, J.stream_source(run["stream"])).report
    assert rep["refused_by_reason"] == {"text_mismatch": 1, "no_match": 1, "no_ref": 1, "no_label": 1}
    assert rep["labelled"] == N and rep["joined"] == N - 3
    assert all("text" not in r for r in rep["refused"])  # ids and reasons only, no user text


def test_decision_log_without_scores_and_nbest_store(run: dict) -> None:
    rep = J.join(run["rows"], J.decision_log_source(run["decisions"])).report
    assert rep["refused_by_reason"] == {"no_nbest": N} and rep["notes"]
    evs = [json.loads(x) for x in run["stream"].read_text(encoding="utf-8").splitlines()]
    sid = evs[0]["meta"]["stream.id"]
    store = run["tmp"] / "a.nbest.jsonl"
    with open(store, "w", encoding="utf-8") as f:
        for e in evs:
            if e["type"] == "hypothesis":
                f.write(json.dumps(J.store_record(e["nbest"], stream_id=sid, hypothesis=e)) + "\n")
    res = J.join(run["rows"], J.nbest_store_source(store))
    assert res.report["join_rate"] == 1.0
    # a store and the stream hold the same output: two matches, so the row is refused (never guessed)
    rep2 = J.join(run["rows"], J.stream_source(run["stream"]), J.nbest_store_source(store)).report
    assert rep2["refused_by_reason"] == {"ambiguous": N}


def test_command_line(run: dict, capsys: pytest.CaptureFixture[str]) -> None:
    rows = run["tmp"] / "rows.jsonl"
    # the command line refuses rows marked unaudited_accepts (D-19), so it gets the default export (no accepts)
    cli_rows = F.export_calibration(run["feedback"])
    assert cli_rows and not any(r["export"]["unaudited_accepts"] for r in cli_rows)
    rows.write_text("".join(json.dumps(r) + "\n" for r in cli_rows), encoding="utf-8")
    out = run["tmp"] / "joined.jsonl"
    assert J.main([str(rows), "--stream", str(run["stream"]), "--out", str(out)]) == 0
    rep = json.loads(capsys.readouterr().out)
    assert rep["join_rate"] == 1.0
    first = json.loads(out.read_text(encoding="utf-8").splitlines()[0])
    assert first["input_kind"] == "nbest" and first["decoder_input"][0]["score"] is not None


def test_typing_page_live_source_keeps_the_stream(tmp_path: Path) -> None:
    from fidetype.typing_ui.sources import LiveSource

    s, fb = tmp_path / "ui.nts.jsonl", tmp_path / "ui.feedback.jsonl"
    w = F.FeedbackWriter(fb, fsync=False)
    sess = TypingSession(feedback=w)
    LiveSource(["--source", "synthetic", "--utterances", "4", "--speed", "0", "--out", str(s)]).run(
        sess, threading.Event())
    for e in list(sess.entries):
        sess.act("correct", e.id, text="the true text")  # labels only; the texts the page showed stay as they were
    w.close()
    rep = J.join(F.export_calibration(fb), J.stream_source(s)).report
    assert rep["labelled"] == 4 and rep["join_rate"] == 1.0
    # as `fidetype live`: --out S.jsonl writes the decision log S.decisions.jsonl by default (review 2026-12-01)
    dlog = tmp_path / "ui.nts.decisions.jsonl"
    assert dlog.exists()
    assert sum(json.loads(x)["type"] == "trust_decision" for x in dlog.read_text(encoding="utf-8").splitlines()) == 4



# ---------------------------------------------------------------------------
# unit tests on small hand-made files (review of f0712e2, 2026-12-01)
# ---------------------------------------------------------------------------

NB = [{"text": "the cat sat", "score": -1.0}, {"text": "the hat sat", "score": -2.5}, {"text": "a cat", "score": -4.0}]
SID = "stream-x"


def _row(rid: str = "r#0", *, text: str | None = "the cat sat", kind: str = "full", committed: str | None = None,
         choices: list[str] | None = None, inp: dict | None = None, session: str = "s1", seq: int = 0,
         utterance: int = 0) -> dict:
    return {"id": rid, "text": text, "kind": kind, "committed_text": committed, "choices": choices or [],
            "ref": {"session": session, "seq": seq, "utterance": utterance, "input": inp}}


def _jsonl(path: Path, evs: list[dict]) -> Path:
    path.write_text("".join(json.dumps(e) + "\n" for e in evs), encoding="utf-8")
    return path


def _hyp_stream(tmp: Path) -> tuple[Path, dict]:
    from fidetype.writer import hypothesis_event

    h = hypothesis_event(NB, is_final=True, id="u0", t_start=0.1, t_end=0.3)
    return _jsonl(tmp / "h.nts.jsonl", [{"type": "header", "meta": {"stream.id": SID}}, h, {"type": "end"}]), h


def _frames_stream(tmp: Path) -> Path:
    import math

    lp = [round(math.log(0.5), 6), None, round(math.log(0.5), 6)]
    evs: list[dict] = [{"type": "header", "meta": {"stream.id": SID}}]
    evs += [{"type": "frame", "t": t, "log_probs": lp} for t in (0.1, 0.2, 0.3)]
    evs.append({"type": "segment_end", "t": 0.3})
    evs += [{"type": "frame", "t": t, "log_probs": lp} for t in (1.0, 1.1)]
    evs += [{"type": "segment_end", "t": 1.1}, {"type": "end"}]
    return _jsonl(tmp / "f.nts.jsonl", evs)


def _frames_inp(t0: float = 0.1, t1: float = 0.3, sid: str | None = SID) -> dict:
    inp = {"kind": "frames", "frame_range": [0, 3], "t_range": [t0, t1]}
    return {**inp, "stream_id": sid} if sid else inp


def _collect(path: Path, events: list[dict], *, append: bool = False, types: tuple[str, ...] = ("*",)) -> None:
    from fidetype.collector.exporters import JsonlExporter

    exporter = JsonlExporter("archive", lambda _: None, path, list(types), append=append)
    exporter.start()
    try:
        exporter.deliver([("same-receiver", event) for event in events])
    finally:
        exporter.stop()


def test_join_appended_collector_streams_through_cli(run: dict, tmp_path: Path) -> None:
    from fidetype.typing_ui.feedback_replay import ReplayError, _final_stream

    second, decisions, truth = _live(tmp_path, "second", "--seed", "9")
    feedback = tmp_path / "second.feedback.jsonl"
    _simulate(decisions, truth, feedback)
    archive = tmp_path / "collector.jsonl"
    rows = []
    expected = {}
    runs = [(run["stream"], run["feedback"], run["decisions"]), (second, feedback, decisions)]
    for i, (stream, actions, log) in enumerate(runs):
        events = [json.loads(line) for line in stream.read_text(encoding="utf-8").splitlines()]
        # A passthrough guard can emit its final decision after the input end.
        last_decision = json.loads(log.read_text(encoding="utf-8").splitlines()[-1])
        assert events[-1]["type"] == "end" and last_decision["type"] == "trust_decision"
        _collect(archive, [*events, last_decision], append=bool(i))
        labels = F.export_calibration(actions)
        assert labels
        rows.extend(labels)
        sid = events[0]["meta"]["stream.id"]
        for event in events:
            if event["type"] == "hypothesis":
                expected[sid, event["id"]] = event["nbest"]

    report, output = tmp_path / "report.json", tmp_path / "joined.jsonl"
    assert J.main([str(_jsonl(tmp_path / "labels.jsonl", rows)), "--stream", str(archive),
                   "--report", str(report), "--out", str(output)]) == 0
    assert json.loads(report.read_text(encoding="utf-8"))["joined_by_key"] == {"hash": len(rows)}
    joined = [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()]
    assert len(joined) == len(rows)
    for item, label in zip(joined, rows):
        ref = label["ref"]["input"]
        assert item["decoder_input"] == expected[ref["stream_id"], ref["hypothesis_id"]]
    # The offline guard check still requires one stream for each evaluation role.
    with pytest.raises(ReplayError, match="one header"):
        _final_stream(archive)


def test_multi_stream_hypothesis_needs_matching_stream_and_record(tmp_path: Path) -> None:
    single, h = _hyp_stream(tmp_path)
    header = {"type": "header", "meta": {"stream.id": "second"}}
    other = dict(h, nbest=[dict(NB[0], score=-1.5), *NB[1:]])
    first = [json.loads(line) for line in single.read_text(encoding="utf-8").splitlines()]
    archive = _jsonl(tmp_path / "two.jsonl", [*first, header, other, {"type": "end"}])
    ref = {"kind": "hypothesis", "hypothesis_id": "u0"}
    hashed = dict(ref, hypothesis_sha256=J.hypothesis_sha256(h))
    rows = [_row("first", committed=NB[0]["text"], inp=dict(ref, stream_id=SID)),
            _row("second", committed=NB[0]["text"], inp=dict(ref, stream_id="second")),
            _row("wrong-scope", inp=dict(hashed, stream_id="second")),
            _row("unknown", inp=dict(hashed, stream_id="another")),
            _row("missing", session=SID, committed=NB[0]["text"], inp=hashed)]
    result = J.join(rows, J.stream_source(archive))
    assert result.inputs == [h["nbest"], other["nbest"]]
    assert result.report["refused_by_reason"] == {"no_match": 2, "weak_key": 1}
    # A duplicate of the same record in a single-stream file cannot resolve a missing stream ID.
    assert J.join(rows[-1:], J.stream_source(archive, single)).report["refused_by_reason"] == {"ambiguous": 1}


def test_multi_stream_frames_with_identical_ranges(tmp_path: Path) -> None:
    events = []
    for sid, probs in ((SID, [0.0, None]), ("second", [None, 0.0])):
        events.append({"type": "header", "meta": {"stream.id": sid}})
        events.extend({"type": "frame", "t": t, "log_probs": probs} for t in (0.1, 0.2, 0.3))
        events.append({"type": "end"})
    lookup = J.make_lookup(J.stream_source(_jsonl(tmp_path / "frames.jsonl", events)), kind="logits")
    assert lookup(_row(inp=_frames_inp(sid="second"))).tolist() == [[-float("inf"), 0.0]] * 3
    assert lookup(_row(inp=_frames_inp())).tolist() == [[0.0, -float("inf")]] * 3
    assert lookup(_row(inp=_frames_inp(sid=None))) is None
    assert lookup.report()["refused_by_reason"] == {"ambiguous": 1}


@pytest.mark.parametrize("bad_layout", ["missing-id", "duplicate-id", "overlap", "no-end", "trailing-event"])
def test_unsafe_multi_stream_file_is_refused_in_full(tmp_path: Path, bad_layout: str) -> None:
    single, h = _hyp_stream(tmp_path)
    first = [json.loads(line) for line in single.read_text(encoding="utf-8").splitlines()]
    second_id = {"missing-id": None, "duplicate-id": SID}.get(bad_layout, "second")
    second = [{"type": "header", "meta": {"stream.id": second_id}}, h, {"type": "end"}]
    if bad_layout == "overlap":
        first.pop()
        second.append({"type": "end"})
    elif bad_layout == "no-end":
        second.pop()
    elif bad_layout == "trailing-event":
        second.append(h)
    source = J.stream_source(_jsonl(tmp_path / "bad.jsonl", first + second))
    row = _row(inp={"kind": "hypothesis", "stream_id": SID, "hypothesis_sha256": J.hypothesis_sha256(h)})
    report = J.join([row], source).report
    assert report["refused_by_reason"] == {"no_match": 1}
    assert any("file not used" in note for note in report["notes"])


@pytest.mark.parametrize("layout", ["filtered", "corrupt-header", "corrupt-without-end", "extra-end", "before-header"])
def test_missing_boundary_cannot_assign_scores_to_surviving_header(tmp_path: Path, layout: str) -> None:
    single, h = _hyp_stream(tmp_path)
    first = [json.loads(line) for line in single.read_text(encoding="utf-8").splitlines()]
    other = dict(h, id="foreign")
    second = [dict(first[0], meta={"stream.id": "second"}), other, {"type": "end"}]
    archive = tmp_path / "collector.jsonl"
    _collect(archive, first)
    if layout == "filtered":
        _collect(archive, second, append=True, types=("hypothesis", "end"))
    elif layout.startswith("corrupt"):
        if layout == "corrupt-without-end":
            _collect(archive, first[:-1])
        with archive.open("a", encoding="utf-8") as f:
            f.write('{"type":"hea\n')
        _collect(archive, second[1:], append=True)
    elif layout == "extra-end":
        _collect(archive, [{"type": "end"}], append=True)
    else:
        _collect(archive, [other, *first])
    rows = [_row(inp={"kind": "hypothesis", "stream_id": SID, "hypothesis_sha256": J.hypothesis_sha256(record)})
            for record in (h, other)]
    report = J.join(rows, J.stream_source(archive)).report
    assert report["refused_by_reason"] == {"no_match": 2}
    assert any("file not used" in note for note in report["notes"])


def test_open_single_stream_still_joins_without_stream_id(tmp_path: Path) -> None:
    path, h = _hyp_stream(tmp_path)
    _jsonl(path, [{"type": "header"}, h])
    row = _row(inp={"kind": "hypothesis", "hypothesis_sha256": J.hypothesis_sha256(h)})
    assert J.join([row], J.stream_source(path)).inputs == [h["nbest"]]


def test_frames_key_strength_and_t_range_tolerance(tmp_path: Path) -> None:
    src = J.stream_source(_frames_stream(tmp_path))
    no_text = dict(text="the cat sat")
    lk = J.make_lookup(src, kind="logits")
    m = lk(_row("a", inp=_frames_inp(), **no_text))  # no shown text, frames+stream: strong, kept
    assert m is not None and m.shape == (3, 3)
    assert lk(_row("b", inp=_frames_inp(sid=None), **no_text)) is None  # frames alone: weak, no text
    assert lk(_row("c", inp=_frames_inp(0.1 + 1e-10, 0.3 - 1e-10), **no_text)) is not None  # within 1e-9
    assert lk(_row("d", inp=_frames_inp(0.1 + 1e-6), **no_text)) is None  # outside the tolerance
    assert lk(_row("e", inp=_frames_inp(sid="other"), **no_text)) is None  # another stream
    rep = lk.report()
    assert rep["joined_by_key"] == {"frames+stream": 2}
    assert rep["refused_by_reason"] == {"no_text_check": 1, "no_match": 2}


def test_frames_key_kind_mismatch_and_decode_fn(tmp_path: Path) -> None:
    src = J.stream_source(_frames_stream(tmp_path))
    shown = _row("a", committed="the cat sat", inp=_frames_inp(sid=None))
    rep = J.join([shown], src, kind="nbest").report
    assert rep["refused_by_reason"] == {"kind_mismatch": 1}
    rep = J.join([shown], src, kind="logits").report  # a (T, V) input needs decode_fn for the text check
    assert rep["refused_by_reason"] == {"no_text_check": 1}
    res = J.join([shown], src, kind="logits", decode_fn=lambda m: [("the cat sat", -1.0), ("a cat", -3.0)])
    assert res.report["joined_by_key"] == {"frames": 1} and res.rows[0]["join"]["text_check"] == "passed"
    rep = J.join([shown], src, kind="logits", decode_fn=lambda m: "a dog").report
    assert rep["refused_by_reason"] == {"text_mismatch": 1}


def test_prefix_commit_check(tmp_path: Path) -> None:
    s, h = _hyp_stream(tmp_path)
    inp = {"kind": "hypothesis", "hypothesis_id": "u0", "hypothesis_sha256": J.hypothesis_sha256(h), "stream_id": SID}
    rows = [_row("first", kind="prefix", committed="the", inp=inp),
            _row("two", kind="prefix", committed="the  cat", inp=inp),  # white space is normalised
            _row("partial", kind="prefix", committed="the ca", inp=inp),
            _row("case", kind="prefix", committed="The", inp=inp)]
    res = J.join(rows, J.stream_source(s))
    assert [r["id"] for r in res.rows] == ["first", "two"]
    assert res.report["refused_by_reason"] == {"text_mismatch": 2}


def test_offer_with_a_foreign_choice_is_refused(tmp_path: Path) -> None:
    s, h = _hyp_stream(tmp_path)
    inp = {"kind": "hypothesis", "hypothesis_id": "u0", "hypothesis_sha256": J.hypothesis_sha256(h)}
    ok = _row("ok", kind="offer", choices=["the cat sat", "the hat sat"], inp=inp)
    bad = _row("bad", kind="offer", choices=["the cat sat", "a dog"], inp=inp)
    res = J.join([ok, bad], J.stream_source(s))
    assert [r["id"] for r in res.rows] == ["ok"] and res.report["refused_by_reason"] == {"text_mismatch": 1}


def test_wrong_hypothesis_id_with_correct_sha_is_no_match(tmp_path: Path) -> None:
    s, h = _hyp_stream(tmp_path)
    inp = {"kind": "hypothesis", "hypothesis_id": "u9", "hypothesis_sha256": J.hypothesis_sha256(h)}
    rep = J.join([_row(committed="the cat sat", inp=inp)], J.stream_source(s)).report
    assert rep["refused_by_reason"] == {"no_match": 1}


def test_store_session_seq_utterance_key(tmp_path: Path) -> None:
    store = _jsonl(tmp_path / "s.nbest.jsonl", [J.store_record(NB, session="s1", seq=3, utterance=0, stream_id=SID)])
    src = J.nbest_store_source(store)
    ok = _row("ok", committed="the cat sat", seq=3, inp={"kind": "hypothesis"})
    other = _row("other", committed="the cat sat", seq=4, inp={"kind": "hypothesis"})
    wrong_sid = _row("sid", committed="the cat sat", seq=3, inp={"kind": "hypothesis", "stream_id": "other"})
    bad_seq = _row("bool", committed="the cat sat", inp={"kind": "hypothesis"})
    bad_seq["ref"]["seq"] = True
    no_text = _row("none", seq=3, inp={"kind": "hypothesis"})  # weak key and no shown text
    res = J.join([ok, other, wrong_sid, bad_seq, no_text], src)
    assert [r["id"] for r in res.rows] == ["ok"] and res.report["joined_by_key"] == {"id": 1}
    assert res.report["refused_by_reason"] == {"no_match": 2, "weak_key": 1, "no_text_check": 1}


def test_store_nbest_must_equal_the_hashed_record(tmp_path: Path) -> None:
    _, h = _hyp_stream(tmp_path)
    sha = J.hypothesis_sha256(h)
    swapped = [dict(NB[0], score=-9.0), *NB[1:]]
    renamed = [dict(NB[0], text="the bat sat"), *NB[1:]]
    for nb, reason in ((NB, None), (swapped, "record_mismatch"), (renamed, "record_mismatch")):
        store = _jsonl(tmp_path / "m.nbest.jsonl", [J.store_record(nb, stream_id=SID, hypothesis=h)])
        res = J.join([_row(committed="the hat sat", inp={"kind": "hypothesis", "hypothesis_sha256": sha})],
                     J.nbest_store_source(store))
        assert res.report["refused_by_reason"] == ({reason: 1} if reason else {})
        if reason is None:
            assert res.report["joined_by_key"] == {"hash": 1} and res.inputs[0] == NB
    # the session key checks a carried record too
    store = _jsonl(tmp_path / "m2.nbest.jsonl", [J.store_record(swapped, session="s1", seq=0, utterance=0,
                                                                 hypothesis=h)])
    rep = J.join([_row(committed="the cat sat", inp={"kind": "hypothesis"})], J.nbest_store_source(store)).report
    assert rep["refused_by_reason"] == {"record_mismatch": 1}


def test_decision_log_key_is_weak_unless_it_carries_the_record(tmp_path: Path) -> None:
    _, h = _hyp_stream(tmp_path)
    sha = J.hypothesis_sha256(h)
    inp = {"kind": "hypothesis", "hypothesis_id": "u0", "hypothesis_sha256": sha}
    dec = {"type": "trust_decision", "is_final": True, "session": "s1", "seq": 0, "utterance": 0, "input": inp,
           "nbest": NB}
    shown, silent = _row("shown", committed="the cat sat", inp=inp), _row("silent", inp=inp)
    # no record in the log: the sha is not checked, so the key is "decision" (weak)
    res = J.join([shown, silent], J.decision_log_source(_jsonl(tmp_path / "d1.jsonl", [dec])))
    assert res.report["joined_by_key"] == {"decision": 1}
    assert res.report["refused_by_reason"] == {"no_text_check": 1}
    # the log carries the record and its hash matches: strong
    res = J.join([shown, silent], J.decision_log_source(_jsonl(tmp_path / "d2.jsonl", [dict(dec, hypothesis=h)])))
    assert res.report["joined_by_key"] == {"hash": 2}
    # a carried record that does not hash to the key: no match
    other = dict(h, t_end=9.0)
    rep = J.join([shown], J.decision_log_source(_jsonl(tmp_path / "d3.jsonl", [dict(dec, hypothesis=other)]))).report
    assert rep["refused_by_reason"] == {"no_match": 1}
    # a carried record whose n-best disagrees with the decision's nbest
    bad = dict(dec, hypothesis=h, nbest=[dict(NB[0], score=0.0), *NB[1:]])
    rep = J.join([shown], J.decision_log_source(_jsonl(tmp_path / "d4.jsonl", [bad]))).report
    assert rep["refused_by_reason"] == {"record_mismatch": 1}


def test_writer_writes_exactly_the_hashed_record(tmp_path: Path) -> None:
    from fidetype.live.runner import hypothesis_record, record_sha256
    from fidetype.writer import StreamWriter

    nb = [{"text": "hi", "score": -1, "char_confidences": [1, 0.5]}, {"text": "ho", "score": -2}]
    rec = hypothesis_record(nb, "u0", 0.1, 0.25)
    p = tmp_path / "w.nts.jsonl"
    with StreamWriter(p, vocab=[], blank_id=None, source="test") as w:
        assert w.write_hypothesis(rec) == "u0"
        with pytest.raises(ValueError):
            w.write_hypothesis(rec)  # the id is used
        with pytest.raises(ValueError):
            w.write_hypothesis(dict(rec, id="u1", nbest=[{"text": "hi", "score": "x"}]))  # not a built record
        with pytest.raises(ValueError):
            w.write_hypothesis(dict(rec, id="u2", extra=1))
        w.hypothesis(nb, is_final=True, id="u3", t_start=0.1, t_end=0.25)
    lines = p.read_text(encoding="utf-8").splitlines()
    written = [json.loads(x) for x in lines if json.loads(x)["type"] == "hypothesis"]
    assert written[0] == rec and J.hypothesis_sha256(written[0]) == record_sha256(rec)
    assert written[1] == dict(rec, id="u3")  # hypothesis() and hypothesis_record() build the same record
    raw = next(x for x in lines if '"hypothesis"' in x)
    import hashlib

    assert hashlib.sha256(raw.encode("utf-8")).hexdigest() != record_sha256(rec)  # not a hash of the raw line
