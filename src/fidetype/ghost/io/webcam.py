"""MediaPipe feature bridge. Run as a module in a fresh local process."""
from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
import sys
import threading
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

from fidetype.ghost.io.privacy import Consent, NOTICE

MARKERS = {"ai_action": "ai", "screen_change": "behaviour", "key_press": "behaviour"}
WIDTH = {"gaze": 2, "blink": 1, "face": 3, "marker": 1}


def local_lsl():
    """Configure machine discovery before liblsl reads its process-wide config."""
    if "pylsl" in sys.modules:
        raise RuntimeError("start in a fresh process before importing pylsl")
    cfg = Path(__file__).with_name("local.cfg")
    if not cfg.is_file():
        raise RuntimeError("missing local LSL configuration")
    os.environ["LSLAPICFG"] = str(cfg)
    import pylsl  # type: ignore[import-not-found]
    return pylsl


def outlets(lsl, consent):
    session = uuid4().hex
    streams = {}
    for name, width in WIDTH.items():
        if name == "marker":
            if not consent.signals.intersection(MARKERS.values()):
                continue
        elif ("face" if name == "blink" else name) not in consent.signals:
            continue
        kind = "string" if name == "marker" else "float32"
        info = lsl.StreamInfo("ghost-" + name, "Markers" if name == "marker" else "Features",
                              width, 0, kind, session + "-" + name)
        streams[name] = lsl.StreamOutlet(info)
    return streams


def features(points, consent):
    """Iris position and eye aperture in eye-width units, plus normalized face geometry."""
    if points is None:
        return {}
    if len(points) < 478:
        raise ValueError("expected iris landmarks")
    a, b = points[33], points[133]
    width = math.hypot(b.x - a.x, b.y - a.y)
    if not math.isfinite(width) or width < 1e-6:
        return {}
    result = {}
    if "gaze" in consent.signals:
        iris = points[468]
        result["gaze"] = [(iris.x - a.x) / width, (iris.y - a.y) / width]
    if "face" in consent.signals:
        aperture = abs(points[159].y - points[145].y) / width
        result["blink"] = [float(aperture < 0.15)]
        result["face"] = [points[1].x, points[1].y, width]
    return result


def synthetic_face(i):
    """Generated landmarks, with the eyelid closed every third sample."""
    points = [SimpleNamespace(x=0.5, y=0.5) for _ in range(478)]
    points[33].x = 0.35
    points[133].x = 0.45
    points[468].x = 0.4 + 0.01 * math.sin(i)
    points[159].y = 0.5 if i % 3 == 1 else 0.47
    return points


class Bridge:
    def __init__(self, consent, streams, clock):
        self.consent, self.streams, self.clock = consent, streams, clock
        self.lock = threading.Lock()

    def receive(self, message):
        """One feature group or a marker name only. Never forward text or images."""
        if not isinstance(message, str) or len(message) > 512:
            raise ValueError("invalid message")
        group: dict[str, list[Any]]
        if message in MARKERS:
            self.consent.require(MARKERS[message])
            group = {"marker": [message]}
        else:
            group = json.loads(message)
            if not isinstance(group, dict) or not group:
                raise ValueError("expected features")
            for name, row in group.items():
                if name not in ("gaze", "blink", "face"):
                    raise ValueError("unknown feature")
                self.consent.require("face" if name == "blink" else name)
                if not isinstance(row, list) or len(row) != WIDTH[name] or not all(
                    type(x) in (float, int) and -100 <= x <= 100 for x in row
                ):
                    raise ValueError("invalid feature")
                if name == "blink" and row[0] not in (0, 1):
                    raise ValueError("invalid blink")
        with self.lock:
            timestamp = self.clock()
            for name, row in group.items():
                self.streams[name].push_sample(row, timestamp)
        return timestamp


def main():
    from websockets.sync.client import connect  # type: ignore[import-not-found]
    from websockets.sync.server import serve  # type: ignore[import-not-found]

    parser = argparse.ArgumentParser(description=NOTICE)
    parser.add_argument("--model", type=Path, help="explicit live capture with local face model")
    parser.add_argument("--enable", nargs="+", choices=["face", "gaze", "ai", "behaviour"])
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--frames", type=int, default=0)
    parser.add_argument("--allow-lsl", action="store_true")
    args = parser.parse_args()
    live = args.model is not None
    if live and (not args.allow_lsl or not {"face", "gaze"}.intersection(args.enable or [])):
        parser.error("live capture requires --allow-lsl and --enable gaze or face")
    if args.frames < 0:
        parser.error("invalid frame count")
    consent = Consent(args.enable or ("face", "gaze", "ai", "behaviour"))
    lsl = local_lsl()
    bridge = Bridge(consent, outlets(lsl, consent), lsl.local_clock)

    private_path = "/" + uuid4().hex

    def handle(ws):
        internal = ws.request.path == private_path
        for message in ws:
            if not internal and (not live or not isinstance(message, str) or message not in MARKERS):
                ws.close(1008, "marker unavailable")
                return
            try:
                bridge.receive(message)
            except (ValueError, PermissionError):
                ws.close(1008, "invalid or disabled input")
                return
            ws.send("ok")

    with serve(handle, "127.0.0.1", args.port, origins=[None], max_size=512) as server:
        port = server.socket.getsockname()[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        print(f"{NOTICE}. Local bridge on port {port}", flush=True)
        if live:
            from fidetype.ghost.io.camera import camera_frames
            frames = camera_frames(args.model, consent)
        else:
            frames = (synthetic_face(i) for i in range(args.frames or 3))
        try:
            with connect(f"ws://127.0.0.1:{port}{private_path}", proxy=None) as client:
                for i, points in enumerate(frames):
                    group = features(points, consent)
                    if group:
                        client.send(json.dumps(group, allow_nan=False))
                        client.recv()
                    if not live:
                        marker = tuple(MARKERS)[i % 3]
                        if MARKERS[marker] in consent.signals:
                            client.send(marker)
                            client.recv()
                    if args.frames and i + 1 >= args.frames:
                        break
        finally:
            frames.close()
            server.shutdown()
            thread.join()
    print("bridge stopped")


if __name__ == "__main__":
    main()
