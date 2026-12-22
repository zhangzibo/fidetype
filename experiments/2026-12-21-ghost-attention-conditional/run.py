"""One CPU process for the frozen conditional attention analysis."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import sys

for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ[key] = "1"
os.environ["HIP_VISIBLE_DEVICES"] = os.environ["CUDA_VISIBLE_DEVICES"] = "-1"

import numpy as np
import scipy


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PARENT = HERE.parent / "2026-12-21-ghost-attention-lapse"
LOCK = "4bfa5f5bbbf1e5953805bd3d917c1da5ccd3e0111d37ed8e72eb5e533e68ea0f"
ARMS = {"CP": range(1, 1000), "S1": range(10001, 10200)}


def sha(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def provenance():
    lock = HERE / "freeze.json"
    if sha(lock) != LOCK:
        raise ValueError("changed freeze")
    frozen = json.loads(lock.read_bytes())
    for name, expected in frozen["sha256_lf"].items():
        if sha(ROOT / name) != expected:
            raise ValueError("changed pinned source")
    sources = {name: sha(HERE / name) for name in ("run.py", "inputs.py", "assessment.py", "conditional.py")}
    return dict(freeze_sha256_lf=LOCK, manifest_sha256=frozen["manifest_sha256"],
                sources_sha256_lf=sources, python=platform.python_version(),
                numpy=np.__version__, scipy=scipy.__version__)


def fingerprint(value):
    raw = json.dumps(value, allow_nan=False, sort_keys=True).encode()
    return hashlib.sha256(raw).hexdigest()


def progress(message):
    print(message, file=sys.stderr, flush=True)


def save(path, payload):
    temp = path.with_suffix(".partial")
    temp.write_text(json.dumps(payload, allow_nan=False), encoding="utf-8")
    temp.replace(path)


def restore(path, signature, arm):
    if not path.exists():
        return []
    state = json.loads(path.read_bytes())
    checksum = state.pop("checksum")
    values = state["values"]
    if (state["signature"] != signature or state["arm"] != arm
            or checksum != fingerprint(state)
            or not isinstance(values, list) or len(values) > len(ARMS[arm])
            or any(type(x) is not float or not -1 <= x <= 1 for x in values)):
        raise ValueError("checkpoint mismatch")
    return values


def sample(folds, total, delta, permuted, seed, raw):
    rng = np.random.default_rng(seed)
    q = np.full(total, np.nan)
    for fold in folds:
        part = permuted(fold, rng, raw=raw)
        if part.shape != fold.test.shape or not np.isnan(q[fold.test]).all():
            raise ValueError("misaligned permutation")
        q[fold.test] = part
    if not np.isfinite(q).all() or (q < 0).any() or (q > 1).any():
        raise ValueError("invalid permutation scores")
    return float(delta(q))


def simulate(folder, signature, arm, calculate):
    path = folder / (arm + ".json")
    values = restore(path, signature, arm)
    seeds = ARMS[arm]
    for seed in seeds[len(values):]:
        value = float(calculate(seed, arm == "S1"))
        if not -1 <= value <= 1:
            raise ValueError("invalid AUC difference")
        values.append(value)
        if len(values) % 10 == 0 or len(values) == len(seeds):
            state = dict(arm=arm, signature=signature, values=values)
            save(path, {**state, "checksum": fingerprint(state)})
            progress(f"{arm} {len(values)}/{len(seeds)}")
    return values


def workspace(name):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,48}", name):
        raise ValueError("invalid run name")
    data = Path(os.environ.get("FIDETYPE_BCI_DATA", Path.home() / "bci-data"))
    base = data / "derived"
    folder = base / HERE.name / name
    if folder.resolve().is_relative_to(ROOT) or folder.resolve() != base.resolve() / HERE.name / name:
        raise ValueError("expected separate private directory")
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", required=True, help="unique local run name, reuse to resume")
    args = parser.parse_args()
    info = provenance()
    folder = workspace(args.checkpoint)
    sys.path[:0] = [str(ROOT / "src"), str(HERE), str(PARENT)]
    import assessment
    import conditional
    import inputs
    import scoring

    for module, origin in [(assessment, HERE), (conditional, HERE), (inputs, HERE), (scoring, PARENT)]:
        if Path(module.__file__).resolve().parent != origin:
            raise ValueError("unexpected import")
    progress("Verifying parent inputs")
    ids, segments, y, x, counts, old = inputs.load(folder, fingerprint(info))
    if counts != old["data_gate"] or not counts["pass"]:
        raise ValueError("parent data check failed")
    names, person = np.unique(ids, return_inverse=True)
    _, assignments = scoring._folds(names)
    folds = conditional.prepare(x, y, assignments[person])
    observed, delta = assessment.verify(ids, segments, y, x, folds, old)
    progress("Parent reproduction verified")
    # Index repeats by the exact ordered rows as well as sources and environment.
    signature = hashlib.sha256(fingerprint(info).encode())
    for arr in (ids, segments, y, x):
        signature.update(np.ascontiguousarray(arr).tobytes())
    def calculate(seed, raw):
        return sample(folds, len(ids), delta, conditional.permuted, seed, raw)

    draws = {arm: simulate(folder, signature.hexdigest(), arm, calculate) for arm in ARMS}
    metrics = assessment.finish(observed, draws["CP"], draws["S1"])
    if provenance() != info:
        raise ValueError("sources changed")
    report = dict(provenance=info, data_gate=counts, analysis=metrics)
    print(json.dumps({"report": report, "draws": draws}, allow_nan=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        raise SystemExit(f"Conditional replay stopped ({type(exc).__name__}). No report released.") from None
