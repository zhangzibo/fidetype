"""Offline Study N comparison. Importing this file does no I/O.

verify_inputs(root) returns pairs in roster order. For example,
load_epochs(pair["Wet"][3]) loads only the fourth Wet calibration run.
Run the CLI only after both review and commit gates in prereg.md.
"""
import hashlib
import json
import os
from pathlib import Path
import platform
import re
from typing import NamedTuple

import numpy as np

FREEZE = "f7e2d801255caf880f3cfbe405362c5d99b9f8b0512ecab76ec4ffa874011b45"
SETUPS = ("Dry", "Wet")
SITES = ("Fz", "Cz", "P3", "Pz", "P4", "PO7", "PO8", "Oz")
MARKERS = ("PhaseInSequence", "StimulusBegin", "StimulusType")
LENGTH = 205


class Invalid(ValueError):
    """Only constant gate names may reach the aggregate report."""


def require(ok, gate):
    if not ok:
        raise Invalid(gate)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def repo_digest(path):
    return digest(path.read_bytes().replace(b"\r\n", b"\n"))


def pins():
    directory = Path(__file__).resolve().parent
    data = (directory / "freeze.json").read_bytes().replace(b"\r\n", b"\n")
    require(digest(data) == FREEZE, "freeze")
    spec = json.loads(data)
    for path, expected in spec["repo_sha256_crlf_to_lf"].items():
        require(repo_digest(directory.parents[1] / path) == expected, "repository")
    require(tuple(spec["selected_sites"]) == SITES and tuple(spec["markers"]) == MARKERS
            and spec["fit_positions"] == [1, 2, 3] and spec["held_out_positions"] == [4, 5]
            and spec["hz"] == 256 and spec["pairs"] == 8
            and (spec["shift_seed"], spec["paired_seed"]) == (5221, 5222), "design")
    return spec


class Source(NamedTuple):
    root: Path
    path: Path
    sha256: str
    sites: tuple[str, ...]


def _read(source):
    path = source.path.resolve(strict=True)
    require(path == source.path and source.root in path.parents, "path")
    data = path.read_bytes()
    require(digest(data) == source.sha256, "file digest")
    return data


def verify_inputs(root):
    """Check all pins and raw hashes before returning any run handles."""
    return _inventory(Path(root).resolve(strict=True), pins())


def _inventory(root, spec):
    path = root / "SHA256SUMS.txt"
    require(path.resolve(strict=True) == path, "manifest path")
    data = path.read_bytes()
    require(len(data) == spec["manifest_bytes"] and digest(data) == spec["manifest_sha256"],
            "manifest")
    records, seen, groups = {}, set(), {}
    for line in data.decode("ascii").splitlines():
        h, name = line.split(maxsplit=1)
        if not name.startswith("bigP3BCI-data/StudyN/") or "/Train/" not in name:
            continue
        match = re.fullmatch(spec["edf_fullmatch"], name)
        require(match and name not in records and re.fullmatch("[0-9a-f]{64}", h)
                and h not in seen, "inventory entry")
        records[name] = h
        seen.add(h)
        key, visit, setup = match.groups()
        k = int(name[-6:-4])
        group = groups.setdefault(key, {}).setdefault(setup, {})
        require(k not in group, "run number")
        group[k] = (visit, name)

    canonical = "".join(f"{records[p]}  {p}\n" for p in sorted(records)).encode("ascii")
    require(len(records) == spec["edf_count"] and len(groups) == spec["pairs"]
            and digest(canonical) == spec["inventory_sha256"], "inventory")
    found = set()
    for base, dirs, names in root.walk(on_error=_walk_error):
        require(all((base / d).resolve(strict=True) == base / d for d in dirs), "path")
        found.update((base / p).relative_to(root).as_posix()
                     for p in names if p.lower().endswith(".edf"))
    require(found == set(records), "file set")
    pairs, paths = [], set()
    total = early = 0
    for key in sorted(groups):
        group = groups[key]
        require(set(group) == set(SETUPS), "setups")
        visits, pair = set(), {}
        for setup in SETUPS:
            runs = group[setup]
            sessions = {v for v, _ in runs.values()}
            require(len(runs) == 5 and len(sessions) == 1, "session runs")
            visits.update(sessions)
            early += int(setup == "Dry" and "SE001" in sessions)
            sources = []
            for k in sorted(runs):
                _, name = runs[k]
                src = Source(root, root / name, records[name], tuple(spec["eeg_sites"]))
                require(src.path not in paths, "duplicate")
                paths.add(src.path)
                total += len(_read(src))
                sources.append(src)
            pair[setup] = tuple(sources)
        require(visits == {"SE001", "SE002"}, "visits")
        pairs.append(pair)
    require(early == spec["dry_in_se001"] and total == spec["edf_bytes"], "cohort")
    return tuple(pairs)


def _walk_error(error):
    raise Invalid("inventory access") from None


class Epochs(NamedTuple):
    eeg: np.ndarray     # float64 microvolts, flash x site (SITES) x 205
    y: np.ndarray       # target membership
    onset: np.ndarray   # zero-based sample in this file
    rail: np.ndarray    # any selected site touches a digital rail


def load_epochs(source):
    """Recheck this run's bytes and return every complete aligned flash or fail."""
    try:
        return _decode(_read(source), source.sites)
    except Invalid:
        raise
    except (ValueError, OSError, OverflowError, FloatingPointError):
        raise Invalid("EDF") from None


def _decode(data, sites):
    require(len(data) >= 256 and data[:8].strip() == b"0"
            and data[192:236].strip() == b"EDF+C", "format")
    header, records = int(data[184:192]), int(data[236:244])
    seconds, n = float(data[244:252]), int(data[252:256])
    require(records > 0 and n > 0 and header == 256 * (n + 1) < len(data), "length")

    def field(start, width, i):
        pos = 256 + start * n + width * i
        return data[pos:pos + width].strip()

    labels = [field(0, 16, i) for i in range(n)]
    eeg = [x for x in labels if x.startswith(b"EEG_")]
    require(len(eeg) == len(sites) and set(eeg) == {b"EEG_" + s.encode() for s in sites},
            "montage")
    counts = [int(field(216, 8, i)) for i in range(n)]
    require(min(counts) > 0 and header + 2 * records * sum(counts) == len(data), "length")
    raw = np.frombuffer(data, dtype="<i2", offset=header).reshape(records, sum(counts))
    offsets = np.cumsum([0, *counts])
    for i, label in enumerate(labels):
        if label in eeg:
            require(field(96, 8, i) == b"uV" and counts[i] == seconds * 256, "EEG units or rate")

    def channel(label):
        require(labels.count(label) == 1, "channel")
        i = labels.index(label)
        require(counts[i] == seconds * 256, "alignment")
        lo, hi = (int(field(j, 8, i)) for j in (120, 128))
        a, b = (float(field(j, 8, i)) for j in (104, 112))
        require(-32768 <= lo < hi <= 32767 and np.isfinite([a, b]).all() and a < b, "scale")
        codes = raw[:, offsets[i]:offsets[i + 1]].reshape(-1)
        require(codes.min() >= lo and codes.max() <= hi, "digital range")
        values = (codes.astype(np.float64) - lo) * ((b - a) / (hi - lo)) + a
        require(np.isfinite(values).all(), "finite")
        return values, (codes == lo) | (codes == hi)

    def marker(name, maximum):
        values, _ = channel(name.encode())
        rounded = np.rint(values)
        require(np.all(np.abs(values - rounded) <= 1e-6) and rounded.min() >= 0
                and rounded.max() <= maximum, "marker")
        return rounded.astype(np.int8)

    phase, begin, target = (marker(k, v) for k, v in zip(MARKERS, (3, 1, 1)))
    onset = np.flatnonzero(np.diff(begin, prepend=0) == 1)
    require(len(onset) and (phase[onset] == 2).all() and onset[-1] + LENGTH <= len(phase),
            "flash window")
    y = target[onset]
    require(0 < y.sum() < len(y), "classes")
    ix = onset[:, None] + np.arange(LENGTH)
    x = np.empty((len(y), len(SITES), LENGTH))
    rail = np.zeros(len(y), bool)
    for j, site in enumerate(SITES):
        values, clipped = channel(b"EEG_" + site.encode())
        x[:, j] = values[ix]
        rail |= clipped[ix].any(axis=1)
    return Epochs(x, y, onset, rail)


def quality(run):
    span = np.ptp(run.eeg, axis=2)
    peak = span.max(axis=1)
    large, flat = peak >= 100, span.min(axis=1) <= 0.5
    return dict(flagged=(large | flat | run.rail).mean(), large=large.mean(), flat=flat.mean(),
                rail=run.rail.mean(), median_peak_to_peak_uv=np.median(peak))


def features(x):
    bins = np.arange(17) * LENGTH // 16
    means = np.add.reduceat(x, bins[:-1], axis=2) / np.diff(bins)
    return means - means.mean(axis=2, keepdims=True)


def matched(y_dry, y_wet):
    """Sorted midpoint sample for a single paired training position."""
    picks = [[], []]
    for c in (0, 1):
        indices = [np.flatnonzero(y == c) for y in (y_dry, y_wet)]
        m = min(map(len, indices))
        require(m > 0, "fit classes")
        for result, ix in zip(picks, indices):
            result.append(ix[(2 * np.arange(m) + 1) * len(ix) // (2 * m)])
    return tuple(np.sort(np.concatenate(p)) for p in picks)


def fit(x, y):
    require(len(y) > 2 and 0 < y.sum() < len(y), "fit")
    means = np.stack([x[y == c].mean(axis=0) for c in (0, 1)])
    residual = x - means[y]
    weights = np.zeros_like(means[0])
    for j, r in enumerate(residual.transpose(1, 0, 2)):
        s = r.T @ r / (len(y) - 2)
        delta = means[1, j] - means[0, j]
        if s.trace() and delta.any():
            v = 0.9 * s + 0.1 * s.trace() * np.eye(16) / 16
            weights[j] = np.linalg.solve(v, delta)
    require(np.isfinite(weights).all(), "fit")
    return means.mean(axis=0), weights


def score(model, x):
    center, weights = model
    units = np.rint(100000 * ((x - center) * weights).sum(axis=2))
    require(np.isfinite(units).all() and np.abs(units).max() < 2**60, "score range")
    return units.astype(np.int64).sum(axis=1)


def rotation_aucs(y, scores):
    """AUC for every forward label rotation, starting at zero, using midranks."""
    n, m = len(y), int(y.sum())
    require(0 < m < n and n == len(scores) and 2 * n * n < 2**53, "rank range")
    ordered = np.sort(scores)
    ranks2 = (np.searchsorted(ordered, scores, side="left")
              + np.searchsorted(ordered, scores, side="right") + 1).astype(float)
    sums = np.correlate(np.r_[ranks2, ranks2[:-1]], y.astype(float), "valid")
    return (sums - m * (m + 1)) / (2 * m * (n - m))


def _tally(counts, role, y):
    cell = counts.setdefault(role, dict(files=0, flashes=0, targets=0, others=0))
    cell["files"] += 1
    cell["flashes"] += len(y)
    cell["targets"] += int(y.sum())
    cell["others"] += len(y) - int(y.sum())


def _models(pair, counts):
    training = {s: [] for s in SETUPS}
    for i in range(3):
        runs = [load_epochs(pair[s][i]) for s in SETUPS]
        indices = matched(runs[0].y, runs[1].y)
        for setup, run, ix in zip(SETUPS, runs, indices):
            _tally(counts[setup], "fit_before", run.y)
            _tally(counts[setup], "fit_after", run.y[ix])
            training[setup].append((features(run.eeg[ix]), run.y[ix]))
    models = {}
    for setup, rows in training.items():
        x, y = zip(*rows)
        models[setup] = fit(np.concatenate(x), np.concatenate(y))
    return models


def paired(values, scale):
    """People x setups x runs. Never weight by the number of flashes."""
    people = np.mean(values, axis=2)
    draws = np.random.default_rng(5222).integers(0, 8, size=(10000, 8))
    out = {}
    for label, v in zip((*SETUPS, "dry_minus_wet"),
                        (people[:, 0], people[:, 1], scale * (people[:, 0] - people[:, 1]))):
        ci = np.quantile(v[draws].mean(axis=1), [0.025, 0.975])
        out[label] = dict(mean=float(v.mean()), ci95=ci.tolist())
    out["difference_unit"] = "percentage points" if scale == 100 else "native"
    return out


def control(rotations):
    rng = np.random.default_rng(5221)
    draws = np.empty((999, len(rotations)))
    for row in draws:
        for j, aucs in enumerate(rotations):
            row[j] = aucs[rng.integers(1, len(aucs))]
    pooled = draws.reshape(999, 8, 2, 2).mean(axis=3).mean(axis=1)
    return {s: dict(median=float(np.median(v)),
                    range95=np.quantile(v, [0.025, 0.975]).tolist())
            for s, v in zip(SETUPS, pooled.T)}


def analyse(pairs):
    require(len(pairs) == 8, "pairs")
    counts = {s: {} for s in SETUPS}
    metrics, rotations = [], []
    with np.errstate(invalid="raise", divide="raise", over="raise"):
        for pair in pairs:
            models = _models(pair, counts)
            for s in SETUPS:
                for source in pair[s][3:5]:
                    run = load_epochs(source)
                    _tally(counts[s], "held_out", run.y)
                    row = quality(run)
                    aucs = rotation_aucs(run.y, score(models[s], features(run.eeg)))
                    rotations.append(aucs)
                    metrics.append(dict(**row, auc=aucs[0]))
        estimates = {}
        for key in metrics[0]:
            values = np.array([r[key] for r in metrics]).reshape(8, 2, 2)
            estimates[key] = paired(values, 100 if key in ("flagged", "large", "flat", "rail") else 1)
        return dict(pairs=8, counts=counts, estimates=estimates, shifted_auc=control(rotations))


def main():
    try:
        for name in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES", "OMP_NUM_THREADS",
                     "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
            require(os.getenv(name) == ("-1" if "DEVICES" in name else "1"), "CPU mask")
        root = Path(os.environ.get("FIDETYPE_BCI_DATA", Path.home() / "bci-data"))
        code = repo_digest(Path(__file__))
        result = analyse(verify_inputs(root / "raw" / "g5-dry-wet"))
        spec = pins()
        require(repo_digest(Path(__file__)) == code, "code")
        result.update(gates="valid", python=platform.python_version(), numpy=np.__version__,
                      code_sha256_lf=code, freeze_sha256_lf=FREEZE,
                      inventory_sha256=spec["inventory_sha256"])
        output = json.dumps(result, allow_nan=False, sort_keys=True, indent=2)
    except Exception as error:
        gate = str(error) if isinstance(error, Invalid) else "input or computation"
        print(json.dumps(dict(gates="invalid", reason=gate)))
        return 1
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
