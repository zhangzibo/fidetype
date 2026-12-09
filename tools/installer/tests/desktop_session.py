"""Exercise a desktop typing launcher, raw LSL decode and local feedback on a disposable runner."""

import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import uuid
from urllib.request import ProxyHandler, build_opener

HERE = Path(__file__).resolve()


def publish(name, data):
    from fidetype.live.replay import publish_signal, replay_kt
    from fidetype.live.sources import SyntheticSource

    if data:
        # Same SHA-checked CC BY run and in-sample plumbing recipe as tools/ci/kt_lsl_replay.py.
        result = replay_kt(data, run="run3", name=name, speed=4, wait_consumers=30)
        return result["segments"]
    src = SyntheticSource(4, seed=7)
    start = int(src.utterances[1].t_end * src.fs) + 1
    end = int(src.utterances[2].t_end * src.fs) + 1
    null = SyntheticSource(4, seed=7, null=True)
    src.x[start:end] = null.x[start:end]
    publish_signal(src.x, src.fs, list(src.markers), name, speed=2, wait_consumers=30)
    return 4


def records(path):
    return [json.loads(line) for line in path.read_bytes().splitlines()]


@contextmanager
def page(entry, work, args):
    log = work / "page.log"
    with log.open("wb") as stream:
        proc = subprocess.Popen([*entry, "--no-browser", "--port", "0", "--duration", "120",
                                 "--save-feedback", "feedback.jsonl", *args], cwd=work, stderr=stream)
        try:
            deadline = time.monotonic() + 25
            while time.monotonic() < deadline and proc.poll() is None:
                match = re.search(rb"typing page: (http://127\.0\.0\.1:\d+)", log.read_bytes())
                if match:
                    yield match[1].decode("ascii")
                    return
                time.sleep(0.1)
            raise RuntimeError("packaged typing page did not open")
        finally:
            proc.terminate()
            proc.wait(timeout=8)


def feedback_check(work, ui):
    rows = records(work / "feedback.jsonl")
    initial = [r for r in rows if r["rev"] == 0]
    assert [r["decision"]["kind"] for r in initial] == ui["kinds"]
    original, = [r for r in initial if r["entry"] == ui["id"]]
    correction, = [r for r in rows if r["rev"] != 0]
    assert correction["rev"] == 1 and correction["entry"] == original["entry"]
    assert correction["page_session"] == original["page_session"] and correction["decision"] == original["decision"]
    action = "corrected" if original["decision"]["kind"] == "full" else "typed_myself"
    assert correction["action"] == action and correction["final_text"] == "generated session correction"
    return [r["decision"] for r in initial]


def correct(url, emitted, mode):
    # Keep guard text in the browser driver's stdin. Its stdout contains only kinds and an entry number.
    expected = [{"action": r["action"], "shown": r.get("shown", [])} for r in emitted]
    run = subprocess.run(["node", HERE.with_suffix(".mjs"), url, mode], input=json.dumps(expected),
                         capture_output=True, text=True, timeout=55)
    if run.returncode:
        raise RuntimeError("rendered session or correction failed: " + run.stderr)
    return json.loads(run.stdout)


def session(entry, data, work):
    from fidetype.conformance.binding_producers import LSL_LOOPBACK_CFG
    from fidetype.live.model import resolve_asset

    config = work / "loopback.cfg"
    config.write_text(LSL_LOOPBACK_CFG, encoding="utf-8")
    os.environ["LSLAPICFG"] = str(config)
    name = "fidetype-desktop-" + uuid.uuid4().hex
    py = [sys.executable, "-IB"]
    live = ["--live", "--source", "lsl", "--stream-name", name, "--max-reconnects", "0",
            "--out", "input.nts.jsonl", "--decisions-out", "decisions.jsonl"]
    producer = [*py, str(HERE), "--publish", name]
    if data:
        model_dir = work / "model"
        subprocess.run([*py, "-m", "fidetype", "live", "train-kt", "--data", data, "--out", model_dir,
                        "--fit-run", "run3", "--guard-run", "run3", "--guard-chunk-keys", "5"],
                       check=True, timeout=180, stdout=subprocess.DEVNULL)
        guard = model_dir / "kt-semg-lda.guard.json"
        live.extend(["--model", model_dir / "kt-semg-lda.model.json", "--guard", guard, "--duration", "40"])
        producer.extend(["--public-kt", data])
    else:
        guard = resolve_asset("builtin:synthetic-keys", ".guard.json")
        live.extend(["--max-decisions", "4"])
    mode = "public" if data else "synthetic"
    with page(entry, work, live) as url:
        sent = subprocess.run(producer, check=True, cwd=work, capture_output=True, text=True, timeout=90)
        count = int(sent.stdout.strip())
        assert count > 0
        http = build_opener(ProxyHandler({}))
        deadline = time.monotonic() + 25
        while time.monotonic() < deadline:
            with http.open(url + "/api/state", timeout=2) as response:
                status = json.load(response)["source"]["status"]
            if status == "finished":
                break
            if status == "error":
                raise RuntimeError("live decoder reported a source error")
            time.sleep(0.2)
        else:
            raise RuntimeError("live decoder did not close its recording")
        emitted = [r for r in records(work / "decisions.jsonl") if r.get("is_final")]
        assert len(emitted) == count
        ui = correct(url, emitted, mode)
    decisions = feedback_check(work, ui)
    assert [(r["action"], r["seq"], r["config_id"]) for r in emitted] == [
        (r["action"], r["seq"], r["config_id"]) for r in decisions]
    inputs = records(work / "input.nts.jsonl")
    assert any(r["type"] == "frame" for r in inputs)
    assert sum(r["type"] == "hypothesis" and r.get("is_final", False) for r in inputs) == count
    if data:
        assert "kt-semg run3" in inputs[0]["meta"]["fidetype.replay"]
    replay = work / "replay"
    replay.mkdir()
    with page(entry, replay, ["--stream", work / "input.nts.jsonl", "--guard", guard, "--speed", "0"]) as url:
        replay_ui = correct(url, emitted, mode)
    assert replay_ui["kinds"] == ui["kinds"]
    feedback_check(replay, replay_ui)
    print(f"Passed {mode} desktop session with {count} guarded decisions and persisted correction.")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--public-kt", type=Path, help="SHA-checked public run3 inputs prepared by CI")
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--publish", help="test helper: local raw LSL outlet name")
    group.add_argument("--entry", nargs=argparse.REMAINDER, help="installed typing-page launcher and arguments")
    a = p.parse_args()
    if a.publish:
        print(publish(a.publish, a.public_kt))
    elif a.entry:
        with tempfile.TemporaryDirectory() as tmp:
            session(a.entry, a.public_kt, Path(tmp))
    else:
        p.error("missing installed launcher")


if __name__ == "__main__":
    main()
