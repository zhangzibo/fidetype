"""Run the frozen, private ATTLAPSE baseline transfer analysis on one CPU."""
import argparse
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import platform
import re
import sys

for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[key] = "1"
os.environ["HIP_VISIBLE_DEVICES"] = os.environ["CUDA_VISIBLE_DEVICES"] = "-1"

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PARENT = HERE.with_name("2026-12-21-ghost-attention-lapse")
LOCK = "17c8b40074a3d4ba51b01be646a9fda26b242502d93811ded5c5afb810868faa"
sys.path[:0] = [str(HERE), str(ROOT / "src")]

import numpy as np
import scipy

import personal_transfer as study
from fidetype.ghost.detectors import attention, errp
from personal_transfer import require


def sha(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def verify():
    lock = HERE / "freeze.json"
    require(sha(lock) == LOCK)
    pins = json.loads(lock.read_bytes())
    require(all(sha(ROOT / file) == h for file, h in pins["sha256_lf"].items()))
    for mod, path in ((study, HERE / "personal_transfer.py"),
                      (attention, ROOT / "src/fidetype/ghost/detectors/attention.py"),
                      (errp, ROOT / "src/fidetype/ghost/detectors/errp.py")):
        require(Path(mod.__file__).resolve() == path)
    return dict(freeze_sha256_lf=LOCK, python=platform.python_version(), numpy=np.__version__,
                scipy=scipy.__version__, threads=1,
                sources_sha256_lf={k: sha(HERE / k) for k in ("personal_transfer.py", "run.py")})


def parent_module(name):
    spec = importlib.util.spec_from_file_location("_transfer_parent_" + name, PARENT / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def completed(base):
    expected = {f"part-{i:02d}.npz" for i in range(56)}
    found = []
    for d in base.iterdir() if base.exists() else ():
        if d.is_dir():
            parts = {p.name for p in d.glob("part-*.npz")}
            if len(parts) >= 56:
                require(parts == expected and d.resolve() == d)
                found.append(d)
    require(len(found) <= 1)
    return found[0] if found else None


def read_part(folder, i, signature):
    path = folder / f"part-{i:02d}.npz"
    require(path.resolve() == path and path.stat().st_nlink == 1)
    raw = path.read_bytes()
    with np.load(io.BytesIO(raw), allow_pickle=False) as z:
        require(len(z.files) == len(set(z.files)) and z["index"].shape == ()
                and z["index"].dtype.kind in "iu" and int(z["index"]) == i
                and z["signature"].shape == () and str(z["signature"]) == signature)
        row = json.loads(str(z["counts"])), z["segments"], z["y"], z["x"]
    return row, hashlib.sha256(raw).hexdigest()


def load(root):
    parent = parent_module("run")
    recordings = parent_module("recordings")
    scoring = parent_module("scoring")
    pin = json.loads((PARENT / "freeze.json").read_bytes())["data"]
    ref = json.loads((PARENT / "results/aggregate.json").read_bytes())
    prov = ref["provenance"]
    require(parent.code_hashes() == prov["sources_sha256_lf"]
            and pin["manifest_sha256"] == prov["manifest_sha256"]
            and recordings.CHANNELS == attention.CHANNELS)
    signature = hashlib.sha256(json.dumps(prov, sort_keys=True).encode()).hexdigest()
    raw = root / "raw/attlapse/extracted/BIDS"
    paths = parent.verify_inputs(raw, pin)
    events = sorted((p for p in paths if p.name.endswith("_events.tsv")), key=lambda p: p.name)
    names = np.array([p.name.split("_")[0] for p in events])
    require(len(events) == 56 and len(paths) == 224 and np.array_equal(names, np.unique(names)))
    require({p.with_name(p.name.removesuffix("_events.tsv") + suffix) for p in events
             for suffix in pin["suffixes"]} == set(paths))
    require(all(p.resolve() == p for p in paths))
    strata, folds = scoring._folds(names)
    base = root / "derived" / PARENT.name
    folder = completed(base)
    rows, hashes = [], []
    for i, event in enumerate(events):
        if folder is None:
            row = parent.extract(event, recordings.recording, attention.features)
        else:
            row, digest = read_part(folder, i, signature)
            hashes.append(digest)
        counts, seg, y, x = row
        require(len(y) + sum(counts[key] for key in parent.REASONS) == counts["complete"])
        rows.append(row)
    require(all(parent.stamp(p) == stamp for p, stamp in paths.items()))
    require(ref["data_gate"]["pass"] and parent.data_report(rows) == ref["data_gate"])

    def recheck():
        require(parent.verify_inputs(raw, pin) == paths and completed(base) == folder)
        for i, expected in enumerate(hashes):
            require(read_part(folder, i, signature)[1] == expected)

    inputs = dict(manifest_sha256=pin["manifest_sha256"], signature=signature,
                  checkpoint_sha256=hashes, mode="parent" if hashes else "fresh")
    return [r[1:] for r in rows], strata, folds, inputs, recheck


def save(folder, name, data):
    message = json.dumps(data, allow_nan=False, indent=2)
    with (folder / name).open("x", encoding="utf8") as stream:
        stream.write(message + "\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, help="new private run name")
    name = parser.parse_args(argv).output
    stage = "registration"
    try:
        info = verify()
        stage = "workspace"
        require(re.fullmatch("[a-z0-9][a-z0-9-]{0,48}", name))
        root = Path(os.environ.get("FIDETYPE_BCI_DATA", Path.home() / "bci-data")).resolve(strict=True)
        folder = root / "derived" / HERE.name / name
        require(folder.resolve() == folder and not folder.is_relative_to(ROOT))
        folder.mkdir(mode=0o700, parents=True, exist_ok=False)
        stage = "input verification"
        print("Verifying parent inputs", file=sys.stderr, flush=True)
        rows, strata, folds, receipt, recheck = load(root)
        save(folder, "receipt.json", dict(provenance=info, inputs=receipt))
        stage = "scoring"
        try:
            with np.errstate(over="raise", invalid="raise", divide="raise"):
                result = study.analyse(rows, strata, folds)
        except study.InsufficientCoverage:
            result = dict(status="insufficient_coverage")
        stage = "final verification"
        print("Rechecking inputs", file=sys.stderr, flush=True)
        recheck()
        require(info == verify())
        stage = "private output"
        save(folder, "aggregate.json", dict(provenance=info, result=result))
        print(result["status"])
        return 0 if result["status"] == "scored" else 1
    except (Exception, SystemExit):
        print("Invalid replay at " + stage, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
