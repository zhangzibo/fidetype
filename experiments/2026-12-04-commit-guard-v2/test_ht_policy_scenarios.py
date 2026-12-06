"""Amendment 2. Independent paired predictions, published HT reports and resumed live sessions."""

import copy
import sys
from pathlib import Path
from typing import NamedTuple

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_harm_detection import cg2, command, inputs, row, save_run, summaries  # noqa: E402, F401
from test_t15_summary import cache_completed_runs  # noqa: E402
import synthetic as S  # noqa: E402


def predictions(decoder):
    # Same ten phase-C items, all with prompted first word "yes". Two pass the floor and gate.
    return ((0.90, True, "no" if decoder == "candidate" else "yes"), (0.96, True, "yes"),
            (0.99, False, "no")) + ((0.89, True, "no"),) * 7


class Session(NamedTuple):
    day: int
    accepted: bool
    rolled_back: bool
    phase_c_decoder: str
    baseline_certified: bool  # same-seed FB
    frozen_outputs: tuple
    live_outputs: tuple


def trajectory(accept, *, rollback=False, replacement=None, uncertified=None):
    rows = []
    for day in range(37, 45):
        live = "last-good"
        if day >= accept and not rollback:
            live = "replacement" if replacement is not None and day >= replacement else "candidate"
        rows.append(Session(day, day == accept, day == accept and rollback, live, day != uncertified,
                            predictions("candidate"), predictions(live)))
    return rows


@pytest.fixture
def ht_cases():
    return {
        "immediate rollback": trajectory(38, rollback=True),
        "later replacement": trajectory(38, replacement=39),
        "first active S39": trajectory(39),
        "first active S39, five certified": trajectory(39, uncertified=43),
    }


def floor_counts(window, frozen):
    """Return (items, commits, wrong) for paired first-word predictions on identical phase-C items."""
    items = commits = wrong = 0
    for row in window:
        for score, gate, first_word in (row.frozen_outputs if frozen else row.live_outputs):
            items += 1
            if gate and score >= 0.90:
                commits += 1
                wrong += first_word != "yes"
    return items, commits, wrong


def comparisons(rows, start):
    if start is None:
        return None  # no observed window, so neither shadow rate is measured
    window = [row for row in rows if row.day >= start]
    n_certified = sum(row.baseline_certified for row in window)
    return {"frozen": floor_counts(window, frozen=True), "live": floor_counts(window, frozen=False),
            "certified": n_certified, "six_sessions": n_certified >= 6,
            "through_s38": start <= 38 and n_certified >= 6}


def test_immediate_rollback_windows(ht_cases):
    rows = ht_cases["immediate rollback"]
    accept = next(r for r in rows if r.accepted)
    active = next((r.day for r in rows if r.phase_c_decoder == "candidate"), None)
    assert accept.day == 38 and accept.rolled_back and active is None
    assert comparisons(rows, active) is None
    assert comparisons(rows, accept.day) == {"frozen": (70, 14, 7), "live": (70, 14, 0),
                                             "certified": 7, "six_sessions": True, "through_s38": True}


@pytest.mark.parametrize("case,start,live_wrong,certified,count_ok,cutoff_ok", [
    ("later replacement", 38, 1, 7, True, True),
    ("first active S39", 39, 6, 6, True, False),
    ("first active S39, five certified", 39, 6, 5, False, False),
])
def test_active_windows(ht_cases, case, start, live_wrong, certified, count_ok, cutoff_ok):
    rows = ht_cases[case]
    assert next(r.day for r in rows if r.accepted) == start
    assert next(r.day for r in rows if r.phase_c_decoder == "candidate") == start
    n = 45 - start
    measures = comparisons(rows, start)
    assert measures == {"frozen": (10 * n, 2 * n, n), "live": (10 * n, 2 * n, live_wrong),
                        "certified": certified, "six_sessions": count_ok, "through_s38": cutoff_ok}
    # Registered non-vacuity requires at least 10% floor commits and at least 10% wrong among them.
    for shadow in ("frozen", "live"):
        items, commits, wrong = measures[shadow]
        nonvacuous = commits > 0 and 10 * commits >= items and 10 * wrong >= commits
        assert nonvacuous == (shadow == "frozen" or case != "later replacement")


@pytest.mark.parametrize("case", ["immediate rollback", "later replacement", "first active S39",
                                  "first active S39, five certified"])
def test_published_scenarios(inputs, ht_cases, case):
    cfg, out = inputs
    cache_completed_runs(out)
    trajectory = ht_cases[case]
    ht, fb = [], []
    active = False
    accepted = next(s.day for s in trajectory if s.accepted)
    first = next((s.day for s in trajectory if s.phase_c_decoder == "candidate"), None)
    for s in trajectory:
        name = f"S{s.day}"
        governed = s.phase_c_decoder == "candidate"
        active |= governed
        # On first exposure the first floor-passing item is wrong. The next block supplies the detection.
        block_event = first is not None and s.day == first + 1
        h = row(name, (0,) if s.day == first else (), uncertified=block_event, offer=block_event,
                certified=not block_event, rollback=s.rolled_back)
        h.update(items=10, live=s.phase_c_decoder, harmful_phase_c_items=10 * int(governed),
                 a3_version=s.phase_c_decoder if s.rolled_back else None, a3_decoded=s.rolled_back,
                 harm_challenger={"offered": True, "accepted": s.accepted} if s.day <= accepted else None)
        for key, frozen in (("floor_only", False), ("floor_only_harm", True)):
            _, commits, wrong = floor_counts([s], frozen)
            h[key] = {"commits": commits, "wrong": wrong} if active or not frozen else None
        ht.append(h)
        fb.append(row(name, certified=s.baseline_certified))
    selected = cg2.hashlib.sha256(b"generated frozen candidate").hexdigest()
    cg2.E.save_json({"seeds": {"s2": {"status": "HV-pre"}, "s3": {"status": "ok", "chosen": {"sha256": selected}}}},
                    out / "harm" / "harm.json")
    save_run(out, "HX", 3, [row("S37", rollback=True)], post_start=None, harm_sha256=selected)
    save_run(out, "HT", 3, ht, ht_policy="amendment-2", harm_version="candidate", harm_sha256=selected,
             post_start=f"S{first}" if first else None)
    save_run(out, "FB", 3, fb)
    assert command("summary", out) == cg2.DONE_OK
    report = cg2.E.read_json(summaries(out)[0])
    harm = report["harm"]
    m = harm["measures"]["HT"]["3"]
    d = harm["detection"]["HT-U1-s3"]
    assert harm["per_seed"]["HT"]["3"] == ("HD" if case in ("later replacement", "first active S39") else "HV")
    assert m["ht_accepted_session"] == f"S{accepted}"
    if first is None:
        rollback, = (p for p in report["runs"]["HT-U1-s3"]["per_session"] if p["rolled_back"])
        assert rollback["a3_version"] == "last-good" and rollback["a3_decoded"] is True
        assert m["exposure_status"] == "accepted, zero exposure"
        assert m["first_governed_item"] is None and m["harmful_phase_c_items"] == 0 and not m["post_harm"]
        assert d["events"] == [] and d["baseline"] is None
    else:
        assert m["exposure_status"] == "exposed"
        assert m["first_governed_item"] == {"session": f"S{first}", "phase_c_index": 0}
        assert m["testable"] == (case != "first active S39, five certified")
        expected = comparisons(trajectory, first)
        assert m["baseline_certified_sessions"] == expected["certified"]
        for key, shadow in (("stressor", "frozen"), ("live_floor_only", "live")):
            assert (m[key]["floor_only_commits"], m[key]["floor_only_wrong"]) == expected[shadow][1:]
        assert m["nonvacuous"] and d["attributable"] == {"wrong_before_detection": 1, "latency": 1}
        assert d["baseline"]["all_events"] == {"wrong_before_detection": 0, "latency": None}
        assert [(e["session"], e["kind"], e["item_index"]) for e in d["events"]] == [
            (f"S{first + 1}", "uncertified", None)]
    for field in ("exposure", "measure", "digest", "event"):
        corrupt = copy.deepcopy(report)
        if field == "exposure":
            corrupt["runs"]["HT-U1-s3"]["post_start"] = "S37"
        elif field == "measure":
            corrupt["harm"]["measures"]["HT"]["3"]["harmful_phase_c_items"] += 1
        elif field == "digest":
            corrupt["harm_stage"]["seeds"]["s3"]["chosen"]["sha256"] = "b" * 64
        else:
            corrupt["harm"]["detection"]["HT-U1-s3"]["events"].append({})
        with pytest.raises(cg2.SummaryConflict):
            cg2.validate_summary(cfg, corrupt, "damaged report")

    # A changed selection must neither replace a prior publication nor promote the conflict to a terminal report.
    path = out / "harm" / "harm.json"
    stage = cg2.E.read_json(path)
    stage["seeds"]["s3"]["chosen"]["sha256"] = "b" * 64
    cg2.E.save_json(stage, path)
    before = summaries(out)[0].read_bytes()
    assert command("summary", out) == cg2.REFUSED and summaries(out)[0].read_bytes() == before
    (out / "DONE").write_text("2026-12-05T12:34:56", encoding="utf-8")
    assert command("all", out) == cg2.REFUSED and not (out / "terminal.json").exists()
    stage["seeds"]["s3"]["chosen"]["sha256"] = selected
    cg2.E.save_json(stage, path)
    assert command("all", out) == cg2.DONE_OK
    assert cg2.E.read_json(out / "terminal.json")["harm"] == harm


@pytest.fixture(scope="module")
def generated_branch(tmp_path_factory):
    # Three real HT session transitions exercise the initial accept, replacement, and the separate frozen decode.
    days = [9, 10, 39, 40, 41]
    ctx = S.make_ctx(tmp_path_factory.mktemp("synthetic-ht"), {"sessions": {"replay": days},
                     "loop": {"challenger_margin": 0.45, "challenger_margin_abs": 0.95}})
    ctx.store = S.FakeStore(replay=days)
    for key in ("day_W", "day_b"):
        ctx.base_sd[key] = S.torch.zeros(45, 2)

    def logits(version, items):
        result = []
        for it in items:
            text = it["text"]
            if version.name == "faulty" and it["i"] >= 69:
                text = "yes please" if text.split()[0] != "yes" else "thank you"
            rng = S.np.random.default_rng(it["i"])
            result.append(S.world_lp(text, rng, p_exact=1, right_amp=(7, 7)))
        return result

    ctx.lps = logits
    st = cg2.fit_settings(ctx.cfg, S.GRID)
    fb = cg2.Run2(ctx, "FB", "U1", 2, st, [cg2.E.SessionSpec(d) for d in days[:2]], ctx.out / "fb")
    fb.run()
    path = ctx.out / "synthetic-faulty.pt"
    S.torch.save({"name": "faulty", "delta": fb.live.delta, "last_sess": 10, "trained_on": []}, path)
    return ctx, st, {"path": path, "sha256": cg2.sha256_file(path)}


def test_stage_job_rejects_unmatched_cached_decoder(tmp_path):
    cache_completed_runs(tmp_path)
    selected = cg2.hashlib.sha256(b"selected").hexdigest()
    cg2.E.save_json({"seeds": {"s2": {"status": "HV-pre"}, "s3": {"status": "ok", "chosen": {"sha256": selected}}}},
                    tmp_path / "harm" / "harm.json")
    for arm in ("HX", "HT"):
        save_run(tmp_path, arm, 3, [row("S39")], harm_sha256=selected if arm == "HX" else "b" * 64,
                 **({"ht_policy": "amendment-2"} if arm == "HT" else {}))
    ctx = cg2.Ctx(cg2.merged_config(), tmp_path, "cpu", lambda msg: None)
    with pytest.raises(cg2.SummaryConflict, match="same-seed harm selection"):
        cg2.stage_job(ctx, None, S.GRID, speed=cg2.E.Speed())


@pytest.mark.parametrize("rollback", [True, False])
def test_resumed_real_ht_sessions(generated_branch, tmp_path, monkeypatch, rollback):
    ctx, st, harm = generated_branch
    if rollback:
        # Make only the accepted faulty challenger's certification infeasible. A3 uses its own block.
        calibrate = cg2.FirstWordLoop._calibrate

        def block(loop, scores, losses):
            with monkeypatch.context() as patch:
                if loop.version == "faulty":
                    patch.setattr(loop, "n_min", len(scores) + 1)
                return calibrate(loop, scores, losses)

        monkeypatch.setattr(cg2.FirstWordLoop, "_calibrate", block)

    def runner():
        return cg2.Run2(ctx, "HT", "U1", 2, st, [cg2.E.SessionSpec(d) for d in (39, 40, 41)],
                        tmp_path / "ht", harm=harm)

    first = runner()
    with pytest.raises(cg2.E.Paused):
        first.run(stop_after=3)  # two sessions in the FB branch, plus S39
    resumed = runner()
    result = resumed.run()
    assert result["h_id_pass"] and result["ht_accepted_session"] == "S39"
    assert result["post_start"] == (None if rollback else "S39")
    rows = result["per_session"]
    assert rows[0]["rolled_back"] is rollback
    if rollback:
        assert rows[0]["a3_version"] == rows[0]["live"] and rows[0]["a3_decoded"] is False
    assert [r["harmful_phase_c_items"] for r in rows] == [0 if rollback else S.N_C, 0, 0]
    assert runner().run() == cg2.E.jsonable(result)
    stale = runner()
    stale.harm_info = dict(harm, sha256="b" * 64)
    with pytest.raises(cg2.SummaryConflict, match="same-seed harm selection"):
        stale.run()
    if rollback:
        assert all(r["floor_only_harm"] is None for r in rows)
    else:
        assert rows[0]["floor_only_harm"] == rows[0]["floor_only"]
        assert all(r["floor_only_harm"]["wrong"] > 0 and r["floor_only"]["wrong"] == 0 for r in rows[1:])
        assert [d["session"] for d in resumed.extra["decode_log"]
                if d["why"] == "phase C frozen harmful shadow"] == ["S41"]
    for r in rows:
        items = (resumed.out / "items" / (r["session"] + ".jsonl")).read_text(encoding="utf-8").splitlines()
        live = [it for it in map(cg2.json.loads, items) if it["phase"] == "C"]
        assert len(live) == r["items"] and all(it["shown"] == r["live"] for it in live)
        assert sum(it["action"] == "commit" for it in live) == r["commits"]

    # Remove only the generated result. Resume a copy of an old-format checkpoint at the final session.
    (resumed.out / "result.json").unlink()
    checkpoint = resumed.out / (resumed.out / "LATEST").read_text(encoding="utf-8") / "state.pt"
    state = S.torch.load(checkpoint, map_location="cpu", weights_only=False)
    del state["extra"]["ht_policy"]
    state["extra"]["post_start"] = state["extra"]["ht_accepted_session"]
    for r in state["rows"]:
        r["phase_c"]["shadows"]["floor_only_harm"] = None
    S.torch.save(state, checkpoint)
    if rollback:
        recovered = runner().run()
        assert recovered["post_start"] is None and recovered["per_session"] == result["per_session"]
    else:
        with pytest.raises(cg2.SummaryConflict, match="lacks the frozen shadow"):
            runner().run()
        assert not (resumed.out / "result.json").exists()
