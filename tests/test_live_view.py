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
