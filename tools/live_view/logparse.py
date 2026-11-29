"""Log parsers and job state for the live training viewer (tools/live_view). Standard library only.

Every reader here is READ ONLY. A log file is read incrementally: ``Tail`` keeps a byte offset and reads only the
new bytes on each poll. Only complete lines (ending in a newline) are parsed; a partial last line waits for the
next poll. If a file gets shorter (truncated or replaced), the reader starts again from byte 0.

Supported log formats:
- M4-13 trainer ``train.log``: ``YYYY-MM-DD HH:MM:SS {json}`` lines (train loss, LR, s/step; validation records
  with ``val_per``) and one ``start ... model={...} train={...}`` line.
- E2 runner ``run.log`` (experiments/2026-11-23-e2-self-teaching-t15): ``YYYY-MM-DDTHH:MM:SS [tag] message``.
- F3-style runner ``run.log`` (experiments/2026-11-25-f3-small-data-falcon and later runners with the same
  format): ``[stage/run] step a/b loss x y s/step``, ``start, ...``, ``final train loss ... -> trained True``,
  ``DONE val CER x`` / ``DONE test CER x``.
- Generic (any other job, see ``parse_generic_line``): JSON-lines records with ``step`` and a loss
  (``train_loss`` / ``loss``), optionally after a time stamp or a ``[tag]``, and text lines like
  ``step 120/800 loss 2.31``. Validation keys: ``val_per`` / ``val_cer`` / ``val_wer`` / ``val_loss``.
"""

from __future__ import annotations

import json
import os
import re
import time
from datetime import datetime
from pathlib import Path

# ---------------------------------------------------------------------------
# incremental file reader
# ---------------------------------------------------------------------------


class Tail:
    """Read the new complete lines of a growing text file. Never writes, never locks for long."""

    MAX_READ = 16 * 1024 * 1024  # bytes per poll (a very large backlog is read over several polls)

    def __init__(self, path: Path | str):
        self.path = Path(path)
        self.offset = 0
        self.buf = b""
        self.resets = 0

    def poll(self) -> list[str]:
        try:
            size = self.path.stat().st_size
        except OSError:
            return []
        if size < self.offset:  # truncated or replaced: start again
            self.offset, self.buf = 0, b""
            self.resets += 1
        if size == self.offset:
            return []
        try:
            with open(self.path, "rb") as fh:  # short read; the writer appends, so no conflict
                fh.seek(self.offset)
                data = fh.read(min(size - self.offset, self.MAX_READ))
        except OSError:
            return []
        self.offset += len(data)
        data = self.buf + data
        cut = data.rfind(b"\n")
        if cut < 0:
            self.buf = data
            return []
        self.buf = data[cut + 1:]
        return [ln.rstrip("\r") for ln in data[:cut].decode("utf-8", "replace").split("\n")]


def tail_lines(path: Path | str, n: int = 40, max_bytes: int = 64 * 1024) -> list[str]:
    """The last ``n`` lines of a file, reading at most ``max_bytes`` from its end."""
    p = Path(path)
    try:
        size = p.stat().st_size
        with open(p, "rb") as fh:
            fh.seek(max(0, size - max_bytes))
            data = fh.read()
    except OSError:
        return []
    lines = data.decode("utf-8", "replace").splitlines()
    if size > max_bytes and lines:
        lines = lines[1:]  # the first line may be cut
    return lines[-n:]


def read_json(path: Path | str, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


# ---------------------------------------------------------------------------
# line parsers (pure functions; tested in tests/test_live_view.py)
# ---------------------------------------------------------------------------

_TS_SPACE = re.compile(r"^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}) (.*)$")
_TS_T = re.compile(r"^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}) (.*)$")
_TAG = re.compile(r"^\[([^\]]+)\] ?(.*)$")
_F3_STEP = re.compile(r"^step (\d+)/(\d+) loss ([-+0-9.eE]+|nan|inf) ([0-9.]+) s/step(?: skipped (\d+))?")
_F3_FINAL = re.compile(r"^final train loss ([-+0-9.eE]+|nan|inf|None), label-prior loss ([-+0-9.eE]+|nan|None) -> trained (True|False)")
_F3_DONE = re.compile(r"^DONE (val|test) CER ([0-9.]+|nan|None)(?: C1 ([0-9.]+|nan|None))?")
_F3_START = re.compile(r"^start, lr ([0-9.eE-]+), steps (\d+)")
_GPU_CLOCK = re.compile(r"GPU clock ([0-9.]+) h")
# E2 replay: run tag ``ARM-USER-sSEED`` (+ `` Snn``) and the per-session result line of e2.py Run.run()
_E2_TAG = re.compile(r"^((F|FB|OR|ST|SH|CR|FBX)-(U\d+)-s(\d+))(?: S(\d+))?$")
_E2_LIVE = re.compile(r"^live (\S+) accepted (\[[^\]]*\]) commits (\d+)/(\d+) wrong (\d+) WER ([-+0-9.eE]+|nan)"
                      r"(?: .*?\(([0-9.]+) s\))?")


def to_epoch(ts: str) -> float | None:
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(ts, fmt).timestamp()
        except ValueError:
            pass
    return None


def _num(s):
    if s in (None, "None"):
        return None
    try:
        v = float(s)
    except ValueError:
        return None
    return v if v == v and v not in (float("inf"), float("-inf")) else None


def parse_trainlog_line(line: str) -> dict | None:
    """One M4-13 ``train.log`` line -> a record, or None.

    Kinds: ``train`` (step, train_loss, lr, s_per_step), ``val`` (step, val_per, val_loss, train_hours),
    ``start`` (model and train config), ``event`` (any other text, e.g. resumed / pause / done).
    """
    m = _TS_SPACE.match(line)
    if not m:
        return None
    t = to_epoch(m.group(1))
    rest = m.group(2)
    if rest.startswith("{"):
        end = rest.rfind("}")
        try:
            d = json.loads(rest[:end + 1])
        except ValueError:
            return {"kind": "event", "t": t, "text": rest}
        if "train_loss" in d:
            return {"kind": "train", "t": t, "step": int(d["step"]), "train_loss": _num(d.get("train_loss")),
                    "lr": _num(d.get("lr")), "s_per_step": _num(d.get("s_per_step"))}
        if "val_per" in d:
            vp = d["val_per"]
            vl = d.get("val_loss", {})
            per = _num(next(iter(vp.values()))) if isinstance(vp, dict) and vp else _num(vp)
            vloss = _num(next(iter(vl.values()))) if isinstance(vl, dict) and vl else _num(vl)
            return {"kind": "val", "t": t, "step": int(d["step"]), "val_per": per, "val_loss": vloss,
                    "train_hours": _num(d.get("train_hours")), "lr": _num(d.get("lr"))}
        return {"kind": "event", "t": t, "text": rest}
    if rest.startswith("start "):
        rec = {"kind": "start", "t": t, "text": rest[:300]}
        for key in ("model", "train"):
            i = rest.find(f" {key}={{")
            if i >= 0:
                try:
                    rec[key] = json.JSONDecoder().raw_decode(rest[i + len(key) + 2:])[0]
                except ValueError:
                    pass
        return rec
    return {"kind": "event", "t": t, "text": rest}


def parse_runlog_line(line: str) -> dict | None:
    """One runner ``run.log`` line (E2 or F3 style) -> a record, or None.

    Fields: ``t``, ``tag`` (text in [ ], or None), ``stage`` (tag before the first '/' or space),
    ``run`` (the tag when it names a run), ``text`` and the parsed ``kind``:
    ``step`` / ``final`` / ``done`` / ``runstart`` (F3 style), ``launch`` (``start stage=...``), ``all_done``,
    ``failed``, ``msg``.
    """
    m = _TS_T.match(line)
    if not m:
        return None
    t = to_epoch(m.group(1))
    rest = m.group(2)
    rec: dict = {"t": t, "tag": None, "stage": None, "run": None, "text": rest, "kind": "msg"}
    if rest.startswith("start stage="):
        rec["kind"] = "launch"
        rec["launch_stage"] = rest.split()[1].split("=", 1)[1]
        return rec
    if rest.startswith("ALL DONE"):
        rec["kind"] = "all_done"
        return rec
    if rest.startswith("FAILED"):
        rec["kind"] = "failed"
        return rec
    mt = _TAG.match(rest)
    if not mt:
        return rec
    tag, body = mt.group(1), mt.group(2)
    rec["tag"], rec["text"] = tag, body
    first = tag.split(" ")[0]
    rec["stage"] = first.split("/")[0]
    if "/" in first:
        rec["run"] = first
    g = _GPU_CLOCK.search(body)
    if g:
        rec["gpu_clock_h"] = float(g.group(1))
    if (s := _F3_STEP.match(body)):
        rec.update(kind="step", step=int(s.group(1)), total=int(s.group(2)), loss=_num(s.group(3)),
                   s_per_step=_num(s.group(4)))
    elif (s := _F3_FINAL.match(body)):
        rec.update(kind="final", final_loss=_num(s.group(1)), prior_loss=_num(s.group(2)),
                   trained=s.group(3) == "True")
    elif (s := _F3_DONE.match(body)):
        rec.update(kind="done", split=s.group(1), cer=_num(s.group(2)), c1=_num(s.group(3)))
    elif (s := _F3_START.match(body)):
        rec.update(kind="runstart", lr=_num(s.group(1)), steps=int(s.group(2)))
    return rec


_GEN_TS = re.compile(r"^\[?(\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2})(?:[.,]\d+)?(?:Z|[+-]\d{2}:?\d{2})?\]?[ ,|-]*")
_GEN_STEP = re.compile(r"\bstep[ =:]*(\d+)(?:\s*/\s*(\d+))?", re.I)
_NUMRE = r"([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?|nan|inf)"
_GEN_LOSS = re.compile(r"\b(?:train[_ ])?loss[ =:]+" + _NUMRE, re.I)
_GEN_LR = re.compile(r"\b(?:lr|learning[_ ]rate)[ =:]+" + _NUMRE, re.I)
_GEN_SPS = re.compile(r"([0-9.]+) ?s/step")
_VAL_KEYS = ("val_per", "val_cer", "val_wer", "val_loss", "valid_loss")


def _first_num(d: dict, keys):
    """(key, number) of the first key of d in keys (a dict value: its first item), or (None, None)."""
    for k in keys:
        if k in d:
            v = d[k]
            if isinstance(v, dict) and v:
                v = next(iter(v.values()))
            return k, (_num(str(v)) if isinstance(v, (int, float, str)) else None)
    return None, None


def parse_generic_line(line: str) -> dict | None:
    """Any job log line -> a ``train`` / ``val`` / ``start`` record (the TrainLogState kinds), or None.

    Tries, in order: the M4-13 format; a JSON object (after an optional time stamp and ``[tag]``) with ``step``;
    a text line with ``step N[/T]`` and ``loss x``. ``val`` records carry the metric name in ``val_label``;
    a record may carry ``total_steps``."""
    r = parse_trainlog_line(line)
    if r is not None and r["kind"] in ("train", "val", "start"):
        return r
    m = _GEN_TS.match(line)
    t = to_epoch(m.group(1).replace("T", " ")) if m else None
    rest = line[m.end():] if m else line
    mt = _TAG.match(rest)
    if mt:
        rest = mt.group(2)
    rest = rest.strip()
    if rest.startswith("{"):
        try:
            d = json.JSONDecoder().raw_decode(rest)[0]
        except ValueError:
            return None
        if not isinstance(d, dict) or "step" not in d:
            return None
        try:
            step = int(float(d["step"]))
        except (TypeError, ValueError):
            return None
        if isinstance(d.get("time"), (int, float)):
            t = float(d["time"])
        vk, vv = _first_num(d, _VAL_KEYS)
        lk, lv = _first_num(d, ("train_loss", "loss", "train/loss"))
        lr = _first_num(d, ("lr", "learning_rate"))[1]
        sps = _first_num(d, ("s_per_step", "sec_per_step", "seconds_per_step"))[1]
        if lk is not None:
            rec = {"kind": "train", "t": t, "step": step, "train_loss": lv, "lr": lr, "s_per_step": sps}
        elif vk is not None:
            rec = {"kind": "val", "t": t, "step": step, "val_per": vv,
                   "val_loss": _first_num(d, ("val_loss", "valid_loss"))[1], "lr": lr, "train_hours": None,
                   "val_label": vk.replace("valid_", "val_").split("_", 1)[1].upper()}
        else:
            return None
        total = d.get("total_steps") or d.get("steps_total")
        if isinstance(total, (int, float)) and total > 0:
            rec["total_steps"] = int(total)
        return rec
    ms, ml = _GEN_STEP.search(rest), _GEN_LOSS.search(rest)
    if ms and ml:
        lr, sp = _GEN_LR.search(rest), _GEN_SPS.search(rest)
        rec = {"kind": "train", "t": t, "step": int(ms.group(1)), "train_loss": _num(ml.group(1)),
               "lr": _num(lr.group(1)) if lr else None, "s_per_step": _num(sp.group(1)) if sp else None}
        if ms.group(2):
            rec["total_steps"] = int(ms.group(2))
        return rec
    return None


# ---------------------------------------------------------------------------
# stage plans
# ---------------------------------------------------------------------------

E2_STAGES = [
    ("base", "Train the base decoder", "30,000 training steps on sessions S0-S7 (about 10-15 h)."),
    ("check", "Check the base decoder", "Stop the job if the validation error is above 0.30."),
    ("guard", "Calibrate the start guard", "Set the safety check on session S8."),
    ("grid", "Choose the update settings", "Try two learning rates on session S8."),
    ("gate", "Wait for a commit", "A person commits results/grid.json. Then the job starts again."),
    ("replay", "Replay sessions", "24 runs x 36 sessions of simulated daily use (about 40 h)."),
    ("summary", "Summary", "Compute the outcome and write the results."),
]
E2_REPLAY_RUNS = 24  # fallback when no config.json names the job folder
E2_REPLAY_SESSIONS = 36
E2_ARM_ROLE = {"F": "baseline", "FB": "primary", "SH": "negative control", "OR": "upper bound",
               "ST": "naive self-training", "CR": "Card-rule baseline (secondary)",
               "FBX": "FB + randomised exposure (secondary)"}
E2_WINDOWS = {"early": (9, 20), "late": (36, 44)}
REPO = Path(__file__).resolve().parents[2]
_E2_PLAN_CACHE: dict[str, dict | None] = {}


def e2_plan(folder: Path, experiments: Path | None = None) -> dict | None:
    """The replay plan of an E2 job from the committed experiment config (``experiments/*/config.json`` whose
    ``out`` folder has the job folder's name and that has ``execution_order`` or ``run_order``): planned run
    names in execution order and the replay session numbers. Repo files only (never the job folder)."""
    exp = Path(experiments) if experiments else REPO / "experiments"
    key = f"{Path(folder).name}|{exp}"
    if key in _E2_PLAN_CACHE:
        return _E2_PLAN_CACHE[key]
    plan = None
    for cfgp in sorted(exp.glob("*/config.json")):
        cfg = read_json(cfgp)
        if not isinstance(cfg, dict) or not cfg.get("out"):
            continue
        if Path(str(cfg["out"]).replace("\\", "/")).name != Path(folder).name:
            continue
        order = cfg.get("execution_order") or (list(cfg.get("run_order") or []) + list(cfg.get("secondary_runs") or []))
        if not order:
            continue
        sess = (cfg.get("sessions") or {}).get("replay") or list(range(9, 9 + E2_REPLAY_SESSIONS))
        plan = {"runs": [str(x) for x in order], "sessions": [int(x) for x in sess],
                "source": f"{cfgp.parent.parent.name}/{cfgp.parent.name}/{cfgp.name}"}
        break
    _E2_PLAN_CACHE[key] = plan
    return plan


def _mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def e2_replay_summary(rs: "RunLogState", plan: dict | None, alive: bool, now: float | None = None) -> dict | None:
    """Replay-stage view of an E2 run.log: planned / done runs, the current run and session, an ETA estimate
    (mean seconds per finished session, per arm when the arm has finished sessions) and one row per run with
    its WER by session. No decoded text: run.log has none."""
    if not rs.replay_runs:
        return None
    now = now or time.time()
    sessions = (plan or {}).get("sessions") or list(range(9, 9 + E2_REPLAY_SESSIONS))
    n_sess = len(sessions)
    planned = list((plan or {}).get("runs") or [])
    names = planned + [n for n in rs.replay_order if n not in planned]
    n_planned = len(planned) if planned else max(E2_REPLAY_RUNS, len(names))
    last_run = rs.replay_order[-1]
    all_secs = [x["seconds"] for e in rs.replay_runs.values() for x in e["sessions"].values() if x["seconds"]]
    mean_all = _mean(all_secs)
    arm_secs: dict[str, list] = {}
    for e in rs.replay_runs.values():
        arm_secs.setdefault(e["arm"], []).extend(x["seconds"] for x in e["sessions"].values() if x["seconds"])
    rows, remaining_s, n_done, remaining_n = [], 0.0, 0, 0
    lo_e, hi_e = E2_WINDOWS["early"]
    lo_l, hi_l = E2_WINDOWS["late"]
    for name in names:
        e = rs.replay_runs.get(name)
        m = _E2_TAG.match(name)
        arm, user, seed = (m.group(2), m.group(3), int(m.group(4))) if m else (name.split("-")[0], None, None)
        ss = sorted((e or {}).get("sessions", {}).values(), key=lambda x: x["si"])
        done = len(ss) >= n_sess
        n_done += done
        state = "done" if done else ("current" if name == last_run else ("started" if e else "todo"))
        left = max(0, n_sess - len(ss))
        remaining_n += left
        per = _mean(arm_secs.get(arm) or []) or mean_all
        if per:
            remaining_s += left * per
        rows.append({
            "run": name, "arm": arm, "user": user, "seed": seed, "role": E2_ARM_ROLE.get(arm, ""), "state": state,
            "planned": name in planned, "n_sessions": len(ss),
            "sessions": [[x["si"], x["wer"], x["commits"], x["items"], x["wrong"], x["seconds"], x["t"], x["kinds"]]
                         for x in ss],
            "mean_wer": _mean([x["wer"] for x in ss]),
            "early_wer": _mean([x["wer"] for x in ss if lo_e <= x["si"] <= hi_e]),
            "late_wer": _mean([x["wer"] for x in ss if lo_l <= x["si"] <= hi_l]),
            "commits": sum(x["commits"] for x in ss) if ss else None,
            "items": sum(x["items"] for x in ss) if ss else None,
            "wrong": sum(x["wrong"] for x in ss) if ss else None,
            "t_start": (e or {}).get("t_start"),
            "t_end": ss[-1]["t"] if done else None,
        })
    cur = None
    ce = rs.replay_runs[last_run]
    if len(ce["sessions"]) < n_sess:
        nxt = next((si for si in sessions if si not in ce["sessions"]), None)
        cur = {"run": last_run, "arm": ce["arm"], "session": nxt, "sessions_done": len(ce["sessions"]),
               "sessions_total": n_sess, "t_start": ce["t_start"], "session_started": ce.get("t_mark")}
    have_eta = bool(all_secs) and remaining_n > 0
    return {
        "plan_source": (plan or {}).get("source"), "planned_runs": planned, "n_planned": n_planned,
        "n_done": n_done, "n_started": len(rs.replay_order), "sessions": sessions, "sessions_per_run": n_sess,
        "sessions_done": sum(len(e["sessions"]) for e in rs.replay_runs.values()),
        "sessions_total": n_planned * n_sess,
        "current": cur, "mean_session_s": mean_all,
        "eta_s": remaining_s if (have_eta and alive) else None,
        "eta_at": (now + remaining_s) if (have_eta and alive) else None,
        "eta_note": "Estimate: the sessions still to run x the mean seconds per finished session (of the same arm "
                    "when it has finished sessions, else of all arms).",
        "windows": {k: list(v) for k, v in E2_WINDOWS.items()}, "roles": E2_ARM_ROLE, "runs": rows,
        "base_done_t": rs.base_done_t,
    }


def e2_stage_of(rec: dict) -> str | None:
    st = rec.get("stage")
    if st is None:
        return None
    if st == "base":
        return "check" if ("DONE" in rec["text"] or "base stop" in rec["text"]) else "base"
    if st in ("guard", "grid", "gate", "summary"):
        return st
    if re.match(r"^(F|FB|OR|ST|SH|CR|FBX)-U\d-s\d", st):
        return "replay"
    return None


# ---------------------------------------------------------------------------
# job state (incremental)
# ---------------------------------------------------------------------------


def _median(xs):
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return None
    n = len(xs)
    return xs[n // 2] if n % 2 else 0.5 * (xs[n // 2 - 1] + xs[n // 2])


class TrainLogState:
    """Accumulated state of one M4-13 ``train.log``."""

    val_label = "PER"

    def __init__(self, path: Path):
        self.tail = Tail(path)
        self.path = Path(path)
        self.train: list[dict] = []
        self.val: list[dict] = []
        self.events: list[dict] = []
        self.start: dict | None = None
        self.total_steps: int | None = None

    def poll(self) -> None:
        for ln in self.tail.poll():
            r = parse_trainlog_line(ln)
            if r is None:
                continue
            k = r["kind"]
            if k == "train":
                if self.train and r["step"] <= self.train[-1]["step"]:  # resumed: drop the replayed steps
                    self.train = [x for x in self.train if x["step"] < r["step"]]
                self.train.append(r)
            elif k == "val":
                self.val = [x for x in self.val if x["step"] < r["step"]] + [r]
            elif k == "start":
                self.start = r
                ts = (r.get("train") or {}).get("total_steps")
                if ts:
                    self.total_steps = int(ts)
            else:
                self.events.append(r)
                self.events = self.events[-50:]

    def summary(self, status: dict | None = None, now: float | None = None) -> dict:
        now = now or time.time()
        total = (status or {}).get("total_steps") or self.total_steps
        step = self.train[-1]["step"] if self.train else 0
        if status and status.get("step"):
            step = max(step, int(status["step"]))
        recent = [x["s_per_step"] for x in self.train[-5:]]
        sps = _median(recent)
        eta = (total - step) * sps if (total and sps) else None
        best = min((v for v in self.val if v["val_per"] is not None), key=lambda v: v["val_per"], default=None)
        return {
            "step": step, "total_steps": total, "s_per_step": sps,
            "eta_s": eta, "eta_at": (now + eta) if eta is not None else None,
            "train": [[x["t"], x["step"], x["train_loss"], x["lr"], x["s_per_step"]] for x in self.train],
            "val": [[x["t"], x["step"], x["val_per"], x["val_loss"]] for x in self.val],
            "best_val": {"step": best["step"], "val_per": best["val_per"]} if best else None,
            "model_config": (self.start or {}).get("model"),
            "train_config": (self.start or {}).get("train"),
            "started": (self.start or {}).get("t"),
            "val_label": self.val_label,
        }


class RunLogState:
    """Accumulated state of one runner ``run.log`` (E2 or F3 style)."""

    def __init__(self, path: Path):
        self.tail = Tail(path)
        self.path = Path(path)
        self.runs: dict[str, dict] = {}  # F3 style: one entry per run tag
        self.order: list[str] = []
        self.stages_seen: list[str] = []
        self.last: dict | None = None
        self.launches: list[float] = []
        self.all_done = False
        self.failed = False
        self.gpu_clock_h: float | None = None
        self.gpu_clock_t: float | None = None
        self.replay_sessions: dict[str, int] = {}  # E2: sessions finished per replay run
        self.replay_runs: dict[str, dict] = {}  # E2: per run, its finished sessions by number (last line wins)
        self.replay_order: list[str] = []  # E2 replay runs in the order of their (last) start
        self.base_done_t: float | None = None
        self.replay_session_t: list[float] = []
        self.e2_stage: str | None = None
        self.gate_waiting = False
        self.spans: list[list[float]] = []  # [first, last] line time of each launch

    def poll(self) -> None:
        for ln in self.tail.poll():
            r = parse_runlog_line(ln)
            if r is None:
                continue
            self._add(r)

    def _add(self, r: dict) -> None:
        self.last = r
        k = r["kind"]
        if r["t"] is not None:
            if k == "launch" or not self.spans:
                self.spans.append([r["t"], r["t"]])
            else:
                self.spans[-1][1] = r["t"]
        if k == "launch":
            self.launches.append(r["t"])
            self.all_done = self.failed = False
            return
        if k == "all_done":
            self.all_done = True
            self.e2_stage = "summary"
            return
        if k == "failed":
            self.failed = True
            return
        if r.get("gpu_clock_h") is not None:
            self.gpu_clock_h, self.gpu_clock_t = r["gpu_clock_h"], r["t"]
        st = r.get("stage")
        if st and st not in self.stages_seen:
            self.stages_seen.append(st)
        e2 = e2_stage_of(r)
        if e2:
            self.e2_stage = e2
            self.gate_waiting = e2 == "gate" and "waits" in r["text"]
        if e2 == "check" and r["text"].startswith("DONE"):
            self.base_done_t = r["t"]
        if e2 == "replay" and r["tag"]:
            self._add_replay(r)
        run = r.get("run")
        if run is None:
            return
        if run not in self.runs:
            self.runs[run] = {"run": run, "stage": st, "steps_total": None, "step": 0, "loss": None,
                              "s_per_step": None, "curve": [], "final_loss": None, "trained": None,
                              "val_cer": None, "test_cer": None, "c1": None, "t_start": r["t"], "t_end": None,
                              "lr": None}
            self.order.append(run)
        e = self.runs[run]
        if k == "runstart":
            if e["curve"]:  # a re-run of the same tag (resume): start the curve again
                e["curve"] = []
            e.update(lr=r["lr"], steps_total=r["steps"], t_start=r["t"])
        elif k == "step":
            e.update(step=r["step"], steps_total=r["total"], loss=r["loss"], s_per_step=r["s_per_step"])
            e["curve"].append([r["t"], r["step"], r["loss"], r["s_per_step"]])
        elif k == "final":
            e.update(final_loss=r["final_loss"], trained=r["trained"])
        elif k == "done":
            e["t_end"] = r["t"]
            e["val_cer" if r["split"] == "val" else "test_cer"] = r["cer"]
            if r.get("c1") is not None:
                e["c1"] = r["c1"]

    def _add_replay(self, r: dict) -> None:
        """One E2 replay line: a run start (``[RUN] start: ...`` / ``resume after``) or a session result
        (``[RUN Snn] live ...``). A session that runs again after a resume replaces the earlier result."""
        m = _E2_TAG.match(r["tag"])
        if not m:
            return
        name = m.group(1)
        e = self.replay_runs.get(name)
        if e is None:
            e = self.replay_runs[name] = {"run": name, "arm": m.group(2), "user": m.group(3), "seed": int(m.group(4)),
                                          "sessions": {}, "t_start": r["t"], "t_mark": r["t"]}
            self.replay_order.append(name)
        elif self.replay_order[-1] != name:
            self.replay_order.remove(name)
            self.replay_order.append(name)
        if m.group(5) is None:
            if r["text"].startswith("start:"):
                e["t_mark"] = r["t"]  # the next session starts here
            return
        lv = _E2_LIVE.match(r["text"])
        if lv is None:
            return
        si = int(m.group(5))
        e["sessions"][si] = {"si": si, "t": r["t"], "live": lv.group(1),
                             "kinds": re.findall(r"'([A-Za-z_]+)'", lv.group(2)),
                             "commits": int(lv.group(3)), "items": int(lv.group(4)), "wrong": int(lv.group(5)),
                             "wer": _num(lv.group(6)), "seconds": _num(lv.group(7)) if lv.group(7) else None}
        e["t_mark"] = r["t"]
        self.replay_sessions[name] = len(e["sessions"])
        self.replay_session_t.append(r["t"])
        self.replay_session_t = self.replay_session_t[-200:]

    def current_run(self) -> dict | None:
        for name in reversed(self.order):
            e = self.runs[name]
            if e["t_end"] is None and e["curve"]:
                return e
        return None

    def finished_runs(self) -> list[dict]:
        return [{k: v for k, v in self.runs[n].items() if k != "curve"} for n in self.order if self.runs[n]["t_end"]]


class GenericLogState(TrainLogState):
    """Loss curve of any job log (``parse_generic_line``). A step that goes back starts the curve again from
    that step (a resume, or the next run of a multi-run job)."""

    val_label = "validation metric"
    MAX_POINTS = 20000

    def poll(self) -> None:
        for ln in self.tail.poll():
            r = parse_generic_line(ln)
            if r is None:
                continue
            if r.get("total_steps"):
                self.total_steps = int(r["total_steps"])
            if r.get("val_label"):
                self.val_label = r["val_label"]
            if r["kind"] == "train":
                if self.train and r["step"] <= self.train[-1]["step"]:
                    self.train = [x for x in self.train if x["step"] < r["step"]]
                    self.val = [x for x in self.val if x["step"] < r["step"]]
                self.train.append(r)
                self.train = self.train[-self.MAX_POINTS:]
            elif r["kind"] == "val":
                self.val = [x for x in self.val if x["step"] < r["step"]] + [r]
            elif r["kind"] == "start":
                self.start = r
                ts = (r.get("train") or {}).get("total_steps")
                if ts:
                    self.total_steps = int(ts)


# ---------------------------------------------------------------------------
# job discovery
# ---------------------------------------------------------------------------


def detect_kind(folder: Path) -> str:
    """'e2' / 'f3' / 'm413' / 'generic' from the files in a job folder (reads at most 64 KB)."""
    if (folder / "train.log").exists() and not (folder / "run.log").exists():
        return "m413"
    head = ""
    try:
        with open(folder / "run.log", "rb") as fh:
            head = fh.read(64 * 1024).decode("utf-8", "replace")
    except OSError:
        pass
    if "[base] train.py" in head or (folder / "base").is_dir():
        return "e2"
    if re.search(r"\[[^\]]+/[^\]]+\] (step \d+/\d+|start, lr)", head) or "[prep]" in head:
        return "f3"
    return "generic"


def gpu_hours(folder: Path, runlog: "RunLogState | None", alive: bool, now: float | None = None,
              read_file: bool = True) -> float | None:
    """GPU clock hours. The E2 / F3 runners count the wall time of the job (it blocks the GPU).

    A finished job: gpu_clock.json (read_file=True). A live job: the runner replaces that file by rename, so
    it is NOT opened; the hours are the sum over launches in run.log (first to last line of each launch), with
    the current launch counted up to now."""
    now = now or time.time()
    if read_file:
        gc = read_json(folder / "gpu_clock.json")
        if gc is not None:
            return float(gc.get("seconds", 0.0)) / 3600.0
    if runlog is None or not runlog.spans:
        return None
    total = 0.0
    for i, (a, b) in enumerate(runlog.spans):
        last = i == len(runlog.spans) - 1
        total += max(0.0, (now if (last and alive) else b) - a)
    return total / 3600.0


def fmt_age(seconds: float | None) -> str:
    if seconds is None:
        return "-"
    s = int(seconds)
    if s < 90:
        return f"{s} s"
    if s < 5400:
        return f"{s // 60} min"
    return f"{s / 3600:.1f} h"


def safe_id(name: str) -> bool:
    return bool(re.fullmatch(r"[A-Za-z0-9._-]{1,80}", name or "")) and name not in (".", "..")


def newest(paths) -> Path | None:
    best, bt = None, -1.0
    for p in paths:
        try:
            m = os.stat(p).st_mtime
        except OSError:
            continue
        if m > bt:
            best, bt = Path(p), m
    return best
