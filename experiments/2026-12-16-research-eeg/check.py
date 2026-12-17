"""Read fixed continuous EDF files and print aggregate stress diagnostics only."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import runpy

import numpy as np
from fidetype.adapters.edf import read_edf
from fidetype.signal import preset
from fidetype.signal.stages import CommonAverage

HERE = Path(__file__).resolve().parent
P300 = runpy.run_path(str(HERE.parent / "2026-12-07-eeg-preset-comparison/run.py"))
FS = 256
START = 65 * FS
ARMS = ("plain_car", "robust_car", "plain_off", "robust_off")


def recordings(root):
    groups = P300["registered_groups"]()
    for group in groups.values():
        entry = group[1]
        path = root / entry["name"]
        if P300["digest"](path) != entry["sha256"]:
            raise ValueError("recording checksum mismatch")
        P300["check_clock"](path)
        data = read_edf(path)
        ix = [i for i, label in enumerate(data["labels"]) if label.startswith("EEG_")]
        if len(ix) != 32 or any(data["units"][i] != "uV" for i in ix):
            raise ValueError("channel contract mismatch")
        x = data["signal"][:, ix].copy()
        del data
        if not np.isfinite(x).all():
            raise ValueError("nonfinite EEG")
        yield x


def window(x):
    n = (len(x) - START) // FS
    if n < 10:
        raise ValueError("insufficient complete seconds")
    return x[START:START + n * FS].reshape(n, FS, x.shape[1])


def severity(x):
    ranges = np.ptp(window(x), axis=1)
    large = (ranges >= 200).sum(axis=1)
    return dict(heavy=bool(10 * np.count_nonzero(large) >= len(large)), seconds=len(large),
                large=int(np.count_nonzero(large)), multi=int((large >= 2).sum()),
                extreme=int((ranges.max(axis=1) >= 400).sum()))


def car_check(x, before, after):
    expected = before - before.mean(axis=1, keepdims=True)
    np.testing.assert_allclose(after, expected, rtol=1e-6, atol=1e-5)
    raw = np.ptp(window(x), axis=1)
    eligible = (raw.max(axis=1, keepdims=True) >= 200) & (raw < 100)
    old = np.ptp(window(before), axis=1)[eligible]
    new = np.ptp(window(after), axis=1)[eligible]
    return new - old, int((old < 100).sum()), int(((old < 100) & (new >= 100)).sum())


def measure(x):
    result = {}
    for arm in ARMS:
        pipe = preset("eeg-research", FS, x.shape[1], line_hz=60, unit="uV",
                      car=arm.endswith("car"), z_robust=arm.startswith("robust"))
        out = pipe.run(x)
        if out.shape != x.shape or not np.isfinite(out).all():
            raise ValueError("invalid preset output")
        y = window(out).reshape(-1, x.shape[1]).astype(float)
        scale = np.diff(np.percentile(y, [25, 75], axis=0), axis=0)[0] / 1.349
        bulk = float(np.median(scale))
        hits = int(np.count_nonzero(np.abs(y) >= 5))
        result[arm] = dict(bulk=bulk, error=abs(bulk - 1), std=float(np.median(y.std(axis=0))),
                           clamped=hits, values=y.size, rate=hits / y.size)
        if arm == "plain_car":
            pipe.reset()
            signal = x
            for stage in pipe.stages:
                previous = signal
                signal = stage.process(signal)
                if isinstance(stage, CommonAverage):
                    result["reference"] = car_check(x, previous, signal)
                    break
            else:
                raise ValueError("missing reference")
    return result


def summarize(rows):
    if not rows:
        return None
    result = {}
    for arm in ARMS:
        stats = [row[arm] for row in rows]
        result[arm] = {key: float(np.median([s[key] for s in stats])) for key in ("bulk", "std", "rate", "error")}
        result[arm].update({key: sum(s[key] for s in stats) for key in ("clamped", "values")})
    for ref in ("car", "off"):
        changes = np.array([row["robust_" + ref]["error"] - row["plain_" + ref]["error"] for row in rows])
        result["paired_" + ref] = dict(change=float(np.median(changes)), improved=int((changes < 0).sum()))
    changes, below, crossed = zip(*(r["reference"] for r in rows))
    diff = np.concatenate(changes)
    result["reference"] = dict(eligible=len(diff), below=sum(below), crossed=sum(crossed),
                               median_change_uv=float(np.median(diff)) if diff.size else None)
    return result


def run(source):
    screens = [severity(x) for x in source()]
    result = {}
    for name, heavy in (("high", True), ("remaining", False)):
        items = [s for s in screens if s["heavy"] == heavy]
        result[name] = dict(files=len(items), **{k: sum(s[k] for s in items)
                                                for k in ("seconds", "large", "multi", "extreme")})
    if not result["high"]["files"]:
        return result
    groups = {True: [], False: []}
    for x, screen in zip(source(), screens, strict=True):
        if severity(x) != screen:
            raise ValueError("input changed between passes")
        groups[screen["heavy"]].append(measure(x))
    result["high"]["metrics"] = summarize(groups[True])
    result["remaining"]["metrics"] = summarize(groups[False])
    result["qualifying_alternatives"] = [
        a for a in ARMS[1:] if all(row[a][k] < row["plain_car"][k] if heavy
                                   else row[a][k] <= row["plain_car"][k]
                                   for heavy, rows in groups.items() for row in rows for k in ("error", "rate"))]
    return result


if __name__ == "__main__":
    root = Path(os.environ.get("FIDETYPE_BCI_DATA") or Path.home() / "bci-data").expanduser() / "raw/bigp3bci"
    if hashlib.sha256((root / "README.md").read_bytes()).hexdigest() != (
            "9589d354f3d432fba1906ea94350679e706b30cf0c582c42d507edb44daea86a"):
        raise ValueError("release documentation mismatch")
    print(json.dumps(run(lambda: recordings(root)), allow_nan=False, indent=2))
