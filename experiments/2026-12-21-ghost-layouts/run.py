"""Offline layouts. Private checkpoints, aggregate-only stdout, progress on stderr."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import time
import warnings

for key in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[key] = "1"
os.environ["HIP_VISIBLE_DEVICES"] = os.environ["CUDA_VISIBLE_DEVICES"] = "-1"

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "src")]

import numpy as np
import scipy

import layout_data as data
import layout_model as model
import layout_search as ranks
from layout_search import Invalid, digest, encode, integrity, publish, require

LOCK = "28e703d4104639b1f88072604a475e5dc6ab7e1c112bdfaed788bede85ad38c2"
CODE = ("run.py", "layout_search.py", "layout_data.py", "layout_model.py", "test_layouts.py")
LABEL = "internal benchmark (ErrP, BNCI 013-2015, CC BY-NC-ND 4.0)"
SCREENS = ("errp32", "p30032", "errp64_supplemental")
SOURCES = ("errp", "p300")


def lf(raw):
    return sha256(raw.replace(b"\r\n", b"\n")).hexdigest()


def revision(names):
    def git(*args):
        return subprocess.check_output(["git", "--no-optional-locks", *args], cwd=ROOT,
                                       stderr=subprocess.DEVNULL)
    paths = [(HERE / name).relative_to(ROOT).as_posix() for name in names]
    rev = git("log", "-1", "--format=%H", "--", *paths).decode().strip()
    integrity(re.fullmatch("[0-9a-f]{40}", rev))
    for path in paths:
        integrity(lf(git("show", rev + ":" + path)) == lf((ROOT / path).read_bytes()))
    return rev


def provenance():
    raw = (HERE / "freeze.json").read_bytes()
    integrity(lf(raw) == LOCK)
    plan = json.loads(raw)
    for path, expected in plan["sha256_lf"].items():
        integrity(lf((ROOT / path).read_bytes()) == expected)
    for module in (data, model, ranks):
        integrity(Path(module.__file__).resolve() == HERE / (module.__name__ + ".py"))
    plan_rev, code_rev = revision(("prereg.md", "freeze.json")), revision(CODE)
    info = dict(plan_commit=plan_rev, code_commit=code_rev, freeze_sha256_lf=LOCK,
                inputs_sha256_lf=plan["sha256_lf"], seeds=plan["seeds"],
                code_sha256_lf={name: lf((HERE / name).read_bytes()) for name in CODE},
                python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
                system=platform.system(), machine=platform.machine(), threads=1)
    return plan, info


def workspace(root, name, resume):
    integrity(re.fullmatch("[a-z0-9][a-z0-9_-]{0,62}", name) and not Path(name).is_reserved())
    folder = root / "derived" / HERE.name / name
    resolved = folder.resolve()
    integrity(resolved.is_relative_to(root.resolve()) and not resolved.is_relative_to(ROOT)
              and not resolved.is_relative_to((root / "raw").resolve()))
    integrity(resolved == root.resolve() / "derived" / HERE.name / name)
    if resume:
        integrity((folder / "run.json").is_file())
    else:
        folder.mkdir(parents=True, exist_ok=False)
    integrity(not any(p.is_symlink() for p in folder.iterdir()))
    return folder


def persist(path, value):
    if path.exists():
        integrity(path.read_bytes() == encode(value) + b"\n")
    else:
        publish(path, value)


def count_add(totals, counts):
    for key, value in counts.items():
        totals.setdefault(key, np.zeros((2, 2), dtype=np.int64))
        totals[key] += value


def counts_report(totals):
    return {k: {label: dict(negative=int(row[0]), positive=int(row[1]))
                for label, row in zip(("retained", "dropped"), v, strict=True)}
            for k, v in totals.items()}


def screen(task, files, common):
    sites, seen = None, set()
    counts, draws, scores, recordings = {}, {}, {}, []
    for i, group in enumerate(files):
        runs = data.recordings(group, common, task, i, False)
        sites, totals, traces, fit_y, y, parts = model.assemble(runs, task, i, False, sites, seen)
        count_add(counts, totals)
        recordings.append(traces)
        selected, values = model.screen_person(fit_y, y, parts, task, i)
        for sid, a in values.items():
            scores.setdefault(sid, []).append(a)
            draws.setdefault(sid, []).append(selected[sid])
    return sites, counts_report(counts), recordings, draws, {k: np.stack(v) for k, v in scores.items()}


def controls(sid, m, k, count):
    rng = np.random.default_rng([512, sid, k])
    return [list(ranks.unrank(m, k, i)) for i in rng.choice(count, 99, replace=False)]


def fixed(sites, task):
    definitions = {"midline2": "Fz Cz", "midline4": "Fz Cz Pz Oz", "proxy4": "F7 F8 T7 T8"}
    if not task:
        definitions["central8"] = "Fz FC1 FCz FC2 C1 Cz C2 CPz"
    return dict(all32=list(range(32)), **{
        key: sorted(sites.index(site) for site in names.split()) for key, names in definitions.items()})


def select(folder, task, files, plan, binding, log, sealed):
    sites, counts, recordings, draws, matrices = screen(task, files, plan["sites"])
    panels, baselines, indices, reports = fixed(sites, task), {}, {}, {}
    dev = digest([binding, sites, counts, recordings, draws])
    for sid, scores in matrices.items():
        label, m = SCREENS[sid], scores.shape[-1]
        counts_key = plan["supplemental_errp"]["subsets"] if sid == 2 else plan["subsets_per_task"]
        for k in (2, 4, 8):
            key = f"{label}_{k}"
            log("ranking " + key)
            index = ranks.search(folder / key, scores, k, [dev, sid],
                                 lambda n, total: log(f"{key} {n}/{total}", True), sealed=sealed)
            integrity(index["count"] == counts_key[str(k)])
            indices[sid, k] = index
            panels[key] = index["winner"]
            baselines[key] = controls(sid, m, k, index["count"])
            reports[key] = {field: index[field] for field in ("count", "denominator", "units", "ties",
                                                             "index_digest")}
    for (sid, k), index in indices.items():
        m = matrices[sid].shape[-1]
        key = f"{SCREENS[sid]}_{k}"
        ranks_by_name = {}
        for name, panel in panels.items():
            if len(panel) == k and max(panel) < m:
                entry = ranks.lookup(folder / key, index, panel, m)
                integrity(entry["units"] == ranks.direct(matrices[sid], panel))
                ranks_by_name[name] = entry
        integrity(ranks_by_name[key]["rank"] == 1)
        reports[key]["ranked_panels"] = ranks_by_name
    return dict(status="sealed", sites=sites, counts=counts, recordings=recordings,
                panels=panels, controls=baselines, screens=reports, development=dev)


def checkpoint(path, binding, compute):
    if not path.exists():
        payload = compute()
        publish(path, dict(binding=binding, sha256=digest(payload), payload=payload))
    record = json.loads(path.read_bytes())
    integrity(record["binding"] == binding and record["sha256"] == digest(record["payload"]))
    return record["payload"]


def evaluate(folder, task, files, plan, seal, binding, log):
    sites, panels, baselines = seal["sites"], seal["panels"], seal["controls"]
    seen, counts, results = set(), {}, []
    for i, group in enumerate(files):
        def compute():
            runs = data.recordings(group, plan["sites"], task, i, True)
            _, totals, traces, fy, y, parts = model.assemble(runs, task, i, True, sites, set())
            integrity(traces[:len(seal["recordings"][i])] == seal["recordings"][i])
            outcome = model.final_person(fy, y, parts, task, panels, baselines)
            return dict(counts={k: v.tolist() for k, v in totals.items()}, recordings=traces, outcome=outcome)

        item = checkpoint(folder / f"eval-{task}-{i:02}.json", digest([binding, task, i]), compute)
        for trace in item["recordings"]:
            require(trace not in seen)
            seen.add(trace)
        count_add(counts, item["counts"])
        results.append(item["outcome"])
        log("evaluation checkpoint " + SOURCES[task], True)
    stats = counts_report(counts)
    integrity({k: stats[k] for k in ("fit", "screen")} == seal["counts"])
    named = {name: [sites[j] for j in ix] for name, ix in panels.items()}
    return dict(status="complete", people=len(files), counts=stats, sites=sites, panels=named,
                rankings=seal["screens"], **model.summary(task, results, panels, baselines))


def execute(root, folder, plan, info, log):
    persist(folder / "run.json", info)
    seal_path = folder / "selection.json"
    if (folder / "aggregate.json").exists() or any(folder.glob("eval-*.json")):
        integrity(seal_path.is_file())
    inventories, selections = {}, {}
    for task, name in enumerate(SOURCES):
        log("verify " + name)
        try:
            inventories[task] = data.inventory(root, plan["sources"][name])
            selections[name] = select(folder, task, inventories[task], plan, digest(info), log,
                                      seal_path.exists())
        except (Invalid, ArithmeticError, np.linalg.LinAlgError):
            selections[name] = dict(status="invalid", gate="development")
    # A byte-for-byte comparison on resume also protects the random control lists.
    sealed = dict(binding=digest(info), tasks=selections)
    for files in inventories.values():
        data.unchanged(files)
    integrity(provenance() == (plan, info))
    persist(seal_path, sealed)
    log("selection sealed")
    report = dict(scope=LABEL, provenance=info, selection_sha256=digest(sealed),
                  reference="as recorded", conditions=plan["simulation"])
    for task, name in enumerate(SOURCES):
        selection = selections[name]
        if selection["status"] == "invalid":
            report[name] = selection
            continue
        log("evaluation " + name)
        try:
            report[name] = evaluate(folder, task, inventories[task], plan, selection, digest(sealed), log)
        except (Invalid, ArithmeticError, np.linalg.LinAlgError):
            report[name] = dict(status="invalid", gate="final")
        data.unchanged(inventories[task])
    integrity(provenance() == (plan, info))
    persist(folder / "aggregate.json", report)
    return report


def single_core():
    """Limit only this CLI process, respecting an inherited CPU set."""
    if os.name == "nt":
        import ctypes as ct

        kernel = ct.WinDLL("kernel32")
        handle = ct.c_void_p(-1)
        current, system = ct.c_size_t(), ct.c_size_t()
        integrity(kernel.GetProcessAffinityMask(handle, ct.byref(current), ct.byref(system)))
        low_bit = current.value & -current.value
        integrity(kernel.SetProcessAffinityMask(handle, ct.c_size_t(low_bit)))
    elif hasattr(os, "sched_getaffinity"):
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output", required=True, help="fresh private run name under this study")
    ap.add_argument("--resume", action="store_true", help="verify and continue an existing run")
    ap.add_argument("--progress-every", type=int, default=30, metavar="SECONDS")
    ap.add_argument("--quiet", action="store_true", help="silence stderr progress")
    args = ap.parse_args(argv)
    last = -float("inf")

    def log(message, periodic=False):
        nonlocal last
        now = time.monotonic()
        if not args.quiet and (not periodic or now - last >= args.progress_every):
            print(f"internal benchmark | {message}", file=sys.stderr, flush=True)
            last = now

    try:
        integrity(args.progress_every >= 0)
        single_core()
        plan, info = provenance()
        root = Path(os.environ.get("FIDETYPE_BCI_DATA", Path.home() / "bci-data")).resolve()
        folder = workspace(root, args.output, args.resume)
        with warnings.catch_warnings(), np.errstate(over="raise", invalid="raise", divide="raise"):
            warnings.simplefilter("error")
            report = execute(root, folder, plan, info, log)
        print(encode(report).decode())
        return int(any(report[key]["status"] != "complete" for key in SOURCES))
    except Exception:
        print(json.dumps(dict(scope=LABEL, status="invalid", gate="input, computation or integrity")))
        return 1


if __name__ == "__main__":
    sys.exit(main())
