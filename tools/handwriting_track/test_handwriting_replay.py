"""Public role metadata and generated, in-memory counts, readouts and references."""

from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import Mock

import numpy as np
import pytest
from fidetype import trust

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.handwriting_track import prepare, replay as r  # noqa: E402
from tools.handwriting_track.word_guard import Readout, Report  # noqa: E402


X = np.arange(12 * 192, dtype=np.uint16).reshape(12, 192).astype(np.uint8)
LP = np.full((len(X), 98), -np.log(98), dtype=np.float32)


def rows():
    entries = prepare._entries()
    groups = list(dict.fromkeys(e["g"] for e in entries))
    return tuple(prepare.VerifiedTrial(**e, session_index=groups.index(e["g"]),
                                       n_write=len(X), frames=len(X), sha256=sha256(X.tobytes()).hexdigest())
                 for e in entries if e["s"] == "test")


def report(status):
    refused = status == "refused"
    controls = tuple(trust.ControlResult(k, "", 300, 16 if refused else 0, 15)
                     for k in ("uniform", "shuffled"))
    return Report(status, "commit" if refused else None, (31, 47, 46), status != "vacuous",
                  np.inf if status == "vacuous" else .8, 0, 0, controls)


def test_pinned_split_historical_order_and_sealing():
    trials = rows()
    calls = []
    result = Readout("x", "x", "withhold", None)

    def infer(x, session):
        row = trials[len(calls) // 3]
        seed = int.from_bytes(sha256(row.h.encode()).digest()[:4], "big")
        order = np.random.default_rng(seed).permutation(len(X))
        expected = (X, X[order], np.zeros_like(X))[len(calls) % 3]
        assert x.dtype == np.uint8 and session == row.session_index
        np.testing.assert_array_equal(x, expected)
        x.fill(255)  # The next variant must still start from authenticated bytes.
        return LP

    def read(lp):
        calls.append(1)
        return result

    def release():
        assert len(calls) == 762
        return b"unauthenticated"

    loader = Mock(side_effect=lambda h: (h, np.asfortranarray(X)))
    with pytest.raises(ValueError, match="truth digest"):
        r.replay(trials, loader, infer, (report("feasible"), read), release)
    assert [c.args[0] for c in loader.call_args_list] == [t.h for t in trials]


def test_invalid_roster_or_guard_never_opens_a_cut():
    trials = rows()
    last = trials[-1]
    never = Mock()
    guard = report("feasible")
    for bad in (trials[:-1], trials[::-1], trials + trials[:1], trials[:-1] + trials[:1]):
        with pytest.raises(ValueError):
            r.replay(bad, never, never, (guard, never), never)
    for change in (dict(s="cal"), dict(fp="bad"), dict(g="other"), dict(n_write=1),
                   dict(session_index=float(last.session_index)), dict(sha256=None),
                   dict(frames=float(len(X))), dict(h=np.str_(last.h))):
        with pytest.raises(ValueError):
            r.replay(trials[:-1] + (replace(last, **change),), never, never, (guard, never), never)
    for change in (dict(threshold=np.inf), dict(controls=()), dict(split=(32, 46, 46)),
                   dict(controls=report("refused").controls)):
        with pytest.raises(ValueError):
            r.replay(trials, never, never, (replace(guard, **change), never), never)
    never.assert_not_called()


def test_wrong_cuts_and_late_missing_decision_stop_before_truth():
    trials = rows()
    never = Mock()
    for bad in ((trials[1].h, X), (trials[0].h, X[:-1]), (trials[0].h, X.astype(float)),
                (trials[0].h, X ^ 1), (trials[0].h, np.ma.array(X))):
        with pytest.raises(ValueError):
            r.replay(trials, lambda h: bad, never, (report("feasible"), never), never)
    never.assert_not_called()
    for lp in (LP[:-1], LP + np.nan):
        with pytest.raises(ValueError):
            r.replay(trials, lambda h: (h, X), lambda x, s: lp, (report("feasible"), never), never)
    for status, out in (("vacuous", Readout("", "x", "commit", "x")),
                        ("feasible", Readout("", "x", "commit", None)),
                        ("feasible", Readout("", "x", "withhold", "x"))):
        with pytest.raises(ValueError, match="action"):
            r.replay(trials, lambda h: (h, X), lambda x, s: LP, (report(status), lambda _: out), never)
    read = Mock(side_effect=[Readout("", "", None, None)] * 761 + [Readout("", "", "offer", None)])
    with pytest.raises(ValueError, match="action"):
        r.replay(trials, lambda h: (h, X), lambda x, s: LP, (report("refused"), read), never)
    assert read.call_count == 762
    never.assert_not_called()


@pytest.fixture
def generated(monkeypatch):
    # Preserve split order and group sizes. Give the three sessions synthetic
    # names and IDs so the SDK can actually verify synthetic truth fingerprints.
    entries = prepare._entries()
    groups = list(dict.fromkeys(e["g"] for e in entries))
    records = [dict(schema=r.scorecard.TRUTH_SCHEMA, track="willett-hw")]
    for j, entry in enumerate(entries):
        session = groups.index(entry["g"])
        if session < 7:
            continue
        group = f"synthetic-{session}"
        uid = f"{group}|{j}"
        text = "a  #"
        payload = f"{text}|{len(X)}"
        unit = r.tracks.LocalUnit("trial", uid, group, payload, entry["s"])
        entries[j] = unit.entry("willett-hw")
        if entry["s"] == "test":
            records.append(dict(unit=entries[j]["h"], id=uid, payload=payload,
                                group=group, text=text, neural_s=len(X) * .01))
    split = json.dumps(dict(entries=entries)).encode()
    data = "\n".join(map(json.dumps, records)).encode()
    monkeypatch.setattr(prepare, "_SPLIT", Mock(read_bytes=lambda: split))
    monkeypatch.setattr(prepare, "_SHA256", sha256(split).hexdigest())
    monkeypatch.setattr(r, "_TRUTH", sha256(data).hexdigest())
    return rows(), data


@pytest.mark.parametrize("status,limit,passed", [
    ("feasible", 12, True), ("feasible", 13, False), ("vacuous", 0, True), ("refused", 0, False)])
def test_aggregates_and_null_boundary(generated, status, limit, passed):
    trials, data = generated
    observed = []

    def read(lp):
        j, condition = divmod(len(observed), 3)
        greedy = {0: "x #", 2: "x x"}.get(j, "a #")
        top = ("A #" if j == 1 else "a #", "x #", "zzz" if j < limit else "")[condition]
        action, text = "withhold", None
        if status == "refused":
            action = None
        elif status == "feasible" and condition == 0 and j in (0, 3):
            action, text = "commit", ("x #" if j == 0 else "a #")
        elif condition == 2 and j < limit:
            action, text = "commit", top
        elif j == 4:
            action = "offer"
        out = Readout(greedy, top, action, text)
        observed.append(out)
        return out

    def release():
        assert len(observed) == 762
        object.__setattr__(observed[0], "top", "tampered")
        return data

    result = r.replay(trials, lambda h: (h, X), lambda x, s: LP, (report(status), read), release)
    real = result["conditions"]["real"]
    assert (real["n"], real["chars"], real["greedy_edits"], real["edits"]) == (254, 762, 3, 1)
    assert (real["greedy_exact"], real["exact"], real["gains"], real["losses"]) == (252, 253, 2, 1)
    assert real["cer"] == 1 / 762 and real["accuracy"] == 253 / 254
    assert result["conditions"]["zeros"]["cer"] == 1
    controls = result["controls"]
    assert controls["passed"] is passed
    assert controls["shuffled"]["cer_gap"] == 253 / 762
    assert controls["zeros"]["cer_gap_ci"][0] > 0
    null = controls["null_commit"]
    if status == "refused":
        assert null == {"status": "unavailable", "commit_rate_zeros": None}
        assert all(real[k] is None for k in ("commit", "offer", "withhold", "coverage", "wrong"))
    else:
        assert null["commit_rate_zeros"] == limit / 254
        assert null["status"] == ("pass" if limit <= 12 else "fail")
    if status == "feasible":
        assert (real["commit"], real["offer"], real["withhold"], real["wrong"]) == (2, 1, 251, 1)
        assert real["coverage"] == 2 / 254 and real["wrong_rate"] == 1 / 254
        assert real["error_among_commits"] == .5
    else:
        assert real["error_among_commits"] is None
    assert "a #" not in json.dumps(result, allow_nan=False)


def test_clustered_gap_can_fail_with_positive_point_estimate(generated):
    trials, data = generated
    outputs = (Readout("", top, "withhold", None) for row in trials
               for top in ("a #", "" if row.g == trials[0].g else "a #", ""))
    got = r.replay(trials, lambda h: (h, X), lambda x, s: LP,
                   (report("feasible"), lambda lp: next(outputs)), lambda: data)
    controls = got["controls"]
    gap = controls["shuffled"]
    assert gap["cer_gap"] > 0 and gap["cer_gap_ci"] == [0., 1.]
    assert gap["status"] == "fail" and not controls["passed"]
    assert got["conditions"]["real"]["error_among_commits"] is None


def test_truth_payload_must_equal_scored_text(generated, monkeypatch):
    trials, data = generated
    records = list(map(json.loads, data.splitlines()))
    records[-1]["text"] = "other"
    changed = "\n".join(map(json.dumps, records)).encode()
    monkeypatch.setattr(r, "_TRUTH", sha256(changed).hexdigest())
    with pytest.raises(ValueError, match="truth does not match"):
        r._references(trials, changed)
