"""Offline replay of frozen event probabilities. No fitting on raw recordings."""

import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import re
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if __name__ == "__main__":
    sys.path[:0] = [str(ROOT / "src"), str(HERE)]

from conformal_replay import Events, analyse, require

LOCK = "7e7205a7ec62d7c22a3eca37408819004b28b230a749391b94c595989be9f0e1"
ERRP = "2026-12-21-ghost-iwane-fresh"
P300 = "2026-12-21-ghost-confirm-p300"
WORK = "2026-12-20-ghost-workload"
BENCH = "STEW, internal benchmark"
CACHE = ("policy.npz", "truth.npz", "aggregate.json", "cache.json")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def provenance():
    def sha(path):
        return digest(path.read_bytes().replace(b"\r\n", b"\n"))

    lock = HERE / "freeze.json"
    require(sha(lock) == LOCK)
    pins = json.loads(lock.read_bytes())["sha256_lf"]
    require(all(sha(ROOT / path) == h for path, h in pins.items()))
    require(all(os.environ.get(k) == "-1" for k in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES")))
    require(all(os.environ.get(k) == "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")))
    return dict(freeze_sha256_lf=LOCK, python=platform.python_version(), numpy=np.__version__,
                system=platform.system(), machine=platform.machine(), threads=1,
                sources_sha256_lf={k: sha(HERE / k) for k in ("run.py", "conformal_replay.py")})


def workspace(base, name):
    require(re.fullmatch(r"[a-z0-9][a-z0-9-]{0,47}", name))
    out = base / HERE.name / name
    require(out.resolve() == out and not out.is_relative_to(ROOT))
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    return out


def inputs(base):
    completed = [d for d in (base / P300).iterdir()
                 if d.is_dir() and all((d / k).is_file() for k in CACHE)]
    require(len(completed) == 1)
    paths = {s: base / ERRP / f"per_trial_primary_{s}.npz" for s in ("S2", "S3")}
    paths[BENCH] = base / "ghost-workload" / "per_window_predictions.npz"
    paths.update({k: completed[0] / k for k in CACHE})
    require(all(p.resolve() == p for p in paths.values()))
    return {k: p.read_bytes() for k, p in paths.items()}


def arrays(raw, fields):
    with np.load(io.BytesIO(raw), allow_pickle=False) as z:
        require(len(set(z.files)) == len(z.files))
        return {k: z[k] for k in fields.split()}


def integers(x, shape):
    require(x.shape == shape and x.dtype.kind == "i")
    return x


def reproduce(events, parent):
    require(abs(np.mean((events.p - events.y) ** 2) - parent["brier"]) <= 1e-8
            and abs(events.veto.mean() - parent["abstain_rate"]) <= 1e-8)


def errp(raw, parent):
    visits, indices = [], []
    for s, n in (("S2", 3840), ("S3", 3483)):
        z = arrays(raw[s], "person index y M0__p M0__abstain")
        e = Events(z["person"], z["y"], z["M0__p"], z["M0__abstain"])
        require(e.p.size == n and np.array_equal(np.unique(e.person), np.arange(16)))
        reproduce(e, parent["primary"][s]["maps"]["M0"])
        visits.append(e)
        indices.append(integers(z["index"], (n,)))
    idx = np.concatenate(indices)
    require(idx.min() >= 0 and np.unique(idx).size == idx.size)
    events = Events(*(np.concatenate([getattr(e, k) for e in visits]) for k in ("person", "y", "p", "veto")))
    roles = {k: [] for k in ("primary", "matched_across", "matched_within", "S2_within")}
    for i in range(16):
        a = np.flatnonzero(visits[0].person == i)
        b = np.flatnonzero(visits[1].person == i) + visits[0].p.size
        require(np.all(np.diff(idx[np.r_[a, b]]) > 0))
        m, h = len(b) // 2, len(a) // 2
        require(0 < m <= len(a) and h > 0)
        roles["primary"].append((a, b))
        roles["matched_across"].append((a[-m:], b[m:]))
        roles["matched_within"].append((b[:m], b[m:]))
        roles["S2_within"].append((a[:h], a[h:]))
    return events, roles, np.arange(16)[:, None]


def p300(raw, parent):
    cache = json.loads(raw["cache.json"])
    binding = digest(json.dumps(parent["provenance"], sort_keys=True).encode())
    require(json.loads(raw["aggregate.json"]) == parent and cache["binding"] == binding
            and all(digest(raw[k + ".npz"]) == cache["sha256"][k] for k in ("policy", "truth")))
    keys = "binding person run trial "
    z = arrays(raw["policy.npz"], keys + "probability abstain occurrence axis group onset rate")
    truth = arrays(raw["truth.npz"], keys + "target")
    for data in (z, truth):
        require(data["binding"].dtype == np.uint8 and data["binding"].shape == (32,)
                and data["binding"].tobytes().hex() == binding)
        for k in ("person", "run", "trial"):
            require(np.array_equal(integers(data[k], (468,)), z[k]))
    require(np.array_equal(z["person"], np.repeat(np.arange(13), 36))
            and np.array_equal(z["occurrence"], np.arange(1, 8))
            and np.array_equal(z["axis"], np.repeat([0, 1], [9, 8]))
            and np.array_equal(z["group"], np.r_[0:9, 0:8]))
    shape = (468, 7, 17)
    onset = integers(z["onset"], shape)
    require(z["probability"].shape == z["abstain"].shape == shape
            and z["rate"].shape == (468,) and np.all(np.abs(z["rate"] - 256) <= .001)
            and np.all(onset >= 205) and np.all(np.diff(onset, axis=1) > 0))
    ordered = np.sort(onset.reshape(468, -1))
    require(np.all(np.diff(ordered, axis=1) > 0))
    for i in range(13):
        mine = z["person"] == i
        runs = z["run"][mine]
        require(np.array_equal(np.unique(runs), np.arange(6, 11)) and np.all(np.diff(runs) >= 0))
        for r in range(6, 11):
            use = mine & (z["run"] == r)
            require(np.array_equal(z["trial"][use], np.arange(use.sum()))
                    and np.all(ordered[use][1:, 0] > ordered[use][:-1, -1]))
    t = integers(truth["target"], (468,))
    require(np.all((t >= 0) & (t < 72)))
    slots = np.arange(17)
    lit = (slots == t[:, None] // 8) | (slots == 9 + t[:, None] % 8)
    require(np.all(lit.sum(axis=1) == 2))
    y = np.broadcast_to(lit[:, None, :], shape).ravel()
    run = np.repeat(z["run"], 119)
    events = Events(np.repeat(z["person"], 119), y, z["probability"].ravel(), z["abstain"].ravel())
    require(len(y) == 55692)
    for label, mask in (("target", y), ("other", ~y)):
        ref = parent["flash"][label]
        require(mask.sum() == ref["flashes"] and events.veto[mask].sum() == ref["abstain"]["count"])
    roles = []
    for i in range(13):
        mine = events.person == i
        roles.append((np.flatnonzero(mine & (run < 8)), np.flatnonzero(mine & (run >= 8))))
    return events, {"primary": roles}, np.arange(13)[:, None], run


def workload(raw, parent):
    z = arrays(raw[BENCH], "subject y window AE__p AE__abstain")
    subject = integers(z["subject"], (3552,))
    window = integers(z["window"], (3552,))
    people = np.arange(1, 49)
    require(np.array_equal(np.unique(subject), people) and np.all((window >= 0) & (window < 37)))
    events = Events(subject - 1, z["y"], z["AE__p"], z["AE__abstain"])
    require(np.unique(np.column_stack((subject, events.y, window)), axis=0).shape[0] == len(subject))
    reproduce(events, parent["primary_fit_split_norm"]["AE"])
    blocks = np.random.default_rng(0).permutation(people).reshape(8, 6)
    roles = []
    for k, (block, ref) in enumerate(zip(blocks, parent["folds"], strict=True)):
        others = np.random.default_rng(100 + k).permutation(np.setdiff1d(people, block))
        require(ref == dict(test=sorted(block), cal=sorted(others[:8]), fit=sorted(others[8:])))
        left, right = [np.flatnonzero(np.isin(subject, half)) for half in np.split(block, 2)]
        roles.extend(((left, right), (right, left)))
    return events, {"primary": roles}, blocks - 1


def reference(study):
    file = "summary.json" if study == ERRP else "aggregate.json"
    return json.loads((ROOT / "experiments" / study / "results" / file).read_bytes())


def save(out, name, data):
    message = json.dumps(data, allow_nan=False, sort_keys=True, indent=2)
    with (out / name).open("x", encoding="utf8") as stream:
        stream.write(message + "\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    stage = "source pins and CPU masks"
    try:
        info = provenance()
        stage = "new private output"
        base = Path(os.environ.get("FIDETYPE_BCI_DATA", Path.home() / "bci-data")).resolve() / "derived"
        out = workspace(base, args.output)
        stage = "input inventory"
        raw = inputs(base)
        hashes = {k: digest(v) for k, v in raw.items()}
        save(out, "receipt.json", dict(provenance=info, input_sha256=hashes))
        results, counts = {}, {}
        for name, loader, study in (("ErrP visits", errp, ERRP), ("P300 runs", p300, P300),
                                    (BENCH, workload, WORK)):
            stage = name + " checks and replay"
            results[name], counts[name] = analyse(*loader(raw, reference(study)))
        stage = "final integrity"
        require(info == provenance() and hashes == {k: digest(v) for k, v in inputs(base).items()})
        stage = "private output"
        save(out, "counts.json", counts)
        save(out, "aggregate.json", dict(provenance=info, results=results))
        print("Completed offline replay including STEW, internal benchmark.")
        return 0
    except Exception:
        print("INVALID replay at " + stage, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
