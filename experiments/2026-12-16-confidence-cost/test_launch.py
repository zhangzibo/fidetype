"""Generated receipts, synthetic counters and fake children only."""
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

spec = importlib.util.spec_from_file_location("supervisor", Path(__file__).with_name("launch.py"))
op = importlib.util.module_from_spec(spec)
spec.loader.exec_module(op)


@pytest.fixture
def lab(tmp_path, monkeypatch):
    s = SimpleNamespace(state=tmp_path / "confidence-p11-15", jobs=[], loads=[24.99] * 8,
                        now=0, calls=[], snapshots=0, attempts=[], outcomes=[], inputs=0)
    s.state.mkdir()
    s.stop = s.state / "STOP"

    def sample():
        s.snapshots += 1
        if s.snapshots % 2:
            return [(0, 0)]
        load = s.loads.pop(0)
        return None if load is None else [(load, 100)]

    def sleep(seconds):
        s.now += seconds

    def preflight():
        s.inputs += 1

    def launch(cmd, **kwargs):
        s.calls.append(cmd)
        arm, folder = cmd[-2:]
        s.attempts.append(arm)
        s.outcomes.pop(0)(arm, Path(folder))
        return SimpleNamespace(poll=lambda: 0, wait=lambda: 0)

    monkeypatch.setattr(op, "time", SimpleNamespace(monotonic=lambda: s.now, sleep=sleep,
                                                    strftime=lambda fmt: "stamp"))
    monkeypatch.setattr(op, "os", SimpleNamespace(cpu_count=lambda: 1))
    monkeypatch.setattr(op, "iso", SimpleNamespace(
        cpu_times=sample, load_pct=op.iso.load_pct, list_jobs=lambda prune: s.jobs,
        TimingLock=lambda: SimpleNamespace(owner_path=tmp_path / "owner"),
        physical_cores=lambda: [], plan_classes=lambda cores: SimpleNamespace(timing=(8, 10, 12, 14)),
        cpu_model=lambda: "fake", CLEAN_FOREIGN_LOAD_PCT=5))
    monkeypatch.setattr(op, "subprocess", SimpleNamespace(Popen=launch, DEVNULL=-3, STDOUT=-2))
    monkeypatch.setattr(op, "inputs", preflight)
    return s


def receipt(foreign=0, sibling=0, match=True, latency=.05, shuffled=0, zeros=0):
    def emit(arm, root):
        reasons = []
        if foreign is not None and foreign >= 5:
            reasons.append("other load on the class CPUs 5% >= 5.0%")
        if sibling >= 20:
            reasons.append("SMT siblings of timing cores busy 20%")
        iso = dict(clean=not reasons, clean_reasons=reasons, timing_lock_held=True, affinity_set=True,
                   priority_set=True, priority="above_normal", cpus=[8, 10, 12, 14], cpu_model="fake",
                   exit_code=0, command=op.command(arm, root), wall_s=1, machine_load_pct=12,
                   foreign_load_pct=foreign, idle_sibling_load_pct=sibling)
        iso["class"] = "timing"
        (root / f"{arm}.iso.json").write_text(json.dumps(iso))
        n = op.cost["N"]
        path = root / f"{arm}.jsonl"
        counts = dict(real=285, shuffled=shuffled, zeros=zeros)
        rows = (dict(kind=k, index=i, commit=i < counts[k], match=match,
                     timing=dict(D=latency, chunks=[.04])) for k in op.cost["KINDS"] for i in range(n))
        path.write_text("".join(json.dumps(row) + "\n" for row in rows))
        score = dict(n_commits=285, n_wrong_commits=52, wrong_commit_rate=52/n,
                     control_shuffled_commits=shuffled, control_zeros_commits=zeros,
                     safe_v01=dict(status="certified", value=6.8, ci=[4.49, 9.63]))
        result = op.cost["summarize"](path, score, True)
        (root / f"{arm}.json").write_text(json.dumps(dict(arm=arm, **result)))
    return emit


def test_first_clean_only(lab):
    lab.loads = [25, 24.99, 1, 2, 3]
    lab.outcomes = [receipt(5, latency=.001), receipt(latency=.06), receipt(sibling=20), receipt()]
    op.supervise(lab.state, 120)
    assert lab.attempts == ["end", "end", "stream", "stream"]
    assert lab.inputs == 4 and lab.snapshots == 10 and lab.now == 140
    for cmd in lab.calls:
        arm, folder = cmd[-2:]
        assert cmd == op.PY + ["-m", "fidetype.utils.isolation", "run", "--class", "timing",
                               "--threads", "1", "--env-json", str(Path(folder) / f"{arm}.iso.json"),
                               "--", *op.PY, str(op.RUN), arm, folder]
    assert op.read(lab.state / "comparison.json")["success"]
    with pytest.raises(ValueError, match="already recorded"):
        op.supervise(lab.state, 60)
    assert len(lab.calls) == 4


@pytest.mark.parametrize("loads", [[None], [float("nan")], [25, 100]])
def test_no_admission(lab, loads):
    lab.loads = loads
    with pytest.raises((TimeoutError, ValueError)):
        op.supervise(lab.state, 120)
    assert not lab.calls and not list(lab.state.iterdir())


@pytest.mark.parametrize("failure", ["job", "owner", "STOP", "late job", "missing input", "running"])
def test_other_gates(lab, monkeypatch, failure):
    if failure == "job":
        lab.jobs.append({})
    if failure == "owner":
        op.iso.TimingLock().owner_path.touch()
    if failure == "STOP":
        lab.stop.touch()
    if failure == "late job":
        monkeypatch.setattr(op.time, "sleep", lambda seconds: lab.jobs.append({}))
    if failure == "missing input":
        monkeypatch.setattr(op, "inputs", lambda: op.check(False, "missing"))
    if failure == "running":
        (lab.state / "RUNNING").touch()
    with pytest.raises((ValueError, FileExistsError)):
        op.supervise(lab.state, 60)
    assert not lab.calls


@pytest.mark.parametrize("end_ok,stream_ok", [(False, True), (True, False), (False, False)])
def test_negative_quality_keeps_both_clean_budgets(lab, end_ok, stream_ok):
    lab.outcomes = [receipt(match=end_ok, latency=.06), receipt(match=stream_ok)]
    op.supervise(lab.state, 60)
    assert lab.attempts == ["end", "stream"]
    comparison = op.read(lab.state / "comparison.json")
    end, stream = (comparison["results"][arm] for arm in ("end", "stream"))
    assert end["quality"] is end_ok and stream["quality"] is stream_ok
    assert not end["budget"] and stream["budget"]
    assert comparison["cheaper"] and comparison["success"] is False


def test_retry_contamination_then_keep_clean_nonzero_controls(lab):
    lab.outcomes = [receipt(5, match=False), receipt(shuffled=1, zeros=2, latency=.06), receipt()]
    op.supervise(lab.state, 60)
    assert lab.attempts == ["end", "end", "stream"]
    comparison = op.read(lab.state / "comparison.json")
    end = comparison["results"]["end"]
    assert end["commits"] == dict(real=285, shuffled=1, zeros=2)
    assert end["quality"] is False and comparison["success"] is False


def inconsistent_controls(arm, root):
    receipt(5, shuffled=1, zeros=2)(arm, root)
    path = root / f"{arm}.json"
    result = op.read(path)
    result["commits"]["zeros"] = 1
    path.write_text(json.dumps(result))


@pytest.mark.parametrize("outcomes", [[receipt(5), receipt(sibling=20)], [inconsistent_controls],
                                      [receipt(None)], [lambda arm, root: None]])
def test_preserve_failures_across_restarts(lab, outcomes):
    lab.outcomes = outcomes.copy()
    for _ in range(2):
        with pytest.raises((ValueError, FileNotFoundError)):
            op.supervise(lab.state, 60)
    assert lab.attempts == ["end"] * len(outcomes)
    assert not (lab.state / "comparison.json").exists()


def test_resume_after_timeout_and_confirmed_stop(lab, monkeypatch):
    lab.loads = [0, 25]
    lab.outcomes = [receipt()]
    with pytest.raises(TimeoutError):
        op.supervise(lab.state, 60)
    original = op.subprocess.Popen

    def stop(cmd, **kwargs):
        arm, folder = cmd[-2:]
        assert arm == "stream"
        lab.stop.touch()
        (Path(folder) / "stream.iso.json").write_text(json.dumps(
            dict(exit_code=3, command=op.command(arm, Path(folder)))))
        return SimpleNamespace(poll=lambda: None, wait=lambda: 3)

    monkeypatch.setattr(op.subprocess, "Popen", stop)
    lab.loads = [0, 0]
    with pytest.raises(ValueError, match="interrupted"):
        op.supervise(lab.state, 60)
    assert (lab.state.with_name(lab.state.name + "-stream-1") / "STOP").exists()
    lab.stop.rename(lab.state / "STOP.acknowledged")
    monkeypatch.setattr(op.subprocess, "Popen", original)
    lab.outcomes = [receipt()]
    op.supervise(lab.state, 60)
    assert lab.attempts == ["end", "stream"]
    assert lab.calls[-1][-1].endswith("-stream-2")
    assert not op.read(lab.state / "comparison.json")["success"]  # tie, no speed-based retry


def test_conflict_during_arm(lab, monkeypatch):
    def conflict(cmd, **kwargs):
        lab.jobs.append(dict(label="another process"))
        return SimpleNamespace(poll=lambda: None, wait=lambda: 3)

    monkeypatch.setattr(op.subprocess, "Popen", conflict)
    with pytest.raises(ValueError, match="interrupted"):
        op.supervise(lab.state, 60)
    assert (lab.state.with_name(lab.state.name + "-end-1") / "STOP").exists()
    assert not (lab.state / "stream-1").exists()


def test_metadata_only_and_short_slice(tmp_path, monkeypatch):
    import numpy as np
    from fidetype.trust import dropin

    for name in ("lexicon.json", "eng_tatoeba_6gram_mkn_noE2Q.npz", "index.json",
                 "p11-07/modellat-gpu.json", "p11-07/modellat-params-u0.npz"):
        path = tmp_path / name
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(b"x")
    rows = [dict(unit=i, i=i, j=0, session="fake", lo=0, end=2) for i in range(8)]
    p = SimpleNamespace(OWN=tmp_path, P1101=tmp_path, split_digest=lambda rows: "889054516bbeb637")
    r = SimpleNamespace(p1109=lambda: p, split_rows=lambda x: ([], x), prompts=lambda: rows)
    model = SimpleNamespace(digest=lambda: "c71fc7ed44fa")
    lf = SimpleNamespace(p1111=lambda: r, OWN=tmp_path, OUT=tmp_path, P1111=tmp_path, P1112=tmp_path,
                         DER=tmp_path, Learned=SimpleNamespace(from_dict=lambda d: model))
    sheet = dict(feasible=True, controls=[dict(passed=True)] * 3)
    guard = SimpleNamespace(config_id=op.cost["CONFIG"], sheet=SimpleNamespace(to_dict=lambda: sheet))
    gate = dict(k_min=1, r_max=2, r_min=0)
    d = dict(p_top1=.5, action="offer", top1="", text=None, complete=True, n_words_committed=0, gate=True)
    saved = {k: [d] * 8 for k in op.cost["KINDS"]}
    saved["units"] = list(range(8))
    files = {"decisions-L-FL.json": saved, "model-L-FL.json": {}, "guard-L-FL.json": dict(sheet=sheet),
             "gate.json": gate, "results.json": dict(gate=gate)}
    monkeypatch.setitem(op.cost, "historical", lambda: lf)
    monkeypatch.setitem(op.cost, "N", 8)
    monkeypatch.setattr(op, "read", lambda path: files[path.name])
    monkeypatch.setattr(dropin, "load", lambda *a, **kw: guard)
    frames = 2

    def header(path, mmap_mode, allow_pickle):
        assert mmap_mode == "r" and allow_pickle is False
        shapes = {"feat.npy": (frames, 32, 12), "real.npy": (2, 98), "shuf33.npy": (2, 33)}
        return SimpleNamespace(shape=next((v for k, v in shapes.items() if path.name.endswith(k)), (98,)))

    monkeypatch.setattr(np, "load", header)
    op.inputs()
    frames = 1
    with pytest.raises(ValueError, match="short input"):
        op.inputs()
    saved["units"].reverse()
    with pytest.raises(ValueError, match="reference decisions"):
        op.inputs()
