"""Offline eye gesture replay. Only a complete, disclosure-checked report leaves memory."""

import csv
import hashlib
import io
import json
import platform
import re
from collections import Counter
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SECOND = 1_000_000
WINDOW = 4 * SECOND
CYCLE = 5 * SECOND
GAP = 50_000
OFFSETS = (0, 2_500_000)
ORIGINAL = ("dwell", "return", "double_blink")
PROXY = ("gaze_only_dwell", "gaze_only_return")
OUTCOMES = ("match", "expiry", "external", "gap", "invalid", "sequence")
# State, minimum, maximum in microseconds. A zero minimum N is optional.
STEPS = {
    "dwell": (("N", 200000, None), ("A", 1200000, None)),
    "return": (("N", 200000, None), ("A", 300000, None), ("N", 0, 400000),
               ("B", 300000, None), ("N", 0, 400000), ("A", 400000, None)),
    "double_blink": (("N", 200000, None), ("A", 300000, None), ("C", 100000, 350000),
                     ("A", 150000, 500000), ("C", 100000, 350000), ("A", 300000, None)),
}
GAZE = ("gaze_point_on_display_area_x", "gaze_point_on_display_area_y",
        "gaze_point_valid", "gaze_point_available")
LID = ("eye_openness_diameter", "eye_openness_valid", "eye_openness_available")


def require(ok):
    if not ok:
        raise ValueError("invalid replay input or accounting")


def flags(values):
    return np.fromiter((v.strip().lower() == "true" or number(v) == 1 for v in values), bool)


def number(value):
    try:
        return float(value)
    except ValueError:
        return np.nan


def decode(stream):
    """Keep only relative times, discrete states and lid availability in memory."""
    reader = csv.reader(stream, delimiter="\t", strict=True)
    header = [s.strip() for s in next(reader, [])]
    fields = ["device_time_stamp"]
    for suffix in GAZE + LID:
        fields.extend(side + suffix for side in ("left_", "right_"))
    require(all(header.count(key) == 1 for key in fields[:9]))
    require(all(header.count(key) <= 1 for key in fields[9:]))
    lids = all(key in header for key in fields[9:])
    columns = [header.index(key) for key in (fields if lids else fields[:9])]
    raw = [[] for _ in columns]
    for row in reader:
        require(len(row) == len(header))
        for col, index in zip(raw, columns):
            col.append(row[index])
    require(len(raw[0]) >= 2 and all(re.fullmatch(r"[0-9]+(?:\.0+)?", v.strip()) for v in raw[0]))
    t = np.array([int(v.split(".")[0]) for v in raw[0]], dtype=np.int64)
    t -= t[0]
    intervals = np.diff(t)
    require(np.all(intervals > 0) and t[-1] >= CYCLE and 7000 <= np.median(intervals) <= 10000)
    end = min(int(t[-1]), 600 * SECOND)
    n = np.searchsorted(t, end, side="right")
    t = t[:n]
    x1, x2, y1, y2 = [np.fromiter(map(number, col[:n]), float) for col in raw[1:5]]
    good = np.logical_and.reduce([flags(col[:n]) for col in raw[5:9]])
    for coord in (x1, x2, y1, y2):
        good &= (coord >= 0) & (coord <= 1)
        coord[~good] = 0
    x, y = (x1 + x2) / 2, (y1 + y2) / 2
    band = (y >= 0.40) & (y < 0.60)
    gaze = np.full(n, "N")
    gaze[band & (x >= 0.45) & (x < 0.55)] = "A"
    gaze[band & (x >= 0.75) & (x < 0.85)] = "B"
    gaze[~good] = "?"
    original = np.full(n, "?")
    bounds = []
    if lids:
        both_open, closed = good.copy(), np.ones(n, bool)
        for i in range(2):
            value = np.fromiter(map(number, raw[9+i][:n]), float)
            ok = flags(raw[11+i][:n]) & flags(raw[13+i][:n]) & np.isfinite(value) & (value >= 0)
            valid = value[ok]
            bounds.append((valid.min(), valid.max()) if valid.size else ())
            both_open &= ok & (value > 1)
            closed &= ok & (value <= 1)
        if all(pair and pair[0] < pair[1] for pair in bounds):
            original[both_open] = gaze[both_open]
            original[closed] = "C"
            original[closed & ~good] = "c"  # closure measured, gaze missing
    return t, end, int(intervals.sum()) - end, gaze, original, bounds


def has_closure(t, states):
    closed = (states == "C") | (states == "c")
    edges = np.flatnonzero(np.diff(np.r_[False, closed, False]))
    for i, j in edges.reshape(-1, 2):
        if (i > 0 and j < len(t) and states[i-1] in "NAB" and states[j] in "NAB"
                and 100000 <= t[j] - t[i] <= 350000 and np.diff(t[i-1:j+1]).max() <= GAP):
            return True
    return False


def attempt(track, times, states, arm, cancel=None):
    """One armed slice. Return the terminal reason and observed active microseconds."""
    if arm is None:
        return "disarmed", 0
    steps = STEPS[track.removeprefix("gaze_only_")]
    expiry = arm + WINDOW
    stop, reason = (cancel, "external") if cancel is not None and cancel < expiry else (expiry, "expiry")
    last = entered = None
    index = 0
    for now, sample in zip(times, states, strict=True):
        if now < arm:
            continue
        base = arm if last is None else last
        if base + GAP + 1 <= now and base + GAP + 1 < stop:
            return "gap", 0 if last is None else last - start
        if now >= stop:
            break
        if last is None:
            start = entered = now
        elif now <= last:
            raise ValueError("non-increasing clock")
        previous = 0 if last is None else last - start
        if sample == "?":
            return "invalid", previous
        state, minimum, maximum = steps[index]
        elapsed = now - entered
        legal = maximum is None or elapsed <= maximum
        if sample.upper() != state:
            index += 1
            if index < len(steps) and steps[index][1] == 0 and sample != "N":
                index += 1
            legal = (legal and elapsed >= minimum and index < len(steps)
                     and sample.upper() == steps[index][0])
            entered = now
        if not legal:
            return ("invalid", previous) if sample == "c" else ("sequence", now - start)
        last = now
        if index == len(steps) - 1 and now - entered >= steps[index][1]:
            return "match", now - start
    base = arm if last is None else last
    return ("gap" if base + GAP + 1 < stop else reason), (0 if last is None else last - start)


def tally(trace, track, offset):
    t, end, discarded, gaze, original, _ = trace
    s = gaze if track in PROXY else original
    count = (end - offset) // CYCLE
    result = Counter(attempts=count, span=end, discarded=discarded, tail=end-offset-count*CYCLE)
    if track == "double_blink":
        result["closure"] = int(has_closure(t, s))
    usable = s != "?"
    opened = usable & (s != "C") & (s != "c")
    starts = offset + SECOND + CYCLE * np.arange(count, dtype=np.int64)
    for arm, i, j in zip(starts, t.searchsorted(starts), t.searchsorted(starts + WINDOW)):
        dt = np.diff(t[i:j])
        for key, mask in (("coverage", usable), ("open", opened)):
            valid = mask[i:j]
            result[key] += int(dt[(dt <= GAP) & valid[1:] & valid[:-1]].sum())
        reason, active = attempt(track, t[i:j], s[i:j], int(arm))
        result[reason] += 1
        result["active"] += int(active)
    return result


def _group(rows, track):
    total = sum(rows, Counter())
    k = total["attempts"]
    require(k == sum(total[key] for key in OUTCOMES))
    require(0 <= total["active"] <= total["coverage"] <= WINDOW * k)
    require(0 <= total["open"] <= total["coverage"])
    closure_ok = track != "double_blink" or sum(r["closure"] > 0 for r in rows) >= 5
    passed = (k > 0 and total["active"] > 0 and total["coverage"] * 2 >= WINDOW * k
              and (track in PROXY or total["open"] * 2 >= WINDOW * k) and closure_ok)
    return dict(attempts=k, scheduled_seconds=5*k, nominal_arm_seconds=4*k,
                span_seconds=total["span"]/SECOND, beyond_cap_seconds=total["discarded"]/SECOND,
                tail_seconds=total["tail"]/SECOND, coverage=total["coverage"]/(WINDOW*k) if k else None,
                open_coverage=total["open"]/(WINDOW*k) if k and track in ORIGINAL else None,
                closure_gate=closure_ok if track == "double_blink" else None, gate=passed)


def _outcomes(rows, indices):
    total = sum(rows, Counter())
    m, k = total["match"], total["attempts"]
    counts = np.array([[r["match"], r["attempts"], r["active"]] for r in rows], dtype=np.int64)
    boot = counts[indices].sum(axis=1)
    rates = {}
    for name, factor, col in (("scheduled_hour", 720, 1), ("attempt", 1, 1),
                              ("valid_armed_hour", 3600*SECOND, 2)):
        ci, status = None, "zero_matches_uninformative"
        if m and (boot[:, col] > 0).all():
            draws = factor * boot[:, 0] / boot[:, col]
            ci = np.quantile(draws, [0.025, 0.975], method="linear").tolist()
            status = "percentile"
        elif m:
            status = "undefined_denominator"
        denominator = k if col == 1 else total["active"]
        rates[name] = dict(estimate=factor*m/denominator, ci95=ci, interval=status)
    return dict(matches=m, valid_armed_seconds=total["active"]/SECOND,
                people_with_attempts=sum(r["attempts"] > 0 for r in rows),
                people_with_exposure=sum(r["active"] > 0 for r in rows),
                cancellations={key: dict(count=total[key], fraction=total[key]/k)
                               for key in OUTCOMES if key != "match"}, rates=rates)


def publish(track, groups, indices):
    """Check every gate before constructing any outcomes, even for a zero pool."""
    require(len(groups) == 5 and all(len(rows) == 15 for rows in groups.values()))
    public = {key: _group(rows, track) for key, rows in groups.items()}
    release = all(group["gate"] for group in public.values())
    if release:
        for key, rows in groups.items():
            public[key].update(_outcomes(rows, indices))
    return dict(status="assessable" if release else "withheld", groups=public)


def analyse(traces, tasks):
    people = sorted(traces)
    require(len(people) == 15 and len(tasks) == 3)
    indices = np.random.default_rng(413).integers(0, 15, size=(10000, 15))
    bounds = [traces[p][task][-1] for p in people for task in tasks]
    lids = all(bounds) and all(len({v for b in bounds for v in b[i]}) >= 2 for i in range(2))
    output = {}
    for track in PROXY + ORIGINAL:
        if track in ORIGINAL and not lids:
            output[track] = dict(status="unassessable", reason="missing_or_constant_openness",
                                 matches=None, valid_armed_seconds=None, rates=None,
                                 attempts={key: val["attempts"] for key, val in
                                           output[PROXY[0]]["groups"].items()})
            continue
        groups = {task: [] for task in tasks}
        groups.update(pooled=[], shifted=[])
        for person in people:
            for offset in OFFSETS:
                totals = Counter()
                for task in tasks:
                    row = tally(traces[person][task], track, offset)
                    totals.update(row)
                    if offset == 0:
                        groups[task].append(row)
                groups["shifted" if offset else "pooled"].append(totals)
        output[track] = publish(track, groups, indices)
    return output


def load(archive, pin):
    with archive.open("rb") as src:
        require(hashlib.file_digest(src, "md5").hexdigest() == pin["archive_md5"])
        src.seek(0)
        with ZipFile(src) as z:
            members = {}
            roots = set()
            for info in z.infolist():
                path = PurePosixPath(info.filename)
                if path.name not in pin["tasks"] or info.is_dir() or "__MACOSX" in path.parts:
                    continue
                require(not path.is_absolute() and ".." not in path.parts and path.parent.name)
                roots.add(path.parent.parent)
                key = path.parent.name, path.name
                require(key not in members)
                members[key] = info
            people = sorted({p for p, _ in members})
            require(len(roots) == 1 and len(people) == pin["people"] and len(members) == pin["files"])
            traces = {p: {} for p in people}
            for (person, task), member in members.items():
                with z.open(member) as raw, io.TextIOWrapper(raw, encoding="utf-8-sig", newline="") as stream:
                    traces[person][task] = decode(stream)  # read to EOF for ZIP CRC
    return traces


def main():
    freeze = HERE / "freeze.json"
    pin = json.loads(freeze.read_bytes())
    hashes = {}
    for path in [*(ROOT / p for p in pin["sha256_lf"]), freeze, HERE / "run.py", HERE / "test_confirm_eye.py"]:
        name = path.relative_to(ROOT).as_posix()
        hashes[name] = hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    require(all(hashes[p] == digest for p, digest in pin["sha256_lf"].items()))
    data = pin["data"]
    archive = Path.home() / "bci-data" / data["archive"].removeprefix("<bci-data>/")
    report = analyse(load(archive, data), data["tasks"])
    print(json.dumps(dict(tracks=report, sources_sha256_lf=hashes, archive_md5=data["archive_md5"],
                          python=platform.python_version(), numpy=np.__version__), allow_nan=False))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        raise SystemExit("Invalid replay. No results released.") from None
