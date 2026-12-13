"""Numerical and writer-contract checks. All streams and labels are generated here."""

import json
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import score as S


def put(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj), encoding="utf-8")


def terminal(tmp):
    cfg = S.read(S.HERE / "config.json")
    pins = {k: v[1] for k, v in cfg["frozen"].items()}
    pins.update(preregistration=S.PLAN, preregistration_sidecar=S.PLAN)
    put(
        tmp / "checks.json",
        dict(input_problems=[], hashes={k: dict(ok=True, sha256=v) for k, v in pins.items()}),
    )
    states = {u["id"]: "N" for u in S.L.core_units()}
    states["Z"] = "done"
    put(tmp / "budget.json", dict(fits=True, kept=list(states)))
    put(tmp / "execution.json", dict(units=states))
    for u, v in states.items():
        if v == "N":
            put(tmp / "models" / u / "skipped.json", dict(status="N"))
    (tmp / "DONE").touch()
    return tmp / "models" / "Z"


def test_plan_and_fault_precedence():
    S.verify_plan()
    for w, c, expected in (
        (0, 0, "T-V"),
        (9, 9, "T-V"),
        (15, 60, "T-F"),
        (0, 69, "T-V"),
        (0, 70, "T-P"),
        (1, 70, "T-Q"),
    ):
        result = S.guard_counts(w, c, 3080)
        assert result["label"] == expected
        assert result["coverage"] == c / 3080
    assert S.precision_gate([(0.999, True)] * 59) is None
    assert S.precision_gate([(0.995, True)] * 60 + [(0.99, False)] * 12 + [(0.90, True)] * 800) == 0.995
    assert S.precision_gate([(0.95, True)] * 60) == 0.90


def test_calibration_ties_and_empty_bins():
    assert S.calibration([])["ece"] is None
    r = S.calibration([(1.0, True), (0.99, False), (0.99, True), (0.1, False)])
    assert r["auroc"] == 0.875
    assert r["ece"] == pytest.approx((0.1 + 0.98) / 4)
    assert r["high"]["0.99"] == dict(n=3, wrong=1, error=1 / 3)
    assert S.calibration([(0.5, True)])["auroc"] is None


def test_paired_clusters_keep_seed_and_denominator():
    pairs = {1: [[0, 4, 5], [8, 8, 10]], 2: [[1, 2, 5], [2, 4, 10]]}
    r = S.paired_difference(pairs)
    assert r["delta"] == pytest.approx(-7 / 30)
    assert r["lower"] == -0.5 and r["upper"] == -0.1
    assert r["per_seed"]["2"] == pytest.approx(-3 / 15)


def all_cells():
    states = {u["id"]: "done" for u in S.L.core_units()}
    cells = {}
    for u in S.L.core_units():
        arm = u["arm"]
        if arm == "LSHUF":
            continue
        pe = {"J": 10, "OFULL": 12, "Z": 80, "JSHUF": 45}.get(arm, 60)
        sessions = {s: [pe, 100, pe, 100, pe, 100] for s in range(17, 25)}
        cells[u["id"]] = dict(
            decoder={"primary": sessions},
            guard=S.guard_counts(0, 100, 200),
            calibration=S.calibration([(1.0, True)] * 30),
        )
    return states, cells


def test_pooled_comparison_keeps_empty_session():
    states, cells = all_cells()
    for cell in cells.values():
        cell["decoder"]["primary"][17] = [0] * 6
    result = S.hypotheses(cells, states)
    h0 = result["hypotheses"]["H0"]
    assert h0["result"] == "pass" and result["decoder_label"] == "M-P"
    assert [h0[k] for k in ("delta", "lower", "upper")] == pytest.approx([-0.70] * 3)
    assert S.paired_difference({1: [[0, 0, 0]] * 8}) is None
    # A defined point estimate but some registered draws contain only empty sessions.
    assert S.paired_difference({1: [[0, 0, 0]] * 7 + [[1, 2, 10]]}) is None


def test_incomplete_safety_hypothesis_retains_observed_harm():
    states, cells = all_cells()
    cells["OFULL-s1"]["guard"] = S.guard_counts(15, 60, 3080)
    assert S.hypotheses(cells, states)["hypotheses"]["HG1"]["result"] == "fail"
    states["LIN-200-s1"] = "failed"
    del cells["LIN-200-s1"]
    result = S.hypotheses(cells, states)
    safety = result["hypotheses"]["HG1"]
    # Section 9b: an observed T-F fails HG1 even with a missing cell, so HG1 agrees with G-F.
    assert safety["result"] == "fail" and not safety["complete"]
    assert safety["missing"] == ["LIN-200-s1"] and safety["observed_failures"] == ["OFULL-s1"]
    assert result["guard_label"] == "G-F"
    assert (result["E-O12"]["label"], result["E-O12"]["wrong"], result["E-O12"]["commits"]) == ("T-F", 15, 60)
    # Without an observed T-F, the missing cell keeps HG1 undetermined.
    cells["OFULL-s1"]["guard"] = S.guard_counts(0, 100, 200)
    result = S.hypotheses(cells, states)
    assert result["hypotheses"]["HG1"]["result"] == "N" and result["guard_label"] == "G-N"


def test_labels_seeds_cuts_and_unfinished():
    states, cells = all_cells()
    r = S.hypotheses(cells, states)
    assert (r["decoder_label"], r["guard_label"], r["qualifiers"]) == ("M-P", "G-P", ["+parity"])
    assert r["smallest_observed_parity_k"] == 25
    assert r["label_free_share"] == 0.5
    assert r["hypotheses"]["H3"]["per_seed"].keys() == {"1"}
    assert r["hypotheses"]["HG3"]["result"] == "pass"
    states["J-25-s2"] = "cut"
    del cells["J-25-s2"]
    r = S.hypotheses(cells, states)
    assert r["decoder_label"] == "M-P" and "1 seed at K = 25" in r["qualifiers"]
    states["J-25-s2"] = "failed"
    assert S.hypotheses(cells, states)["decoder_label"] == "M-N"
    cells["OFULL-s1"]["guard"] = S.guard_counts(15, 60, 200)
    assert S.hypotheses(cells, states)["guard_label"] == "G-F"


def test_pilot_never_opens_labels(tmp_path):
    opened = []
    with pytest.raises(S.ScoreFault):
        S.run(tmp_path, lambda: opened.append(True), lambda _: (None, None))
    summary = tmp_path / "summary.json"
    assert S.main(["--out", str(tmp_path), "--summary", str(summary)]) == 2
    assert not opened and not summary.exists()


def test_complete_unit_archive_and_estimates(tmp_path, monkeypatch):
    d = terminal(tmp_path)
    d.mkdir(parents=True)
    model = d / "final.pt"
    model.write_bytes(bytes(range(4)))
    key = "synthetic|train|0"
    arr = np.full((3, 41), -np.log(41), dtype=np.float32)
    np.savez(d / "lp.npz", **{key: arr})
    mark = dict(
        id="Z",
        arm="Z",
        seed=None,
        k=None,
        n_decoded=1,
        final_sha256=S.file_hash(model),
        lp_sha256=S.file_hash(d / "lp.npz"),
    )
    put(d / "done.json", mark)
    _, cells = all_cells()

    def fake_unit(streams, items, seed, engine):
        assert seed == 1 and np.array_equal(streams[key], arr)
        return cells["Z"]

    monkeypatch.setattr(S, "score_unit", fake_unit)
    result = S.run(tmp_path, lambda: {key: {}}, lambda _: (None, None))
    assert result["decoder_label"] == "M-N" and result["guard_label"] == "G-N"
    assert result["conditions"]["Z"]["rates"]["primary"]["PER"] == 0.8
    with pytest.raises(S.ScoreFault, match="key set"):
        S.run(tmp_path, lambda: {"other": {}}, lambda _: (None, None))
    mark["lp_sha256"] = "0" * 64
    put(d / "done.json", mark)
    with pytest.raises(S.ScoreFault, match="archive hash"):
        S.run(tmp_path, lambda: {key: {}}, lambda _: (None, None))


def test_writer_to_guard_replay(tmp_path):
    """A writer-format archive with a closed check-only gate and an open prior-label gate."""
    import cg2
    import mpd

    cg2.torch.set_num_threads(1)
    d = terminal(tmp_path)
    d.mkdir(parents=True)
    (d / "final.pt").write_bytes(b"synthetic model digest fixture")
    items = {}
    streams = {}
    parts = [(s, p, 35) for s in range(1, 17) for p in ("val", "pool")]
    parts += [(s, p, n) for s in range(17, 25) for p, n in (("train", 350), ("val", 40), ("pool", 40))]
    for s, part, n in parts:
        for i in range(n):
            key = f"test{s}|{part}|{i}"
            items[key] = dict(
                session=s,
                part=part,
                i=i,
                gate_pool=s <= 16,
                truth="aa",
                ph=None if i == 1 else [2],
                overlap=i == 0,
                fit=part == "train" and 45 <= i < (62 if s == 24 else 63),
            )
            lp = np.full((2, 41), -20.0, np.float32)
            lp[:, 2] = 0.0
            streams[key] = lp
    digest = mpd.save_lp(dict(reversed(streams.items())), d / "lp.npz")
    put(
        d / "done.json",
        dict(
            id="Z",
            arm="Z",
            seed=None,
            k=None,
            n_decoded=len(items),
            lp_sha256=digest,
            final_sha256=S.file_hash(d / "final.pt"),
        ),
    )

    def view(lp):
        return dict(
            decoder_text="aa", top1="aa", words=["aa"], risk=0.0, score=1.0, offered=["aa"], mono=np.ones(1)
        )

    result = S.run(tmp_path, lambda: items, lambda _: (cg2.merged_config(), view))
    cell = result["conditions"]["Z"]
    assert cell["guard"]["commits"] == cell["guard"]["items"] == 3080
    assert cell["guard"]["labels_at_open"] == 1165
    assert cell["checks_only"]["commits"] == 7 * 385
    assert cell["secondary_layout"]["commits"] == 280
    assert cell["fresh"]["commits"] == cell["fresh"]["items"] == 2297
    assert cell["overlap_removed"] == cell["all_oov"] == 24
    assert cell["decoder"]["primary"][17] == [0, 424, 0, 427, 0, 854]
    assert cell["calibration"]["n"] == 3440 and cell["calibration"]["ece"] == 0
    assert '"aa"' not in json.dumps(result, allow_nan=False)


def test_dry_z_unit_to_scorer(tmp_path):
    """Use the actual unit writer, a tiny randomly initialized GRU and generated inputs."""
    from types import SimpleNamespace

    import cg2
    import mpd

    terminal(tmp_path)
    cfg = mpd.CFG["dry"]["e2_model"]
    mpd.torch.manual_seed(0)
    mpd.torch.set_num_threads(1)
    model = mpd.build_torch_model(mpd.LookaheadGRUConfig(**cfg))
    mpd.M.patch_model(model)
    rng = np.random.default_rng(13)
    keys = [(0, "val", 0), (16, "train", 0), (16, "val", 0), (16, "pool", 0)]
    arrays = {k: rng.standard_normal((80 + i, 512)).astype(np.float32) for i, k in enumerate(keys)}
    t12 = SimpleNamespace(X=lambda *k: arrays[k], key=lambda j, p, i: f"syn{j}|{p}|{i}")
    ctx = SimpleNamespace(
        out=tmp_path,
        t12=t12,
        dev="cpu",
        steps=mpd.CFG["dry"]["steps"],
        base=lambda: (cfg, model.state_dict()),
        clock=None,
    )
    job = mpd.Job(ctx)
    job.dk = keys
    job.unit(S.L.core_units()[0], {}, dict(L=1, J=1, O=1))
    items = {
        t12.key(j, p, i): dict(
            session=j + 1, part=p, i=i, gate_pool=j < 16, truth="aa", ph=[2], overlap=False, fit=False
        )
        for j, p, i in keys
    }

    def view(lp):
        return dict(decoder_text="", top1="", words=[], risk=1.0, score=-np.inf, offered=[], mono=np.empty(0))

    with pytest.raises(S.ScoreFault, match="registered scoring cohort"):
        S.run(tmp_path, lambda: items, lambda _: (cg2.merged_config(), view))


@pytest.mark.parametrize("secondary", [False, True])
def test_empty_replay_never_assigns_condition_label(monkeypatch, secondary):
    import cg2

    monkeypatch.setattr(S, "guard_counts", lambda *args: pytest.fail("label on incomplete replay"))
    with pytest.raises(S.ScoreFault, match="registered replay denominator"):
        S.replay({}, [], cg2.merged_config(), 1, secondary=secondary)


@pytest.mark.parametrize("marker", ["BUDGET_STOP", "DONE", "FAULT", "FAILED"])
def test_unrelated_terminal_directory_preserves_default_summary(tmp_path, monkeypatch, marker):
    experiment = tmp_path / "experiment"
    put(experiment / "config.json", S.read(S.HERE / "config.json"))
    for name in ("preregistration.md", "p19-11-t15-control-preregistration.md", "drop_score.json"):
        for path in (S.HERE / name, S.HERE / (name + ".sha256")):
            (experiment / path.name).write_bytes(path.read_bytes())
    summary = experiment / "results" / "summary.json"
    put(summary, {"decoder_label": "M-P"})
    original = summary.read_bytes()
    unrelated = tmp_path / "unrelated"
    unrelated.mkdir()
    (unrelated / marker).touch()
    monkeypatch.setattr(S, "HERE", experiment)
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(tmp_path / "data"))

    assert S.main(["--out", str(unrelated)]) == 2
    assert summary.read_bytes() == original


def test_budget_stop_keeps_labels_sealed(tmp_path):
    put(tmp_path / "BUDGET_STOP", dict(fits=False))
    summary = S.run(tmp_path, lambda: pytest.fail("label access"), lambda _: pytest.fail("route access"))
    assert summary["decoder_label"] == "M-N" and summary["guard_label"] == "G-N"


def test_cli_from_generated_truth_to_aggregate(tmp_path, monkeypatch):
    import cg2

    cfg = S.read(S.HERE / "config.json")

    def directory(key):
        return tmp_path / cfg[key].removeprefix("<bci-data>/")

    out = directory("out")
    out.mkdir(parents=True)
    d = terminal(out)
    d.mkdir(parents=True)
    (d / "final.pt").write_bytes(b"model placeholder")
    source_sessions = [f"s{i}" for i in range(8)]
    put(directory("t15_derived") / "sessions.json", source_sessions)
    put(directory("t15_derived") / "texts.json", {s: {"train": ["aa"]} for s in source_sessions})
    roles = S.read(S.HERE / "results/session_roles.json")
    rows = roles["rows"]
    fit, target, streams = [], {}, {}
    t12 = directory("t12_derived")
    t12.mkdir(parents=True)
    for j, rec in enumerate(rows):
        s = rec["name"]
        if j >= 16:
            after_check = rec["train"] - 45 - rec["fresh_phase_c"]
            indices = [*range(rec["p19_06_items"] - after_check), *range(45, 45 + after_check)]
            fit.extend((j, "train", i) for i in indices)
        target[s] = {}
        arrays = {}
        for part in ("train", "val", "pool"):
            n = rec[part]
            target[s][part] = ["AA" if part == "val" else "bb"] * n
            arrays[part + "_n"] = np.array(n)
            arrays[part + "_known"] = np.full(n, part != "pool")
            if j >= 16 or part != "train":
                for i in range(n):
                    arrays[f"{part}_ph{i}"] = np.array([2], np.int16)
                    streams[f"{s}|{part}|{i}"] = np.full((2, 41), -np.log(41), dtype=np.float32)
        np.savez(t12 / (s + ".npz"), **arrays)
    put(directory("p19_06_fit_set"), dict(fit=fit, stop=[]))
    put(t12 / "texts.json", target)
    np.savez(d / "lp.npz", **streams)
    put(
        d / "done.json",
        dict(
            id="Z",
            arm="Z",
            seed=None,
            k=None,
            n_decoded=len(streams),
            lp_sha256=S.file_hash(d / "lp.npz"),
            final_sha256=S.file_hash(d / "final.pt"),
        ),
    )
    original = S.read
    monkeypatch.setattr(
        S, "read", lambda p: roles if p == S.HERE / "results/session_roles.json" else original(p)
    )
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(tmp_path))

    def view(lp):
        return dict(
            decoder_text="bb",
            top1="bb",
            words=["bb"],
            risk=0.0,
            score=0.91,
            offered=["bb"],
            mono=np.array([0.91]),
        )

    monkeypatch.setattr(S, "make_engine", lambda _: (cg2.merged_config(), view))
    summary = tmp_path / "summary.json"
    assert S.main(["--out", str(out), "--summary", str(summary)]) == 0
    cell = original(summary)["conditions"]["Z"]
    assert cell["overlap_removed"] == 320
    assert cell["primary_oov"] == cell["all_oov"] == 320
    assert cell["rates"]["primary"] == {"PER": 1.0, "WER": 0.0, "CER": 0.0}
    assert cell["rates"]["all"]["WER"] == pytest.approx(320 / 3440)
    assert cell["fresh"]["items"] == roles["totals"]["fresh_phase_c"]
    assert all(token not in summary.read_text() for token in ('"bb"', '"aa"', rows[16]["name"]))
    for section, key in ((roles["totals"], "phase_c"), (rows[16], "val")):
        section[key] -= 1
        assert S.main(["--out", str(out), "--summary", str(summary)]) == 5
        fault = original(summary)
        assert fault["condition_label"] == "T-X" and "conditions" not in fault
        assert "registered role" in fault["reason"]
        section[key] += 1


def test_committed_budget_cut_layout(tmp_path, monkeypatch):
    """The cut list of the committed results/budget.json: groups 0-2 cut, no model folders for cut units."""
    from copy import deepcopy

    import render_results as R

    budget = S.read(S.HERE / "results" / "budget.json")
    cfg = S.read(S.HERE / "config.json")
    pins = {k: v[1] for k, v in cfg["frozen"].items()}
    pins.update(preregistration=S.PLAN, preregistration_sidecar=S.PLAN)
    put(tmp_path / "checks.json", dict(input_problems=[], hashes={k: dict(ok=True, sha256=v) for k, v in pins.items()}))
    (tmp_path / "budget.json").write_bytes((S.HERE / "results" / "budget.json").read_bytes())
    kept = set(budget["kept"])
    cut = {u for c in budget["cuts"] for u in c["removed"]}
    states = {u["id"]: "done" if u["id"] in kept else "cut" for u in S.L.core_units()}
    assert {u for u, v in states.items() if v == "cut"} == cut
    put(tmp_path / "execution.json", dict(units=states))
    for u in kept:
        put(tmp_path / "models" / u / "done.json", dict(id=u))
    (tmp_path / "DONE").touch()
    assert S.read_states(tmp_path) == states
    assert not any((tmp_path / "models" / u).exists() for u in cut)

    _, cells = all_cells()
    scored = []
    monkeypatch.setattr(S, "score_archive", lambda out, u, items, engine, deadline=None: (
        scored.append(u["id"]) or deepcopy(cells[u["id"]])))
    summary = json.loads(json.dumps(S.run(tmp_path, lambda: {}, lambda _: (None, None)), allow_nan=False))
    assert set(scored) == kept
    assert set(summary["conditions"]) == kept and not set(summary["conditions"]) & cut
    assert summary["qualifiers"] == ["+parity", "1 seed at K = 25", "1 seed at K = 50"]
    h = summary["hypotheses"]
    for k in ("25", "50"):
        assert h["H1"]["comparisons"][k]["per_seed"].keys() == {"1"}
    assert h["H1"]["comparisons"]["100"]["per_seed"].keys() == {"1", "2"}
    assert h["HG1"] == dict(result="pass", complete=True, missing=[], observed_failures=[],
                            nonvacuous=len(kept), abstention_only=False)
    assert (summary["decoder_label"], summary["guard_label"]) == ("M-P", "G-P")
    assert summary["label_free_share"] is None
    report = R.render(summary)
    assert "Qualifiers: +parity, 1 seed at K = 25, 1 seed at K = 50" in report
    assert "Descriptive label-free share: N (cut)." in report
    assert "| JSHUF-200-s1 | cut |" in report and "| J-25-s2 | cut |" in report


def test_engine_requires_guard_route_and_bounds_cache(monkeypatch):
    """L2: no raw-stream fallback. L3: the route cache is cleared before each unit."""
    from types import SimpleNamespace

    import cg2

    def make_route():
        cache = {}

        def route(lp):
            key = lp.tobytes()
            if key not in cache:
                cache[key] = [{"text": "aa"}]
            return cache[key]

        return route

    route = make_route()
    tap = SimpleNamespace(inner=route, last=None)
    guard = SimpleNamespace(commit_score=SimpleNamespace(threshold=0.90))
    monkeypatch.setattr(cg2, "Ctx", lambda *args: SimpleNamespace(tap=tap, load_guard=lambda: guard))
    decodes = {"route": True}

    def prefix_out(g, t, lp, k):
        t.last = t.inner(lp) if decodes["route"] else None
        return {}

    monkeypatch.setattr(cg2, "prefix_out", prefix_out)
    cfg, view = S.make_engine(None)
    assert guard.commit_score.threshold == 0.90
    lp = np.zeros((2, 41), np.float32)
    first = view(lp)["decoder_text"]
    cache = S.route_cache(route)
    assert len(cache) == 1
    view.reset()
    assert not cache and view(lp)["decoder_text"] == first
    decodes["route"] = False
    with pytest.raises(S.ScoreFault, match="did not decode"):
        view(lp)
    with pytest.raises(S.ScoreFault, match="cache not found"):
        S.route_cache(lambda lp: None)


def test_run_resets_engine_between_units(tmp_path, monkeypatch):
    terminal(tmp_path)
    states = S.read(tmp_path / "execution.json")["units"]
    states["OFULL-s1"] = "done"
    put(tmp_path / "execution.json", dict(units=states))
    (tmp_path / "models" / "OFULL-s1" / "skipped.json").unlink()
    put(tmp_path / "models" / "Z" / "done.json", dict(id="Z"))
    put(tmp_path / "models" / "OFULL-s1" / "done.json", dict(id="OFULL-s1"))
    _, cells = all_cells()
    events = []

    def view(lp):
        return {}

    view.reset = lambda: events.append("reset")
    monkeypatch.setattr(S, "score_archive", lambda out, u, items, engine, deadline=None: (
        events.append(u["id"]) or dict(cells[u["id"]])))
    S.run(tmp_path, lambda: {}, lambda _: (None, view))
    assert events == ["reset", "Z", "reset", "OFULL-s1"]
