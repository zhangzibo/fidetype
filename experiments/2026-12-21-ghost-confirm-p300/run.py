"""Masked CPU replay. Write separate private scores and truth, print aggregates only."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import re
import sys

for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[key] = "1"
os.environ["HIP_VISIBLE_DEVICES"] = os.environ["CUDA_VISIBLE_DEVICES"] = "-1"

import numpy as np
import scipy

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PARENT = HERE.with_name("2026-12-19-ghost-p300")
LOCK = "b5ab1a566d9d5f6a8ea7cb44d2cab6d3603a20f5f730df64a0c6307398cc83c7"
ARMS = ("full", "pre-stimulus", "artefact-only")


def check(ok):
    if not ok:
        raise ValueError("study check failed")


def sha(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def provenance():
    lock = HERE / "freeze.json"
    check(sha(lock) == LOCK)
    frozen = json.loads(lock.read_bytes())
    pins = frozen["sha256_lf"]
    check(all(sha(ROOT / name) == digest for name, digest in pins.items()))
    manifest = frozen["data"]["manifest"]
    return ROOT / manifest, dict(freeze_sha256_lf=LOCK, manifest_sha256_lf=pins[manifest],
        sources_sha256_lf={name: sha(HERE / name) for name in ("run.py", "proxy.py")},
        python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
        system=platform.system(), machine=platform.machine(), threads=1)


def modules():
    sys.path[:0] = [str(ROOT / "src"), str(HERE)]
    import proxy
    from fidetype.adapters import bigp3bci, edf
    from fidetype.ghost.detectors import p300
    from fidetype.ghost import contract

    for module in (bigp3bci, edf, p300, contract):
        check(Path(module.__file__).resolve() == (ROOT / "src" / module.__name__.replace(".", "/")).with_suffix(".py"))
    check(Path(proxy.__file__).resolve() == HERE / "proxy.py")
    spec = importlib.util.spec_from_file_location("_confirm_parent_c3", PARENT / "run.py")
    c3 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(c3)
    return proxy, c3, edf, bigp3bci


def inventory(root, entries):
    """Check all original bytes and the numerical roles before fitting anyone."""
    check(len(entries) == 130)
    people, sessions, seen = {}, {}, set()
    for entry in entries:
        rel = Path(entry["name"])
        path = root / rel
        check(not rel.is_absolute() and path.resolve().is_relative_to(root.resolve())
              and path.resolve() not in seen and rel.suffix == ".edf")
        seen.add(path.resolve())
        study, person, session, phase, paradigm, _ = rel.parts[-6:]
        n = int(rel.stem[-2:])
        check(study == "StudyA" and paradigm == "RC" and 1 <= n <= 10
              and phase == ("Train" if n <= 5 else "Test")
              and sessions.setdefault(person, session) == session)
        runs = people.setdefault(person, {})
        check(n not in runs)
        before = stamp(path)
        with path.open("rb") as stream:
            check(hashlib.file_digest(stream, "sha256").hexdigest() == entry["sha256"])
        check(stamp(path) == before)
        runs[n] = (path, before)
    check(len(people) == 13 and all(len(runs) == 10 for runs in people.values()))
    return [[people[p][n] for n in range(1, 11)] for p in sorted(people)]


def stamp(path):
    st = path.stat()
    return st.st_size, st.st_mtime_ns, st.st_ino


def slots(r):
    """Map lit cells to row then column groups, independent of code numbering."""
    on = r.flash_samples
    check(r.grid == (9, 8) and r.n_trials > 0 and r.flash_items.shape == (len(on), 72)
          and np.array_equal(r.flash_trial, np.repeat(np.arange(r.n_trials), 119))
          and np.all(np.diff(on) > 0) and on[0] >= 205 and on[-1] + 205 <= len(r.eeg)
          and np.all((r.trial_target >= 0) & (r.trial_target < 72)))
    cells = np.arange(72)
    masks = np.vstack((cells // 8 == np.arange(9)[:, None], cells % 8 == np.arange(8)[:, None]))
    groups = {mask.tobytes(): i for i, mask in enumerate(masks)}
    g = np.array([groups[mask.tobytes()] for mask in r.flash_items])
    check(np.array_equal(r.flash_is_target, masks[g, r.trial_target[r.flash_trial]]))
    # Stable within group even when successive occurrence orders differ.
    idx = np.argsort(g.reshape(-1, 119), axis=1, kind="stable").reshape(-1, 17, 7).transpose(0, 2, 1)
    idx += 119 * np.arange(r.n_trials)[:, None, None]
    codes = r.flash_codes[idx]
    check(np.all(g[idx] == np.arange(17)) and np.all(codes == codes[:, :1])
          and np.all(np.diff(np.sort(codes[:, 0], axis=1), axis=1) > 0))
    rep = np.empty(len(on), int)
    rep[idx] = np.arange(7)[:, None]
    return idx, rep


def load(block, adapter, c3, seen, montage):
    signal, names, fs = block["signal"], block["labels"], block["sample_rate"]
    check(abs(fs - 256) <= 0.001 and len(set(names)) == len(names) and np.isfinite(signal).all())
    check(all(unit == "uV" for name, unit in zip(names, block["units"], strict=True)
              if name.startswith("EEG_")))
    coords = [tuple(map(int, m.groups())) for name in names if not name.startswith("EEG_")
              and (m := re.fullmatch(r".+_(\d+)_(\d+)", name))]
    check(sorted(coords) == [(i, j) for i in range(1, 10) for j in range(1, 9)])
    for key in ("StimulusBegin", "StimulusType"):
        check(np.isin(signal[:, names.index(key)], (0, 1)).all())
    r = adapter.run_from_signals(signal, names, fs)
    channels = tuple(name.removeprefix("EEG_") for name in r.channel_names)
    check(len(set(c.upper() for c in channels)) == len(channels) == 32
          and (montage is None or channels == montage))
    digest = hashlib.sha256(r.eeg.tobytes()).digest()
    check(digest not in seen)
    seen.add(digest)
    idx, rep = slots(r)
    # The adapter rounds integer-valued EDF control channels after decoding.
    # Validate the entire phase, not just the adapter's modal target.
    phase = np.round(signal[:, names.index("PhaseInSequence")]) == 2
    starts, ends = np.flatnonzero(np.diff(np.r_[False, phase, False])).reshape(-1, 2).T
    target = np.rint(signal[:, names.index("CurrentTarget")])
    for a, b, t in zip(starts, ends, r.trial_target, strict=True):
        check(np.isin(target[a:b], (0, t + 1)).all())
    eeg = r.eeg.T.astype(np.float64)
    def features(offset, window):
        epochs = np.stack([eeg[:, s + offset:s + offset + 205] for s in r.flash_samples])
        x = c3.bin_features(epochs, fs, window, 16)
        check(np.isfinite(x).all())
        return x
    return dict(channels=channels, rate=fs, trial=r.flash_trial, code=r.flash_codes, rep=rep,
                idx=idx, onset=r.flash_samples[idx], target=r.trial_target, y=r.flash_is_target,
                post=features(0, c3.WIN_POST), pre=features(-205, c3.WIN_PRE))


def predict(runs, arm, c3):
    fit, cal, test = runs[:4], runs[4], runs[5:]
    key = "pre" if arm == "pre-stimulus" else "post"
    channels = runs[0]["channels"]
    selected = c3.SETS["artefact-only"] if arm == "artefact-only" else channels
    upper = [c.upper() for c in channels]
    indices = [upper.index(name.upper()) for name in selected]
    cols = np.concatenate([np.arange(i * 16, (i + 1) * 16) for i in indices])
    det = c3.P300Detector(selected, runs[0]["rate"], c3.WIN_PRE if key == "pre" else c3.WIN_POST)
    det.fit_lda(c3.cat(fit, key)[:, cols], c3.cat(fit, "y"))
    det.calibrate(cal[key][:, cols], cal["y"])
    check(all(np.isfinite(a).all() for a in (det.mu, det.sd, det.w, det.b, det.platt, det.abstain_conf)))
    y = c3.cat(test, "y")
    score = det.score_features(c3.cat(test, key)[:, cols])
    p = det.proba_from_score(score)
    ab = det.abstains(p)
    check(score.shape == p.shape == ab.shape == y.shape == (4284,) and ab.dtype == bool
          and np.isfinite(score).all() and np.all((p >= 0) & (p <= 1)))
    metrics = [c3.auc(score, y)]
    if arm == "full":
        metrics.extend([c3.ece(p, y), ab.mean(), *c3.avg_k_auc(test, score)])
    offset = np.cumsum([0] + [len(r["y"]) for r in test[:-1]])
    idx = np.concatenate([r["idx"] + start for r, start in zip(test, offset, strict=True)])
    return metrics, dict(score=score[idx], probability=p[idx], abstain=ab[idx])


def extract(files, c3, edf, adapter):
    seen, montage, people = set(), None, []
    metrics = {arm: [] for arm in ARMS}
    controls = {arm: [] for arm in ARMS[1:]}
    for person, paths in enumerate(files):
        runs = []
        for path, original in paths:
            check(stamp(path) == original)
            run = load(edf.read_edf(path), adapter, c3, seen, montage)
            check(stamp(path) == original)
            montage = run["channels"]
            runs.append(run)
        check(len(runs) == 10 and all(sum(len(r["target"]) for r in part) == 36
                                      for part in (runs[:5], runs[5:])))
        te = runs[5:]
        sizes = [len(r["target"]) for r in te]
        row = dict(person=np.full(36, person), run=np.repeat(np.arange(6, 11), sizes),
                   trial=np.concatenate([np.arange(n) for n in sizes]), onset=c3.cat(te, "onset"),
                   rate=np.repeat([r["rate"] for r in te], sizes), target=c3.cat(te, "target"))
        for arm in ARMS:
            values, scores = predict(runs, arm, c3)
            metrics[arm].append(values)
            if arm == "full":
                row.update(scores)
            else:
                controls[arm].append(scores)
        people.append(row)
    check(len(people) == 13 and len(seen) == 130)
    policy = {key: c3.cat(people, key) for key in people[0] if key != "target"}
    pairs = {arm: (c3.cat(rows, "probability"), c3.cat(rows, "abstain")) for arm, rows in controls.items()}
    return policy, c3.cat(people, "target"), pairs, metrics


def reproduce(metrics, reference):
    report = {}
    for arm in ARMS:
        old = reference[arm]
        expected = {"auc": old["auc"]["mean"]}
        if arm == "full":
            expected.update({name: old[name]["mean"] for name in ("ece", "abstain_rate")})
            expected.update({k: old["avg_k_auc"][k]["mean"] for k in (f"k{i}" for i in range(1, 8))})
        arr = np.asarray(metrics[arm])
        check(arr.shape == (13, len(expected)) and np.isfinite(arr).all()
              and np.allclose(arr.mean(0), list(expected.values()), rtol=0, atol=1e-8))
        report[arm] = dict(zip(expected, arr.mean(0).tolist(), strict=True))
    return report


def workspace(data, name):
    check(re.fullmatch(r"[a-z0-9][a-z0-9-]{0,47}", name))
    base = data.resolve() / "derived" / HERE.name
    folder = base / name
    check(folder.resolve() == folder and not folder.is_relative_to(ROOT))
    folder.mkdir(mode=0o700, parents=True, exist_ok=False)
    return folder


def save(folder, policy, target, report):
    """Cache layout (trial, occurrence, group). Axis 0 = rows, 1 = columns."""
    message = json.dumps(report, allow_nan=False, sort_keys=True, indent=2)
    binding = hashlib.sha256(json.dumps(report["provenance"], sort_keys=True).encode()).digest()
    keys = {name: policy[name] for name in ("person", "run", "trial")}
    arrays = dict(policy=dict(**policy, occurrence=np.arange(1, 8), axis=np.repeat([0, 1], [9, 8]),
                              group=np.r_[0:9, 0:8]), truth=dict(**keys, target=target))
    cache = {}
    for name, fields in arrays.items():
        path = folder / (name + ".npz")
        with path.open("xb") as stream:
            np.savez(stream, binding=np.frombuffer(binding, np.uint8), **fields)
        cache[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    # Private integrity record. Publish only the separate aggregate.
    with (folder / "cache.json").open("x", encoding="utf8") as stream:
        json.dump(dict(binding=binding.hex(), sha256=cache), stream)
    with (folder / "aggregate.json").open("x", encoding="utf8") as stream:
        stream.write(message + "\n")
    return message


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, help="new run name under the private derived folder")
    args = parser.parse_args(argv)
    gate = "frozen sources"
    try:
        manifest, info = provenance()
        proxy, c3, edf, adapter = modules()
        data = Path(os.environ.get("FIDETYPE_BCI_DATA", Path.home() / "bci-data"))
        gate = "new private directory"
        folder = workspace(data, args.output)
        gate = "manifest and split"
        files = inventory(data / "raw" / "bigp3bci", json.loads(manifest.read_bytes())["files"])
        gate = "recordings, alignment and model fits"
        policy, target, controls, metrics = extract(files, c3, edf, adapter)
        gate = "parent reproduction"
        reference = json.loads((PARENT / "results/aggregate.json").read_bytes())["within_subject"]
        reproduced = reproduce(metrics, reference)
        gate = "proxy and controls"
        report = proxy.analyse(policy, target, controls)
        gate = "final integrity"
        check(provenance()[1] == info and all(stamp(p) == s for runs in files for p, s in runs))
        report.update(provenance=info, reproduced=reproduced, edf_files=130,
                      scope="Offline copy-spelling selection agreement only. No consent labels.")
        gate = "private output"
        print(save(folder, policy, target, report))
        return 0
    except Exception:
        print(json.dumps(dict(verdict="invalid", gate=gate)))
        return 2


if __name__ == "__main__":
    sys.exit(main())
