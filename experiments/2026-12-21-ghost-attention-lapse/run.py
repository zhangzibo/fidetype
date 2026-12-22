"""Registered ATTLAPSE replay. No live actions or network access."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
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
DETECTORS = ROOT / "src/fidetype/ghost/detectors"
FROZEN = "063fd6d0e557482c9eb03b1ca418a239681c6649d5b4929bc598e803576fabfa"
REASONS = ("nonfinite", "constant_physical", "constant_bipolar")


def sha(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def code_hashes():
    lock = HERE / "freeze.json"
    if sha(lock) != FROZEN:
        raise ValueError("freeze changed")
    pins = json.loads(lock.read_bytes())
    for name, value in pins["sha256_lf"].items():
        if sha(ROOT / name) != value:
            raise ValueError("frozen source changed")
    files = [lock, HERE / "run.py", HERE / "recordings.py", HERE / "scoring.py",
             DETECTORS / "attention.py"]
    return {**pins["sha256_lf"], **{p.relative_to(ROOT).as_posix(): sha(p) for p in files}}


def stamp(path):
    st = path.stat()
    return st.st_size, st.st_mtime_ns, st.st_ino


def verify_inputs(root, pin):
    files = sorted((p for p in root.rglob("*") if p.name.endswith(tuple(pin["suffixes"]))
                    and p.is_file()), key=lambda p: p.relative_to(root).as_posix())
    before = {p: stamp(p) for p in files}
    if len(files) != pin["file_count"] or sum(s[0] for s in before.values()) != pin["total_bytes"]:
        raise ValueError("inventory mismatch")
    manifest = hashlib.sha256()
    for path in files:
        h = hashlib.sha256()
        with path.open("rb") as src:
            while chunk := src.read(4 << 20):
                h.update(chunk)
        manifest.update(f"{h.hexdigest()}  {path.relative_to(root).as_posix()}\n".encode())
    if manifest.hexdigest() != pin["manifest_sha256"]:
        raise ValueError("input checksum mismatch")
    return before


def quality(data):
    if data.ndim != 3 or data.shape[1:] != (14, 8192) or data.dtype != np.float64:
        raise ValueError("unexpected window")
    finite = np.isfinite(data).all(axis=(1, 2))
    keep = finite.copy()
    keep[finite] = (np.ptp(data[finite], axis=2) > 0).all(axis=1)
    physical = int(finite.sum() - keep.sum())
    eyes = data[keep, :4]
    keep[keep] = (np.ptp(eyes[:, ::2] - eyes[:, 1::2], axis=2) > 0).all(axis=1)
    return keep, dict(zip(REASONS, (int((~finite).sum()), physical,
                                    int(finite.sum() - keep.sum()) - physical)))


def extract(path, recording, features):
    counts, batches = recording(path)
    losses = Counter({reason: 0 for reason in REASONS})
    prev = -1
    parts = []
    for samples, segments, labels, data in batches:
        n = len(samples)
        if not n or samples.shape != segments.shape or labels.shape != (n,) or len(data) != n:
            raise ValueError("unaligned batch")
        if samples[0] <= prev or np.any(samples[1:] <= samples[:-1]) or not np.isin(labels, [0, 1]).all():
            raise ValueError("invalid order or outcome")
        prev = samples[-1]
        keep, rejected = quality(data)
        losses.update(rejected)
        if keep.any():
            x = features(data[keep])
            if x.shape != (keep.sum(), 92) or not np.isfinite(x).all():
                raise ValueError("invalid feature block")
            parts.append((segments[keep], labels[keep], x))
    empty = (np.empty(0, int), np.empty(0, int), np.empty((0, 92)))
    arrays = tuple(np.concatenate(v) for v in zip(*parts)) if parts else empty
    if len(arrays[0]) + sum(losses.values()) != counts["complete"]:
        raise ValueError("incomplete extraction")
    return ({**counts, **losses}, *arrays)


def data_report(rows):
    """No filtering by outcome. Quality failure stops the whole replay."""
    counts = Counter()
    for c, _, _, _ in rows:
        counts.update(c)
    if (Counter(c["channels"] for c, *_ in rows) != {73: 49, 80: 7}
            or Counter(c["go"] for c, *_ in rows) != {720: 53, 719: 3}
            or counts["response"] != 41187
            or any(c["nogo"] != 90 or c["probes"] != 15 for c, *_ in rows)):
        raise ValueError("unexpected study totals")
    kept = sum(len(y) for _, _, y, _ in rows)
    failures = sum(c["complete"] == 0 or 10 * len(y) < 9 * c["complete"]
                   for c, _, y, _ in rows)
    complete = counts["complete"]
    boundaries = {k: counts["excluded_" + k] for k in ("tail", "history", "outcome")}
    if (counts["slow"] + counts["miss"] + counts["timely"] != complete
            or sum(boundaries.values()) + complete != counts["go"]
            or sum(counts[k] for k in REASONS) + kept != complete):
        raise ValueError("outcome or exclusion accounting")
    return {
        "recordings": len(rows), "go": counts["go"], "nogo": counts["nogo"],
        "response_markers": counts["response"], "probe_pairs": counts["probes"],
        "outside_complete_windows": boundaries, "complete": complete,
        "before_quality": {k: counts[k] for k in ("anticipations", "multiple", "miss", "slow", "timely")},
        "excluded": {k: counts[k] for k in REASONS}, "kept": kept,
        "retained_lapses": sum(int(y.sum()) for _, _, y, _ in rows),
        "below_person_floor": failures,
        "pass": bool(failures == 0 and 20 * kept >= 19 * complete),
    }


def checkpoint(folder, index, signature, compute):
    """Resume only completed extractions for these exact inputs and sources."""
    path = folder / f"part-{index:02d}.npz"
    if path.exists():
        with np.load(path, allow_pickle=False) as z:
            if (str(z["signature"]) != signature or "index" not in z.files
                    or int(z["index"]) != index):
                raise ValueError("start a fresh run")
            return json.loads(str(z["counts"])), z["segments"], z["y"], z["x"]
    counts, segments, y, x = compute()
    tmp = path.with_suffix(".partial")
    with tmp.open("wb") as stream:
        np.savez(stream, signature=signature, index=index, counts=json.dumps(counts),
                 segments=segments, y=y, x=x)
    tmp.replace(path)
    return counts, segments, y, x


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", help="optional private run name, reuse to resume extraction")
    args = parser.parse_args()
    data = Path(os.environ.get("FIDETYPE_BCI_DATA", Path.home() / "bci-data"))
    pin = json.loads((HERE / "freeze.json").read_bytes())["data"]
    provenance = dict(sources_sha256_lf=code_hashes(), manifest_sha256=pin["manifest_sha256"],
                      python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__)
    signature = hashlib.sha256(json.dumps(provenance, sort_keys=True).encode()).hexdigest()
    folder = None
    if args.checkpoint:
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,48}", args.checkpoint):
            raise ValueError("invalid run name")
        folder = (data / "derived" / HERE.name / args.checkpoint).resolve()
        if folder.is_relative_to(ROOT) or not folder.is_relative_to((data / "derived").resolve()):
            raise ValueError("expected a private directory")
        folder.mkdir(parents=True, exist_ok=True)

    sys.path[:0] = [str(ROOT / "src"), str(HERE)]
    import recordings
    import scoring
    from fidetype.ghost.detectors import attention, errp

    for module, directory in ((recordings, HERE), (scoring, HERE), (attention, DETECTORS), (errp, DETECTORS)):
        if Path(module.__file__).resolve().parent != directory:
            raise ValueError("unexpected module origin")
    if recordings.CHANNELS != attention.CHANNELS:
        raise ValueError("physical channels do not match the detector")
    paths = verify_inputs(data / "raw/attlapse/extracted/BIDS", pin)
    print("Verified input manifest", file=sys.stderr, flush=True)
    events = sorted((p for p in paths if p.name.endswith("_events.tsv")), key=lambda p: p.name)
    ids = [p.name.split("_")[0] for p in events]
    if len(set(ids)) != 56 or len(events) != 56:
        raise ValueError("invalid roster")
    rows = []
    for i, path in enumerate(events):
        def compute(path=path):
            return extract(path, recordings.recording, attention.features)
        rows.append(checkpoint(folder, i, signature, compute) if folder else compute())
        if (i + 1) % 8 == 0:
            print(f"Extracted {i + 1}/56", file=sys.stderr, flush=True)

    if any(stamp(p) != s for p, s in paths.items()):
        raise ValueError("inputs changed")
    report = {"provenance": provenance, "data_gate": data_report(rows)}
    if report["data_gate"]["pass"]:
        people = np.repeat(ids, [len(y) for _, _, y, _ in rows])
        segments, y, x = (np.concatenate(parts) for parts in list(zip(*rows))[1:])
        report["analysis"] = scoring.analyse(people, segments, y, x, attention.AttentionDetector)
    if code_hashes() != provenance["sources_sha256_lf"]:
        raise ValueError("source changed")
    print(json.dumps(report, allow_nan=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        # Never publish an exception message carrying a local file name or a row.
        raise SystemExit(f"Replay stopped ({type(exc).__name__}). No results released.") from None
