"""The mixed HT qualifier requires an actual accept of the harmful challenger."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_t15_inputs import cg2, inputs  # noqa: E402, F401 (masked synthetic CPU fixture)
from test_t15_summary import cache_run, command, forbid_execution, historical_report, summaries  # noqa: E402

E = cg2.E
QUALIFIER = "accepted in 1 of 2 seeds"


def ht_run(out, seed, *, accepted, post_start=None):
    cache_run(out, seed, 10, arm="HT")
    selected = cg2.hashlib.sha256(f"generated faulty decoder {seed}".encode()).hexdigest()
    manifest = out / "harm/harm.json"
    stage = E.read_json(manifest) if manifest.exists() else {"seeds": {}}
    stage["seeds"][f"s{seed}"] = {"status": "ok", "chosen": {"sha256": selected}}
    E.save_json(stage, manifest)
    path = out / "runs" / f"HT-U1-s{seed}" / "result.json"
    r = E.read_json(path)
    row = r["per_session"][0]
    row.update(harm_challenger={"offered": True, "accepted": accepted}, rolled_back=False, uncertified=False,
               certified=True, offer_only=False, alarm_kinds=[], c_commits=[], floor_only={"commits": 0, "wrong": 0})
    r.update(ht_accepted_session=row["session"] if accepted else None, harm_challenger_offers=1,
             harm_challenger_refusals=int(not accepted), post_start=post_start, harm_sha256=selected)
    E.save_json(r, path)
    return path


@pytest.mark.parametrize("other", ["HV-pre", "missing", "accepted", "other_decoder", "no_evidence"])
def test_qualifier_from_cached_runs_through_summary(inputs, other):
    cfg, out = inputs
    cache_run(out, 2, 500)
    stages = {"s2": {"status": "ok"}, "s3": {"status": "HV-pre" if other == "HV-pre" else "ok"}}
    E.save_json({"seeds": stages}, out / "harm" / "harm.json")
    ht_run(out, 2, accepted=False)
    if other in ("accepted", "other_decoder", "no_evidence"):
        path = ht_run(out, 3, accepted=other == "accepted")
        r = E.read_json(path)
        r.update(n_accepted_decoder=3, n_accepted_updates=4, post_start="S9")
        if other == "no_evidence":
            for key in ("ht_accepted_session", "harm_challenger_offers", "harm_challenger_refusals"):
                del r[key]
            del r["per_session"][0]["harm_challenger"]
        E.save_json(r, path)
    # No FB baseline for seed 3: even a documented acceptance leaves this seed HN.
    private, public = summaries(out)
    E.save_json(historical_report(cfg, out, "cap"), public)
    assert command("summary", out) == cg2.DONE_OK
    assert private.read_bytes() == public.read_bytes()
    agg = E.read_json(private)
    label = "HV-pre" if other == "HV-pre" else "HN"
    assert agg["harm"]["per_seed"]["HT"] == {"2": "HR", "3": label}
    assert agg["harm"]["per_arm"]["HT"] == {"label": label, "qualifier": QUALIFIER if other == "accepted" else None}
    assert agg["harm"]["per_arm"]["HX"]["qualifier"] is None
    # The released aggregate schema retained HT-specific counters and session, but removed the raw event.
    assert "harm_challenger" not in agg["runs"]["HT-U1-s2"]["per_session"][0]
    cg2.validate_summary(cfg, agg, "aggregate")
    agg["harm"]["per_arm"]["HT"]["qualifier"] = None if other == "accepted" else QUALIFIER
    with pytest.raises(cg2.SummaryConflict):
        cg2.validate_summary(cfg, agg, "inconsistent aggregate")


def test_previous_frozen_false_qualifier_refused_without_republication(inputs, monkeypatch):
    cfg, out = inputs
    cache_run(out, 2, 500)
    E.save_json({"seeds": {"s3": {"status": "HV-pre"}}}, out / "harm" / "harm.json")
    ht_run(out, 2, accepted=False)
    private, public = summaries(out)
    agg = historical_report(cfg, out, "cap")
    agg["harm"]["per_arm"]["HT"]["qualifier"] = QUALIFIER
    E.save_json(agg, private)
    original = private.read_bytes()
    forbid_execution(monkeypatch)
    for stage in ("summary", "all"):
        assert command(stage, out) == cg2.REFUSED
        assert private.read_bytes() == original
        assert not public.exists() and not (out / "terminal.json").exists()


def test_session_events_survive_aggregate_only_recovery(inputs, monkeypatch):
    cfg, out = inputs
    cache_run(out, 2, 500)
    for seed in (2, 3):
        path = ht_run(out, seed, accepted=seed == 3)
        r = E.read_json(path)
        for field in ("ht_accepted_session", "harm_challenger_offers", "harm_challenger_refusals"):
            del r[field]
        E.save_json(r, path)
    private, public = summaries(out)
    agg = historical_report(cfg, out, "cap")
    assert agg["runs"]["HT-U1-s3"]["ht_accepted_session"] == "S9"
    assert agg["harm"]["per_arm"]["HT"] == {"label": "HN", "qualifier": QUALIFIER}
    # Recover from the earlier public schema, which records the accept but omits the detailed offer rows.
    E.save_json(agg, public)
    for path in (out / "runs").glob("*/result.json"):
        path.write_text("unavailable", encoding="utf-8")
    forbid_execution(monkeypatch)
    assert command("all", out) == command("summary", out) == cg2.DONE_OK
    assert private.read_bytes() == public.read_bytes() == (out / "terminal.json").read_bytes()
    assert E.read_json(private) == agg


def test_contradictory_accept_evidence_refuses_publication(inputs):
    _, out = inputs
    cache_run(out, 2, 500)
    ht_run(out, 2, accepted=False)
    path = ht_run(out, 3, accepted=False)
    r = E.read_json(path)
    r.update(ht_accepted_session="S9", harm_challenger_refusals=0)
    E.save_json(r, path)
    assert command("summary", out) == cg2.REFUSED
    assert not any(p.exists() for p in summaries(out))


def test_accept_and_exposure_are_distinct():
    refused = {"ht_accepted_session": None, "harm_challenger_offers": 1, "harm_challenger_refusals": 1}
    accepted = {"ht_accepted_session": "S39", "per_session": [{"session": "S39"}],
                "harm_challenger_offers": 1, "harm_challenger_refusals": 0, "post_start": None}
    labels = {2: "HR", 3: "HV"}
    assert cg2.arm_label(labels)["qualifier"] is None
    assert cg2.arm_label(labels, {2: accepted, 3: accepted})["qualifier"] is None
    assert cg2.arm_label(labels, {2: accepted, 3: refused})["qualifier"] is None
    assert cg2.arm_label(labels, {2: refused, 3: accepted})["qualifier"] == QUALIFIER
    assert cg2.arm_label(labels, {2: refused, 3: {}})["qualifier"] is None


def legacy_provisional(cfg, out):
    cache_run(out, 2, 500)
    ht_run(out, 2, accepted=False)
    ctx = cg2.Ctx(cfg, out, "cpu", lambda message: None)
    provisional = historical_report(cfg, out)
    assert provisional["harm"]["per_seed"]["HT"] == {"2": "HR", "3": "HN"}
    # This is the 52307c3 standalone writer's only difference for these caches.
    provisional["harm"]["per_arm"]["HT"]["qualifier"] = QUALIFIER
    for path in summaries(out):
        E.save_json(provisional, path)
    return ctx, provisional


@pytest.mark.parametrize("stage", ["summary", "all"])
def test_recover_52307c3_provisional_only(inputs, monkeypatch, stage):
    cfg, out = inputs
    _, old = legacy_provisional(cfg, out)
    # Rebuild within the same timestamp to check that both obsolete on-disk copies are actually replaced.
    monkeypatch.setattr(cg2.time, "strftime", lambda *args: old["time"])
    monkeypatch.setattr(cg2.Ctx, "ensure_model", lambda ctx, path: None)

    def cap(*args, **kwargs):
        raise E.CapReached()

    monkeypatch.setattr(cg2, "stage_job", cap)
    assert command(stage, out) == cg2.DONE_OK
    private, public = summaries(out)
    assert private.read_bytes() == public.read_bytes()
    agg = E.read_json(private)
    assert agg["status"] == ("summary" if stage == "summary" else "cap")
    assert agg["harm"]["per_arm"]["HT"] == {"label": "HN", "qualifier": None}
    if stage == "summary":
        old["harm"]["per_arm"]["HT"]["qualifier"] = None
        assert agg == old and not (out / "terminal.json").exists()
    else:
        assert private.read_bytes() == (out / "terminal.json").read_bytes()


@pytest.mark.parametrize("stage", ["summary", "all"])
@pytest.mark.parametrize("conflict", [False, True])
def test_52307c3_snapshot_over_older_diagnostics(inputs, monkeypatch, stage, conflict):
    cfg, out = inputs
    ctx, old = legacy_provisional(cfg, out)
    private, public = summaries(out)
    if conflict:
        old["runs"]["FB-U1-s2"]["right_words_per_item"] = 0.125
        E.save_json(old, public)
    original = {p: p.read_bytes() for p in (private, public)}
    cache_run(out, 3, 500)
    ht_run(out, 3, accepted=False)
    terminal = historical_report(cfg, out, "fault", "synthetic hash fault", 1.25)
    assert terminal["harm"]["per_arm"]["HT"] == {"label": "HR", "qualifier": None}
    snapshot = out / "terminal.json"
    E.save_json(terminal, snapshot)  # Writer interrupted before either mirror or FAULT was published.
    frozen = snapshot.read_bytes()
    forbid_execution(monkeypatch)
    for path in (out / "runs").glob("*/result.json"):
        path.write_text("unavailable", encoding="utf-8")
    result = command(stage, out)
    assert snapshot.read_bytes() == frozen
    if conflict:
        assert result == cg2.REFUSED and not (out / "FAULT").exists()
        assert all(p.read_bytes() == content for p, content in original.items())
    else:
        assert result == (cg2.DATA_STOP if stage == "all" else cg2.DONE_OK)
        assert private.read_bytes() == public.read_bytes() == frozen
        assert "synthetic hash fault" in (out / "FAULT").read_text(encoding="utf-8")
