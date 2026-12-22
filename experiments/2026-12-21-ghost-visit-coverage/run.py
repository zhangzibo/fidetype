"""Private cross-visit replay. Invoke only after protocol and code review and commit."""

import argparse
from fractions import Fraction
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import platform
import re
import sys
import warnings
import zipfile

import numpy as np
import scipy
from scipy.io import loadmat

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
LOCK = "75feacf7f44dae7da5ae1078965e031d78099bc99b7fde8e1d8116dc8d16413a"
DRY = HERE.with_name("2026-12-21-ghost-dry-wet")
COMPANION = HERE.with_name("2026-12-21-ghost-conformal")
ROLES = ("fit", "map", "conformal", "visit1_tail", "visit2")
STRATA = ("all", "absence", "presence")


def require(ok):
    if not ok:
        raise ValueError("visit gate failed")


def helper(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


sys.path.insert(0, str(ROOT / "src"))
try:
    from fidetype.ghost.contract import Epoch
    from fidetype.ghost.detectors.p300 import P300Detector
    from fidetype.ghost.detectors.workload import EPOC_CHANNELS, WorkloadDetector

    cr = helper("_visit_conformal", COMPANION / "conformal_replay.py")
    dry = helper("_visit_dry", DRY / "run.py")
finally:
    del sys.path[0]


def sha(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def provenance():
    lock = HERE / "freeze.json"
    require(sha(lock) == LOCK)
    spec = json.loads(lock.read_bytes())
    pins = spec["sha256_lf"]
    for name, expected in pins.items():
        require(sha(ROOT / name) == expected)
    for name, expected in json.loads((COMPANION / "freeze.json").read_bytes())["sha256_lf"].items():
        require(sha(ROOT / name) == expected)
    dry.pins()
    for cls in (P300Detector, WorkloadDetector, cr.SplitConformal):
        path = Path(sys.modules[cls.__module__].__file__).resolve()
        require(path == ROOT / "src" / (cls.__module__.replace(".", "/") + ".py"))
    require(all(os.environ.get(k) == "-1" for k in ("CUDA_VISIBLE_DEVICES", "HIP_VISIBLE_DEVICES")))
    require(all(os.environ.get(k) == "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")))
    info = dict(freeze_sha256_lf=LOCK, inputs_sha256_lf=pins, threads=1,
                software_sha256_lf={k: sha(HERE / k) for k in ("run.py", "test_visit.py")},
                python=platform.python_version(), scipy=scipy.__version__, numpy=np.__version__,
                system=platform.system(), machine=platform.machine())
    return spec, info


def combine(parts):
    x, y = zip(*parts, strict=True)
    return np.concatenate(x), np.concatenate(y)


def flash_roles(pair):
    """Visit is the session directory. Run order comes from the verified inventory."""
    visits = {}
    for setup in dry.SETUPS:
        runs = pair[setup]
        require(len(runs) == 5)
        session, = {s.path.parents[2].name for s in runs}
        suffix = [int(s.path.stem[-2:]) for s in runs]
        require(session not in visits and suffix == sorted(set(suffix)))
        visits[session] = runs
    a, b = visits["SE001"], visits["SE002"]
    require(len({s.path for s in a + b}) == 10)
    for group in (a[:2], a[2:3], a[3:4], a[4:], b):
        def extract(src):
            r = dry.load_epochs(src)
            require(r.eeg.shape == (len(r.y), 8, 205) and r.onset.shape == r.y.shape
                    and r.onset[0] >= 0 and (np.diff(r.onset) > 0).all())
            return r.eeg, r.y
        yield combine(extract(s) for s in group)


def p300(root, spec):
    pairs = dry.verify_inputs(root / "raw/g5-dry-wet")
    require(len(pairs) == 8)
    for pair in pairs:
        yield P300Detector(dry.SITES, fs=256), tuple(flash_roles(pair))


def read_set(blob):
    fields = loadmat(io.BytesIO(blob), variable_names=["data", "srate", "chanlocs"], simplify_cells=True)
    x = fields["data"]
    names = [c["labels"].strip().upper() for c in fields["chanlocs"]]
    require(fields["srate"] == 250 and x.ndim == 3 and x.shape[:2] == (len(names), 500)
            and x.shape[2] >= 60 and x.dtype.kind in "fiu" and np.isfinite(x).all()
            and len(set(names)) == len(names) and all(names))
    picked = x[[names.index(s.upper()) for s in EPOC_CHANNELS]]
    return np.ascontiguousarray(picked.transpose(2, 0, 1), dtype=np.float64)


def matb_roles(blob, person, pin):
    require(len(blob) == pin["bytes"] and hashlib.md5(blob).hexdigest() == pin["md5"])
    parts = [[] for _ in ROLES]
    with zipfile.ZipFile(io.BytesIO(blob)) as archive:
        names = archive.namelist()
        for visit in (1, 2):
            for label, task in enumerate(("easy", "diff")):
                key = (f"P{person:02}/S{visit}/eeg/"
                       f"alldata_sbj{person:02}_sess{visit}_MATB{task}.set")
                require(names.count(key) == 1)
                x = read_set(archive.read(key))
                n = len(x)
                if visit == 1:
                    chunks = np.split(x, [n // 2, 7*n // 10, 17*n // 20])
                    groups = parts[:4]
                else:
                    chunks, groups = [x], parts[4:]
                for group, segment in zip(groups, chunks, strict=True):
                    group.append((segment, np.full(len(segment), label, int)))
    return tuple(combine(group) for group in parts)


def workload(root, spec):
    base = root / "raw/g6-matb-5055046"
    require(len(spec["archives"]) == 15)
    for i, pin in enumerate(spec["archives"], 1):
        path = base / f"P{i:02}.zip"
        require(path.resolve(strict=True) == path and path.stat().st_size == pin["bytes"])
        roles = matb_roles(path.read_bytes(), i, pin)
        yield WorkloadDetector(EPOC_CHANNELS, fs=250, window=(0, 2)), roles


def score(det, roles):
    """Fit once. Use the native per-window veto on all three remaining roles."""
    require(len(roles) == 5)
    for x, y in roles:
        require(x.shape == (len(y), len(det.channels), round(det.fs * det.window[1]))
                and np.isfinite(x).all() and y.shape == (len(x),)
                and np.array_equal(np.unique(y), [0, 1]))
    det.fit(*roles[0], *roles[1])
    outputs = []
    for x, _ in roles[2:]:
        # Local times express the epoch duration only. No acquisition timestamps are inferred.
        values = [det.predict(Epoch(row, det.fs, det.channels, 0., row.shape[1] / det.fs)) for row in x]
        p, veto = map(np.asarray, zip(*values, strict=True))
        require(p.dtype == np.float64 and veto.dtype == bool and ((0 <= p) & (p <= 1)).all())
        outputs.append((p, veto))
    return outputs


def prediction_sets(cal, truth, p):
    sets = cr.predict(cal, truth, p)
    scores = np.where(truth == 1, 1. - cal, 1. - (1. - cal))
    k = (9 * (len(cal) + 1) + 9) // 10
    q = np.inf if k > len(cal) else sorted(scores)[k-1]
    expected = 1. - np.column_stack((1. - p, p)) <= q + 1e-12
    require(np.array_equal(sets, expected))
    control = cr.predict(np.full_like(cal, .5), truth, np.full_like(p, .5))
    require(control.all())
    absence = np.zeros_like(sets)
    absence[:, 0] = True
    argmax = np.column_stack((p <= .5, p > .5))
    return {"conformal": (sets, True), "argmax": (argmax, False), "argmax_veto": (argmax, True),
            "absence": (absence, False), "constant_half": (control, True)}


def person_counts(det, roles):
    (cal, _), (early, veto1), (late, veto2) = score(det, roles)
    p = np.r_[early, late]
    sets = prediction_sets(cal, roles[2][1], p)
    events = cr.Events(np.zeros(len(p), int), np.r_[roles[3][1], roles[4][1]], p, np.r_[veto1, veto2])
    visits = np.split(np.arange(len(p)), [len(early)])
    return {key: np.stack([cr.counts(events, ix, included[ix], veto)[0] for ix in visits])
            for key, (included, veto) in sets.items()}


def report(rows, totals):
    draws = cr.bootstrap(np.arange(len(rows))[:, None])
    tables = {}
    for arm in rows[0]:
        counts = np.stack([person[arm] for person in rows])
        tables[arm] = {}
        for j, label in enumerate(STRATA):
            a, b = counts[:, 0, j], counts[:, 1, j]
            before, after = cr.rates(a), cr.rates(b)
            diff = {k: cr.estimate(after[k] - before[k], draws) for k in before}
            tables[arm][label] = dict(visit1_tail=cr.summary(a, draws), visit2=cr.summary(b, draws),
                                      visit2_minus_visit1=diff)
    coverage = sum(Fraction(int(r["conformal"][1, 0, 1]), int(r["conformal"][1, 0, 0]))
                   for r in rows) / len(rows)
    verdict = "observed target met" if coverage >= Fraction(9, 10) else "below target"
    return dict(status="complete", verdict=verdict, people=len(rows), tables=tables,
                roles={k: dict(negative=int(a), positive=int(b))
                       for k, (a, b) in zip(ROLES, totals, strict=True)})


def analyse(cohort, expected):
    rows = []
    totals = np.zeros((len(ROLES), 2), np.int64)
    for det, roles in cohort:
        rows.append(person_counts(det, roles))
        for i, (_, y) in enumerate(roles):
            totals[i] += np.bincount(y, minlength=2)
    require(len(rows) == expected)
    return report(rows, totals)


def execute(root, name):
    spec, info = provenance()
    require(re.fullmatch("[a-z0-9][a-z0-9-]{0,47}", name) and not Path(name).is_reserved())
    out = root / "derived" / HERE.name / name
    require(out.resolve() == out and not out.is_relative_to(ROOT))
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    results = {}
    for key, loader, size in (("p300", p300, 8), ("workload", workload, 15)):
        try:
            with warnings.catch_warnings(), np.errstate(over="raise", invalid="raise", divide="raise"):
                warnings.simplefilter("error")
                results[key] = analyse(loader(root, spec), size)
        except Exception:
            results[key] = dict(status="incomplete")
    require(provenance() == (spec, info))
    payload = dict(private=True, provenance=info, results=results)
    data = json.dumps(payload, allow_nan=False, sort_keys=True, indent=2)
    with (out / "aggregate.json").open("x", encoding="utf8") as stream:
        stream.write(data + "\n")
    return {k: v["status"] for k, v in results.items()}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    try:
        root = Path(os.environ.get("FIDETYPE_BCI_DATA", Path.home() / "bci-data")).resolve()
        status = execute(root, args.output)
        print(json.dumps(status))
        return int("incomplete" in status.values())
    except Exception:
        print("Visit replay failed an integrity or output check.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
