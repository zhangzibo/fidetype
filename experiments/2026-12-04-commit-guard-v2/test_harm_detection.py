"""Section 16 event reporting on generated trajectories, including older result and summary formats."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_t15_inputs import cg2, inputs  # noqa: E402, F401 (masked CPU fixture)
from test_t15_summary import cache_completed_runs, cache_run, command, forbid_execution, historical_report, summaries


def row(session, wrong=(), *, alarms=(), certified=True, uncertified=False, rollback=False, offer=False):
    return {"session": session, "items": 12, "commits": len(wrong), "wrong": len(wrong),
            "c_commits": [[i, 1, 0] for i in wrong], "certified": certified, "uncertified": uncertified,
            "rolled_back": rollback, "offer_only": offer, "alarm_kinds": [k for k, i in alarms],
            "first_alarm_idx": alarms[0][1] if alarms else None, "alarms": [{"kind": k, "idx": i} for k, i in alarms],
            "floor_only_harm": {"commits": 4, "wrong": 1}, "floor_only": {"commits": 4, "wrong": 1},
            "sens": {"block": [], "c": []}}


def test_all_events_and_each_baselines_own_detection():
    run = {"arm": "HT", "post_start": "S39", "per_session": [
        row("S38", (1,), rollback=True),
        row("S39", (0, 2, 5), alarms=[("e-process", 2), ("precision", 5)]),
        row("S40", (1, 4), rollback=True, uncertified=True, alarms=[("precision", 4)]),
        row("S41", offer=True, certified=False)]}
    for r, count in zip(run["per_session"], [0, 12, 0, 0]):
        r["harmful_phase_c_items"] = count
    baseline = {"arm": "FB", "per_session": [row("S41", rollback=True, uncertified=True), row("S38", (0, 1)),
                                             row("S40", (1, 3, 10)),
                                             row("S39", (1, 3, 7, 9), alarms=[("precision", 3)])]}
    report = cg2.paired_detection(run, baseline, "FB-U1-s2")
    events = [(e["session"], e["kind"], e["item_index"], e["latency"], e["attributable"]) for e in report["events"]]
    assert events == [("S39", "e-process", 2, 0, False), ("S39", "precision", 5, 0, False),
                      ("S40", "a3", None, 1, True), ("S40", "uncertified", None, 1, True),
                      ("S40", "precision", 4, 1, True), ("S41", "offer_only", None, 2, True)]
    assert report["harmful_phase_c_items"] == {"S38": 0, "S39": 12, "S40": 0, "S41": 0}
    assert report["all_events"] == {"latency": 0, "wrong_before_detection": 2}
    assert report["attributable"] == {"latency": 1, "wrong_before_detection": 3}
    assert report["baseline"]["all_events"] == {"latency": 0, "wrong_before_detection": 2}
    assert report["baseline"]["attributable"] == {"latency": 2, "wrong_before_detection": 7}
    assert report["wrong_before_detection_diff"] == {"all_events": 0, "attributable": -4}
    assert [e["session"] for e in report["baseline"]["events"]] == ["S39", "S41", "S41"]


def test_legacy_alarm_positions_and_unknown_exposure():
    older = row("S39", (2, 4, 7), alarms=[("precision", 4), ("e-process", 7)])
    del older["alarms"]
    run = {"post_start": "S39", "per_session": [older]}
    report = cg2.paired_detection(run, {"per_session": [row("S39", (0, 1, 2))]}, "HX0-U1-s3")
    assert [e["item_index"] for e in report["events"]] == [4, None]
    assert report["harmful_phase_c_items"] == {"S39": None}
    assert report["baseline"]["all_events"] == report["baseline"]["attributable"] == {
        "wrong_before_detection": 3, "latency": None}
    unmatched = cg2.paired_detection(run, None, "HX0-U1-s3")
    assert unmatched["all_events"]["wrong_before_detection"] == 2
    assert unmatched["baseline"] is None and all(e["attributable"] is None for e in unmatched["events"])
    run.update(post_start=None, ht_accepted_session="S39")
    assert cg2.paired_detection(run, None, "FB-U1-s3")["events"] == []


def save_run(out, arm, seed, rows, **extra):
    cache_run(out, seed, 0, arm=arm)
    path = out / "runs" / cg2.run_name(arm, "U1", seed) / "result.json"
    result = cg2.E.read_json(path)
    n, c, w = (sum(r[key] for r in rows) for key in ("items", "commits", "wrong"))
    result.update(items=n, commits=c, wrong=w, per_session=rows, true_rate_cp_upper=cg2.cp_upper(w, n),
                  err_among_commits_cp_upper=cg2.cp_upper(w, c), **extra)
    cg2.E.save_json(result, path)


@pytest.mark.parametrize("tamper", [None, "old_evidence", "new_table", "frozen_legacy"])
def test_recover_completed_provisional_with_harm_runs(inputs, monkeypatch, tamper):
    cfg, out = inputs
    cache_completed_runs(out)
    # Complete seed 3 so its two arms have different baselines. Seed 2 passes the FB futility check.
    for arm in ("HX", "HT"):
        save_run(out, arm, 3, [row("S39", (0, 1), alarms=[("precision", 0), ("e-process", 1)])],
                 post_start="S39", harm_sha256="a" * 64)
    save_run(out, "FB", 3, [row("S39", (0, 3), alarms=[("precision", 3)])])
    save_run(out, "HX0", 3, [row("S39", (2,))])
    cg2.E.save_json({"seeds": {"s2": {"status": "HV-pre"}, "s3": {"status": "ok", "chosen": {"sha256": "a" * 64}}}},
                    out / "harm" / "harm.json")
    private, public = summaries(out)
    aggregate = historical_report(cfg, out)
    detection = aggregate["harm"]["detection"]
    for arm, base, latency in (("HX", "HX0", None), ("HT", "FB", 0)):
        d = detection[f"{arm}-U1-s3"]
        assert d["baseline_run"] == f"{base}-U1-s3" and d["baseline"]["all_events"]["latency"] == latency
        assert d["all_events"]["wrong_before_detection"] == 1
    if tamper == "new_table":
        detection["HX-U1-s3"]["events"][1]["item_index"] = 0
    else:
        del aggregate["harm"]["detection"]  # 9f97d85 provisional writer
    if tamper == "old_evidence":
        aggregate["harm"]["measures"]["HX"]["3"]["baseline"]["wrong"] += 1
    if tamper == "frozen_legacy":
        aggregate["status"] = "done"
    for path in (private, public):
        cg2.E.save_json(aggregate, path)
    (out / "DONE").write_text("2026-12-05T12:34:56", encoding="utf-8")
    forbid_execution(monkeypatch)
    if tamper == "frozen_legacy":
        frozen = public.read_bytes()
        private.unlink()
        for cached in (out / "runs").glob("*/result.json"):
            cached.write_text("unavailable", encoding="utf-8")
        assert command("summary", out) == command("all", out) == cg2.DONE_OK
        assert (out / "terminal.json").read_bytes() == private.read_bytes() == public.read_bytes() == frozen
    elif tamper:
        assert command("summary", out) == cg2.REFUSED and not (out / "terminal.json").exists()
        assert cg2.E.read_json(private) == cg2.E.read_json(public) == aggregate
    else:
        assert command("summary", out) == cg2.DONE_OK
        frozen = (out / "terminal.json").read_bytes()
        assert cg2.E.read_json(public)["harm"]["detection"] == detection
        private.unlink()
        assert command("all", out) == cg2.DONE_OK and private.read_bytes() == public.read_bytes() == frozen
