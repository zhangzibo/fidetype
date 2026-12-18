"""Offline generated logs. No collector or process probes."""

import json
from pathlib import Path
import runpy

import pytest

audit = runpy.run_path(str(Path(__file__).with_name("audit_recovery.py")))["audit"]


def decision(i, transport, start=0):
    return dict(type="trust_decision", is_final=True, action="COMMIT",
                session=transport + "/synthetic", shown=[chr(97 + (start+i) % 26)],
                seq=i, utterance=i)


def lines(rows):
    return b"".join(json.dumps(row).encode() + b"\n" for row in rows)


def fixture(root, *, start=0, registered=False, status="running"):
    n = 181 if registered else 4
    epoch = 2 if start else 1
    state = dict(epoch=epoch, revision="a"*40, completed=start+n, status=status,
                 source_resumes=2 if registered else 1, client_resumes=2 if registered else 1,
                 lsl_resumes=1, mode="registered" if registered else "smoke")
    (root / "state.json").write_text(json.dumps(state))
    folder = root / f"epoch-{epoch}"
    folder.mkdir()
    d, r = folder / "decisions.jsonl", folder / "rss.jsonl"
    d.write_bytes(lines(decision(i, t, start) for i in range(n) for t in ("ws", "lsl")))
    r.write_bytes(lines([j, None if j == 0 else 100] for j in range(31 if registered else 4)))
    return d, r


def test_registered_boundaries_and_no_rewrites(tmp_path):
    d, r = fixture(tmp_path, registered=True)
    before = {p: p.read_bytes() for p in (d, r, tmp_path / "state.json")}
    result = audit(tmp_path)
    assert result["saved_pairs_in_epoch"] == 181
    assert result["saved_rss_rows"] == 31 and result["unavailable_rss"] == 1
    assert result["remaining_pairs"] == 8459
    assert all(p.read_bytes() == raw for p, raw in before.items())


def test_resumed_local_numbering_global_letters(tmp_path):
    fixture(tmp_path, start=1, status="paused")
    for wrong in (None, 0, True, 2):
        with pytest.raises(ValueError):
            audit(tmp_path, wrong)
    result = audit(tmp_path, 1)
    assert result["remaining_pairs"] == 1 and result["saved_pairs_in_epoch"] == 4


@pytest.mark.parametrize("count", [0, 1, 2])
def test_uncheckpointed_append_never_advances_progress(tmp_path, count):
    d, r = fixture(tmp_path)
    tail = [decision(4, t) for t in ("ws", "lsl")][:count]
    d.write_bytes(d.read_bytes() + lines(tail) + (b"{" if count < 2 else b""))
    if count == 2:
        r.write_bytes(r.read_bytes() + lines([[4, 105]]))
    report = audit(tmp_path)
    assert report["unsaved_decisions"] == count
    assert report["unsaved_rss"] == (count == 2)
    assert report["torn_append"] == (count < 2)
    assert report["remaining_pairs"] == 2 and report["saved_rss_rows"] == 4


@pytest.mark.parametrize("change", [dict(session="ws/synthetic"), dict(seq=True),
                                    dict(utterance=0), dict(shown=["a"]), dict(ws_seq=4),
                                    dict(action="ABSTAIN"), dict(is_final=1)])
def test_identity(tmp_path, change):
    d, _ = fixture(tmp_path)
    rows = list(map(json.loads, d.read_bytes().splitlines()))
    rows[3].update(change)
    d.write_bytes(lines(rows))
    with pytest.raises(ValueError):
        audit(tmp_path)


@pytest.mark.parametrize("case", ["short", "torn", "missing", "rss_order", "nan", "extra_rss",
                                  "extra_pair", "paused_tail", "source_resumes", "client_resumes",
                                  "lsl_resumes", "failed"])
def test_inconsistent_evidence(tmp_path, case):
    d, r = fixture(tmp_path, status="paused" if case == "paused_tail" else "running")
    if case == "short":
        d.write_bytes(lines([decision(0, "ws")]))
    elif case == "torn":
        d.write_bytes(d.read_bytes()[:-1])
    elif case == "missing":
        r.write_bytes(b"")
    elif case in ("rss_order", "nan"):
        r.write_bytes(lines([[0, 100], [2, 101], [1 if case == "rss_order" else 2, 100],
                             [3, float("nan") if case == "nan" else 104]]))
    elif case == "extra_rss":
        r.write_bytes(r.read_bytes() + lines([[4, 100]]))
    elif case in ("extra_pair", "paused_tail"):
        tail = [decision(4, "ws")]
        if case == "extra_pair":
            tail.extend([decision(4, "lsl"), decision(5, "ws")])
        d.write_bytes(d.read_bytes() + lines(tail))
    else:
        p = tmp_path / "state.json"
        state = json.loads(p.read_bytes())
        if case == "failed":
            state["status"] = "failed"
        else:
            state[case] = 0
        p.write_text(json.dumps(state))
    with pytest.raises(ValueError):
        audit(tmp_path)
