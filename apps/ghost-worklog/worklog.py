"""Private, stub-only work log. A simulated ranking is never a live inference."""
from __future__ import annotations

import argparse
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from getpass import getpass
from pathlib import Path
import re
import secrets
from tempfile import TemporaryDirectory
from uuid import uuid4

import numpy as np

from fidetype.ghost.contract import ConstantDetector, Epoch
from fidetype.ghost.io.pipeline import evaluate, guard
from fidetype.ghost.io.privacy import Consent, NOTICE, Vault
from fidetype.ghost.io.webcam import MARKERS, features, synthetic_face

STATES = ("attention", "surprise", "mattered")
CHANNELS = ("gaze_x", "gaze_y", "blink", "nose_x", "nose_y", "width")
# A script for reviewing retrieval. Scores are inputs to ConstantDetector.
DAY = (
    ("09:05", "screen_change", "Planning board", .94),
    ("09:42", "ai_action", "Draft comparison", .98),
    ("10:15", "screen_change", "Calendar overview", .62),
    ("11:08", "ai_action", "Test summary", .91),
    ("13:11", "screen_change", "Design review", .96),
    ("14:25", "ai_action", "Review checklist", .92),
    ("16:32", "screen_change", "Release timeline", .93),
)


@dataclass(frozen=True)
class Moment:
    time: str
    title: str
    kind: str
    scores: str
    demo: bool
    status: str
    rank: float


def _epoch(kind, stamp, frames):
    if kind not in ("ai_action", "screen_change") or not np.isfinite(stamp) or len(frames) < 2:
        raise ValueError("expected a marked camera window")
    times = np.array([t for t, _ in frames], dtype=float)
    values = np.array([x for _, x in frames], dtype=float)
    if (values.shape != (len(times), len(CHANNELS)) or not np.isfinite(values).all()
            or not np.isfinite(times).all() or not (np.diff(times) > 0).all()
            or times[0] < stamp or times[-1] >= stamp + .8):
        raise ValueError("invalid camera features")
    # Irregular webcam frames are mapped onto a 20 Hz grid for the stub.
    grid = stamp + np.arange(16) / 20
    block = np.array([np.interp(grid, times, v) for v in values.T])
    return Epoch(block, 20., CHANNELS, stamp, stamp + .8, kind)


class Log:
    def __init__(self, vault):
        self.vault = vault
        self.consent = vault.consent

    def _save(self, epoch, when, title, scripted=None):
        simulated = scripted is not None
        sources = ("synthetic",) if simulated else ("synthetic", "gaze", "face", MARKERS[epoch.marker])
        self.consent.require(*sources)
        info = {"moment": uuid4().hex, "local": when, "title": title,
                "kind": epoch.marker, "mode": "demo" if simulated else "live"}
        if simulated:
            clock = lambda: epoch.t1
        else:
            from pylsl import local_clock
            clock = local_clock
        for state, p in zip(STATES, scripted if simulated else (.5, .5, .5), strict=True):
            detector = ConstantDetector(state, p=p, abstain=not simulated)
            event = evaluate(detector, epoch, self.consent, clock, info)
            self.vault.save(replace(event, sources=sources))

    def record(self, kind, stamp, frames):
        """Store derived abstentions. No titles, frame data or keystrokes from the device."""
        self.consent.require("synthetic", "face", "gaze")
        if kind not in ("ai_action", "screen_change"):
            raise ValueError("unsupported marker")
        self.consent.require(MARKERS[kind])
        title = "Screen change" if kind == "screen_change" else "AI action"
        self._save(_epoch(kind, stamp, frames), datetime.now().isoformat(timespec="seconds"), title)

    def demo(self):
        self.consent.require("synthetic")
        day = (date.today() - timedelta(days=1)).isoformat()
        known = {(x.time, x.title) for x in self._moments() if x.demo}
        for i, (hour, kind, title, score) in enumerate(DAY):
            when = day + "T" + hour + ":00"
            if (when, title) in known:
                continue
            stamp = 1000. + i * 60
            frames = []
            for j in range(16):
                feat = features(synthetic_face(j), Consent({"gaze", "face"}))
                frames.append((stamp + j / 20, feat["gaze"] + feat["blink"] + feat["face"]))
            self._save(_epoch(kind, stamp, frames), when, title, (score - .04, score / 2, score))

    def _moments(self):
        groups = {}
        for event in self.vault.events():
            if event.model != "constant-stub" or "moment" not in event.provenance:
                continue
            groups.setdefault(event.provenance["moment"], {})[event.state] = event
        for group in groups.values():
            if set(group) != set(STATES):
                continue
            mattered = group["mattered"]
            meta = mattered.provenance
            demo = meta["mode"] == "demo"
            eligible = demo and guard(mattered) == "OFFER"
            scores = "   ".join(f"{s.title()} {group[s].p:.0%}" for s in STATES)
            status = ("Simulated highlight" if eligible else "Simulated, below threshold") if demo else "Stub abstained"
            yield Moment(meta["local"], meta["title"], meta["kind"], scores, demo, status,
                         mattered.p if eligible else -1)

    def search(self, query):
        """Filter by local calendar date and words, then return up to five moments."""
        words = re.findall(r"\d{4}-\d{2}-\d{2}|\w+", query.lower())
        dates = {"yesterday": date.today() - timedelta(days=1), "today": date.today()}
        day = next((dates[w].isoformat() if w in dates else w for w in words
                    if w in dates or re.fullmatch(r"\d{4}-\d{2}-\d{2}", w)), "")
        filler = set("what did i find important mattered to me the show my moments all yesterday today".split())
        keys = [w for w in words if w not in filler and w != day]
        ranked = "all" not in words and ("important" in words or "mattered" in words)
        rows = []
        for m in self._moments():
            label = (m.title + " " + m.kind.replace("_", " ")).lower()
            if m.time.startswith(day) and all(w in label for w in keys) and (not ranked or m.rank >= 0):
                rows.append(m)
        # An explicit history search must show recent live entries, including abstentions.
        return sorted(rows, key=lambda m: (m.rank if ranked else 0, m.time), reverse=True)[:5]

    def delete_all(self):
        self.vault.delete_all()


def open_log(folder, password, enabled):
    return Log(Vault(folder, password, Consent(enabled)))


def cli():
    parser = argparse.ArgumentParser(description=NOTICE)
    parser.add_argument("--demo", action="store_true", help="temporary generated day with synthetic consent")
    parser.add_argument("--query", default="What did I find important yesterday?")
    parser.add_argument("--folder", type=Path, help="existing private archive directory")
    parser.add_argument("--enable", nargs="+", choices=["synthetic", "gaze", "face", "ai", "behaviour"])
    args = parser.parse_args()
    print(NOTICE)
    if args.demo:
        if args.folder or args.enable:
            parser.error("demo uses only temporary generated events")
        with TemporaryDirectory() as tmp:
            key = secrets.token_urlsafe(32)
            open_log(Path(tmp), key, {"synthetic"}).demo()
            rows = open_log(Path(tmp), key, {"synthetic"}).search(args.query)
    elif args.folder and args.enable:
        if (str(args.folder).startswith(("//", "\\\\"))
                or str(args.folder.resolve()).startswith(("//", "\\\\"))
                or not (args.folder / "ghost-v1.enc").is_file()):
            parser.error("expected an existing local vault")
        rows = open_log(args.folder, getpass(), args.enable).search(args.query)
    else:
        parser.error("use --demo or --folder and --enable")
    print("Constant detector only. No measured importance.")
    for item in rows:
        print(item.time, item.title, item.status, item.scores)
    if not rows:
        print("No matching moments.")
