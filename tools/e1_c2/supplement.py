"""Read-only paired C2 supplement. See plan.md for the exposure and order assumptions."""

from hashlib import sha256
import json
import math
import os
from pathlib import Path
import sys

import numpy as np

EXP = Path(__file__).resolve().parents[2] / "experiments"
SUMMARY = EXP / "2026-11-23-f3-full-data-controls/results/summary.json"
SCORER = EXP / "2026-12-17-alignment-controls/controls.py"
SEEDS = range(5)
LABELS = ("normal", "d0", "d1", "d2")
SENTENCES, CHARACTERS, POOL = 80, 3448, 781


def require(ok):
    if not ok:
        raise ValueError("incomplete or inconsistent E1 evidence")


def pinned(path, digest):
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    require(sha256(raw).hexdigest() == digest)
    return raw


def scorer():
    # Execute only the checked bytes, without importing the GPU trainer.
    raw = pinned(SCORER, "d07d250617c87e2a2f284508248c15600690d2fd9564b9a3273726520607183f")
    ns = {"__name__": "alignment_controls"}
    exec(compile(raw, "controls.py", "exec"), ns)
    return ns["c2"]


def assignment(seed, j):
    """P15-50 label source positions in the seed's salted full-pool ordering."""
    require(type(seed) is int and seed in SEEDS and type(j) is int and j in range(3))
    rng = np.random.default_rng([seed, 77 + j])
    while True:
        order = rng.permutation(POOL)
        if np.all(order != np.arange(POOL)):
            return tuple(map(int, order))


def grid():
    for seed in SEEDS:
        require(len({assignment(seed, j) for j in range(3)}) == 3)
        for label in LABELS:
            shuffled = label != "normal"
            group = "E-" + label if shuffled else "E"
            name = f"E-ball-s{seed}" + ("-labelshuf" if shuffled else "")
            yield seed, label, Path("s2", group, "runs", name, "result.json")


def published():
    raw = pinned(SUMMARY, "c3671fff279ec61f1babb6dd7a02f0522a70cdf955383fd72b689566f4dea777")
    doc = json.loads(raw)
    choice = doc["selection"]["E"]
    require(doc["status"] == "done" and (choice["lr"], choice["steps"]) == (.001, 6000))
    rows = {}
    for run in doc["runs"]:
        if run["arm"] != "E":
            continue
        j = run["j"]
        key = run["seed"], "normal" if j is None else f"d{j}"
        require(key not in rows and run["deranged"] is (j is not None))
        require(run["status"] == "done" and run["steps"] == 6000 and run["skipped"] == 0)
        rows[key] = run["test_cer_final"]
    require(set(rows) == {(s, label) for s in SEEDS for label in LABELS})
    for s in SEEDS:
        original = doc["C2"]["E"][str(s)]
        cers = [rows[s, label] for label in LABELS]
        require(len(set(cers)) == 4 and cers == [original["normal"], *original["deranged"]])
        require(original["pass"] is True and original["individual_pass"] == [True] * 3)
    return rows


def unique(pairs):
    obj = dict(pairs)
    require(len(pairs) == len(obj))
    return obj


def vector(values, minimum):
    require(type(values) is list and len(values) == SENTENCES)
    require(all(type(k) is int and k >= minimum for k in values))
    return values


def collect(root, expected):
    runs = []
    snapshot = sha256()
    for seed, label, rel in grid():
        path = root / rel
        require(path.resolve(strict=True) == path and path.is_file() and path.stat().st_nlink == 1)
        with path.open("rb") as f:
            raw = f.read(65537)
        require(len(raw) <= 65536)
        snapshot.update(sha256(raw).digest())
        r = json.loads(raw, object_pairs_hook=unique)
        require(r["run"] == rel.parent.name and r["arm"] == "E" and r["budget"] == "all")
        require(all(type(r[field]) is int for field in ("seed", "steps", "skipped", "n_train")))
        require(r["seed"] == seed and r["label_shuffle"] is (label != "normal"))
        require((r["steps"], r["skipped"], r["n_train"], r["minutes"]) == (6000, 0, POOL, 506.027))
        ref = vector(r["test_ref"], 1)
        edits = vector(r["test_edits_final"], 0)
        require(sum(ref) == CHARACTERS and type(r["test_cer_final"]) is float)
        require(sum(edits) / CHARACTERS == r["test_cer_final"] == expected[seed, label])
        # eval_set gathers back into splits["test"] order. No historical IDs
        # are available. controls.c2 also checks the full ordered ref vector.
        runs.append(dict(seed=seed, run=label, sentence_ids=list(range(SENTENCES)),
                         test_ref=ref, test_edits_final=edits))
    return runs, snapshot.hexdigest()


def decision(row):
    normal, repeats = row["normal_cer"], row["deranged_cers"]
    low, high = row["ci95"]
    require(len(repeats) == 3 and math.isfinite(low) and math.isfinite(high) and low <= high)
    needed = max(.75, normal + .10)
    count = sum(d >= needed for d in repeats)
    original = float(np.mean(repeats)) >= needed and count >= 2
    return dict(row, needed=needed, individual_passes=count, original_pass=original,
                supplement_pass=original and low >= .10)


def measure(root):
    expected = published()
    runs, digest = collect(root, expected)
    result = scorer()(dict(seeds=list(SEEDS), derangements=list(LABELS[1:]),
                           bootstrap_n=10000, bootstrap_seed=0, runs=runs))
    rows = [decision(row) for row in result["per_seed"]]
    require([r["seed"] for r in rows] == list(SEEDS) and result["n_sentences"] == SENTENCES)
    require(all(r["original_pass"] and r["individual_passes"] == 3 for r in rows))
    return dict(result, per_seed=rows, study="P15-50 E+ paired supplement", budget="all", ref_chars=CHARACTERS,
                pairing="historical position", numpy=np.__version__, snapshot_sha256=digest,
                supplement_pass=all(r["supplement_pass"] for r in rows))


def main(args):
    if args != ["measure"]:
        return 2
    try:
        require(all(os.environ.get(k) == "-1" for k in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES")))
        require(all(os.environ.get(k) == "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")))
        home = Path(os.environ.get("FIDETYPE_BCI_DATA") or Path.home() / "bci-data").expanduser()
        root = (home / "derived").resolve(strict=True) / "p15-50"
        print(json.dumps(measure(root), allow_nan=False))
        return 0
    except Exception:
        print("C2 supplement unavailable. Check the registered evidence.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
