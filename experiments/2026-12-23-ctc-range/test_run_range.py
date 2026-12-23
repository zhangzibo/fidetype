"""Generated beams, clocks, gates, inputs and receipts only."""
from contextlib import nullcontext
from importlib.util import module_from_spec, spec_from_file_location
from itertools import count
import json
from pathlib import Path
from types import SimpleNamespace as NS

import numpy as np
import pytest

spec = spec_from_file_location("stage2", Path(__file__).with_name("run_range.py"))
r = module_from_spec(spec)
spec.loader.exec_module(r)
f = r.f
fixtures = f.module(r.PREV / "test_run_fast.py")
fixtures.f = f  # Reuse generated inputs only, with this private supervisor.


@pytest.mark.parametrize("make", [r.frame_beam, r.cost.second_beam])
def test_same_state_fresh_finalization(make):
    beam = make(["", "a", "b", " "])
    rng = np.random.default_rng(42)
    for size in (4, 4, 2):
        beam.push(np.log(rng.dirichlet(np.ones(4), size=size)))
    before = r.cost.finish(beam)
    shadow = r.opposite(beam)
    assert shadow._vs is beam._vs and shadow._chunks is beam._chunks
    assert shadow._final is None and shadow._pairs is not beam._pairs
    assert shadow.frame_only != beam.frame_only
    assert len(before) > 1 and r.encode(before) == r.encode(r.cost.finish(shadow))
    for item in (beam, shadow):
        variants = item.finalize()[0].confidence_variants
        assert ("nbest" in variants) is (not item.frame_only)
    assert r.encode(before) != r.encode(before[::-1])
    assert r.encode([("a", -0.)]) != r.encode([("a", 0.)])


@pytest.mark.parametrize("native", [False, True])
def test_stream_through_both_arms(monkeypatch, tmp_path, native):
    """Actual FL, second beam, analyser and score calls through measure()."""
    from fidetype.lm.ngram import CharNgramLM

    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(tmp_path))
    cost = r.cost
    lf = cost.historical()
    if native:
        if not r.SCORER.is_file() or not f.module(r.SCORER).DLL.is_file():
            pytest.skip("requires reviewed local CPU build")
        scorer = f.module(r.SCORER).ctc_logliks
    else:
        scorer = lf.ctc_logliks
    monkeypatch.setattr(cost, "N", 1)
    monkeypatch.setattr(f, "WARM", 1)
    monkeypatch.setattr(cost, "clock", count().__next__)
    p, dec = lf.p1107(), lf.p1111().DEC
    lm = CharNgramLM(order=2).train(["ab ab", "ba ba", "aa bb"])
    monkeypatch.setattr(p, "lm", lambda: lm)
    monkeypatch.setattr(p, "lex_norm", lambda: frozenset(["ab"]))
    monkeypatch.setattr(lf, "load_json", lambda _: dict(words=["ab"], k_min=1, r_min=0, r_max=1000))
    monkeypatch.setattr(dec, "load_cache", lambda: pytest.fail("private cache"))
    monkeypatch.setattr(lf.Learned, "digest", lambda self: "c71fc7ed44fa")
    monkeypatch.setattr(cost, "read", lambda _: dict(mean=[0]*10, scale=[1]*10, lo=[-20]*10,
                                                      hi=[20]*10, coef=[.01]*10, intercept=2, dropped=[]))
    events = []
    original = cost.finish

    def finish(beam):
        events.append(("finalize", beam.frame_only))
        return original(beam)

    def replay(arm, root):
        fn = cost.Confidence(lf, arm)
        assert fn.arm == "stream"
        ids = [0, 0, 0, fn.an.KV.index("a"), fn.an.KV.index("a"), 0, fn.an.KV.index("b"), 0, 0]
        x = np.full((len(ids), len(fn.an.KV)), -20.)
        x[np.arange(len(ids)), ids] = 0.

        def session():
            rows = []

            def end():
                fn(np.concatenate(rows))
                events.append("guard returned")
                return NS(action="offer", text=None, complete=True, n_words_committed=0, p_top1=.7)

            return NS(push=lambda piece: rows.append(piece) or piece, end=end)

        with fn.installed():
            for i, data in enumerate((x, x, x, x[:2])):
                events.clear()
                model = NS(push=lambda _: None) if i < 2 else None
                d, timing = cost.window(data, NS(session=session, audit_log=[]), fn, model)
                assert fn.second.frame_only == (arm == "fast")
                if i < 3:
                    assert events == [("finalize", arm == "fast"), "guard returned", ("finalize", arm == "stream")]
                    assert timing["ctc"] == 1 and d["top1"] == "ab"
                else:
                    assert events == ["guard returned"] and timing["ctc"] == 0
        for suffix in ("json", "jsonl"):
            (root / f"{arm}.{suffix}").touch()

    monkeypatch.setattr(cost, "finish", finish)
    monkeypatch.setattr(cost, "measure", replay)
    reports = []
    for arm in f.ARMS:
        root = tmp_path / arm
        root.mkdir()
        r.measure(arm, root, scorer, "generated")
        rec = f.read(root / "audit.json")
        assert r.check_beam(rec["beam"], rec["groups"])
        assert [g["calls"] for g in rec["beam"]["groups"].values()] == [1, 1, 1, 0]
        assert all(g["bad"] == 0 for g in rec["groups"].values())
        reports.append((rec["beam"], rec["trace"], rec["groups"]))
    assert reports[0] == reports[1]


@pytest.mark.parametrize("change", ["missing", "duplicate", "score", "order"])
def test_active_beam_checks_even_during_warmup(change):
    a = r.Audit("fast", None)
    beam = r.frame_beam(["", "a", "b"])
    beam.push(np.log(np.array([[.2, .4, .4]])))
    x = np.zeros((1, 3))
    fn = NS(second=beam, input=x, analysis=dict(status="ok", n_u=1))
    a.reference = lambda *args, **kw: np.zeros(1)
    finish = a.finish

    def altered(b):
        pairs = finish(b)
        if b.frame_only and change == "score":
            text, score = pairs[-1]
            pairs[-1] = text, float(np.nextafter(score, 0.))
        if b.frame_only and change == "order":
            pairs.reverse()
        return pairs

    def window(*args):
        for _ in range({"missing": 0, "duplicate": 2}.get(change, 1)):
            a.capture_finish(beam)
        a.calls.append((x, [(1,)], np.zeros(1)))
        return dict(action="offer", text=None, complete=True, n_words_committed=0,
                    top1="", gate=True, p_top1=.5), {}

    a.finish = altered
    a.window_fn = window
    if change in ("missing", "duplicate"):
        with pytest.raises(ValueError, match="beam finalization"):
            a.window(x, None, fn, object())
    else:
        a.window(x, None, fn, object())
        assert a.beams["warm"]["mismatches"] == 1


@pytest.fixture
def lab(tmp_path, monkeypatch):
    lab = fixtures.lab.__wrapped__(tmp_path, monkeypatch)
    env = dict(TEMP=str(tmp_path), HIP_VISIBLE_DEVICES="-1", CUDA_VISIBLE_DEVICES="-1",
               OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
    monkeypatch.setattr(r, "os", NS(name="nt", environ=env, getenv=env.get))
    monkeypatch.setattr(r, "tempfile", NS(gettempdir=lambda: str(tmp_path)))
    monkeypatch.setattr(r, "sys", NS(flags=NS(isolated=True), dont_write_bytecode=True))
    monkeypatch.setattr(f.op, "HOST", "test")
    monkeypatch.setattr(f.op, "keep_awake", lambda: nullcontext(True))
    monkeypatch.setattr(r, "identity", lambda kernel: lab.method)

    def kernel(path):
        assert path == r.SCORER
        return lab.kernel

    monkeypatch.setattr(f, "module", kernel)
    return lab


def receipt(problem=None, **kwargs):
    def generate(arm, root):
        fixtures.receipt(**kwargs)(arm, root)
        path = root / "audit.json"
        rec = f.read(path)
        groups = {k: dict(calls=v["sets"], pairs=v["sets"], mismatches=0) for k, v in rec["groups"].items()}
        beam = dict(full="ab"*32, frame="ab"*32, groups=groups)
        if problem == "omitted":
            groups["real"]["calls"] -= 1
        if problem == "mismatch":
            groups["real"]["mismatches"] = 1
        if problem == "different":
            beam.update(full="ef"*32, frame="ef"*32)
        if problem == "shadow":
            beam.update(frame="ef"*32)
        path.write_text(json.dumps(dict(rec, beam=beam)))
    return generate


@pytest.mark.parametrize("problem", [None, "omitted", "mismatch", "different", "shadow", "quality", "ctc", "budget"])
def test_cli_and_complete_receipts(lab, problem):
    assert f.op.command("fast", lab.state)[3] == str(r.HERE / "run_range.py")
    assert lab.state.name == "ctc-range-p11-31"
    with pytest.raises(ValueError, match="use --run"):
        r.main([])
    lab.queued = [receipt(foreign=5), receipt(latency=.1),
                  receipt(problem, match=problem != "quality", bad=int(problem == "ctc"),
                          chunk=.041 if problem == "budget" else .04)]
    target = lab.state / "comparison.json"
    if problem == "omitted":
        with pytest.raises(ValueError, match="incomplete beam"):
            r.main(["--run"])
        assert not target.exists()
        return
    r.main(["--run"])
    result = f.read(target)
    assert lab.runs == ["stream", "stream", "fast"]
    assert result["success"] == (problem is None)
    assert result["verified_speedup"] == (problem in (None, "budget"))
    assert result["beam_agreement"] == (problem not in ("different", "mismatch", "shadow"))
    assert result["p95_delta_ms"]["callback_beam"] < 0
    assert result["scorer"] == r.SCORER.stem


def test_cli_stop_and_worker(lab, monkeypatch):
    (lab.state / "STOP").touch()
    with pytest.raises(ValueError, match="STOP"):
        r.main(["--run"])
    assert not lab.runs
    calls = []

    def worker(*args):
        assert f.measure is r.measure and f.first_clean is r.first_clean and f.compare is r.compare
        calls.append(args)

    monkeypatch.setattr(f, "worker", worker)
    root = lab.state / "fast-1"
    r.main(["fast", str(root)])
    assert calls == [(lab.state, "fast", root, lab.kernel)]


@pytest.mark.parametrize("change", ["binary", "method"])
def test_resume_requires_same_implementation(lab, change):
    lab.loads = [25.] * 10
    with pytest.raises(TimeoutError):
        r.main(["--run"])
    if change == "binary":
        lab.kernel.DLL.write_bytes(b"changed generated file")
    else:
        lab.method = "another method"
    with pytest.raises(ValueError, match="method changed"):
        r.main(["--run"])
    assert not lab.runs and not (lab.state / "comparison.json").exists()


def saved_attempt(lab, arm, index, **kwargs):
    root = lab.state / f"{arm}-{index}"
    root.mkdir()
    f.save(root / "admission.json", dict(method=lab.method, arm=arm, attempt=root.name))
    receipt(**kwargs)(arm, root)
    f.save(root / "finished.json", {k: f.digest(root / k) for k in ("audit.json", f"{arm}.iso.json")})


@pytest.mark.parametrize("arm,indices", [("stream", (2,)), ("fast", (2,)), ("stream", (1, 3)),
                                        ("stream", (1, 2)), ("fast", (1,))])
def test_no_launch_on_gap_extra_clean_or_wrong_order(lab, arm, indices):
    for index in indices:
        saved_attempt(lab, arm, index)
    lab.queued = [receipt(latency=.1), receipt()]
    with pytest.raises(ValueError, match="history|clean"):
        r.main(["--run"])
    assert lab.steps == 0 and not lab.runs and not (lab.state / "comparison.json").exists()


@pytest.mark.parametrize("fault", [None, "incomplete", "job_object", "timing_lock_held", "affinity_set",
                                   "priority_set", "wrong cpus", "timeout", "load", "clean flag",
                                   "wrong command", "exit", "no start", "no log", "summary", "finished"])
def test_stop_recovery_needs_worker_and_isolation(lab, fault):
    def stopped(arm, root):
        (lab.state / "STOP").touch()
        (root / "STOP").touch()
        if fault != "no start":
            (root / "started").touch()
        if fault != "no log":
            (root / f"{arm}.jsonl").touch()
        if fault in ("summary", "finished"):
            (root / (f"{arm}.json" if fault == "summary" else "finished.json")).touch()
        rec = dict(command=f.op.command(arm, root), exit_code=3)
        if fault != "incomplete":
            rec.update({"class": "timing"}, cpus=[8, 10, 12, 14], job_object=True,
                       timing_lock_held=True, affinity_set=True, priority_set=True,
                       priority="above_normal", cpu_model="test", wall_s=f.LIMIT,
                       foreign_load_pct=0., idle_sibling_load_pct=0., machine_load_pct=1.,
                       clean=True, clean_reasons=[])
        if fault in ("job_object", "timing_lock_held", "affinity_set", "priority_set"):
            rec[fault] = False
        rec.update({"wrong cpus": {"cpus": []}, "timeout": {"wall_s": f.LIMIT + 100},
                    "load": {"machine_load_pct": None}, "clean flag": {"clean": False},
                    "wrong command": {"command": []}, "exit": {"exit_code": 0}}.get(fault, {}))
        f.save(root / f"{arm}.iso.json", rec)
        raise ValueError("operator stop")

    lab.queued = [receipt(latency=.1), stopped, receipt()]
    with pytest.raises(ValueError, match="operator stop"):
        r.main(["--run"])
    (lab.state / "STOP").rename(lab.state / "STOP-archived")
    target = lab.state / "comparison.json"
    if fault is None:
        r.main(["--run"])
        assert lab.runs == ["stream", "fast", "fast"]
        assert f.read(target)["results"]["fast"]["attempt"] == "fast-2"
    else:
        with pytest.raises(ValueError, match="stop"):
            r.main(["--run"])
        assert lab.runs == ["stream", "fast"] and not target.exists()


@pytest.mark.parametrize("ci", [None, [], [1.], [1., 2., 3.], [2., 1.], [False, 1.], ["1", 2.],
                                [1., float("inf")], [float("-inf"), 1.], [1., 1.]])
def test_interval_checked_even_with_matching_digests(lab, ci):
    def write(arm, root):
        receipt()(arm, root)
        summary = root / f"{arm}.json"
        summary.write_text(json.dumps(dict(f.read(summary), ci=ci)))
        path = root / "audit.json"
        path.write_text(json.dumps(dict(f.read(path), result=f.digest(summary))))

    lab.queued = [receipt(latency=.1), write]
    target = lab.state / "comparison.json"
    if ci == [1., 1.]:
        r.main(["--run"])
        assert f.read(target)["success"]
    else:
        with pytest.raises(ValueError, match="bootstrap interval"):
            r.main(["--run"])
        assert not target.exists()
    assert lab.runs == ["stream", "fast"]


def test_method_binds_new_files(monkeypatch):
    monkeypatch.setattr(r, "base_identity", lambda k: "generated")
    changed = set()
    monkeypatch.setattr(f, "digest", lambda p: "changed" if p in changed else "generated")
    base = r.identity(None)
    for path in (r.HERE / "plan.md", r.HERE / "run_range.py", r.SCORER, r.SCORER.with_suffix(".c")):
        changed.add(path)
        assert r.identity(None) != base
        changed.clear()
    assert r.HARNESS in f.PINS and (r.ROOT / "src/fidetype/lm/beam.py") in f.PINS
