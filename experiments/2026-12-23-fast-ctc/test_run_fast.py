"""Synthetic only. No machine load sampling or recorded inputs."""
from contextlib import nullcontext
from copy import deepcopy
from importlib.util import module_from_spec, spec_from_file_location
from itertools import count
import json
from pathlib import Path
from types import SimpleNamespace as NS

import numpy as np
import pytest

spec = spec_from_file_location("p1131", Path(__file__).with_name("run_fast.py"))
f = module_from_spec(spec)
spec.loader.exec_module(f)


@pytest.mark.parametrize("relative", ["experiments/2026-11-20-p11-07-emg-beam-lm/lmbeam.py",
                                      "src/fidetype/lang.py"])
def test_identity_stops_on_import_drift(monkeypatch, relative):
    target = f.REPO / relative
    original = Path.read_bytes

    def changed(path):
        return original(path) + (b"# generated edit\n" if path == target else b"")

    monkeypatch.setattr(Path, "read_bytes", changed)
    monkeypatch.setattr(f.cost, "historical", lambda: pytest.fail("reached input inventory"))
    with pytest.raises(ValueError, match="historical source drift"):
        f.identity(NS(DLL=f.HERE / "fast_ctc.c"))


def test_generated_beams_and_native_kernel(monkeypatch, tmp_path):
    """Actual FL, incremental beam-64, confidence and native scores. Fake session and clocks."""
    from fidetype.lm.ngram import CharNgramLM

    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(tmp_path))
    kernel = f.module(f.HERE / "fast_ctc.py")
    if not kernel.DLL.is_file():
        pytest.skip("requires the reviewed local build")
    monkeypatch.setattr(f.cost, "clock", count().__next__)
    monkeypatch.setattr(f.cost, "N", 1)
    monkeypatch.setattr(f, "WARM", 1)
    lf = f.cost.historical()
    p, r = lf.p1107(), lf.p1111()
    lm = CharNgramLM(order=2).train(["ab ab", "ba ba", "aa bb"])
    monkeypatch.setattr(p, "lm", lambda: lm)
    monkeypatch.setattr(p, "lex_norm", lambda: frozenset(["ab"]))
    monkeypatch.setattr(lf, "load_json", lambda _: dict(words=["ab"], k_min=1, r_min=0, r_max=1000))
    monkeypatch.setattr(r.DEC, "load_cache", lambda: pytest.fail("unexpected decoder cache"))
    monkeypatch.setattr(lf.Learned, "digest", lambda self: "c71fc7ed44fa")
    monkeypatch.setattr(f.cost, "read", lambda _: dict(mean=[0]*10, scale=[1]*10, lo=[-20]*10,
                                                      hi=[20]*10, coef=[.01]*10, intercept=2, dropped=[]))
    reports = []
    for arm in f.ARMS:
        audit = f.Audit(arm, kernel.ctc_logliks)
        fn = audit.build(lf, arm)
        assert fn.arm == "stream"
        assert audit.timed is (kernel.ctc_logliks if arm == "fast" else lf.ctc_logliks)
        ids = [0, 0, 0, fn.an.KV.index("a"), fn.an.KV.index("a"), 0, fn.an.KV.index("b"), 0, 0]
        x = np.full((len(ids), len(fn.an.KV)), -20.)
        x[np.arange(len(ids)), ids] = 0.
        pushed = []

        def session():
            rows = []

            def end():
                fn(np.concatenate(rows))
                return NS(action="offer", text=None, complete=True, n_words_committed=0, p_top1=.7)

            return NS(push=lambda piece: rows.append(piece) or piece, end=end)

        with fn.installed():
            for i, data in enumerate((x, x, x, x[:2])):
                model = NS(push=pushed.append) if i < 2 else None
                d, times = audit.window(data, NS(session=session, audit_log=[]), fn, model)
                assert len(times["chunks"]) == (len(data)-1)//4
                if i < 3:
                    assert times["ctc"] == 1 and d["top1"] == "ab"
                    assert times["earlier_beam"] == 2 and times["last_second_push"] == 1
                else:
                    assert times["ctc"] == 0 and not d["gate"]
        assert pushed == [0, 4, 8] * 2
        reports.append(audit.report())
    assert reports[0] == reports[1]
    assert [v["sets"] for v in reports[0]["groups"].values()] == [1, 1, 1, 0]
    assert all(not v["bad"] for v in reports[0]["groups"].values())


def test_outside_clock_and_wrong_score(monkeypatch):
    events = []

    def scorer(name, value):
        def call(x, seqs, blank):
            events.append(name)
            return np.array([value])
        return call

    x = np.zeros((1, 2))
    fn = NS(exact=scorer("stream", 1.), input=x, analysis=dict(status="ok", n_u=1))
    monkeypatch.setattr(f.cost, "Confidence", lambda *_: fn)
    audit = f.Audit("fast", scorer("fast", 2.))
    audit.build(None, "fast")

    def span(*args):
        events.append("start")
        fn.exact(x, [(1,)])
        events.append("end")
        return dict(action="offer", text=None, complete=True, n_words_committed=0, top1="", gate=True,
                    p_top1=.5), {}

    audit.window_fn = span
    audit.window(x, None, fn, object())
    assert events == ["start", "fast", "end", "stream"]
    assert audit.groups["warm"]["bad"] == 1
    with pytest.raises(ValueError, match="incomplete"):
        audit.report()
    fn.analysis = None
    with pytest.raises(ValueError, match="duplicate"):
        audit.window(x, None, fn, object())


def test_finite_tolerance_and_impossible_paths():
    a = np.array([0., -np.inf, -np.inf, np.inf, np.nan, 0.])
    b = np.array([f.TOL, -np.inf, 0., np.inf, np.nan, 2*f.TOL])
    assert f.numerical(a, b, 6) == (4, 1, 2*f.TOL)
    for other in (b[:-1], b.astype("f4"), b[:, None]):
        with pytest.raises(ValueError):
            f.numerical(a, other, 6)


@pytest.fixture
def lab(tmp_path, monkeypatch):
    state = tmp_path / f.STATE
    state.mkdir()
    lab = NS(state=state, now=0, jobs=[], runs=[], queued=[], loads=[24.99]*8, steps=0,
             kernel=NS(DLL=tmp_path/"synthetic"), method="test")
    lab.kernel.DLL.touch()

    def sample():
        lab.steps += 1
        return [(0, 0)] if lab.steps % 2 else [(lab.loads.pop(0), 100)]

    def sleep(n):
        lab.now += n

    fake = NS(cpu_times=sample, load_pct=f.iso.load_pct, list_jobs=lambda prune: lab.jobs,
              TimingLock=lambda: NS(owner_path=tmp_path/"owner"), physical_cores=lambda: [],
              plan_classes=lambda _: NS(timing=(8, 10, 12, 14)), cpu_model=lambda: "test",
              CLEAN_FOREIGN_LOAD_PCT=5)
    monkeypatch.setattr(f, "iso", fake)
    monkeypatch.setattr(f.op, "iso", fake)
    monkeypatch.setattr(f.op, "time", NS(monotonic=lambda: lab.now, sleep=sleep, strftime=lambda _: "test"))
    monkeypatch.setattr(f, "time", f.op.time)
    monkeypatch.setattr(f.op, "os", NS(cpu_count=lambda: 1))
    monkeypatch.setattr(f.op, "inputs", lambda: None)
    monkeypatch.setattr(f, "identity", lambda kernel: lab.method)

    def attempt(state, arm, root):
        lab.runs.append(arm)
        lab.queued.pop(0)(arm, root)

    monkeypatch.setattr(f, "execute", attempt)
    return lab


def spans(latency, chunk):
    beam, ctc, push = latency / 16, latency / 2, latency / 32
    return dict(D=latency, last_push=latency/8, callback_inclusive=latency*.75, callback_beam=beam,
                callback_beam_plus_ctc=beam+ctc, last_second_push=push, earlier_beam=chunk/4,
                end_beam=beam+push, ctc=ctc, beam_plus_ctc=beam+push+ctc, chunks=[chunk])


def receipt(foreign=0., sibling=0., latency=.05, chunk=.04, match=True, control=0, bad=0, omit=()):
    def write(arm, root):
        iso = dict(command=f.op.command(arm, root), exit_code=0, cpus=[8,10,12,14], timing_lock_held=True,
                   affinity_set=True, priority_set=True, priority="above_normal", cpu_model="test",
                   job_object=True, wall_s=1., machine_load_pct=13., foreign_load_pct=foreign, idle_sibling_load_pct=sibling)
        reasons = []
        if foreign >= 5:
            reasons.append("other load on the class CPUs 5% >= 5.0%")
        if sibling >= 20:
            reasons.append("SMT siblings of timing cores busy 20%")
        iso.update({"class": "timing", "clean": not reasons, "clean_reasons": reasons})
        f.save(root / f"{arm}.iso.json", iso)
        n = f.cost.N
        path = root / f"{arm}.jsonl"
        with path.open("x") as log:
            for kind in f.cost.KINDS:
                for i in range(n):
                    yes = i < {"real": 285, "shuffled": control, "zeros": 0}[kind]
                    rec = dict(kind=kind, index=i, commit=yes, match=match)
                    if kind == "real":
                        rec["timing"] = spans(latency, chunk)
                        for field in omit:
                            del rec["timing"][field]
                    print(json.dumps(rec), file=log)
        score = dict(n_commits=285, n_wrong_commits=52, wrong_commit_rate=52/n, control_shuffled_commits=control,
                     control_zeros_commits=0, safe_v01=dict(status="certified", value=6.8, ci=[4.49, 9.63]))
        result = f.cost.summarize(path, score, True)
        summary = root / f"{arm}.json"
        f.save(summary, dict(arm=arm, **result))
        trace = {k: "00"*32 for k in ("inputs", "stream", "fast", "decisions")}
        groups = {k: dict(windows=f.WARM if k == "warm" else n, sets=n if k == "real" else 0,
                          scores=n if k == "real" else 0, bad=bad if k == "real" else 0, impossible=0,
                          max_abs=0.) for k in f.KINDS}
        f.save(root / "audit.json", dict(groups=groups, trace=trace, arm=arm, method="test",
                                          result=f.digest(summary), rows=f.digest(path)))
    return write


@pytest.mark.parametrize("arm", f.ARMS)
def test_partial_components_block_even_with_matching_summary_and_digests(lab, arm):
    omitted = set(spans(.05, .04)) - {"D", "ctc", "chunks"}
    lab.queued = [receipt(latency=.09 if name == "stream" else .05, omit=omitted if name == arm else ())
                  for name in f.ARMS]
    with pytest.raises(ValueError, match="missing or unexpected timing spans"):
        f.supervise(lab.state, 120, lab.kernel)
    assert lab.runs[-1] == arm and not (lab.state / "comparison.json").exists()


def test_component_names_sums_and_skipped_paths():
    t = spans(.05, .04)
    f.check_spans(t)
    for field in t:
        with pytest.raises(ValueError, match="timing spans"):
            f.check_spans({k: v for k, v in t.items() if k != field})
        if field != "chunks":
            with pytest.raises(ValueError, match="timing"):
                f.check_spans(dict(t, **{field: False}))
    for field in ("callback_beam_plus_ctc", "end_beam", "beam_plus_ctc"):
        with pytest.raises(ValueError, match="inconsistent"):
            f.check_spans(dict(t, **{field: t[field] / 2}))
    # A single final push and a failed input gate have no earlier beam, finalization or CTC.
    t.update(chunks=[], earlier_beam=0., callback_beam=0., ctc=0., callback_beam_plus_ctc=0.,
             end_beam=t["last_second_push"], beam_plus_ctc=t["last_second_push"])
    f.check_spans(t)


def test_supervisor_first_clean_and_boundary_budgets(lab):
    lab.loads = [25, 24, 1, 1, 3]
    lab.queued = [receipt(5), receipt(latency=.09), receipt(sibling=20), receipt()]
    f.supervise(lab.state, 120, lab.kernel)
    pair = f.read(lab.state / "comparison.json")
    assert pair["success"] and pair["p95_minus_budget_ms"]["fast"] == {"D": 0, "chunk": 0}
    assert pair["verified_speedup"] and pair["budgets"]["fast"] == {"D": True, "chunk": True}
    assert lab.runs == ["stream", "stream", "fast", "fast"] and lab.steps == 10
    with pytest.raises(ValueError, match="already recorded"):
        f.supervise(lab.state, 120, lab.kernel)


@pytest.mark.parametrize("problem", ["baseline", "control", "budget", "slow", "scores"])
def test_miss_is_terminal_without_retry(lab, problem):
    fast = receipt(latency=.09 if problem == "slow" else .05, chunk=.041 if problem == "budget" else .04,
                   control=int(problem == "control"), bad=int(problem == "scores"))
    lab.queued = [receipt(latency=.09, match=problem != "baseline"), fast]
    f.supervise(lab.state, 60, lab.kernel)
    pair = f.read(lab.state / "comparison.json")
    assert not pair["success"] and lab.runs == ["stream", "fast"]
    assert pair["quality"] == (problem not in ("baseline", "control"))
    assert pair["numerical"] == (problem != "scores")
    if problem == "budget":
        assert pair["verified_speedup"] and not pair["budgets"]["fast"]["chunk"]
        assert pair["p95_minus_budget_ms"]["fast"]["chunk"] == 1


def test_order_and_arm_identity(lab):
    lab.queued = [receipt(latency=.09), receipt()]
    f.supervise(lab.state, 60, lab.kernel)
    arms = f.read(lab.state / "comparison.json")["results"]
    for field in ("inputs", "decisions", "fast", "stream"):
        changed = deepcopy(arms["fast"])
        changed["trace"][field] = "ff"*32
        assert not f.compare(arms["stream"], changed)["success"]
    with pytest.raises(ValueError):
        f.compare(arms["stream"], arms["stream"])


def test_exhausted_retries_and_changed_code(lab):
    lab.queued = [receipt(5), receipt(sibling=20)]
    for _ in range(2):
        with pytest.raises(ValueError, match="two contaminated"):
            f.supervise(lab.state, 60, lab.kernel)
    lab.method = "different"
    with pytest.raises(ValueError, match="method changed"):
        f.supervise(lab.state, 60, lab.kernel)
    assert lab.runs == ["stream", "stream"]


def test_quiet_timeout_resume_and_evidence_drift(lab):
    lab.loads = [24, 25]
    lab.queued = [receipt()]
    with pytest.raises(TimeoutError):
        f.supervise(lab.state, 60, lab.kernel)
    assert lab.runs == ["stream"]
    p = lab.state / "stream-1/stream.jsonl"
    with p.open("a") as log:
        print("{}", file=log)
    with pytest.raises((KeyError, ValueError)):
        f.supervise(lab.state, 60, lab.kernel)
    assert lab.runs == ["stream"]


def test_no_competitors_or_partial_reuse(lab):
    lab.jobs.append(dict(label="other"))
    with pytest.raises(ValueError):
        f.supervise(lab.state, 60, lab.kernel)
    lab.jobs.clear()
    lab.queued = [lambda *_: None]
    for _ in range(2):
        with pytest.raises(FileNotFoundError):
            f.supervise(lab.state, 60, lab.kernel)
    assert lab.runs == ["stream"]


def test_stop_and_wall_limit(lab, monkeypatch):
    root = lab.state / "fast-1"
    root.mkdir()
    (lab.state / "STOP").touch()
    codes = iter([None, 3])
    assert f.monitor(NS(poll=lambda: next(codes)), lab.state, root, "self") == 3
    assert (root / "STOP").exists()
    monkeypatch.setattr(f, "LIMIT", 2)
    with pytest.raises(TimeoutError):
        f.monitor(NS(poll=lambda: None), lab.state, root, "self")
    lab.jobs.append({"class": "timing", "label": "other"})
    with pytest.raises(ValueError, match="concurrent"):
        f.monitor(NS(poll=lambda: None), lab.state, root, "self")


def test_supervised_cli_with_fake_jobs(lab, monkeypatch):
    # Exercise the same argument parser and attempt routing as the detached command.
    environment = dict(TEMP=str(lab.state.parent), HIP_VISIBLE_DEVICES="-1", CUDA_VISIBLE_DEVICES="-1",
                       OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
    monkeypatch.setattr(f, "os", NS(name="nt", environ=environment, getenv=environment.get))
    monkeypatch.setattr(f, "tempfile", NS(gettempdir=lambda: str(lab.state.parent)))
    monkeypatch.setattr(f, "sys", NS(flags=NS(isolated=True), dont_write_bytecode=True))
    monkeypatch.setattr(f.op, "HOST", "test")
    monkeypatch.setattr(f.op, "keep_awake", lambda: nullcontext(True))
    monkeypatch.setattr(f, "module", lambda path: lab.kernel)
    lab.queued = [receipt(latency=.1), receipt(latency=.051)]
    with pytest.raises(ValueError):
        f.main([])
    environment["MKL_NUM_THREADS"] = "2"
    with pytest.raises(ValueError):
        f.main(["--run"])
    environment["MKL_NUM_THREADS"] = "1"
    f.main(["--run"])
    pair = f.read(lab.state / "comparison.json")
    assert pair["verified_speedup"] and not pair["success"]
    assert pair["p95_minus_budget_ms"]["fast"]["D"] == pytest.approx(1)
    assert pair["budgets"]["fast"] == {"D": False, "chunk": True}


def test_operator_stop_restarts_only_after_confirmed_exit(lab):
    def stop(arm, root):
        (lab.state / "STOP").touch()
        (root / "STOP").touch()
        f.save(root / f"{arm}.iso.json", dict(command=f.op.command(arm, root), exit_code=3))
        raise ValueError("operator stop")

    lab.queued = [receipt(latency=.09), stop, receipt()]
    with pytest.raises(ValueError, match="operator stop"):
        f.supervise(lab.state, 60, lab.kernel)
    with pytest.raises(ValueError, match="STOP"):
        f.supervise(lab.state, 60, lab.kernel)
    (lab.state / "STOP").rename(lab.state / "STOP-archived")
    f.supervise(lab.state, 60, lab.kernel)
    assert lab.runs == ["stream", "fast", "fast"]
    assert f.read(lab.state / "comparison.json")["results"]["fast"]["attempt"] == "fast-2"


def test_corrupt_audit_never_reused(lab):
    lab.queued = [receipt()]
    lab.loads = [1, 25]
    with pytest.raises(TimeoutError):
        f.supervise(lab.state, 60, lab.kernel)
    (lab.state / "stream-1/audit.json").write_text("{}")
    with pytest.raises(ValueError, match="receipt"):
        f.supervise(lab.state, 60, lab.kernel)
    assert lab.runs == ["stream"]


def test_original_measure_loop_warms_and_audits_all_kinds(tmp_path, monkeypatch):
    """Generated inputs and decisions through the actual P11-15 schedule and file writer."""
    from fidetype.trust import dropin
    from fidetype.utils import power

    monkeypatch.setenv("FIDETYPE_ISOLATION_CLASS", "timing")
    monkeypatch.setenv("FIDETYPE_ISOLATION_CPUS", "1,2,3,4")
    monkeypatch.setattr(power, "keep_awake", lambda: nullcontext(True))
    n = 20
    monkeypatch.setattr(f.cost, "N", n)
    order = [dict(i=j % 8, unit=j) for j in range(n)]
    saved = dict(action="offer", text=None, complete=True, n_words_committed=0, top1="", gate=True, p_top1=.8)
    archive = dict(units=list(range(n)), **{k: [saved] * n for k in f.cost.KINDS})
    sheet = dict(feasible=True, controls=[dict(passed=True)] * 3)
    guard = NS(config_id=f.cost.CONFIG, sheet=NS(to_dict=lambda: sheet))
    monkeypatch.setattr(dropin, "load", lambda *args, **kw: guard)
    monkeypatch.setattr(f.cost, "historical", lambda: NS(OWN=tmp_path, DER=tmp_path))
    monkeypatch.setattr(f.cost, "read", lambda path: archive)
    starts = []
    monkeypatch.setattr(f.cost, "CostModel", lambda der: NS(start=lambda row, size: starts.append(row["unit"])))
    used = []

    def get(row, kind):
        used.append((kind, row["unit"]))
        return np.zeros((5, 2))

    p9 = NS(own=None, OWN=tmp_path, Windows=lambda: NS(get=get), split_digest=lambda rows: "889054516bbeb637")

    def score(name, decisions, ev, controls):
        assert name == "S" and ev == order and controls == sheet
        assert all(len(decisions[k]) == n for k in f.cost.KINDS)
        return dict(n_commits=0, n_wrong_commits=0, wrong_commit_rate=0.,
                    control_shuffled_commits=0, control_zeros_commits=0,
                    safe_v01=dict(status="uncertified", value=None, ci=None))

    r = NS(p1109=lambda: p9, prompts=lambda: order, split_rows=lambda rows: ([], rows), score_arm=score)

    def dummy(x, seqs, blank):
        return np.zeros(len(seqs))

    def make(lf, arm):
        assert arm == "stream"
        return NS(r=r, exact=dummy, installed=nullcontext)

    def span(x, guard, fn, model):
        fn.input, fn.analysis = x, dict(status="ok", n_u=1)
        fn.exact(x, [(1,)])
        return saved.copy(), spans(.04, .01)

    monkeypatch.setattr(f.cost, "Confidence", make)
    monkeypatch.setattr(f.cost, "window", span)
    f.measure("fast", tmp_path, dummy, "test")
    assert starts == list(range(n)) * 2
    assert used == [(k, j) for k in ("real", *f.cost.KINDS) for j in range(n)]
    assert f.read(tmp_path / "fast.json")["quality"] is False
    assert len((tmp_path / "fast.jsonl").read_bytes().splitlines()) == 3*n
    assert all(g["sets"] == n for g in f.read(tmp_path / "audit.json")["groups"].values())
