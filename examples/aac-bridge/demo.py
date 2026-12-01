"""AAC bridge demo: made-up decoder output -> real trust guard -> decision log -> bridge (own process) -> AAC app.

One command, no hardware, no data files::

    python examples/aac-bridge/demo.py                 # then set up the Asterics Grid live element (docs/aac-bridge.md)
    python examples/aac-bridge/demo.py --check --interval 0 --utterances 15   # self-test with a fake AAC app

What it does:

1. Calibrates the typing page's demo prefix guard on made-up data (a few seconds).
2. Starts the bridge as a separate process: ``python -m fidetype.aac_bridge --decisions LOG --follow``.
3. Writes one trust decision per made-up utterance to the decision log (full commits, prefix commits, offers
   and abstentions).
4. With ``--check``: a fake AAC app polls ``/segments`` and the demo compares what it got with the committed
   text of the log. Exit code 0 only if they agree exactly (no offer, no abstention, prefix commits partial).

The sentences and the decoder output are made up. The numbers say nothing about a real decoder.
"""

from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import numpy as np


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def get_json(url: str, timeout: float = 25.0) -> dict:
    with urllib.request.urlopen(url, timeout=timeout) as r:  # noqa: S310 - loopback URL built here
        return json.loads(r.read().decode("utf-8"))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--utterances", type=int, default=12)
    ap.add_argument("--interval", type=float, default=3.0, help="seconds between two decisions (0 = no wait)")
    ap.add_argument("--port", type=int, default=8790, help="bridge port (0 = a free port)")
    ap.add_argument("--log", help="decision log path (default: a new temporary file)")
    ap.add_argument("--check", action="store_true", help="poll the bridge like an AAC app and compare; then exit")
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()

    from fidetype.aac_bridge.core import committed_segment
    from fidetype.commits import mark_complete
    from fidetype.typing_ui.sources import DEMO_PHRASES, _demo_noise, demo_guard, demo_nbest

    port = free_port() if a.port == 0 else a.port
    log = Path(a.log) if a.log else Path(tempfile.mkdtemp(prefix="aac-bridge-demo-")) / "demo.decisions.jsonl"
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text("", encoding="utf-8")

    print("Calibrating the demo trust guard on made-up data ...", flush=True)
    guard = demo_guard()

    cmd = [sys.executable, "-m", "fidetype.aac_bridge", "--decisions", str(log), "--follow", "--port", str(port)]
    if not a.check:
        cmd.append("--echo")
    bridge = subprocess.Popen(cmd, env=os.environ.copy())
    base = f"http://127.0.0.1:{port}"
    try:
        for _ in range(100):
            try:
                get_json(base + "/healthz", timeout=1)
                break
            except OSError:
                if bridge.poll() is not None:
                    print("the bridge did not start", file=sys.stderr)
                    return 1
                time.sleep(0.1)
        print(f"Bridge: {base}/text  (decision log: {log})", flush=True)

        rng = np.random.default_rng(a.seed)
        expected = []
        with open(log, "a", encoding="utf-8", newline="\n") as fh:
            for i in range(a.utterances):
                if i % 5 == 4:
                    x = _demo_noise(rng) if (i // 5) % 2 == 0 else [("", 0.0)]
                else:
                    x = demo_nbest(str(rng.choice(DEMO_PHRASES)), rng)
                ev = mark_complete(guard.decide(x, utterance_id=f"demo-{i}").event)
                fh.write(json.dumps(ev, ensure_ascii=False) + "\n")
                fh.flush()
                seg = committed_segment(ev)
                if seg is not None:
                    expected.append((seg.text, seg.partial))
                label = {True: "partial", False: "full"}.get(seg.partial if seg else None, "not sent")
                print(f"decision {i + 1}: {ev['action']:<8} -> {label}", flush=True)
                if a.interval > 0:
                    time.sleep(a.interval)

        if not a.check:
            print("All decisions written. The bridge keeps serving the last text. Ctrl+C stops.", flush=True)
            bridge.wait()
            return 0

        got: list[tuple[str, bool]] = []
        after, deadline = 0, time.monotonic() + 20
        while len(got) < len(expected) and time.monotonic() < deadline:
            r = get_json(f"{base}/segments?after={after}&wait=2")
            for s in r["segments"]:
                got.append((s["text"], s["partial"]))
                after = s["seq"]
        latest = get_json(base + "/text")
        ok = got == expected and (not expected or (latest["text"], latest["partial"]) == expected[-1])
        print(f"fake AAC app received {len(got)} segments; expected {len(expected)}: {'PASS' if ok else 'FAIL'}")
        if not ok:
            print(f"expected: {expected}\ngot:      {got}", file=sys.stderr)
        return 0 if ok else 1
    except KeyboardInterrupt:
        return 0
    finally:
        if bridge.poll() is None:
            bridge.terminate()
            try:
                bridge.wait(timeout=5)
            except subprocess.TimeoutExpired:
                bridge.kill()


if __name__ == "__main__":
    raise SystemExit(main())
