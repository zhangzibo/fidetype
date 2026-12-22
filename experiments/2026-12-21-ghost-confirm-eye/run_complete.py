"""Amendment 1. Separate offline replay for the fixed complete-case cohort."""

import csv
import hashlib
import importlib.util
import io
import json
import platform
import re
import warnings
from collections import Counter
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
LOCK = "b693c19cd034575eda256d875c1e89a9ff15da70b898fc5fef47aad5275900fc"


def require(ok):
    if not ok:
        raise ValueError("invalid amendment inputs or accounting")


def sha(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def provenance():
    lock = HERE / "amendment-1.json"
    require(sha(lock) == LOCK)
    amendment = json.loads(lock.read_bytes())
    hashes = {lock.relative_to(ROOT).as_posix(): LOCK}
    for pin in (amendment, json.loads((HERE / "freeze.json").read_bytes())):
        for name, digest in pin["sha256_lf"].items():
            require(sha(ROOT / name) == digest)
            hashes[name] = digest
    for name in ("run_complete.py", "test_complete.py", "test_confirm_eye.py"):
        path = HERE / name
        hashes[path.relative_to(ROOT).as_posix()] = sha(path)
    data = json.loads((HERE / "freeze.json").read_bytes())["data"]
    return amendment, data, hashes


def original():
    provenance()
    spec = importlib.util.spec_from_file_location("_eye_original", HERE / "run.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def clock(stream, eye):
    """Consume the whole TSV for CRC and structure. Parse only device times."""
    reader = csv.reader(stream, delimiter="\t", strict=True)
    header = next(reader, None)
    if header is None:
        return "empty"
    header = [s.strip() for s in header]
    require(header.count("device_time_stamp") == 1)
    for side in ("left_", "right_"):
        require(all(header.count(side + field) == 1 for field in eye.GAZE))
        require(all(header.count(side + field) <= 1 for field in eye.LID))
    col = header.index("device_time_stamp")
    values = []
    for row in reader:
        require(len(row) == len(header))
        token = row[col].strip()
        require(re.fullmatch(r"[0-9]+(?:\.0+)?", token))
        values.append(int(token.split(".")[0]))
    if not values:
        return "empty"
    require(len(values) >= 2)
    dt = np.diff(np.asarray(values, dtype=np.int64))
    require(7000 <= np.median(dt) <= 10000)
    span = values[-1] - values[0]
    if (dt > 0).all() and span >= eye.CYCLE:
        return "passing_clocks"
    require(span < eye.CYCLE and (dt < 0).sum() == 1 and (dt != 0).all())
    return "short_single_reversal"


def text_stream(z, member):
    return io.TextIOWrapper(z.open(member), encoding="utf-8-sig", newline="")


def select(z, pin, inventory, eye):
    members, roots = {}, set()
    for info in z.infolist():
        path = PurePosixPath(info.filename)
        if path.name not in pin["tasks"] or info.is_dir() or "__MACOSX" in path.parts:
            continue
        key = path.parent.name, path.name
        require(not path.is_absolute() and ".." not in path.parts and key[0] and key not in members)
        roots.add(path.parent.parent)
        members[key] = info
    people = {p for p, _ in members}
    require(len(roots) == 1 and len(people) == pin["people"] and len(members) == pin["files"])
    excluded, counts = set(), Counter()
    for (person, task), member in members.items():
        with text_stream(z, member) as stream:
            outcome = clock(stream, eye)
        counts[outcome] += 1
        if outcome != "passing_clocks":
            excluded.add(person)
    retained = sorted(people - excluded)
    counts.update(excluded_people=len(excluded), included_people=len(retained),
                  included_files=len(retained) * len(pin["tasks"]))
    require(dict(counts) == inventory)
    return {p: {task: members[p, task] for task in pin["tasks"]} for p in retained}


def load(archive, data, amendment, eye):
    with archive.open("rb") as src:
        require(hashlib.file_digest(src, "md5").hexdigest() == data["archive_md5"])
        src.seek(0)
        with ZipFile(src) as z:
            retained = select(z, data, amendment["inventory"], eye)
            traces = {p: {} for p in retained}
            for p, files in retained.items():
                for task, member in files.items():
                    with text_stream(z, member) as stream:
                        traces[p][task] = eye.decode(stream)
    return traces


def publish(track, groups, indices, eye):
    # Original publish() hardcodes 15. Keep the same all-or-none release rule.
    require(len(groups) == 5 and all(len(rows) == 13 for rows in groups.values()))
    public = {key: eye._group(rows, track) for key, rows in groups.items()}
    release = all(group["gate"] for group in public.values())
    if release:
        for key, rows in groups.items():
            public[key].update(eye._outcomes(rows, indices))
    return dict(status="assessable" if release else "withheld", groups=public)


def analyse(traces, tasks, bootstrap, eye):
    people = sorted(traces)
    require(len(people) == bootstrap["people"] == 13 and len(tasks) == 3)
    indices = np.random.default_rng(bootstrap["seed"]).integers(0, 13, size=(bootstrap["draws"], 13))
    bounds = [traces[p][task][-1] for p in people for task in tasks]
    lids = all(bounds) and all(len({v for b in bounds for v in b[i]}) >= 2 for i in range(2))
    output = {}
    for track in eye.PROXY + eye.ORIGINAL:
        if track in eye.ORIGINAL and not lids:
            output[track] = dict(status="unassessable", reason="missing_or_constant_openness",
                                 matches=None, valid_armed_seconds=None, rates=None,
                                 attempts={key: val["attempts"] for key, val in
                                           output[eye.PROXY[0]]["groups"].items()})
            continue
        groups = {task: [] for task in tasks}
        groups.update(pooled=[], shifted=[])
        for p in people:
            for offset in eye.OFFSETS:
                totals = Counter()
                for task in tasks:
                    row = eye.tally(traces[p][task], track, offset)
                    totals.update(row)
                    if offset == 0:
                        groups[task].append(row)
                groups["shifted" if offset else "pooled"].append(totals)
        output[track] = publish(track, groups, indices, eye)
    return output


def replay(archive):
    amendment, data, hashes = provenance()
    eye = original()
    traces = load(archive, data, amendment, eye)
    output = analyse(traces, data["tasks"], amendment["paired_bootstrap"], eye)
    require(provenance() == (amendment, data, hashes))
    return dict(original_verdict=amendment["original_verdict"], amendment=1,
                inventory=amendment["inventory"], tracks=output, sources_sha256_lf=hashes,
                archive_md5=data["archive_md5"], python=platform.python_version(), numpy=np.__version__)


def main():
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            _, data, _ = provenance()
            path = Path.home() / "bci-data" / data["archive"].removeprefix("<bci-data>/")
            result = json.dumps(replay(path), allow_nan=False)
    except Exception:
        print(json.dumps(dict(original_verdict="invalid", amendment=1, verdict="invalid")))
        return 1
    print(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
