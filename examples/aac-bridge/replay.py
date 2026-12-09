"""Serve a recorded trial's final text to a configured AAC live element."""

import argparse
import os
import re
import secrets
import subprocess
import sys
import time
from contextlib import ExitStack
from pathlib import Path
from urllib.parse import urlsplit

from fidetype.collector.config import is_loopback, parse
from fidetype.collector.service import Collector


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trial", type=Path, required=True, help="one complete NTS JSONL trial with a final hypothesis")
    parser.add_argument("--trust", type=Path, required=True, help="frozen trust configuration")
    parser.add_argument("--ws-port", type=int, default=8766, help="loopback collector port")
    parser.add_argument("--port", type=int, default=8790, help="loopback AAC port")
    parser.add_argument("--allow-origin", help="origin of a local AAC page")
    parser.add_argument("--idle", action="store_true", help="show the committed result in a new Python IDLE editor")
    parser.add_argument("--serve-seconds", type=int, help="stop this many seconds after replay (default: wait for Ctrl+C)")
    args = parser.parse_args(argv)
    if not args.trial.is_file() or not args.trust.is_file():
        parser.error("the trial and trust configuration must both exist")
    if not (0 < args.ws_port < 65536 and 0 < args.port < 65536 and args.ws_port != args.port):
        parser.error("choose two distinct ports in the range 1 to 65535")
    if args.serve_seconds is not None and args.serve_seconds < 1:
        parser.error("--serve-seconds must be positive")
    if args.allow_origin:
        origin = urlsplit(args.allow_origin)
        if (origin.scheme not in ("http", "https") or not is_loopback(origin.hostname or "")
                or origin.username is not None or origin.password is not None or origin.path or origin.query
                or origin.fragment):
            parser.error("--allow-origin must be a loopback browser origin")

    address = f"127.0.0.1:{args.ws_port}"
    config = parse({
        "service": {"log": "quiet"},
        "receivers": {"trial": {"type": "file", "paths": [str(args.trial.resolve())], "eof": "cut"}},
        "processors": {
            "check": {"type": "validate", "on_invalid": "cut"},
            "guard": {"type": "trust", "config": str(args.trust.resolve()), "route": "hypothesis"},
        },
        "exporters": {"ws": {"type": "websocket", "listen": address, "token_env": "FIDETYPE_AAC_REPLAY_TOKEN"}},
        "pipelines": {"aac": {"receivers": ["trial"], "processors": ["check", "guard"], "exporters": ["ws"]}},
    })
    # Only the Collector and its native bridge subscriber receive this per-run credential.
    token_name = "FIDETYPE_AAC_REPLAY_TOKEN"
    previous = os.environ.get(token_name)
    os.environ[token_name] = secrets.token_urlsafe(32)
    try:
        collector = Collector(config)
        bridge_env = os.environ.copy()
    finally:
        if previous is None:
            del os.environ[token_name]
        else:
            os.environ[token_name] = previous
    # Subscriber replay includes retained events even when the small file finishes first.
    bridge = [sys.executable, "-IB", "-m", "fidetype.aac_bridge", "--ws", f"ws://{address}/decisions",
              "--port", str(args.port), "--no-default-origins", "--token-env", token_name]
    if args.allow_origin:
        bridge.extend(["--allow-origin", args.allow_origin])
    try:
        collector.start()
        with ExitStack() as children:
            def start(cmd, **kw):
                child = children.enter_context(subprocess.Popen(cmd, **kw))
                children.callback(child.terminate)
                return child

            child = start(bridge, env=bridge_env, stderr=subprocess.PIPE if args.idle else None, text=True)
            if args.idle:
                # Use the URL announced after the child binds its socket. Never read a competing service.
                first = child.stderr.readline()
                ready = re.match(r"^aac-bridge: serving (http://127\.0\.0\.1:\d+/text) ", first)
                if not ready:
                    parser.exit(1, "The private bridge could not start.\n")
                editor = start([sys.executable, "-IB", str(Path(__file__).with_name("idle_reader.py")), ready[1]])
            while not collector.done and child.poll() is None:
                collector.step()
            checks = collector.metrics()["pipelines"]["aac"]["processors"]["check"]
            if any(checks[k] for k in ("invalid_headers", "invalid_events", "invalid_decisions", "dropped_no_header")):
                parser.exit(1, "Trial failed Collector validation.\n")
            end = time.monotonic() + args.serve_seconds if args.serve_seconds else None
            while child.poll() is None:
                if args.idle and editor.poll() is not None:
                    return editor.returncode
                if end is not None and time.monotonic() >= end:
                    return 0
                time.sleep(0.1)
            return child.returncode
    except KeyboardInterrupt:
        return 0
    finally:
        collector.stop()


if __name__ == "__main__":
    raise SystemExit(main())
