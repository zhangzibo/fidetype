"""CPU tests for the live training viewer log parsers (tools/live_view/logparse.py). Synthetic lines only."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "live_view"))

import logparse as LP  # noqa: E402

START = ('2026-01-02 10:00:00 start dev=cuda which=x run=m4-13-x sessions=3 la=0 eval_every=10 '
         'model={"n_in": 512, "hidden": 8, "layers": 2} train={"total_steps": 100, "lr_max": 0.005}')


def test_trainlog_train_val_start_event():
    r = LP.parse_trainlog_line('2026-01-02 10:01:00 {"step": 100, "train_loss": 0.42, "lr": 0.004, "s_per_step": 1.5}')
    assert r["kind"] == "train" and r["step"] == 100 and r["train_loss"] == 0.42 and r["s_per_step"] == 1.5
    v = LP.parse_trainlog_line('2026-01-02 10:02:00 {"step": 1500, "fraction": 0.05, "val_per": {"0": 0.45}, '
                               '"val_loss": {"0": 32.5}, "score": 0.45, "lr": 0.005, "train_hours": 0.4} best 0.4500@1500')
    assert v["kind"] == "val" and v["val_per"] == 0.45 and v["val_loss"] == 32.5 and v["step"] == 1500
    s = LP.parse_trainlog_line(START)
    assert s["kind"] == "start" and s["model"]["hidden"] == 8 and s["train"]["total_steps"] == 100
    e = LP.parse_trainlog_line("2026-01-02 10:03:00 pause at step 7: latest.pt written")
    assert e["kind"] == "event"
    assert LP.parse_trainlog_line("garbage") is None
    assert LP.parse_trainlog_line('2026-01-02 10:01:00 {"step": 1, "train_loss": NaN, "lr": 0.1, "s_per_step": 1}')["train_loss"] is None


def test_runlog_f3_lines():
    st = LP.parse_runlog_line("2026-01-02T10:00:00 [s2/E-b12-s1] step 300/800 loss 2.8123 0.321 s/step skipped 0")
    assert (st["kind"], st["stage"], st["run"], st["step"], st["total"], st["loss"], st["s_per_step"]) == \
        ("step", "s2", "s2/E-b12-s1", 300, 800, 2.8123, 0.321)
    fi = LP.parse_runlog_line("2026-01-02T10:00:01 [s2/E-b12-s1] final train loss 0.40, label-prior loss 3.08 -> trained False")
    assert fi["kind"] == "final" and fi["trained"] is False and fi["final_loss"] == 0.40
    dv = LP.parse_runlog_line("2026-01-02T10:00:02 [pilot/R-x] DONE val CER 0.8426")
    assert dv["kind"] == "done" and dv["split"] == "val" and dv["cer"] == 0.8426
    dt = LP.parse_runlog_line("2026-01-02T10:00:03 [s2/E-b12-s1] DONE test CER 0.6135 C1 0.9382")
    assert dt["split"] == "test" and dt["cer"] == 0.6135 and dt["c1"] == 0.9382
    rs = LP.parse_runlog_line("2026-01-02T10:00:04 [s1/R-lr0.0003-b12-s10] start, lr 0.0003, steps 800, init seed 10, "
                              "GPU clock 1.50 h")
    assert rs["kind"] == "runstart" and rs["steps"] == 800 and rs["gpu_clock_h"] == 1.5
    ln = LP.parse_runlog_line("2026-01-02T10:00:05 start stage=all device=cuda pid=1")
    assert ln["kind"] == "launch" and ln["launch_stage"] == "all"
    assert LP.parse_runlog_line("2026-01-02T10:00:06 ALL DONE")["kind"] == "all_done"
    g = LP.parse_runlog_line("2026-01-02T10:00:07 [gate] selection.json: committed in abc")
    assert g["stage"] == "gate" and g["run"] is None and g["kind"] == "msg"


def test_e2_stage_mapping():
    def st(line):
        return LP.e2_stage_of(LP.parse_runlog_line(line))
    assert st("2026-01-02T10:00:00 [base] train.py --which p15_49_base --steps 30000") == "base"
    assert st("2026-01-02T10:00:00 [base] DONE: S0-S7 val PER 0.2 on 265 trials") == "check"
    assert st("2026-01-02T10:00:00 [guard] calibrate the start guard on 279 S8 items") == "guard"
    assert st("2026-01-02T10:00:00 [grid] lr 0.0001: S8 phase-C WER 0.3 accepted 1") == "grid"
    assert st("2026-01-02T10:00:00 [FB-U1-s0 S09] live v1 accepted [] commits 3/10 wrong 0") == "replay"
    assert st("2026-01-02T10:00:00 [CR-U1-s1] start: settings {}, GPU clock 12.00 h") == "replay"


def _write(p: Path, lines, mode="a"):
    with open(p, mode, encoding="utf-8", newline="\n") as fh:
        for ln in lines:
            fh.write(ln + "\n")


def test_tail_incremental_partial_and_truncate(tmp_path):
    p = tmp_path / "x.log"
    t = LP.Tail(p)
    assert t.poll() == []  # missing file
    _write(p, ["a", "b"])
    assert t.poll() == ["a", "b"]
    assert t.poll() == []
    with open(p, "a", encoding="utf-8") as fh:
        fh.write("par")  # partial line: wait
    assert t.poll() == []
    with open(p, "a", encoding="utf-8") as fh:
        fh.write("tial\nc\n")
    assert t.poll() == ["partial", "c"]
    _write(p, ["new"], mode="w")  # truncated / replaced
    assert t.poll() == ["new"] and t.resets == 1


def test_tail_reads_only_new_bytes(tmp_path):
    p = tmp_path / "big.log"
    _write(p, [f"line {i}" for i in range(1000)])
    t = LP.Tail(p)
    assert len(t.poll()) == 1000
    off = t.offset
    _write(p, ["one more"])
    assert t.poll() == ["one more"] and t.offset > off


def test_trainlog_state_resume_and_eta(tmp_path):
    p = tmp_path / "train.log"
    _write(p, [START] + [f'2026-01-02 10:{i:02d}:00 {{"step": {i * 10}, "train_loss": {1 / i:.4f}, "lr": 0.001, "s_per_step": 2.0}}'
                         for i in range(1, 6)])
    s = LP.TrainLogState(p)
    s.poll()
    assert [r["step"] for r in s.train] == [10, 20, 30, 40, 50] and s.total_steps == 100
    # resume from step 30: the replayed steps 40, 50 are dropped and replaced
    _write(p, ["2026-01-02 11:00:00 resumed {'step': 30}",
               '2026-01-02 11:01:00 {"step": 40, "train_loss": 0.2, "lr": 0.001, "s_per_step": 2.0}'])
    s.poll()
    assert [r["step"] for r in s.train] == [10, 20, 30, 40] and s.train[-1]["train_loss"] == 0.2
    sm = s.summary(now=0.0)
    assert sm["step"] == 40 and sm["total_steps"] == 100 and sm["eta_s"] == 60 * 2.0
    json.dumps(sm)


def test_runlog_state_f3_runs_table(tmp_path):
    p = tmp_path / "run.log"
    _write(p, [
        "2026-01-02T10:00:00 start stage=all device=cuda pid=1",
        "2026-01-02T10:00:01 [prep] H2 20220518: 30 trials",
        "2026-01-02T10:00:02 [s1/E-b12-s10] start, lr 0.001, steps 200, init seed 10, GPU clock 0.10 h",
        "2026-01-02T10:00:10 [s1/E-b12-s10] step 100/200 loss 2.0 0.3 s/step skipped 0",
        "2026-01-02T10:00:20 [s1/E-b12-s10] step 200/200 loss 1.0 0.3 s/step skipped 0",
        "2026-01-02T10:00:21 [s1/E-b12-s10] final train loss 1.0, label-prior loss 3.0 -> trained True",
        "2026-01-02T10:00:22 [s1/E-b12-s10] DONE val CER 0.7",
        "2026-01-02T10:00:23 [s2/R-b12-s0] start, lr 0.001, steps 800, init seed 0",
        "2026-01-02T10:00:30 [s2/R-b12-s0] step 100/800 loss 3.0 0.5 s/step skipped 0",
    ])
    s = LP.RunLogState(p)
    s.poll()
    fin = s.finished_runs()
    assert len(fin) == 1 and fin[0]["val_cer"] == 0.7 and fin[0]["trained"] is True and fin[0]["lr"] == 0.001
    cur = s.current_run()
    assert cur["run"] == "s2/R-b12-s0" and cur["step"] == 100 and cur["steps_total"] == 800
    assert s.stages_seen == ["prep", "s1", "s2"]
    assert s.gpu_clock_h == 0.1
    # GPU hours of a live job from the launch spans (no gpu_clock.json read)
    h = LP.gpu_hours(tmp_path, s, alive=True, now=s.spans[-1][0] + 3600, read_file=False)
    assert abs(h - 1.0) < 1e-9


def test_runlog_state_e2_replay_and_spans(tmp_path):
    p = tmp_path / "run.log"
    _write(p, [
        "2026-01-02T10:00:00 start stage=all device=cuda pid=1",
        "2026-01-02T10:00:00 [base] train.py --which p15_49_base --steps 30000",
        "2026-01-02T12:00:00 [base] trainer status paused at step 9: exit",
        "2026-01-02T13:00:00 start stage=all device=cuda pid=2",
        "2026-01-02T13:00:01 [base] DONE: S0-S7 val PER 0.2",
        "2026-01-02T13:10:00 [gate] grid.json committed in abc: the replay starts",
        "2026-01-02T13:20:00 [F-U1-s0] start: settings {}, GPU clock 3.00 h",
        "2026-01-02T13:30:00 [F-U1-s0 S09] live v0 accepted [] commits 1/2 wrong 0 WER 0.1 bound 0 <= 0.1 (600 s)",
        "2026-01-02T13:40:00 [F-U1-s0 S10] live v0 accepted [] commits 1/2 wrong 0 WER 0.1 bound 0 <= 0.1 (600 s)",
    ])
    s = LP.RunLogState(p)
    s.poll()
    assert s.e2_stage == "replay" and s.replay_sessions == {"F-U1-s0": 2} and s.gpu_clock_h == 3.0
    assert len(s.spans) == 2
    h = LP.gpu_hours(tmp_path, s, alive=False, read_file=False)
    assert abs(h - (2.0 + 40 / 60)) < 1e-9


def test_gpu_hours_reads_file_only_when_allowed(tmp_path):
    (tmp_path / "gpu_clock.json").write_text(json.dumps({"seconds": 7200}), encoding="utf-8")
    assert LP.gpu_hours(tmp_path, None, alive=False, read_file=True) == 2.0
    assert LP.gpu_hours(tmp_path, None, alive=True, read_file=False) is None


def test_detect_kind_and_safe_id(tmp_path):
    e2 = tmp_path / "e2"
    e2.mkdir()
    _write(e2 / "run.log", ["2026-01-02T10:00:00 [base] train.py --which x"])
    f3 = tmp_path / "f3"
    f3.mkdir()
    _write(f3 / "run.log", ["2026-01-02T10:00:00 [s1/E-b12-s10] step 1/2 loss 1 0.3 s/step"])
    m4 = tmp_path / "m4"
    m4.mkdir()
    _write(m4 / "train.log", [START])
    assert LP.detect_kind(e2) == "e2" and LP.detect_kind(f3) == "f3" and LP.detect_kind(m4) == "m413"
    assert LP.safe_id("p15-49") and LP.safe_id("runs.m4-13-long0")
    assert not LP.safe_id("..") and not LP.safe_id("a/b") and not LP.safe_id("a\\b") and not LP.safe_id("")


def test_tail_lines(tmp_path):
    p = tmp_path / "t.log"
    _write(p, [f"x{i}" for i in range(100)])
    assert LP.tail_lines(p, 3) == ["x97", "x98", "x99"]
    assert LP.tail_lines(p, 3, max_bytes=12)[-1] == "x99"
    assert LP.tail_lines(tmp_path / "missing", 3) == []


# ---------------------------------------------------------------------------------------------------------------
# registration (register.py), generic logs, discovery (jobs.py) and the safety rule. Synthetic folders only.
# ---------------------------------------------------------------------------------------------------------------

import builtins  # noqa: E402
import io  # noqa: E402
import os  # noqa: E402
import time  # noqa: E402

import pytest  # noqa: E402

import jobs as J  # noqa: E402
import register as REG  # noqa: E402
import serve as S  # noqa: E402


def test_register_writes_once_and_checks_fields(tmp_path):
    f = tmp_path / "job"
    p = REG.register(f, "My job", kind="f3", total_runs=4, stages=[("prep", "Prepare", "Read the data.")],
                     extra_logs=["launcher.log"])
    assert p == f / "viewer.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    assert d["schema"] == 1 and d["name"] == "My job" and d["kind"] == "f3" and d["total_runs"] == 4
    assert d["logs"] == {"run": "run.log", "curve": None, "extra": ["launcher.log"]} and d["pid_file"] == "run.pid"
    assert d["stages"] == [{"key": "prep", "label": "Prepare", "desc": "Read the data."}]
    assert REG.register(f, "Other name") is None  # written once: a resume keeps the first file
    assert json.loads(p.read_text(encoding="utf-8"))["name"] == "My job"
    assert not list(f.glob("*.tmp"))
    for bad in (dict(kind="x"), dict(run_log="../up.log"), dict(curve_log="C:/abs.log"), dict(curve_log="/abs.log"),
                dict(extra_logs=["state.json"]), dict(pid_file="run.json")):
        with pytest.raises(ValueError):
            REG.build("n", **bad)
    with pytest.raises(ValueError):
        REG.build("")


def test_generic_parser_formats():
    g = LP.parse_generic_line
    r = g('{"step": 10, "train_loss": 2.5, "lr": 0.001, "total_steps": 100}')
    assert (r["kind"], r["step"], r["train_loss"], r["lr"], r["total_steps"]) == ("train", 10, 2.5, 0.001, 100)
    r = g('2026-01-02T10:00:00 [train] {"step": 20, "loss": 1.5, "s_per_step": 0.2}')
    assert r["kind"] == "train" and r["train_loss"] == 1.5 and r["s_per_step"] == 0.2 and r["t"] is not None
    v = g('{"step": 20, "val_cer": 0.42}')
    assert v["kind"] == "val" and v["val_per"] == 0.42 and v["val_label"] == "CER"
    t = g("2026-01-02 10:00:00,123 INFO epoch 2 step 300/800 loss=0.81 lr 3e-4 0.5 s/step")
    assert (t["step"], t["total_steps"], t["train_loss"], t["lr"], t["s_per_step"]) == (300, 800, 0.81, 3e-4, 0.5)
    assert g('2026-01-02 10:01:00 {"step": 5, "train_loss": 0.4, "lr": 0.1, "s_per_step": 1}')["kind"] == "train"
    assert g("hello world") is None and g('{"no_step": 1}') is None and g("step 3 done") is None


def test_generic_state_restarts_curve_on_a_new_run(tmp_path):
    p = tmp_path / "metrics.jsonl"
    _write(p, [json.dumps({"step": s, "train_loss": 1.0 / s, "s_per_step": 2.0}) for s in (1, 2, 3)]
           + [json.dumps({"step": 3, "val_wer": 0.5})])
    st = LP.GenericLogState(p)
    st.poll()
    assert [x["step"] for x in st.train] == [1, 2, 3] and st.val[0]["val_per"] == 0.5 and st.val_label == "WER"
    _write(p, [json.dumps({"step": 1, "train_loss": 9.0, "s_per_step": 2.0})])  # the next run starts at step 1
    st.poll()
    assert [x["step"] for x in st.train] == [1] and st.train[0]["train_loss"] == 9.0 and st.val == []
    sm = st.summary({"total_steps": 11}, now=0.0)
    assert sm["total_steps"] == 11 and sm["eta_s"] == 10 * 2.0 and sm["val_label"] == "WER"


@pytest.fixture
def lv(tmp_path, monkeypatch):
    d = tmp_path / "derived"
    d.mkdir()
    monkeypatch.setattr(J, "DERIVED", d)
    monkeypatch.setattr(J, "RUNS", tmp_path / "runs")
    monkeypatch.setattr(J, "QUEUE", tmp_path / "queue.json")
    monkeypatch.setattr(J, "QUEUE_STATE", d / "gpu-queue")
    monkeypatch.setattr(J, "KNOWN", {})
    return d


def _pidfile(folder: Path, pid: int | None = None, old: bool = False) -> Path:
    p = folder / "run.pid"
    p.write_text(str(pid or os.getpid()), encoding="utf-8")
    if old:  # written long before this process started: the pid was reused
        os.utime(p, (946684800, 946684800))
    return p


F3_LINES = ["2026-01-02T10:00:00 start stage=all device=cuda pid=1",
            "2026-01-02T10:00:01 [prep] H2: 30 trials",
            "2026-01-02T10:00:02 [F/E-b12-s40] start, lr 0.001, steps 800, init seed 40",
            "2026-01-02T10:00:10 [F/E-b12-s40] step 100/800 loss 2.0 0.3 s/step skipped 0"]


def test_registered_job_is_found_live_and_on_the_gpu(lv):
    f = lv / "planb"
    f.mkdir()
    REG.register(f, "Plan B (P15-70)", kind="f3", total_runs=100, extra_logs=["launcher.log"],
                 stages=[("prep", "Prepare the data", ""), ("gate", "Check committed files", ""),
                         ("F", "Group F runs", ""), ("O", "Group O runs", ""), ("summary", "Summary", "")])
    _write(f / "run.log", F3_LINES)
    _pidfile(f)
    js = J.discover()
    j = js["planb"]
    assert j["label"] == "Plan B (P15-70)" and j["kind"] == "f3" and j["registered"] and j["total_runs"] == 100
    assert J.job_alive(j)[0] and J.active_job(js) == "planb" and J.job_state(j, "planb") == "gpu"
    assert J.safe_to_open(j, f / "launcher.log", live=True) and J.safe_to_open(j, f / "viewer.json", live=True)
    assert not J.safe_to_open(j, f / "gpu_clock.json", live=True)
    d = S.JobView(j).state("planb")
    assert d["gpu_now"] and d["status"] == "running" and d["registered"]
    assert [(s["key"], s["state"]) for s in d["stages"]] == [("prep", "done"), ("gate", "skipped"), ("F", "current"),
                                                             ("O", "todo"), ("summary", "todo")]
    assert d["progress"]["label"].startswith("Steps of run F/E-b12-s40") and d["progress"]["done"] == 100


def test_unregistered_job_with_live_pid_shows_its_loss_curve(lv):
    f = lv / "byhand"
    f.mkdir()
    _write(f / "metrics.jsonl", [json.dumps({"step": s, "train_loss": 3.0 - s / 10}) for s in range(1, 6)])
    _pidfile(f)
    os.utime(f / "metrics.jsonl", (946684800, 946684800))  # an old log: found by the live pid only
    js = J.discover()
    assert js["byhand"]["source"] == "found" and js["byhand"]["kind"] == "generic"
    assert J.active_job(js) == "byhand"
    d = S.JobView(js["byhand"]).state("byhand")
    assert d["gpu_now"] and [r[1] for r in d["trainer"]["train"]] == [1, 2, 3, 4, 5]
    assert d["progress"]["label"] == "Training steps" and d["progress"]["done"] == 5
    assert d["trainer_lines_title"] == "Loss log (metrics.jsonl)"


def test_pid_reuse_and_gpu_false_and_finished_jobs(lv):
    old = lv / "old"
    old.mkdir()
    _write(old / "run.log", F3_LINES)
    _pidfile(old, old=True)  # our pid, but the file is older than this process: pid reuse
    assert J.pid_alive(old / "run.pid") == (False, os.getpid())
    cpu = lv / "cpujob"
    cpu.mkdir()
    REG.register(cpu, "CPU analysis", gpu=False)
    _write(cpu / "run.log", ["2026-01-02T10:00:00 start stage=all"])
    _pidfile(cpu)
    done = lv / "done"
    done.mkdir()
    _write(done / "run.log", F3_LINES)
    (done / "DONE").write_text("x", encoding="utf-8")
    _pidfile(done)
    js = J.discover()
    assert {"old", "cpujob", "done"} <= set(js)
    assert J.active_job(js) is None  # a gpu=false job is never "on the GPU now"; DONE wins over a live pid
    states = {k: J.job_state(v, None) for k, v in js.items()}
    assert states == {"old": "stopped", "cpujob": "running", "done": "done"}
    lst = None
    app = S.App()
    app.jobs, app.active, app.t_disc = js, None, time.time()
    lst = app.job_list()["jobs"]
    assert lst[0]["id"] == "cpujob" and lst[0]["state"] == "running"


def _queue_reg(lv, run, name, job_folder=None, ident="real", log=None):
    rd = lv / "gpu-queue" / "runs" / run
    rd.mkdir(parents=True)
    me = J.proc_info(os.getpid())
    d = {"schema": 1, "source": "gpu-queue", "name": name, "kind": "queue", "supervisor_pid": os.getpid(),
         "supervisor_ident": me["created"] if ident == "real" else 12345, "log": str(log) if log else None,
         "job_folder": str(job_folder) if job_folder else None, "gpu": True}
    (rd / "viewer.json").write_text(json.dumps(d), encoding="utf-8")
    (rd / "sup.json").write_text("{}", encoding="utf-8")  # replaced by rename in the real queue: never opened
    return rd


def test_gpu_queue_jobs_are_found_from_their_viewer_json(lv):
    qlog = lv / "gpu-queue" / "logs" / "q.log"
    qlog.parent.mkdir(parents=True)
    _write(qlog, ["[gpu-queue 2026-01-02T10:00:00] start q mode=foreground: ['x']",
                  '{"step": 1, "loss": 2.0}', '{"step": 2, "loss": 1.0}'])
    (lv / "gpu-queue" / "state.json").write_text("{}", encoding="utf-8")
    jf = lv / "qjob"  # job folder of a queue job, no run.pid yet (the launcher has not written it)
    jf.mkdir()
    _write(jf / "run.log", F3_LINES[:2])
    _queue_reg(lv, "qjob-1", "p15-70-x", job_folder=jf, log=qlog)
    _queue_reg(lv, "solo-1", "solo", log=qlog)  # a foreground job with no job folder
    _queue_reg(lv, "stale-1", "stale", ident="other")  # pid reused: its process start time differs
    js = J.discover()
    assert js["qjob"]["queue"]["id"] == "p15-70-x" and "GPU queue" in js["qjob"]["label"]
    assert J.job_alive(js["qjob"])[0]  # alive by the supervisor (pid + process start time)
    assert js["queue.solo"]["run_log"] == qlog and J.job_alive(js["queue.solo"])[0]
    assert not J.job_alive(js["queue.stale"])[0]
    d = S.JobView(js["queue.solo"]).state(J.active_job(js))
    assert [r[1] for r in d["trainer"]["train"]] == [1, 2]


def test_viewer_opens_only_safe_files_while_a_job_runs(lv, monkeypatch):
    """The SAFETY RULE: discovery and the page state of a live job open no file that a job replaces by rename."""
    f = lv / "live"
    f.mkdir()
    REG.register(f, "Live job", kind="generic", curve_log="metrics.jsonl", extra_logs=["launcher.log"])
    _write(f / "run.log", F3_LINES)
    _write(f / "metrics.jsonl", ['{"step": 1, "train_loss": 1.0}'])
    _write(f / "launcher.log", ["launched"])
    _pidfile(f)
    for n in ("gpu_clock.json", "result.json", "latest.pt", "DONE.json.tmp"):
        (f / n).write_text("{}", encoding="utf-8")
    sub = f / "base" / "m4-13-x"
    sub.mkdir(parents=True)
    (sub / "latest.pt").write_text("x", encoding="utf-8")
    qlog = lv / "gpu-queue" / "logs" / "live.log"
    qlog.parent.mkdir(parents=True)
    _write(qlog, ["[gpu-queue] start"])
    (lv / "gpu-queue" / "state.json").write_text("{}", encoding="utf-8")
    _queue_reg(lv, "live-1", "live-q", job_folder=f, log=qlog)
    opened: list[Path] = []
    real_open = io.open

    def spy(file, *a, **k):
        if isinstance(file, (str, os.PathLike)):
            opened.append(Path(file))
        return real_open(file, *a, **k)
    monkeypatch.setattr(io, "open", spy)
    monkeypatch.setattr(builtins, "open", spy)
    js = J.discover()
    act = J.active_job(js)
    app = S.App()
    app.jobs, app.active, app.t_disc = js, act, time.time()
    app.job_list()
    d = S.JobView(js["live"]).state(act)
    J.checkpoints(js["live"])
    monkeypatch.setattr(io, "open", real_open)
    monkeypatch.setattr(builtins, "open", real_open)
    assert act == "live" and d["gpu_now"] and d["trainer"]["train"]
    names = {p.name for p in opened}
    assert names, "the spy saw no open"
    # queue.json = the repo queue file (edited by people only, never by a running job)
    allowed = J.SAFE_WHILE_LIVE | {"metrics.jsonl", "launcher.log", "live.log", "queue.json"}
    assert names <= allowed, names - allowed
    assert not names & {"state.json", "sup.json", "gpu_clock.json", "result.json", "latest.pt"}


# ---------------------------------------------------------------------------
# E2 replay stage view (synthetic run.log lines only)
# ---------------------------------------------------------------------------

def _live(t, run, si, wer, commits=1, items=10, wrong=0, sec=100, kinds="['decoder']", live="v0"):
    return (f"2026-01-02T{t} [{run} S{si:02d}] live {live} accepted {kinds} commits {commits}/{items} "
            f"wrong {wrong} WER {wer} bound 0.0 <= 0.05 ({sec} s)")


E2_REPLAY_LINES = [
    "2026-01-02T09:00:00 start stage=all device=cuda pid=1",
    "2026-01-02T09:00:01 [base] train.py --which x --steps 30",
    "2026-01-02T09:30:00 [base] DONE: S0-S7 val PER 0.2 on 9 trials (stop if > 0.3): base_stop False",
    "2026-01-02T09:40:00 [gate] grid.json committed in abc: the replay starts",
    "2026-01-02T10:00:00 [F-U1-s0] start: settings {'lr': 0.0003}, GPU clock 1.00 h",
    _live("10:01:00", "F-U1-s0", 9, 0.5, kinds="['recalibration']", live="base"),
    _live("10:02:00", "F-U1-s0", 10, 0.7),
    "2026-01-02T10:02:30 pause / stop: exit (resume with the same command)",
    "2026-01-02T10:05:00 start stage=all device=cuda pid=2",
    "2026-01-02T10:05:01 [speed] switch on for the replay fits: {} (amendment 3)",
    "2026-01-02T10:05:02 [F-U1-s0] start: settings {'lr': 0.0003}, GPU clock 1.10 h",
    "2026-01-02T10:05:03 [F-U1-s0] resume after 1 sessions",
    _live("10:06:00", "F-U1-s0", 10, 0.6),  # S10 runs again after the resume: this result wins
    _live("10:07:00", "F-U1-s0", 11, 0.8, commits=2, wrong=1),
    "2026-01-02T10:08:00 [FB-U1-s0] start: settings {'lr': 0.0003}, GPU clock 1.20 h",
    _live("10:09:00", "FB-U1-s0", 9, 0.4, sec=300),
    "2026-01-02T10:10:00 [FB-U1-s0 S10] accepted decoder FB-U1-s0-S10-c: config gul-x, lambda 0.0, holds True",
]


def _e2_cfg(exp: Path, out_name: str, sessions=(9, 10, 11)) -> Path:
    d = exp / "2026-01-01-e2"
    d.mkdir(parents=True)
    (d / "config.json").write_text(json.dumps({
        "out": f"C:/x/derived/{out_name}", "sessions": {"replay": list(sessions)},
        "run_order": ["F-U1-s0", "FB-U1-s0"], "secondary_runs": ["CR-U1-s0"],
        "execution_order": ["F-U1-s0", "FB-U1-s0", "CR-U1-s0", "F-U2-s0"]}), encoding="utf-8")
    (exp / "other").mkdir()
    (exp / "other" / "config.json").write_text(json.dumps({"out": "C:/x/derived/zzz", "execution_order": ["F-U1-s9"]}),
                                               encoding="utf-8")
    return d / "config.json"


def test_e2_plan_from_config(tmp_path):
    exp = tmp_path / "experiments"
    _e2_cfg(exp, "e2job")
    pl = LP.e2_plan(tmp_path / "derived" / "e2job", experiments=exp)
    assert pl["runs"] == ["F-U1-s0", "FB-U1-s0", "CR-U1-s0", "F-U2-s0"] and pl["sessions"] == [9, 10, 11]
    assert pl["source"] == "experiments/2026-01-01-e2/config.json"
    assert LP.e2_plan(tmp_path / "derived" / "nojob", experiments=exp) is None


def test_e2_replay_parse_resume_and_summary(tmp_path):
    p = tmp_path / "run.log"
    _write(p, E2_REPLAY_LINES)
    rs = LP.RunLogState(p)
    rs.poll()
    assert rs.e2_stage == "replay" and rs.replay_order == ["F-U1-s0", "FB-U1-s0"]
    f = rs.replay_runs["F-U1-s0"]["sessions"]
    assert sorted(f) == [9, 10, 11] and f[10]["wer"] == 0.6 and f[9]["kinds"] == ["recalibration"] and f[9]["live"] == "base"
    assert rs.replay_sessions == {"F-U1-s0": 3, "FB-U1-s0": 1} and rs.base_done_t == LP.to_epoch("2026-01-02T09:30:00")
    plan = {"runs": ["F-U1-s0", "FB-U1-s0", "CR-U1-s0", "F-U2-s0"], "sessions": [9, 10, 11], "source": "x"}
    now = LP.to_epoch("2026-01-02T10:11:00")
    sm = LP.e2_replay_summary(rs, plan, alive=True, now=now)
    assert (sm["n_planned"], sm["n_done"], sm["n_started"], sm["sessions_done"], sm["sessions_total"]) == (4, 1, 2, 4, 12)
    cur = sm["current"]
    assert (cur["run"], cur["session"], cur["sessions_done"], cur["sessions_total"]) == ("FB-U1-s0", 10, 1, 3)
    assert cur["session_started"] == LP.to_epoch("2026-01-02T10:09:00")
    rows = {r["run"]: r for r in sm["runs"]}
    assert [r["run"] for r in sm["runs"]] == plan["runs"]
    fr = rows["F-U1-s0"]
    assert fr["state"] == "done" and fr["arm"] == "F" and fr["user"] == "U1" and fr["seed"] == 0
    assert abs(fr["mean_wer"] - (0.5 + 0.6 + 0.8) / 3) < 1e-9 and abs(fr["early_wer"] - fr["mean_wer"]) < 1e-9
    assert fr["late_wer"] is None and (fr["commits"], fr["items"], fr["wrong"]) == (4, 30, 1)
    assert [q[0] for q in fr["sessions"]] == [9, 10, 11] and fr["sessions"][1][1] == 0.6
    assert rows["FB-U1-s0"]["state"] == "current" and rows["CR-U1-s0"]["state"] == "todo"
    assert rows["CR-U1-s0"]["mean_wer"] is None and rows["F-U2-s0"]["user"] == "U2"
    # ETA: FB has 2 left at the FB mean (300 s); CR and F-U2 have 3 each: CR at the all-arm mean, F at the F mean
    mean_all = (100 * 3 + 300) / 4
    assert sm["mean_session_s"] == mean_all
    assert abs(sm["eta_s"] - (2 * 300 + 3 * mean_all + 3 * 100)) < 1e-6 and abs(sm["eta_at"] - now - sm["eta_s"]) < 1e-6
    assert LP.e2_replay_summary(rs, plan, alive=False, now=now)["eta_s"] is None
    # no plan: the runs seen, 24 planned runs assumed, 36 sessions per run
    np_ = LP.e2_replay_summary(rs, None, alive=True, now=now)
    assert np_["n_planned"] == LP.E2_REPLAY_RUNS and np_["sessions_per_run"] == 36 and np_["n_done"] == 0
    # no replay line yet: no summary
    q = tmp_path / "b.log"
    _write(q, E2_REPLAY_LINES[:4])
    rq = LP.RunLogState(q)
    rq.poll()
    assert LP.e2_replay_summary(rq, plan, alive=True) is None


def test_e2_job_view_replay_api(lv, tmp_path, monkeypatch):
    f = lv / "e2job"
    (f / "base").mkdir(parents=True)
    _write(f / "run.log", E2_REPLAY_LINES)
    _pidfile(f)
    repo = tmp_path / "repo"
    _e2_cfg(repo / "experiments", "e2job")
    monkeypatch.setattr(LP, "REPO", repo)
    js = J.discover()
    j = js["e2job"]
    assert j["kind"] == "e2"
    d = S.JobView(j).state("e2job")
    assert [s["state"] for s in d["stages"] if s["key"] == "replay"] == ["current"]
    rp = d["replay"]
    assert rp["n_planned"] == 4 and rp["n_done"] == 1 and rp["current"]["run"] == "FB-U1-s0"
    assert rp["plan_source"] == "experiments/2026-01-01-e2/config.json"
    pr = d["progress"]
    assert pr["done"] == 1 and pr["total"] == 4 and abs(pr["frac"] - 4 / 12) < 1e-9 and pr["eta_estimate"]
    body = json.dumps(S._clean(rp))
    assert '"early_wer"' in body and '"text"' not in body and "sentence" not in body  # numbers only, no decoded text
