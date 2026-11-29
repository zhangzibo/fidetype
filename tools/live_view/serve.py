"""Live training viewer: a local HTTP server (standard library only). Binds to 127.0.0.1 only.

READ ONLY on every job folder: it tails the job logs (new bytes only on each poll) and reads small status files
and the write-once viewer.json files (jobs.py finds every job: registered, GPU queue, or a live pid / recent log).
It never opens a checkpoint (the snapshot worker does that). It serves the page in ``web/`` and the snapshot
files that the worker wrote to ``~/bci-data/derived/live-view`` (never committed: they come from participant
recordings).

Start / stop: see tools/live_view/README.md (``start.py`` / ``stop.py``). Direct run (console):
    python tools/live_view/serve.py [--port 8765]
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import jobs as J  # noqa: E402
import logparse as LP  # noqa: E402

WEB = HERE / "web"
STATIC = {"/": ("index.html", "text/html; charset=utf-8"),
          "/index.html": ("index.html", "text/html; charset=utf-8"),
          "/app.js": ("app.js", "text/javascript; charset=utf-8"),
          "/style.css": ("style.css", "text/css; charset=utf-8"),
          "/favicon.svg": ("favicon.svg", "image/svg+xml")}
F3_LABELS = {
    "prep": ("Prepare the data", "Read the recordings and count the trials per session."),
    "gate": ("Check committed files", "The job goes on only if its decision files are committed."),
    "pilot": ("Pilot runs", "Short runs that check the training settings."),
    "select": ("Choose the learning rate", "Pick the learning rate from the stage-1 runs."),
    "s1": ("Stage 1 runs", "Runs for the learning-rate choice."),
    "s2": ("Stage 2 runs", "The main runs: each arm, budget and seed."),
    "summary": ("Summary", "Compute the outcome and write the results."),
}
POLL_MIN_S = 3.0
DISCOVER_S = 60.0


class JobView:
    """Parsed state of one job; logs are tailed incrementally on each refresh."""

    def __init__(self, job: dict):
        self.job = job
        self.run_log: Path = job.get("run_log") or job["folder"] / "run.log"
        self.run = LP.RunLogState(self.run_log) if job["kind"] != "m413" else None
        self.trainer: LP.TrainLogState | None = None
        self.trainer_folder: Path | None = None
        self.curve: LP.GenericLogState | None = None  # generic jobs: loss curve from any log format
        self.curve_log: Path | None = None
        self.t_poll = 0.0
        self.lock = threading.Lock()

    def _curve_path(self) -> Path | None:
        """The log with step / loss records of a job that is not E2 / M4-13: the registered curve log, else
        metrics.jsonl, train.log or the run log (generic jobs only)."""
        j = self.job
        if j.get("curve_log"):
            return j["curve_log"]
        if j["kind"] != "generic":
            return None
        f = j["folder"]
        for p in (f / "metrics.jsonl", f / "train.log", self.run_log):
            if p.exists():
                return p
        return None

    def refresh(self) -> None:
        if time.time() - self.t_poll < POLL_MIN_S:
            return
        self.t_poll = time.time()
        if self.run:
            self.run.poll()
        tf = J.trainer_folder(self.job)
        if tf is not None and tf != self.trainer_folder:
            self.trainer_folder, self.trainer = tf, LP.TrainLogState(tf / "train.log")
        if self.trainer:
            self.trainer.poll()
        if self.trainer is None:
            cp = self._curve_path()
            if cp is not None and cp != self.curve_log:
                self.curve_log, self.curve = cp, LP.GenericLogState(cp)
            if self.curve:
                self.curve.poll()

    # -- output -----------------------------------------------------------------------------------------------

    def state(self, active: str | None = None) -> dict:
        with self.lock:
            self.refresh()
            return self._state(active)

    def _state(self, active: str | None = None) -> dict:
        now = time.time()
        j = self.job
        f = j["folder"]
        alive, pid = J.job_alive(j)
        out = {"id": j["id"], "kind": j["kind"], "label": j["label"], "alive": alive, "pid": pid, "now": now,
               "folder": str(f), "gpu_now": alive and j["id"] == active, "source": j.get("source"),
               "registered": bool(j.get("registered")), "task": j.get("task"),
               "queue_job": (j.get("queue") or {}).get("id")}
        status = "running" if alive else "stopped"
        done_txt = None
        if (f / "DONE").exists():
            status = "done"
            try:
                done_txt = (f / "DONE").read_text(encoding="utf-8")[:200]
            except OSError:
                pass
        if (f / "FAILED").exists():
            status = "failed"
        trainer_status = LP.read_json(self.trainer_folder / "status.json") if self.trainer_folder else None
        if j["kind"] == "m413" and trainer_status:
            status = trainer_status.get("status", status)
            if status == "running" and not alive:
                status = "stopped"
        out["status"] = status
        out["done_text"] = done_txt
        live = J.is_live(j)
        out["live"] = live
        out["gpu_hours"] = LP.gpu_hours(f, self.run, alive, now, read_file=not live) if self.run else (
            (trainer_status or {}).get("train_sec", 0) / 3600 if trainer_status else None)
        if self.trainer:
            out["trainer"] = self.trainer.summary(trainer_status, now)
        elif self.curve and self.curve.train:
            out["trainer"] = self.curve.summary({"total_steps": j.get("total_steps")} if j.get("total_steps")
                                                else None, now)
        else:
            out["trainer"] = None
        out["trainer_status"] = trainer_status
        lines = LP.tail_lines(self.run_log, 40) if self.run else []
        out["log_lines"] = lines
        if self.trainer_folder:
            out["trainer_lines"], out["trainer_lines_title"] = LP.tail_lines(self.trainer_folder / "train.log", 12), "Trainer log"
        elif self.curve_log is not None and self.curve_log != self.run_log:
            out["trainer_lines"], out["trainer_lines_title"] = LP.tail_lines(self.curve_log, 12), f"Loss log ({self.curve_log.name})"
        else:
            out["trainer_lines"], out["trainer_lines_title"] = [], None
        ql = (j.get("queue") or {}).get("log")
        out["queue_lines"] = LP.tail_lines(ql, 8) if (ql is not None and ql != self.run_log) else []
        out["last_write"] = J.last_write(j)
        if j["kind"] == "e2":
            out.update(self._e2(status, done_txt, now))
        elif j["kind"] in ("f3", "generic"):
            out.update(self._f3(status, now))
            if j["kind"] == "generic" and out["trainer"] and not out.get("current_run"):
                tr = out["trainer"]
                if not out["stages"]:
                    out["stages"] = [{"key": "train", "label": "Training", "desc": "Training steps of the job.",
                                      "state": "done" if status == "done" else "current"}]
                out["progress"] = {"label": "Training steps", "done": tr.get("step"), "total": tr.get("total_steps"),
                                   "eta_s": tr.get("eta_s") if alive else None,
                                   "eta_at": tr.get("eta_at") if alive else None}
        else:
            tr = out["trainer"] or {}
            stage_state = "done" if status == "done" else "current"
            out["stages"] = [{"key": "train", "label": "Train the decoder", "desc": "Training steps of the M4-13 trainer.",
                              "state": stage_state}]
            out["progress"] = {"label": "Training steps", "done": tr.get("step"), "total": tr.get("total_steps"),
                               "eta_s": tr.get("eta_s") if alive else None, "eta_at": tr.get("eta_at") if alive else None}
        return out

    def _e2(self, status: str, done_txt: str | None, now: float) -> dict:
        r = self.run
        keys = [k for k, _, _ in LP.E2_STAGES]
        cur = r.e2_stage or "base"
        base_done = self.trainer_folder is not None and (self.trainer_folder.parent / "DONE.json").exists()
        if cur == "base" and base_done:
            cur = "check"
        all_done = status == "done"
        base_stop = bool(done_txt and "base stop" in done_txt)
        stages = []
        ci = keys.index(cur) if cur in keys else 0
        for i, (k, lab, desc) in enumerate(LP.E2_STAGES):
            if all_done and not base_stop:
                s = "done"
            elif base_stop:
                s = "done" if i <= keys.index("check") else "skipped"
            else:
                s = "done" if i < ci else ("current" if i == ci else "todo")
            stages.append({"key": k, "label": lab, "desc": desc, "state": s})
        if r.gate_waiting and status != "running":
            status_note = "The job waits for a person to commit results/grid.json."
        else:
            status_note = None
        prog = None
        tr = self.trainer.summary(None, now) if self.trainer else {}
        alive = status == "running"
        if cur in ("base", "check") or not r.replay_sessions:
            prog = {"label": "Base training steps", "done": tr.get("step"), "total": tr.get("total_steps"),
                    "eta_s": tr.get("eta_s") if alive and cur == "base" else None,
                    "eta_at": tr.get("eta_at") if alive and cur == "base" else None}
        else:
            done_n = sum(r.replay_sessions.values())
            total_n = LP.E2_REPLAY_RUNS * LP.E2_REPLAY_SESSIONS
            ts = r.replay_session_t
            per = LP._median([b - a for a, b in zip(ts[:-1], ts[1:]) if 0 < b - a < 3 * 3600]) if len(ts) > 2 else None
            eta = (total_n - done_n) * per if per else None
            prog = {"label": "Replay sessions (all runs)", "done": done_n, "total": total_n,
                    "eta_s": eta if alive else None, "eta_at": (now + eta) if (eta and alive) else None,
                    "runs_started": len(r.replay_sessions)}
        return {"stages": stages, "progress": prog, "status_note": status_note,
                "plan_note": "Plan estimate for the whole job: about 54 h of GPU time (range 54-70 h, cap 90 h)."}

    def _f3(self, status: str, now: float) -> dict:
        r = self.run
        seen = list(r.stages_seen)
        decl = self.job.get("stages") or []  # registered stage plan (viewer.json): labels and the stages to come
        dlab = {d["key"]: (d["label"], d["desc"]) for d in decl}
        order = [d["key"] for d in decl] + [st for st in seen if st not in dlab]
        stages = []
        cur_stage = r.last.get("stage") if r.last else None
        if cur_stage not in order:
            cur_stage = next((st for st in reversed(seen) if st in order), None)
        ci = order.index(cur_stage) if cur_stage in order else -1
        for i, st in enumerate(order):
            lab, desc = dlab.get(st) or F3_LABELS.get(st, (None, ""))
            if lab is None and st.startswith("pretrain-"):
                lab, desc = f"Pretrain {st.split('-', 1)[1]}", "Pretrain a shared model for one arm."
            if st in seen:
                state = "done"
            elif status == "done" or i < ci:
                state = "skipped"
            else:
                state = "todo"
            stages.append({"key": st, "label": lab or st, "desc": desc, "state": state})
        if stages and status not in ("done",):
            for s in stages:
                if s["key"] == cur_stage:
                    s["state"] = "current"
            # stages after the current one in first-seen order are a re-visit (gate re-checks); keep them done
        cur = r.current_run()
        fin = r.finished_runs()
        prog = None
        alive = status == "running"
        if cur and alive:
            sps = cur["s_per_step"]
            rem = (cur["steps_total"] - cur["step"]) * sps if (sps and cur["steps_total"]) else None
            prog = {"label": f"Steps of run {cur['run']}", "done": cur["step"], "total": cur["steps_total"],
                    "eta_s": rem, "eta_at": (now + rem) if rem else None}
        else:
            tot = self.job.get("total_runs")
            prog = {"label": "Finished runs" + (" (planned total)" if tot else ""), "done": len(fin), "total": tot,
                    "eta_s": None, "eta_at": None}
        curve_run = cur or (r.runs[r.order[-1]] if r.order else None)
        return {"stages": stages, "progress": prog, "finished_runs": fin, "n_runs_seen": len(r.order),
                "current_run": ({k: v for k, v in curve_run.items()} if curve_run else None),
                "trained_false": sum(1 for x in fin if x.get("trained") is False)}


class App:
    def __init__(self):
        self.jobs: dict[str, dict] = {}
        self.views: dict[str, JobView] = {}
        self.t_disc = 0.0
        self.active: str | None = None
        self.lock = threading.Lock()

    def discover(self, force: bool = False) -> None:
        with self.lock:
            if not force and time.time() - self.t_disc < DISCOVER_S:
                return
            self.t_disc = time.time()
            self.jobs = J.discover()
            self.active = J.active_job(self.jobs)

    def view(self, jid: str) -> JobView | None:
        self.discover()
        if jid not in self.jobs:
            return None
        with self.lock:
            v = self.views.get(jid)
            if v is None or v.job is not self.jobs[jid]:  # new discovery: keep the parsed state, take the new job
                if v is not None and v.job.get("run_log") == self.jobs[jid].get("run_log") and \
                        v.job["kind"] == self.jobs[jid]["kind"]:
                    v.job = self.jobs[jid]
                else:
                    v = self.views[jid] = JobView(self.jobs[jid])
            return v

    def job_list(self) -> dict:
        self.discover()
        out = []
        order = {"gpu": 0, "running": 1}
        for jid, j in self.jobs.items():
            st = J.job_state(j, self.active)
            out.append({"id": jid, "label": j["label"], "kind": j["kind"], "active": jid == self.active,
                        "state": st, "last_write": J.last_write(j), "source": j["source"],
                        "registered": bool(j.get("registered")), "task": j.get("task"),
                        "queue_job": (j.get("queue") or {}).get("id")})
        out.sort(key=lambda x: (order.get(x["state"], 2), -(x["last_write"] or 0)))
        return {"jobs": out, "active": self.active}


APP = App()


def _clean(o):
    """JSON-safe copy: non-finite floats -> None, paths -> str."""
    if isinstance(o, dict):
        return {str(k): _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    if isinstance(o, float) and (o != o or o in (float("inf"), float("-inf"))):
        return None
    if isinstance(o, Path):
        return str(o)
    return o

_SNAP_FILE = re.compile(r"^[A-Za-z0-9._-]{1,120}\.json$")


class Handler(BaseHTTPRequestHandler):
    server_version = "fidetype-live-view"

    def log_message(self, fmt, *args):  # quiet (pythonw has no console)
        return

    def _host_ok(self) -> bool:
        host = (self.headers.get("Host") or "").split(":")[0].strip("[]").lower()
        return host in ("127.0.0.1", "localhost", "::1")

    def _send(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
                         "connect-src 'self'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code: int = 200) -> None:
        self._send(code, json.dumps(_clean(obj), allow_nan=False, default=str).encode("utf-8"), "application/json")

    def do_GET(self):  # noqa: N802
        if not self._host_ok():
            return self._send(403, b"forbidden", "text/plain")
        path = unquote(urlparse(self.path).path)
        try:
            if path in STATIC:
                name, ctype = STATIC[path]
                return self._send(200, (WEB / name).read_bytes(), ctype)
            parts = [p for p in path.split("/") if p]
            if parts[:1] != ["api"]:
                return self._send(404, b"not found", "text/plain")
            if parts == ["api", "jobs"]:
                return self._json(APP.job_list())
            if len(parts) == 3 and parts[1] == "job":
                v = APP.view(parts[2])
                return self._json(v.state(APP.active)) if v else self._json({"error": "unknown job"}, 404)
            if len(parts) == 3 and parts[1] == "model" and LP.safe_id(parts[2]):
                return self._json(LP.read_json(J.LIVE / parts[2] / "model.json"))
            if len(parts) == 3 and parts[1] == "snapshots" and LP.safe_id(parts[2]):
                return self._json(LP.read_json(J.LIVE / parts[2] / "snapshots" / "index.json", {"snapshots": []}))
            if len(parts) == 4 and parts[1] == "snapshot" and LP.safe_id(parts[2]) and _SNAP_FILE.match(parts[3]):
                p = J.LIVE / parts[2] / "snapshots" / parts[3]
                if p.exists():
                    return self._send(200, p.read_bytes(), "application/json")
                return self._json({"error": "no such snapshot"}, 404)
            if parts == ["api", "worker"]:
                return self._json(LP.read_json(J.LIVE / "worker_status.json", {}))
            return self._json({"error": "not found"}, 404)
        except (BrokenPipeError, ConnectionResetError):
            return None
        except Exception as ex:  # noqa: BLE001
            try:
                return self._json({"error": repr(ex)[:300]}, 500)
            except Exception:  # noqa: BLE001
                return None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    a = ap.parse_args()
    J.LIVE.mkdir(parents=True, exist_ok=True)
    (J.LIVE / "serve.pid").write_text(f"{os.getpid()}", encoding="utf-8")
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), Handler)  # local only: never 0.0.0.0
    srv.daemon_threads = True
    try:
        srv.serve_forever(poll_interval=1.0)
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
