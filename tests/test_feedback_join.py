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
    rows = F.export_calibration(fb, min_reliability="low")  # accepts too: a test of the join, not of the policy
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
    rows.write_text("".join(json.dumps(r) + "\n" for r in run["rows"]), encoding="utf-8")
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
