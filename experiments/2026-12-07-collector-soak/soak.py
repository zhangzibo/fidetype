"""Local generated collector soak. See plan.md for scope, registration and recovery."""

import argparse
import json
import multiprocessing as mp
import os
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

from fidetype.utils.atomic import replace_retry

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
SCHEDULE = {"smoke": (6, .25, 2), "registered": (8640, 10., 90)}


def save(path, data):
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(data, f, allow_nan=False)
        f.flush()
        os.fsync(f.fileno())
    replace_retry(tmp, path)


@contextmanager
def exclusive_slot():
    # Advisory lock is released by the OS even if a harness process dies.
    with (Path(tempfile.gettempdir())/"fidetype-collector-soak.lock").open("a+b") as lock:
        lock.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def rss_mib(peak=False):
    try:
        rss = _read_rss_mib(peak)
    except (OSError, KeyError, ImportError, AttributeError, ValueError, IndexError):
        return None
    return rss if rss is not None and rss > 0 else None


def _read_rss_mib(peak):
    if os.name == "nt":
        sys.path.insert(0, str(HERE.parent/"2026-11-13-m6-13-soak"))
        from common import proc_stats
        sys.path.pop(0)
        rss = proc_stats()["peak_rss_mb" if peak else "rss_mb"]
    elif not sys.platform.startswith("linux"):
        return None
    elif peak:
        import resource
        rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    else:
        rss = int(Path("/proc/self/statm").read_text().split()[1]) * os.sysconf("SC_PAGE_SIZE") / 2**20
    return rss


def run_service(channel, work, name):
    from fidetype.collector import Collector, parse
    from fidetype.live.model import resolve_asset

    cfg = {"service": {"log": "quiet", "latency": True},
           "receivers": {"ws": {"type": "websocket", "listen": "127.0.0.1:0"},
                         "lsl": {"type": "lsl", "stream_name": name, "stream_id": "synthetic",
                                 "merge_window_s": .005, "on_gap": "mark"}},
           "processors": {"check": {"type": "validate"},
                          "guard": {"type": "guard", "guard": str(resolve_asset("builtin:synthetic-keys", ".guard.json"))}},
           "exporters": {"disk": {"type": "jsonl", "path": "decisions.jsonl"},
                         "channel": {"type": "websocket", "receiver": "ws"}},
           "pipelines": {"main": {"receivers": ["ws", "lsl"], "processors": ["check", "guard"],
                                  "exporters": ["disk", "channel"]}}}
    col = Collector(parse(cfg, base_dir=work))
    col.start()
    try:
        channel.send(col.receiver("ws").port)
        while True:
            col.step(.002)
            if channel.poll():
                cmd = channel.recv()
                if cmd == "stop":
                    break
                if cmd == "lsl":
                    channel.send(col.receiver("lsl").stats())
                else:
                    reading = rss_mib()
                    channel.send((time.monotonic(), reading))
    except (EOFError, BrokenPipeError):  # controller lost, do not leave a live server behind
        pass
    finally:
        col.stop()
    try:
        metrics = col.metrics()
        metrics["peak_mib"] = rss_mib(peak=True)
        from fidetype.collector.latency import quantiles
        samples = list(col.pipelines[0].latency.samples.get("added", []))
        metrics["added_by_receiver"] = {k: quantiles(samples[i::2]) for i, k in enumerate(("ws", "lsl"))}
        channel.send(metrics)
    except (BrokenPipeError, EOFError, OSError):
        pass


def receive(pipe, timeout=15):
    if not pipe.poll(timeout):
        raise TimeoutError("collector failed to respond")
    return pipe.recv()


def subscribe(port, seq, *, replay=False):
    from fidetype.adapters import ws
    from websockets.sync.client import connect

    client = connect(f"ws://127.0.0.1:{port}/decisions", subprotocols=[ws.SUBPROTOCOL],
                     open_timeout=5, close_timeout=1, legacy=True)
    try:
        client.send(json.dumps({"type": ws.WS_SUBSCRIBE, "binding": ws.BINDING_VERSION, "from_seq": seq}))
        welcome = json.loads(client.recv(timeout=5))
        if welcome.get("type") != ws.WS_WELCOME or welcome.get("missed"):
            raise ValueError("subscriber history unavailable")
        if replay and welcome.get("replayed") != 1:
            raise ValueError("disconnected subscriber did not recover its pending decision")
        return client
    except BaseException:
        client.close()
        raise


def run_epoch(root, state):
    total, period, cadence = SCHEDULE[state["mode"]]
    first = state["completed"]
    epoch = state["epoch"]
    work = root / f"epoch-{epoch}"
    work.mkdir()
    from fidetype.conformance.binding_producers import LSL_LOOPBACK_CFG

    cfg = work/"lsl.cfg"
    cfg.write_text(LSL_LOOPBACK_CFG, encoding="utf-8")
    os.environ["LSLAPICFG"] = str(cfg)
    from fidetype.adapters.lsl import NTSOutlet
    from fidetype.adapters.ws import WSProducer
    from fidetype.collector.bench import stream_events

    name = "fidetype-soak-" + uuid.uuid4().hex
    header = stream_events("emg-key", 1)[0][0]
    outlet = NTSOutlet(header, name, source_id=name)
    ctx = mp.get_context("spawn")
    pipe, peer = ctx.Pipe()
    worker = ctx.Process(target=run_service, args=(peer, work, name))
    worker.start()
    peer.close()
    client = source = disk = None
    count = 0
    rss_log = work/"rss.jsonl"
    try:
        port = receive(pipe, 30)
        if not outlet.wait_for_consumers(10):
            raise RuntimeError("LSL inlets did not both connect")
        source = WSProducer(f"ws://127.0.0.1:{port}/nts", header, stream_id="synthetic").connect()
        client = subscribe(port, 1)
        start = time.monotonic()
        outlet.start_clock(0.)
        previous = 0
        reconnects = 0
        lsl_resumes = 0
        final_ids = set()
        repeated_finals = 0
        misnumbered_finals = 0
        lsl_cadence = 3 if state["mode"] == "smoke" else 180
        stop = False
        for i in range(first, total):
            if (root/"pause").exists():
                stop = True
                break
            if shutil.disk_usage(root).free < 256 * 2**20:
                raise RuntimeError("scratch free space below reserve")
            local = i-first
            cycle = time.monotonic()-start
            if local and cycle > local * period + max(5, period):
                raise TimeoutError("source schedule overrun")
            scores = [-12.] * len(header["vocab"])
            scores[i % 26] = 0.
            reconnect = local > 0 and local % cadence == 0
            if local and local % lsl_cadence == 0:
                pipe.send("lsl")
                before = receive(pipe)
                outlet.close()
                observed = before
                deadline = time.monotonic()+12
                while observed["lost_streams"] < before["lost_streams"] + 2:
                    if time.monotonic() >= deadline:
                        raise TimeoutError("collector did not observe LSL source loss")
                    time.sleep(.05)
                    pipe.send("lsl")
                    observed = receive(pipe)
                outlet = NTSOutlet(header, name, source_id=name)
                if not outlet.wait_for_consumers(12):
                    raise TimeoutError("new LSL source did not reconnect both inlets")
                deadline = time.monotonic()+12
                while observed["reconnects"] < before["reconnects"] + 2:
                    if time.monotonic() >= deadline:
                        raise TimeoutError("collector did not record LSL reconnection")
                    time.sleep(.05)
                    pipe.send("lsl")
                    observed = receive(pipe)
                outlet.start_clock(time.monotonic()-start)
                lsl_resumes += 1
            if reconnect:
                client.close()
                client = None
                source.drop()
            for transport in ("ws", "lsl"):
                send = source.send if transport == "ws" else outlet.push
                # An actual key frame followed by the explicit producer boundary.
                stamp = time.monotonic()-start
                send({"type": "frame", "t": stamp, "log_probs": scores})
                send({"type": "segment_end", "t": stamp, "unit": "utterance"})
                if client is None:
                    # Wait until the file exporter observes the event, then resume /decisions.
                    deadline = time.monotonic()+5
                    while (work/"decisions.jsonl").stat().st_size == previous:
                        if time.monotonic() >= deadline:
                            raise TimeoutError("offline subscriber interval saw no file decision")
                        time.sleep(.005)
                    client = subscribe(port, count+1, replay=True)
                    reconnects += 1
                wire = json.loads(client.recv(timeout=5))
                count += 1
                if (wire.pop("ws_seq", None) != count or wire.get("type") != "trust_decision"
                        or wire.get("is_final") is not True or wire.get("session") != transport+"/synthetic"
                        or type(wire.get("utterance")) is not int
                        or wire.get("seq") != local
                        or wire.get("action") != "COMMIT" or wire.get("shown") != [chr(97+i%26)]):
                    raise ValueError("lost, repeated or unexpected decision identity")
                final_id = (wire["session"], wire["utterance"])
                repeated_finals += final_id in final_ids
                misnumbered_finals += wire["utterance"] != local
                final_ids.add(final_id)
                if disk is None:
                    disk = (work/"decisions.jsonl").open("rb")
                if json.loads(disk.readline()) != wire:
                    raise ValueError("file and WebSocket decisions differ")
                previous = disk.tell()
            if local % (6 if state["mode"] == "registered" else 1) == 0:
                pipe.send("rss")
                measured, value = receive(pipe)
                with rss_log.open("a", encoding="utf-8") as f:
                    f.write(json.dumps([measured-start, value])+"\n")
            time.sleep(max(0., start+(local+1)*period-time.monotonic()))
            state.update(completed=i+1, source_resumes=source.reconnects, client_resumes=reconnects,
                         lsl_resumes=lsl_resumes)
            save(root/"state.json", state)
        source.send({"type": "end"})
        source.close()
        source = None
        outlet.push({"type": "end"})
        pipe.send("stop")
        metrics = receive(pipe)
        worker.join(10)
        if worker.exitcode != 0:
            raise RuntimeError("collector did not exit cleanly")
        pipeline = metrics["pipelines"]["main"]
        latency = pipeline["latency_ms"]
        if ((disk and disk.read()) or latency["decision_steps"] != count
                or any(pipeline["exporters"][k]["exported"] != count for k in ("disk", "channel"))
                or pipeline["processors"]["guard"]["decisions"] != count):
            raise ValueError("unexpected terminal decisions or latency sample count")
        samples = [json.loads(line) for line in rss_log.read_text().splitlines()] if rss_log.exists() else []
        stride = 6 if state["mode"] == "registered" else 1
        if len(samples) != len(range(0, state["completed"]-first, stride)):
            raise ValueError("incomplete collector memory samples")
        warm = 600 if state["mode"] == "registered" else 0
        rss = [value for seconds, value in samples if seconds >= warm]
        added = latency["stages"].get("added", {})
        growth = max(rss)-rss[0] if rss and all(v is not None for v in rss) else None
        peak = metrics["peak_mib"]
        peak_ok = None if peak is None else peak <= 768
        rss_ok = peak_ok is True and growth is not None and growth <= 128
        p95 = added.get("p95")
        if count and (added.get("n") != count or latency["stages"]["receive"]["n"] != count
                      or state["source_resumes"] != reconnects or reconnects != (state["completed"]-first-1)//cadence):
            raise ValueError("missing receive timestamp, reconnect or added-latency sample")
        gates = bool(count and p95 is not None and p95 < 50 and rss_ok
                     and repeated_finals == 0 and misnumbered_finals == 0)
        result = dict(decisions=count, duration_s=time.monotonic()-start, rss_samples=len(samples),
                      lsl_source_resumes=lsl_resumes, peak_mib=peak, peak_within_limit=peak_ok,
                      added_by_receiver=metrics["added_by_receiver"],
                      growth_mib=growth, latency=latency, source_and_client_resumes=reconnects,
                      repeated_final_ids=repeated_finals, out_of_sequence_final_ids=misnumbered_finals,
                      engineering_gates=gates)
        save(work/"summary.json", result)
        peaks = []
        for number in range(1, epoch+1):
            summary = root / f"epoch-{number}" / "summary.json"
            peaks.append(json.loads(summary.read_bytes()).get("peak_mib") if summary.exists() else None)
        state["epoch_peaks_mib"] = peaks
        state["peak_within_limit"] = (False if any(p is not None and p > 768 for p in peaks)
                                      else None if None in peaks else True)
        state["status"] = ("paused" if stop else "smoke-complete" if state["mode"]=="smoke"
                           else "pass" if gates and epoch==1 and state["mode"]=="registered"
                           else "incomplete" if epoch>1 else "failed")
        return result
    finally:
        if disk:
            disk.close()
        if client:
            client.close()
        if source and source.conn:
            source.drop()
        pipe.close()
        worker.join(5)
        if worker.is_alive():
            worker.terminate()
            worker.join(5)
        outlet.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["smoke", "registered", "resume", "status", "pause"])
    parser.add_argument("root", type=Path)
    parser.add_argument("--reviewed-revision", help="full committed and independently reviewed protocol revision")
    a = parser.parse_args()
    root = a.root.resolve()
    if root.is_relative_to(REPO):
        parser.error("choose a private scratch directory outside the checkout")
    path = root/"state.json"
    if a.action == "status":
        print(path.read_text())
        return
    if a.action == "pause":
        if not path.exists():
            parser.error("unknown run")
        (root/"pause").touch()
        return
    for flag in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES", "OMP_NUM_THREADS"):
        if os.environ.get(flag) != ("1" if flag == "OMP_NUM_THREADS" else "-1"):
            parser.error("set both GPU masks to -1 and OMP_NUM_THREADS to 1")
    with exclusive_slot():
        if a.action == "resume":
            state = json.loads(path.read_bytes())
            if state["status"] not in ("paused", "running"):
                parser.error("only a paused or interrupted run can resume")
        else:
            state = dict(mode=a.action, revision=a.reviewed_revision, completed=0, epoch=0,
                         source_resumes=0, client_resumes=0)
        if state["mode"] == "registered":
            rev = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip()
            if rev != state["revision"]:
                parser.error("checkout must match the independently reviewed registration revision")
            for file in (HERE/"soak.py", HERE/"plan.md"):
                blob = subprocess.check_output(["git", "show", f"{rev}:{file.relative_to(REPO).as_posix()}"], cwd=REPO)
                if blob.replace(b"\r\n", b"\n") != file.read_bytes().replace(b"\r\n", b"\n"):
                    parser.error("registered protocol files changed")
        if a.action != "resume":
            root.mkdir(parents=True, exist_ok=False)
        elif (root/"pause").exists():
            (root/"pause").unlink()
        state.update(status="running", epoch=state["epoch"]+1, peak_within_limit=None)
        save(path, state)
        try:
            result = run_epoch(root, state)
        except BaseException:
            state["status"] = "failed"
            raise
        finally:
            save(path, state)
        print(json.dumps({"status": state["status"], **result}, allow_nan=False))
        if state["status"] == "failed":
            raise SystemExit(1)


if __name__ == "__main__":
    main()
