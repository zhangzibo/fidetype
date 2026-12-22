"""Rebuild the frozen Go study inputs in the conditional study's private folder."""
import importlib.util
import json
import os
from pathlib import Path
import sys

import numpy as np

PARENT = Path(__file__).resolve().parent.with_name("2026-12-21-ghost-attention-lapse")


def _modules():
    spec = importlib.util.spec_from_file_location("_lapse_parent_runner", PARENT / "run.py")
    parent = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(parent)
    import recordings
    import scoring
    from fidetype.ghost.detectors import attention, errp

    for module, file in ((parent, PARENT / "run.py"), (recordings, PARENT / "recordings.py"),
                         (scoring, PARENT / "scoring.py"), (attention, parent.DETECTORS / "attention.py"),
                         (errp, parent.DETECTORS / "errp.py")):
        if Path(module.__file__).resolve() != file:
            raise ValueError("unexpected source")
    if recordings.CHANNELS != attention.CHANNELS:
        raise ValueError("channel mismatch")
    return parent, recordings.recording, attention.features, scoring._folds


def _files(event, pin):
    return [event.with_name(event.name.removesuffix("_events.tsv") + s) for s in pin["suffixes"]]


def _roster(paths, pin):
    events = sorted((p for p in paths if p.name.endswith("_events.tsv")), key=lambda p: p.name)
    names = [p.name.split("_")[0] for p in events]
    expected = {p for event in events for p in _files(event, pin)}
    if (len(paths) != 224 or expected != set(paths) or len(names) != 56
            or names != sorted(set(names))):
        raise ValueError("invalid roster")
    return events, np.asarray(names)


def _validate(row, reasons):
    counts, segments, y, x = row
    n = len(y)
    if (not n or segments.shape != (n,) or y.shape != (n,) or x.shape != (n, 92)
            or segments.dtype.kind not in "iu" or y.dtype.kind not in "iu"
            or segments[0] < 0 or segments[-1] >= 15 or (segments[1:] < segments[:-1]).any()
            or not np.isin(y, [0, 1]).all() or x.dtype != np.float64 or not np.isfinite(x).all()):
        raise ValueError("invalid extracted arrays")
    lapses = counts["miss"] + counts["slow"]
    if (any(type(v) is not int or v < 0 for v in counts.values())
            or n + sum(counts[k] for k in reasons) != counts["complete"]
            or lapses + counts["timely"] != counts["complete"]
            or y.sum() > lapses or n - y.sum() > counts["timely"]):
        raise ValueError("inconsistent extraction counts")


def _roles(strata, folds, rows, analysis):
    sizes = np.array([len(y) for _, _, y, _ in rows])
    cases = np.array([int(y.sum()) for _, _, y, _ in rows])
    eligible = (cases >= 10) & (sizes - cases >= 10)
    by_prefix = {p: int(np.sum(eligible & (strata == p))) for p in "PT"}
    if (not analysis["eligibility_pass"] or analysis["status"] != "scored"
            or analysis["rows"] != sizes.sum() or analysis["prevalence"] != cases.sum() / sizes.sum()
            or analysis["eligible"] != eligible.sum() or analysis["eligible_by_prefix"] != by_prefix
            or eligible.sum() < 36 or min(by_prefix.values()) < 14):
        raise ValueError("eligibility mismatch")
    for k in range(7):
        test, cal = folds == k, folds == (k + 1) % 7
        if any(np.sum(test & (strata == p)) != 4 for p in "PT"):
            raise ValueError("invalid split")
        for mask in (~(test | cal), cal):
            if not 0 < cases[mask].sum() < sizes[mask].sum():
                raise ValueError("missing class")
    return sizes


def _load(folder, signature):
    parent, recording, features, folds = _modules()
    data = Path(os.environ.get("FIDETYPE_BCI_DATA", Path.home() / "bci-data"))
    if (not folder.is_dir() or folder.resolve().is_relative_to(parent.ROOT)
            or folder.resolve().is_relative_to((data / "derived" / PARENT.name).resolve())):
        raise ValueError("expected a separate private directory")
    old = json.loads((PARENT / "results/aggregate.json").read_bytes())
    sources = parent.code_hashes()
    pin = json.loads((PARENT / "freeze.json").read_bytes())["data"]
    if (sources != old["provenance"]["sources_sha256_lf"]
            or pin["manifest_sha256"] != old["provenance"]["manifest_sha256"]):
        raise ValueError("parent provenance mismatch")
    paths = parent.verify_inputs(data / "raw/attlapse/extracted/BIDS", pin)
    events, names = _roster(paths, pin)
    strata, assignments = folds(names)
    print("Verified 224 inputs", file=sys.stderr, flush=True)
    rows = []
    for i, path in enumerate(events):
        def compute(path=path):
            result = parent.extract(path, recording, features)
            # Never save a part if its inputs changed during extraction.
            if any(parent.stamp(p) != paths[p] for p in _files(path, pin)):
                raise ValueError("recording changed")
            return result

        for suffix in ("npz", "partial"):
            part = folder / f"part-{i:02d}.{suffix}"
            if part.is_symlink() or (part.exists() and part.stat().st_nlink != 1):
                raise ValueError("linked checkpoint")
            if suffix == "npz" and part.exists():
                with np.load(part, allow_pickle=False) as saved:
                    slot = saved["index"]
                    if slot.shape != () or slot.dtype.kind not in "iu" or slot.item() != i:
                        raise ValueError("invalid checkpoint slot")
        row = parent.checkpoint(folder, i, signature, compute)
        _validate(row, parent.REASONS)
        rows.append(row)
        if (i + 1) % 8 == 0:
            print(f"Checked {i + 1}/56", file=sys.stderr, flush=True)

    if any(parent.stamp(p) != stamp for p, stamp in paths.items()) or parent.code_hashes() != sources:
        raise ValueError("inputs changed")
    counts = parent.data_report(rows)
    if not counts["pass"] or counts != old["data_gate"]:
        raise ValueError("parent data gate mismatch")
    sizes = _roles(strata, assignments, rows, old["analysis"])
    segments, y, x = (np.concatenate(parts) for parts in list(zip(*rows))[1:])
    return np.repeat(names, sizes), segments, y, x, counts, old


def load(folder: Path, signature: str):
    """Return parent-ordered IDs, segments, labels, features, data gate and aggregate."""
    try:
        return _load(folder, signature)
    except Exception:
        raise ValueError("Conditional input verification failed") from None
