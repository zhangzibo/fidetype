"""Private work log and a separate, chronological EEG replay viewer."""
from __future__ import annotations

import argparse
import json
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from getpass import getpass
import math
import os
from pathlib import Path
import re
import secrets
from tempfile import TemporaryDirectory
from uuid import uuid4

import numpy as np

from fidetype.ghost.contract import ConstantDetector, Epoch, StateEvent
from fidetype.ghost.io.events import loads
from fidetype.ghost.io.pipeline import evaluate, guard
from fidetype.ghost.io.privacy import Consent, NOTICE, Vault
from fidetype.ghost.io.webcam import MARKERS, features, synthetic_face

STATES = ("attention", "surprise", "mattered")
LICENCES = {"error": "internal benchmark", "surprise": "CC BY 4.0"}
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


def _trial(event, decision, delay_ms):
    if event.sources != ("eeg",) or event.state not in LICENCES:
        raise ValueError("expected an EEG replay event")
    if event.provenance.get("licence") != LICENCES[event.state]:
        raise ValueError("incorrect replay licence")
    ordinal = event.provenance.get("ordinal")
    if not isinstance(ordinal, str) or not re.fullmatch("[1-9][0-9]*", ordinal):
        raise ValueError("expected a positive decimal trial ordinal")
    if type(delay_ms) not in (int, float) or not math.isfinite(delay_ms) or delay_ms < 0:
        raise ValueError("invalid replay delay")
    if decision not in ("ABSTAIN", "OFFER") or guard(event) != decision:
        raise ValueError("invalid replay guard decision")
    return int(ordinal)


class _ReplayVault(Vault):
    """Never silently skip a different source in an EEG archive."""

    def __init__(self, folder, password, consent, *, read_only):
        super().__init__(folder, password, consent)
        self.read_only = read_only

    def save(self, event):
        if self.read_only:
            raise PermissionError("read-only replay archive")
        super().save(event)

    def save_delays(self, licence, offset, values):
        """An encrypted receipt after the writes it measures, without changing v1."""
        if self.read_only:
            raise PermissionError("read-only replay archive")
        self.consent.require("eeg")
        self._append(b"T" + json.dumps([licence, offset, values], allow_nan=False).encode())

    def delays(self):
        self.consent.require("eeg")
        for data in self._records(b"T"):
            licence, offset, values = json.loads(data)
            for ordinal, ms in enumerate(values, start=offset + 1):
                yield ordinal, licence, ms

    def events(self):
        self.consent.require("eeg")
        # Vault.events filters out unselected sources. A mixed archive must
        # instead fail closed, including when reopened by the producer.
        for data in self._records(b"E"):
            event = loads(data.decode())
            if event.sources != ("eeg",):
                raise ValueError("mixed replay archive")
            yield event

    def delete_all(self):
        raise PermissionError("cannot delete a replay archive")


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
    def __init__(self, vault, *, read_only=False):
        self.vault = vault
        self.consent = vault.consent
        self.read_only = read_only
        self.replay = self.consent.signals == {"eeg"}
        self._ordinals = set()
        if self.replay and not read_only:
            self._ordinals.update(self._trials())

    def record_replay(self, event: StateEvent, decision: str, delay_ms: float):
        """Save the marker-to-guard delay (recorded lookahead plus measured CPU work)."""
        if not self.replay or self.read_only:
            raise PermissionError("a dedicated EEG writer is required")
        ordinal = _trial(event, decision, delay_ms)
        if ordinal in self._ordinals:
            raise ValueError("duplicate trial ordinal")
        info = dict(event.provenance, decision=decision, marker_to_guard_ms=str(delay_ms))
        self.vault.save(replace(event, provenance=info))
        self._ordinals.add(ordinal)

    def _trials(self):
        rows = {}
        for event in self.vault.events():
            info = event.provenance
            decision = info.get("decision")
            delay = float(info.get("marker_to_guard_ms", info.get("delay_ms", "nan")))
            ordinal = _trial(event, decision, delay)
            if ordinal in rows:
                raise ValueError("duplicate trial ordinal")
            title = f"{event.state.title()} · {info['licence']}"
            scores = f"p={event.p}   abstain={event.abstain}   marker to guard={delay:g} ms"
            rows[ordinal] = Moment(f"Trial {ordinal}", title, event.state, scores, False, decision, -1)
        seen = set()
        for ordinal, licence, ms in self.vault.delays():
            if (ordinal in seen or ordinal not in rows or LICENCES[rows[ordinal].kind] != licence
                    or not math.isfinite(ms) or ms < 0):
                raise ValueError("invalid work log timing receipt")
            seen.add(ordinal)
            row = rows[ordinal]
            rows[ordinal] = replace(row, scores=row.scores + f"   marker to log={ms:.3f} ms")
        return rows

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
        """Show EEG trials in run order or up to five private log moments."""
        if self.replay:
            key = query.strip().lower()
            if key not in ("all", *LICENCES):
                return []
            trials = self._trials()
            return [row for _, row in sorted(trials.items()) if key == "all" or row.kind == key]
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
        if self.replay or self.read_only:
            raise PermissionError("cannot delete a replay archive")
        self.vault.delete_all()


def _local(path):
    path = Path(path)
    if str(path).startswith(("//", "\\\\")) or ":" in str(path)[len(path.drive):]:
        raise ValueError("expected a local folder")
    resolved = path.resolve()
    if str(resolved).startswith(("//", "\\\\")):
        raise ValueError("expected a local folder")
    return resolved


def _folder(folder, *, replay, existing):
    path = _local(folder)
    data = os.environ.get("FIDETYPE_BCI_DATA", Path.home() / "bci-data")
    root = _local(data) / "derived" / "ghost-replay"
    if replay:
        if path == root or not path.is_relative_to(root) or _local(root) != root or not path.is_dir():
            raise ValueError("expected a folder under derived/ghost-replay")
    elif path.is_relative_to(root):
        raise PermissionError("use replay mode for EEG archives")
    archive = path / "ghost-v1.enc"
    if archive.is_symlink() or (archive.exists() and (not archive.is_file() or archive.stat().st_nlink != 1)):
        raise ValueError("expected a regular vault file")
    if existing and not archive.is_file():
        raise ValueError("expected an existing vault")
    return path


def open_log(folder, password, enabled, *, read_only=False):
    consent = Consent(enabled)
    replay = "eeg" in consent.signals
    if replay and consent.signals != {"eeg"}:
        raise PermissionError("EEG replay needs separate consent")
    path = _folder(folder, replay=replay, existing=read_only)
    if replay:
        vault = _ReplayVault(path, password, consent, read_only=read_only)
    else:
        vault = Vault(path, password, consent)
    return Log(vault, read_only=read_only)


def cli():
    parser = argparse.ArgumentParser(description=NOTICE, allow_abbrev=False)
    parser.add_argument("--demo", action="store_true", help="temporary generated day with synthetic consent")
    parser.add_argument("--query")
    parser.add_argument("--replay-folder", type=Path, help="existing encrypted EEG replay directory")
    parser.add_argument("--folder", type=Path, help="existing private archive directory")
    parser.add_argument("--enable", nargs="+", choices=["synthetic", "gaze", "face", "ai", "behaviour", "eeg"])
    args = parser.parse_args()
    if args.replay_folder:
        if args.demo or args.folder or (args.enable and args.enable != ["eeg"]):
            parser.error("replay cannot be combined with other signals or logs")
        if args.query is None and args.enable:
            parser.error("enable EEG in the desktop after launch")
        if args.query is not None and not args.enable:
            parser.error("use --enable eeg to review replay trials")
        try:
            folder = _folder(args.replay_folder, replay=True, existing=True)
        except (ValueError, OSError, RuntimeError):
            parser.error("expected an existing local replay vault under derived/ghost-replay")
        if args.query is None:
            return folder
    elif "eeg" in (args.enable or ()):
        parser.error("EEG requires --replay-folder")
    if args.query is None:
        args.query = "What did I find important yesterday?"
    print(NOTICE)
    if args.replay_folder:
        rows = open_log(folder, getpass(), {"eeg"}, read_only=True).search(args.query)
        print("EEG replay in trial order. No actions.")
    elif args.demo:
        if args.folder or args.enable:
            parser.error("demo uses only temporary generated events")
        with TemporaryDirectory() as tmp:
            key = secrets.token_urlsafe(32)
            open_log(Path(tmp), key, {"synthetic"}).demo()
            rows = open_log(Path(tmp), key, {"synthetic"}).search(args.query)
    elif args.folder and args.enable:
        try:
            folder = _folder(args.folder, replay=False, existing=True)
        except (ValueError, OSError, RuntimeError):
            parser.error("expected an existing local vault")
        rows = open_log(folder, getpass(), args.enable, read_only=True).search(args.query)
    else:
        parser.error("use --demo or --folder and --enable")
    if not args.replay_folder:
        print("Constant detector only. No measured importance.")
    for item in rows:
        print(item.time, item.title, item.status, item.scores)
    if not rows:
        print("No matching moments.")
