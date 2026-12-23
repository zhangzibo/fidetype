"""Offline comparison for Search targets. Publish only screened aggregate metrics."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import sys

import numpy as np
from fidetype.ghost.detectors import mattered

HERE = Path(__file__).resolve().parent


def require(ok):
    if not ok:
        raise ValueError("study input check")


def read_search(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return [r for r in csv.DictReader(f, delimiter="\t") if r["task"] == "Search"]


def join(enc, test, fix, *, search_scenes=False):
    require(len(enc) == 50 and [int(r["trial_num"]) for r in enc] == list(range(1, 51)))
    who = int(enc[0]["subj"])
    task = int(enc[0]["task_num"])
    require(all(int(r["subj"]) == who and int(r["task_num"]) == task and r["task"] == "Search"
                for r in enc + test))
    objects = [r["obj"] for r in enc]
    scenes = {r["obj"]: r["scene"] for r in enc}
    require(len(scenes) == 50 and len(set(scenes.values())) == (5 if search_scenes else 10))
    labels = {}
    for r in test:
        if r["obj_type"] == "Target":
            obj = r["obj"]
            require(obj not in labels and scenes[obj] == r["scene"])
            require(r["rk_judg"] in ("Remember", "Know", "New"))
            labels[obj] = int(r["rk_judg"] == "Remember")
    require(set(labels) == set(objects))
    durations = dict.fromkeys(objects, 0.0)
    tracked = set()
    rows = np.flatnonzero(np.asarray(fix["subj"]) == who)
    for j in rows:
        if fix["task"][j] != "Search":
            continue
        require(fix["task_num"][j] == task)
        scene, trial = fix["scene"][j], int(fix["trial_num"][j])
        require(1 <= trial <= 50 and fix["obj"][j] == objects[trial - 1])
        require(scene == enc[trial - 1]["scene"])
        duration = float(fix["fix_dur"][j])
        require(np.isfinite(duration) and duration >= 0)
        if duration > 0:
            tracked.add(scene)
        if fix["obj_type"][j] == "Target":
            obj = fix["fix_obj"][j]
            require(scenes[obj] == scene)
            durations[obj] += duration * 1000
    require(tracked == set(scenes.values()) and sum(durations.values()) > 0)
    rt = []
    for r in enc:
        require(r["timeout"] in ("0", "1"))
        value = np.nan if r["timeout"] == "1" else float(r["rt"]) * 1000
        require(r["timeout"] == "1" or (np.isfinite(value) and value >= 0))
        rt.append(value)
    return who, [durations[o] for o in objects], rt, [labels[o] for o in objects]


def features(channels, epochs):
    require(epochs.shape == (50, 62, 3500) and np.isfinite(epochs).all())
    names = [s.upper() for s in channels]
    require(len(set(names)) == len(names) == 62 and not set(names).intersection({"TP9", "TP10"}))
    rows = []
    for part in np.split(epochs, 5):
        common = part.mean(axis=1, keepdims=True, dtype=float)
        x = np.concatenate((part, common, common), axis=1)
        rows.append(mattered.epoch_features(x, 1000, names + ["TP9", "TP10"], reference_is_fp1=False)[:2])
    return tuple(np.concatenate(v) for v in zip(*rows, strict=True))


def verify(search_scenes=False):
    pins = json.loads((HERE / "freeze.json").read_bytes())
    if search_scenes:
        pins.update(json.loads((HERE / "amendment-1.json").read_bytes()))
    for name, digest in pins.items():
        data = (HERE.parents[1] / name).read_bytes().replace(b"\r\n", b"\n")
        require(hashlib.sha256(data).hexdigest() == digest)
    return pins


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--search-scenes", action="store_true")
    args = parser.parse_args()
    name = args.output
    require(re.fullmatch(r"[a-z0-9][a-z0-9-]{0,62}", name))
    require(all(os.environ.get(k) == "-1" for k in ["HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"]))
    require(os.environ.get("OMP_NUM_THREADS") == "1")
    base = Path(os.environ.get("FIDETYPE_BCI_DATA", Path.home() / "bci-data")).resolve()
    out = base / "derived" / HERE.name / name
    require(not out.resolve().is_relative_to(HERE.parents[1]) and out.resolve().is_relative_to(base))
    out.mkdir(parents=True, exist_ok=False)
    pins = verify(args.search_scenes)
    sys.path.insert(0, str(HERE))
    import analysis
    import fetch
    import fixations

    fix = fixations.fixation_table(base / "raw" / "ghost-memory-search-sources" / "data_SearchSupRecFam.RData")
    items, seen = [], set()
    for enc, test, channels, epochs in fetch.records(base):
        who, dwell, rt, y = join(read_search(enc), read_search(test), fix, search_scenes=args.search_scenes)
        require(who not in seen)
        seen.add(who)
        items.append((*features(channels, epochs), dwell, rt, y))
        print("processed", len(items), flush=True)
    require(len(items) == 29)
    result = analysis.evaluate(*(np.asarray(a) for a in zip(*items, strict=True)))
    require(verify(args.search_scenes) == pins)
    (out / "aggregate.json").write_bytes((json.dumps(result, allow_nan=False, indent=2, sort_keys=True)
                                          + "\n").encode())
    print("complete")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        raise SystemExit("stopped " + type(exc).__name__) from None
